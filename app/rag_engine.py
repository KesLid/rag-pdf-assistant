"""Pure-Python hybrid BM25 + TF-IDF lexical RAG retriever tuned for Polish & English."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Iterable, Optional

from app.models import ChunkRecord, Citation

_POLISH_FOLD_TABLE = str.maketrans(
    {
        "ą": "a",
        "ć": "c",
        "ę": "e",
        "ł": "l",
        "ń": "n",
        "ó": "o",
        "ś": "s",
        "ź": "z",
        "ż": "z",
        "Ą": "a",
        "Ć": "c",
        "Ę": "e",
        "Ł": "l",
        "Ń": "n",
        "Ó": "o",
        "Ś": "s",
        "Ź": "z",
        "Ż": "z",
    }
)

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[:./-][a-z0-9]+)?")

_STOPWORDS = frozenset(
    {
        # Polish stopwords
        "i", "w", "z", "na", "do", "o", "u", "a", "po", "za", "od", "ze", "we",
        "czy", "jest", "sa", "jak", "jaki", "jaka", "jakie", "jakich", "jakim",
        "ile", "przy", "dla", "oraz", "lub", "albo", "nie", "sie", "to", "ten",
        "ta", "te", "tym", "tego", "tej", "tych", "przez", "nad", "pod", "bez",
        "jako", "co", "gdzie", "kiedy", "kto", "ma", "maja", "mozna", "moze",
        "byc", "byl", "byla", "byly", "jego", "jej", "ich", "nas", "nam", "tak",
        "tez", "juz", "tylko", "ktory", "ktora", "ktore", "ktorych", "ktorym",
        "wszystkie", "wszystkich", "kazdy", "kazda", "kazde", "zostac", "zostal",
        "zostala", "zostaly", "bedzie", "beda", "bardzo", "wiecej", "mniej",
        "przysluguje", "dotyczy", "dziala", "wynosi", "sa", "sie", "wraz",
        # English stopwords
        "the", "is", "are", "was", "were", "be", "been", "being", "of", "in",
        "to", "for", "and", "or", "an", "on", "at", "with", "from", "by", "as",
        "what", "how", "when", "where", "who", "which", "does", "do", "did",
        "can", "could", "should", "would", "have", "has", "had", "this", "that",
        "these", "those", "it", "its", "about", "into", "their", "our", "your",
    }
)

# Common Polish inflectional suffixes ordered longest-first.
_PL_SUFFIXES = (
    "owaniu", "owanie", "owania", "owaniem", "owych", "owego", "owemu", "owymi",
    "owej", "iami", "kach", "kami", "aniu", "anie", "ania", "enia", "eniu", "enie",
    "osci", "osc", "ach", "ami", "ego", "emu", "ych", "ymi", "owe", "owa", "owy",
    "nej", "nym", "nych", "nego", "nemu", "ow", "om", "em", "ej", "ie", "ia",
    "iu", "ii", "ki", "ka", "ke", "ku", "ch", "cy", "ce", "ci", "ne", "na", "ny",
    "a", "e", "i", "o", "u", "y",
)

# Lightweight domain synonym groups (diacritic-folded) to bridge phrasing variations.
_SYNONYM_GROUPS: tuple[frozenset[str], ...] = (
    frozenset({"kosztuje", "koszt", "cena", "cennik", "oplata", "abonament", "stawka", "price", "cost"}),
    frozenset({"rabat", "znizka", "upust", "discount"}),
    frozenset({"rocznej", "rocznym", "roczny", "roczna", "rok", "annual", "yearly"}),
    frozenset({"platnosci", "platnosc", "rozliczeniu", "rozliczenie", "faktura", "fakturowanie", "payment", "invoice"}),
    frozenset({"zdalnej", "zdalna", "zdalnie", "zdalny", "remote"}),
    frozenset({"wsparcie", "wsparcia", "helpdesk", "support", "service"}),
    frozenset({"godzinach", "godziny", "godzin", "hours"}),
    frozenset({"incydent", "incydentow", "naruszenie", "awaria", "bezpieczenstwa", "bezpieczenstwo", "security"}),
    frozenset({"zwrot", "wydatkow", "kosztow", "reimbursement", "delegacje"}),
    frozenset({"gwarancja", "gwarancji", "warranty"}),
    frozenset({"migracja", "migracji", "chmury", "chmurowej", "cloud"}),
    frozenset({"reakcji", "sla", "dostepnosc"}),
    frozenset({"szyfrowanie", "szyfrowania", "szyfrowane", "aes-256", "tls", "encryption"}),
    frozenset({"backup", "backupy", "backupow", "kopie", "kopii", "zapasowe", "zapasowych"}),
    frozenset({"rodo", "gdpr", "uodo", "iod"}),
    frozenset({"retencji", "retencja", "przechowywania", "przechowywane", "retention"}),
    frozenset({"pentesty", "penetracyjne", "penetracyjnych"}),
)

_SYNONYM_LOOKUP: dict[str, str] = {}
for _group_idx, _group in enumerate(_SYNONYM_GROUPS):
    _tag = f"syn_{_group_idx}"
    for _term in _group:
        _SYNONYM_LOOKUP[_term] = _tag


def fold_polish(text: str) -> str:
    """Lowercase text and fold Polish diacritics into ASCII equivalents."""
    return text.translate(_POLISH_FOLD_TABLE).lower()


def stem_token(token: str) -> str:
    """Apply lightweight Polish/English stemming while keeping short acronyms intact."""
    if len(token) <= 4 or token[0].isdigit():
        return token

    for suffix in _PL_SUFFIXES:
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            return token[: -len(suffix)]
    return token


def tokenize_terms(text: str, include_synonyms: bool = False) -> list[str]:
    """Tokenize text into folded + stemmed lexical terms (excluding stopwords)."""
    folded = fold_polish(text)
    raw_tokens = _TOKEN_RE.findall(folded)
    terms: list[str] = []

    for tok in raw_tokens:
        if len(tok) < 2 and not tok.isdigit():
            continue
        if tok in _STOPWORDS:
            continue

        stemmed = stem_token(tok)
        if stemmed in _STOPWORDS:
            continue

        terms.append(stemmed)
        if stemmed != tok:
            terms.append(tok)

        if include_synonyms:
            syn_tag = _SYNONYM_LOOKUP.get(tok) or _SYNONYM_LOOKUP.get(stemmed)
            if syn_tag:
                terms.append(syn_tag)

    return terms


def tokenize_content_words(text: str) -> list[str]:
    """Extract primary content stems for exact query-coverage evaluation."""
    folded = fold_polish(text)
    result: list[str] = []
    for tok in _TOKEN_RE.findall(folded):
        if len(tok) < 2 and not tok.isdigit():
            continue
        if tok in _STOPWORDS:
            continue
        stemmed = stem_token(tok)
        if stemmed in _STOPWORDS:
            continue
        result.append(stemmed)
    return result


@dataclass
class RetrievedChunk:
    """Internal search hit combining a ChunkRecord with its relevance score and excerpt."""

    chunk: ChunkRecord
    score: float
    excerpt: str

    def to_citation(self) -> Citation:
        return Citation(
            document_id=self.chunk.document_id,
            filename=self.chunk.filename,
            page_number=self.chunk.page_number,
            chunk_index=self.chunk.chunk_index,
            excerpt=self.excerpt,
            score=round(max(0.0, min(1.0, self.score)), 4),
        )


class HybridRAGEngine:
    """Hybrid BM25 + TF-IDF cosine + term-coverage retriever for Polish & English PDFs."""

    def __init__(
        self,
        k1: float = 1.5,
        b: float = 0.75,
        min_score: float = 0.18,
    ) -> None:
        self.k1 = k1
        self.b = b
        self.min_score = min_score

    def _build_excerpt(self, chunk_text: str, query_stems: set[str], max_len: int = 380) -> str:
        """Select the highest-signal snippet from a chunk while preserving exact wording."""
        cleaned = chunk_text.strip()
        if len(cleaned) <= max_len:
            return cleaned

        lines = [ln.strip() for ln in cleaned.split("\n") if ln.strip()]
        if not lines:
            return cleaned[: max_len - 1].rstrip() + "…"

        scored_indices: list[tuple[int, int]] = []
        for idx, line in enumerate(lines):
            line_stems = set(tokenize_content_words(line))
            hits = len(line_stems & query_stems)
            scored_indices.append((hits, idx))

        best_hits, best_idx = max(scored_indices, key=lambda pair: (pair[0], -pair[1]))
        if best_hits == 0:
            return cleaned[: max_len - 1].rstrip() + "…"

        # Expand around the best matching line to preserve context.
        selected = [lines[best_idx]]
        total_chars = len(lines[best_idx])
        left = best_idx - 1
        right = best_idx + 1

        while (left >= 0 or right < len(lines)) and total_chars < max_len:
            added = False
            if right < len(lines) and total_chars + len(lines[right]) + 1 <= max_len:
                selected.append(lines[right])
                total_chars += len(lines[right]) + 1
                right += 1
                added = True
            if left >= 0 and total_chars + len(lines[left]) + 1 <= max_len:
                selected.insert(0, lines[left])
                total_chars += len(lines[left]) + 1
                left -= 1
                added = True
            if not added:
                break

        snippet = "\n".join(selected)
        if len(snippet) > max_len:
            snippet = snippet[: max_len - 1].rstrip() + "…"
        return snippet

    def search(
        self,
        question: str,
        chunks: Iterable[ChunkRecord],
        document_ids: Optional[list[str]] = None,
        top_k: int = 4,
    ) -> list[RetrievedChunk]:
        """Rank chunks for a question, filtering out-of-scope queries below min_score."""
        candidate_chunks = list(chunks)
        if document_ids is not None:
            allowed_ids = set(document_ids)
            candidate_chunks = [c for c in candidate_chunks if c.document_id in allowed_ids]

        if not candidate_chunks:
            return []

        query_terms = tokenize_terms(question, include_synonyms=True)
        query_stems = list(dict.fromkeys(tokenize_content_words(question)))
        if not query_terms or not query_stems:
            return []

        query_stem_set = set(query_stems)
        query_folded = fold_polish(question)
        query_bigrams = [
            f"{query_stems[i]} {query_stems[i + 1]}"
            for i in range(len(query_stems) - 1)
        ]

        # Tokenize corpus once for this query.
        doc_term_lists: list[list[str]] = []
        doc_term_counters: list[Counter[str]] = []
        doc_stem_sets: list[set[str]] = []
        doc_syn_sets: list[set[str]] = []
        df: Counter[str] = Counter()

        for chunk in candidate_chunks:
            terms = tokenize_terms(chunk.text, include_synonyms=True)
            counter = Counter(terms)
            doc_term_lists.append(terms)
            doc_term_counters.append(counter)
            doc_stem_sets.append(set(tokenize_content_words(chunk.text)))
            doc_syn_sets.append({t for t in counter if t.startswith("syn_")})
            for unique_term in counter:
                df[unique_term] += 1

        num_docs = len(candidate_chunks)
        avg_dl = sum(len(t) for t in doc_term_lists) / max(1, num_docs)

        # Compute IDF smoothed for small corpora (works accurately even with 1 document).
        idf: dict[str, float] = {}
        for term, doc_freq in df.items():
            idf[term] = math.log(((num_docs - doc_freq + 0.5) / (doc_freq + 0.5)) + 1.0)

        # Query TF-IDF vector.
        query_tf = Counter(query_terms)
        query_vec: dict[str, float] = {}
        for term, freq in query_tf.items():
            term_idf = idf.get(term, math.log(num_docs + 1.5))
            query_vec[term] = (1.0 + math.log(freq)) * term_idf
        query_norm = math.sqrt(sum(v * v for v in query_vec.values())) or 1.0

        query_syns = {t for t in query_terms if t.startswith("syn_")}

        hits: list[RetrievedChunk] = []
        for idx, chunk in enumerate(candidate_chunks):
            d_counter = doc_term_counters[idx]
            d_len = len(doc_term_lists[idx])
            if d_len == 0:
                continue

            # Direct stem matches & synonym matches.
            direct_matches = query_stem_set & doc_stem_sets[idx]
            syn_matches = query_syns & doc_syn_sets[idx]

            # Require at least one direct stem match (or two distinct synonym matches)
            # so completely unrelated queries never hallucinate relevance.
            if not direct_matches and len(syn_matches) < 2:
                continue

            # 1. BM25 score
            bm25 = 0.0
            for term in query_tf:
                tf = d_counter.get(term, 0)
                if tf == 0:
                    continue
                term_idf = idf.get(term, 0.0)
                weight = 0.55 if term.startswith("syn_") else 1.0
                denom = tf + self.k1 * (1.0 - self.b + self.b * (d_len / max(1.0, avg_dl)))
                bm25 += weight * term_idf * ((tf * (self.k1 + 1.0)) / denom)

            bm25_norm = bm25 / (bm25 + 2.5) if bm25 > 0 else 0.0

            # 2. TF-IDF cosine similarity
            dot_product = 0.0
            doc_norm_sq = 0.0
            for term, freq in d_counter.items():
                val = (1.0 + math.log(freq)) * idf.get(term, 0.0)
                doc_norm_sq += val * val
                if term in query_vec:
                    dot_product += val * query_vec[term]
            doc_norm = math.sqrt(doc_norm_sq) or 1.0
            cosine = dot_product / (query_norm * doc_norm)

            # 3. Query term coverage (direct + partial credit for synonyms)
            effective_matched = len(direct_matches) + 0.5 * len(syn_matches)
            coverage = min(1.0, effective_matched / max(1, len(query_stem_set)))

            # 4. Exact phrase / bigram bonus
            chunk_folded = fold_polish(chunk.text)
            phrase_bonus = 0.0
            if len(query_folded) >= 6 and query_folded in chunk_folded:
                phrase_bonus = 0.12
            elif query_bigrams:
                chunk_stem_seq = " ".join(tokenize_content_words(chunk.text))
                if any(bg in chunk_stem_seq for bg in query_bigrams):
                    phrase_bonus = 0.07

            combined = (0.48 * bm25_norm) + (0.28 * cosine) + (0.24 * coverage) + phrase_bonus
            combined = min(0.99, max(0.0, combined))

            # Guard against weak 1-word accidental hits on long unrelated questions.
            if len(query_stem_set) >= 3 and len(direct_matches) == 1 and not syn_matches and combined < 0.28:
                continue

            if combined >= self.min_score:
                excerpt = self._build_excerpt(chunk.text, query_stem_set)
                hits.append(RetrievedChunk(chunk=chunk, score=combined, excerpt=excerpt))

        hits.sort(
            key=lambda item: (item.score, -item.chunk.page_number, -item.chunk.chunk_index),
            reverse=True,
        )
        return hits[: max(1, top_k)]
