"""Pure-Python hybrid BM25 + TF-IDF lexical RAG retriever tuned for Polish & English."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Iterable, Literal, Optional

from app.models import (
    ChunkRecord,
    Citation,
    DocumentInfo,
    DocumentSummaryResponse,
    ExtractedFact,
    PageHighlight,
    SearchHit,
)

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


_WHITESPACE_COLLAPSE_RE = re.compile(r"\s+")
_HEADING_CANDIDATE_RE = re.compile(r"(?:^|\n)\s*(?:\d+\.\s+)?([A-ZĄĆĘŁŃÓŚŹŻ][^\n:]{5,60})(?::|\n)")

_CURATED_FOLLOWUPS: dict[str, list[str]] = {
    "cennik": [
        "Czy przysługuje rabat przy płatności rocznej lub umowie na 24 miesiące?",
        "Ile kosztuje migracja środowiska do chmury oraz audyt gotowości?",
        "Jaki jest termin płatności faktur i wysokość podatku VAT?",
        "Jakie są stawki godzinowe za prace dodatkowe poza pakietem?",
        "Czym różnią się pakiety Starter, Business i Enterprise pod względem SLA?",
    ],
    "regulamin": [
        "Jakie są zasady pracy zdalnej i wymagania techniczne VPN?",
        "W jakim czasie i jakimi kanałami należy zgłosić incydent bezpieczeństwa?",
        "Jak wygląda rozliczanie wydatków pracowniczych i limity delegacji?",
        "W jakich godzinach działa wsparcie techniczne i ile trwa gwarancja?",
        "Jak przebiega 30-dniowy proces onboardingu nowego pracownika?",
    ],
    "rodo": [
        "Jakie standardy szyfrowania (AES-256, TLS 1.3) i MFA obowiązują w firmie?",
        "Jak często wykonywane są automatyczne backupy i gdzie są replikowane?",
        "W jakim czasie zgłasza się naruszenie RODO do Prezesa UODO?",
        "Jaki jest kontakt do IOD i okres retencji dokumentacji finansowej?",
        "Jakie prawa przysługują podmiotom danych RODO i w jakim terminie są realizowane?",
    ],
}


def _fold_with_index_map(text: str) -> tuple[str, list[int]]:
    """Fold Polish diacritics & case while preserving exact character index mapping."""
    folded_chars: list[str] = []
    index_map: list[int] = []
    for idx, ch in enumerate(text):
        mapped = ch.translate(_POLISH_FOLD_TABLE).lower()
        for out_ch in mapped:
            folded_chars.append(out_ch)
            index_map.append(idx)
    return "".join(folded_chars), index_map


def _build_centered_snippet(
    display_text: str,
    match_start: int,
    match_end: int,
    max_len: int = 180,
) -> str:
    """Slice a ~180-char contextual snippet centered on the first match with clean word boundaries."""
    text_len = len(display_text)
    if text_len <= max_len:
        return display_text

    center = (match_start + match_end) // 2
    half = max_len // 2
    start = max(0, center - half)
    end = min(text_len, start + max_len)
    start = max(0, end - max_len)

    if start > 0:
        space_after = display_text.find(" ", start, min(match_start, start + 18))
        if space_after != -1:
            start = space_after + 1

    if end < text_len:
        space_before = display_text.rfind(" ", max(match_end, end - 18), end)
        if space_before != -1:
            end = space_before

    snippet = display_text[start:end].strip()
    if start > 0:
        snippet = "..." + snippet
    if end < text_len:
        snippet = snippet + "..."
    return snippet


def search_pages(
    query: str,
    pages: Iterable[tuple[DocumentInfo, int, str]],
    limit: int = 20,
) -> tuple[int, list[SearchHit]]:
    """Polish diacritic-insensitive & case-insensitive exact substring search across PDF pages."""
    normalized_query = _WHITESPACE_COLLAPSE_RE.sub(" ", query).strip()
    folded_query = fold_polish(normalized_query)
    if not folded_query:
        return 0, []

    query_len = len(folded_query)
    hits: list[SearchHit] = []
    total_matches = 0

    for doc, page_number, raw_page_text in pages:
        display_text = _WHITESPACE_COLLAPSE_RE.sub(" ", raw_page_text).strip()
        if not display_text:
            continue

        folded_text, index_map = _fold_with_index_map(display_text)
        match_count = 0
        first_pos = -1
        pos = 0
        while True:
            found_at = folded_text.find(folded_query, pos)
            if found_at == -1:
                break
            if first_pos == -1:
                first_pos = found_at
            match_count += 1
            pos = found_at + query_len

        if match_count == 0:
            continue

        total_matches += match_count
        orig_start = index_map[first_pos]
        orig_end = index_map[min(first_pos + query_len - 1, len(index_map) - 1)] + 1
        snippet = _build_centered_snippet(display_text, orig_start, orig_end, max_len=180)
        hits.append(
            SearchHit(
                document_id=doc.id,
                filename=doc.filename,
                page_number=page_number,
                match_count=match_count,
                snippet=snippet,
            )
        )

    hits.sort(key=lambda item: (-item.match_count, item.filename.lower(), item.page_number))
    return total_matches, hits[: max(1, limit)]


def compute_confidence(
    query: str,
    citations: list[Citation],
) -> tuple[float, Literal["high", "medium", "low", "none"]]:
    """Compute a calibrated 0..1 confidence score and level for retrieved citations."""
    if not citations:
        return 0.0, "none"

    top_score = max(c.score for c in citations)

    query_stems = set(tokenize_content_words(query))
    query_syns = {t for t in tokenize_terms(query, include_synonyms=True) if t.startswith("syn_")}

    cited_stems: set[str] = set()
    cited_syns: set[str] = set()
    for cit in citations:
        cited_stems.update(tokenize_content_words(cit.excerpt))
        cited_syns.update(
            t for t in tokenize_terms(cit.excerpt, include_synonyms=True) if t.startswith("syn_")
        )

    if query_stems:
        direct_cov = len(query_stems & cited_stems) / len(query_stems)
    else:
        direct_cov = top_score

    syn_bonus = (
        0.15 * (len(query_syns & cited_syns) / len(query_syns))
        if query_syns
        else 0.0
    )
    coverage = min(1.0, direct_cov + syn_bonus)

    strong_count = sum(1 for c in citations if c.score >= 0.35)
    support = min(1.0, 0.5 + 0.25 * min(2, strong_count))

    raw = (0.55 * top_score) + (0.30 * coverage) + (0.15 * support)
    score = round(max(0.0, min(1.0, raw)), 2)

    if score >= 0.72:
        level: Literal["high", "medium", "low", "none"] = "high"
    elif score >= 0.45:
        level = "medium"
    else:
        level = "low"

    return score, level


def _is_too_similar(query_stems: set[str], candidate: str) -> bool:
    if not query_stems:
        return False
    cand_stems = set(tokenize_content_words(candidate))
    if not cand_stems:
        return True
    overlap_q = len(query_stems & cand_stems) / len(query_stems)
    overlap_c = len(query_stems & cand_stems) / len(cand_stems)
    return max(overlap_q, overlap_c) >= 0.6


def generate_followup_questions(
    query: str,
    citations: list[Citation],
    max_items: int = 3,
) -> list[str]:
    """Generate up to 3 contextual Polish follow-up questions grounded in cited documents."""
    if not citations:
        return []

    query_stems = set(tokenize_content_words(query))
    candidates: list[str] = []

    cited_filenames = list(dict.fromkeys(c.filename for c in citations))
    matched_pool = False

    for fname in cited_filenames:
        folded_name = fold_polish(fname)
        if "cennik" in folded_name:
            candidates.extend(_CURATED_FOLLOWUPS["cennik"])
            matched_pool = True
        elif "regulamin" in folded_name or "procedur" in folded_name:
            candidates.extend(_CURATED_FOLLOWUPS["regulamin"])
            matched_pool = True
        elif "rodo" in folded_name or "bezpieczenstw" in folded_name:
            candidates.extend(_CURATED_FOLLOWUPS["rodo"])
            matched_pool = True

    if not matched_pool:
        top_fname = cited_filenames[0]
        # Extract section headings or prominent phrases from arbitrary uploaded PDF excerpts.
        extracted_topics: list[str] = []
        for cit in citations:
            for match in _HEADING_CANDIDATE_RE.finditer(cit.excerpt):
                topic = match.group(1).strip(" .:-•")
                if 5 <= len(topic) <= 55 and topic not in extracted_topics:
                    extracted_topics.append(topic)

        for topic in extracted_topics[:2]:
            candidates.append(
                f"Jakie szczegółowe wymagania lub liczby podano w „{top_fname}” w sekcji „{topic}”?"
            )

        candidates.extend(
            [
                f"Jakie kluczowe terminy, limity lub koszty zawiera dokument „{top_fname}”?",
                f"Czy w dokumencie „{top_fname}” opisano wyjątki lub procedury postępowania?",
                f"Jakie najważniejsze zasady podsumowuje dokument „{top_fname}”?",
            ]
        )

    selected: list[str] = []
    seen: set[str] = set()
    for cand in candidates:
        key = fold_polish(cand)
        if key in seen or _is_too_similar(query_stems, cand):
            continue
        seen.add(key)
        selected.append(cand)
        if len(selected) >= max_items:
            break

    return selected


_SUMMARY_SOFT_WRAP_RE = re.compile(r"(?<![.!?:])\n(?!\s*(?:•|-|\*|\d+\.\s))")
_SUMMARY_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-ZĄĆĘŁŃÓŚŹŻ0-9])")

_FACT_PATTERNS: tuple[tuple[Literal["kwota", "procent", "termin", "kontakt", "standard"], re.Pattern[str]], ...] = (
    (
        "kwota",
        re.compile(
            r"\b\d{1,3}(?:[ \u00a0]\d{3})*(?:[.,]\d{1,2})?\s*(?:PLN|EUR|USD|zł)"
            r"(?:\s+(?:netto|brutto))?(?:\s*/\s*(?:mies(?:\.|iąc)?|rok|godz(?:\.)?|h|dobę))?",
            re.IGNORECASE,
        ),
    ),
    (
        "procent",
        re.compile(r"\b\d{1,3}(?:[.,]\d{1,2})?\s*%"),
    ),
    (
        "termin",
        re.compile(
            r"(?:"
            r"\bco\s+\d+\s+(?:godzin(?:y|ę)?|minut(?:y)?|dni|miesi[eę]c(?:y|e)?|lat(?:a)?)\b"
            r"|\b\d{1,2}:\d{2}\s*[–-]\s*\d{1,2}:\d{2}\b"
            r"|\b\d+\s+(?:godzin(?:y|ę)?(?:\s+robocz(?:ych|e))?|minut(?:y)?|dni(?:\s+(?:w\s+tygodniu|robocz(?:ych|e)|kalendarzow(?:ych|e)))?|lat(?:a)?|miesi[eę]c(?:y|e)?)\b"
            r"|\b\d+-miesi[eę]czn[aąe]\b"
            r"|\b24/7(?:/365)?\b"
            r")",
            re.IGNORECASE,
        ),
    ),
    (
        "kontakt",
        re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b"),
    ),
    (
        "standard",
        re.compile(
            r"\b(?:AES-256|AES-128|TLS\s*1\.[23]|RODO|GDPR|UODO|ISO\s*27001|SOC\s*2"
            r"|OWASP(?:\s+ASVS)?|MFA/2FA|MFA|2FA|FIDO2(?:/WebAuthn)?|HSTS|SLA|VPN|KSeF|SAST/DAST)\b"
        ),
    ),
)

_HIGHLIGHT_SIGNAL_RE = re.compile(
    r"\d+|%|PLN|EUR|USD|VAT|SLA|MFA|2FA|VPN|24/7|AES-256|TLS|RODO|UODO|IOD|@|:",
    re.IGNORECASE,
)


def _is_boilerplate_line(line: str) -> bool:
    low = line.lower()
    if "dokument demonstracyjny" in low:
        return True
    if low.startswith("strona ") and " z " in low:
        return True
    if " | " in line or line.startswith("|"):
        return True
    return False


def _extract_page_highlights(page_number: int, raw_text: str, max_per_page: int = 2) -> list[PageHighlight]:
    """Select 1-2 substantive highlight sentences from a single page."""
    # Filter out boilerplate running header/footer lines before reflowing.
    kept_lines = [
        ln.strip()
        for ln in raw_text.splitlines()
        if ln.strip() and not _is_boilerplate_line(ln.strip())
    ]
    if not kept_lines:
        return []

    reflowed = _SUMMARY_SOFT_WRAP_RE.sub(" ", "\n".join(kept_lines))
    candidates: list[tuple[float, int, str]] = []
    seen: set[str] = set()
    order = 0

    for block in reflowed.split("\n"):
        block = block.strip()
        if not block:
            continue
        for part in _SUMMARY_SENTENCE_SPLIT_RE.split(block):
            cleaned = _WHITESPACE_COLLAPSE_RE.sub(" ", part).strip(" \t•-")
            if len(cleaned) < 30 or _is_boilerplate_line(cleaned):
                continue
            key = cleaned.lower()
            if key in seen:
                continue
            seen.add(key)

            score = 0.0
            if _HIGHLIGHT_SIGNAL_RE.search(cleaned):
                score += 2.0
            if ":" in cleaned and not cleaned.endswith(":"):
                score += 1.2
            if 50 <= len(cleaned) <= 240:
                score += 1.0
            elif len(cleaned) > 240:
                score += 0.4
            if cleaned.endswith(":"):
                score -= 2.0

            candidates.append((score, order, cleaned))
            order += 1

    if not candidates:
        return []

    top = sorted(candidates, key=lambda item: (-item[0], item[1]))[:max_per_page]
    top.sort(key=lambda item: item[1])  # preserve page reading order

    highlights: list[PageHighlight] = []
    for _, _, text in top:
        clipped = text if len(text) <= 230 else text[:229].rstrip() + "…"
        highlights.append(PageHighlight(page_number=page_number, text=clipped))
    return highlights


def _extract_document_facts(pages: dict[int, str], max_facts: int = 12) -> list[ExtractedFact]:
    """Extract deduplicated structured facts across pages, balanced across all 5 categories."""
    per_category: dict[str, list[ExtractedFact]] = {cat: [] for cat, _ in _FACT_PATTERNS}
    seen_keys: set[tuple[str, str]] = set()

    for page_num in sorted(pages.keys()):
        raw_text = pages[page_num]
        if not raw_text:
            continue
        cleaned_lines = [
            ln.strip()
            for ln in raw_text.splitlines()
            if ln.strip() and not _is_boilerplate_line(ln.strip())
        ]
        normalized = _WHITESPACE_COLLAPSE_RE.sub(" ", " ".join(cleaned_lines)).strip()
        if not normalized:
            continue

        for category, pattern in _FACT_PATTERNS:
            for match in pattern.finditer(normalized):
                value = _WHITESPACE_COLLAPSE_RE.sub(" ", match.group(0)).strip(" .,:;")
                if not value:
                    continue
                dedup_key = (category, fold_polish(value))
                if dedup_key in seen_keys:
                    continue
                seen_keys.add(dedup_key)
                per_category[category].append(
                    ExtractedFact(category=category, value=value, page_number=page_num)
                )

    # Balance facts across categories using round-robin so one category never crowds out others.
    balanced: list[ExtractedFact] = []
    cursors = {cat: 0 for cat, _ in _FACT_PATTERNS}
    cat_order = [cat for cat, _ in _FACT_PATTERNS]

    while len(balanced) < max_facts:
        progressed = False
        for cat in cat_order:
            items = per_category[cat]
            idx = cursors[cat]
            if idx < len(items):
                balanced.append(items[idx])
                cursors[cat] = idx + 1
                progressed = True
                if len(balanced) >= max_facts:
                    break
        if not progressed:
            break

    balanced.sort(key=lambda f: (f.page_number, cat_order.index(f.category)))
    return balanced


def _build_document_starter_questions(
    doc: DocumentInfo,
    facts: list[ExtractedFact],
    pages: dict[int, str],
) -> list[str]:
    """Generate 3 document-specific Polish starter questions."""
    folded_name = fold_polish(doc.filename)
    if "cennik" in folded_name:
        return [
            "Ile kosztuje pakiet Enterprise i jakie ma gwarantowane SLA?",
            "Czy przysługuje rabat przy płatności rocznej i jaki jest termin płatności faktur?",
            "Ile kosztuje migracja środowiska średniego do chmury oraz audyt gotowości?",
        ]
    if "regulamin" in folded_name or "procedur" in folded_name:
        return [
            "Ile dni w tygodniu można pracować zdalnie i jakie obowiązują core hours?",
            "W jakim czasie należy zgłosić incydent bezpieczeństwa i na jaki adres?",
            "W jakich godzinach działa wsparcie techniczne i ile trwa gwarancja?",
        ]
    if "rodo" in folded_name or "bezpieczenstw" in folded_name:
        return [
            "Jakie standardy szyfrowania (AES-256, TLS 1.3) i MFA obowiązują w firmie?",
            "W jakim czasie zgłasza się naruszenie RODO do Prezesa UODO i jaki jest kontakt do IOD?",
            "Jak często wykonywane są automatyczne backupy i ile wynosi okres retencji logów?",
        ]

    # Arbitrary user-uploaded PDF: derive tailored starter questions from facts/headings.
    questions: list[str] = []
    categories_present = {f.category for f in facts}
    if "kwota" in categories_present or "procent" in categories_present:
        questions.append(
            f"Jakie kwoty, ceny lub stawki procentowe określono w dokumencie „{doc.filename}”?"
        )
    if "termin" in categories_present:
        questions.append(
            f"Jakie najważniejsze terminy, limity czasowe lub harmonogramy zawiera „{doc.filename}”?"
        )
    if "standard" in categories_present or "kontakt" in categories_present:
        questions.append(
            f"Jakie standardy, wymagania lub dane kontaktowe wskazano w „{doc.filename}”?"
        )

    # Extract a heading if we still need more starter questions.
    if len(questions) < 3:
        for page_num in sorted(pages.keys()):
            for match in _HEADING_CANDIDATE_RE.finditer(pages[page_num]):
                topic = match.group(1).strip(" .:-•")
                if 5 <= len(topic) <= 55 and not _is_boilerplate_line(topic):
                    questions.append(
                        f"Co dokument „{doc.filename}” określa w zakresie: {topic}?"
                    )
                    break
            if len(questions) >= 3:
                break

    fallbacks = [
        f"Jakie są najważniejsze zasady i ustalenia w dokumencie „{doc.filename}”?",
        f"Jakie wymagania, limity lub wyjątki opisano w „{doc.filename}”?",
        f"Jakie kluczowe liczby i terminy zawiera dokument „{doc.filename}”?",
    ]
    for fb in fallbacks:
        if len(questions) >= 3:
            break
        if fb not in questions:
            questions.append(fb)

    return questions[:3]


def summarize_document(
    doc: DocumentInfo,
    pages: dict[int, str],
) -> DocumentSummaryResponse:
    """Build a structured Polish summary with page highlights, extracted facts, and starter questions."""
    ordered_texts = [pages[p] for p in sorted(pages.keys()) if pages.get(p)]
    full_text = "\n".join(ordered_texts)
    word_count = len(re.findall(r"\S+", full_text))
    estimated_read_minutes = max(1, round(word_count / 200))

    max_highlights = 8
    highlights: list[PageHighlight] = []
    for page_num in sorted(pages.keys()):
        if len(highlights) >= max_highlights:
            break
        remaining = max_highlights - len(highlights)
        per_page_cap = min(2, remaining)
        highlights.extend(
            _extract_page_highlights(page_num, pages[page_num], max_per_page=per_page_cap)
        )

    extracted_facts = _extract_document_facts(pages, max_facts=12)
    suggested_questions = _build_document_starter_questions(doc, extracted_facts, pages)

    return DocumentSummaryResponse(
        document_id=doc.id,
        filename=doc.filename,
        page_count=doc.page_count,
        word_count=word_count,
        estimated_read_minutes=estimated_read_minutes,
        key_highlights=highlights,
        extracted_facts=extracted_facts,
        suggested_questions=suggested_questions,
    )
