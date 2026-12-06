"""Thread-safe in-memory RAG session analytics (zero PII, zero query text, zero API keys)."""

from __future__ import annotations

import threading
import time
from typing import Callable, Iterable

from app.models import AnalyticsResponse, DocumentCitationStat


class SessionAnalytics:
    """Tracks aggregate RAG runtime metrics in memory without storing any user PII."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._started_at: float = clock()
        self._total_queries: int = 0
        self._grounded_queries: int = 0
        self._ungrounded_queries: int = 0
        self._rate_limited_requests: int = 0
        self._total_latency_ms: float = 0.0
        self._search_queries: int = 0
        self._citations_by_doc: dict[str, int] = {}

    def record_ask(
        self,
        found: bool,
        latency_ms: float,
        citation_filenames: Iterable[str],
    ) -> None:
        """Record one completed /api/ask execution."""
        with self._lock:
            self._total_queries += 1
            if found:
                self._grounded_queries += 1
            else:
                self._ungrounded_queries += 1
            self._total_latency_ms += max(0.0, float(latency_ms))
            for filename in citation_filenames:
                if filename:
                    self._citations_by_doc[filename] = (
                        self._citations_by_doc.get(filename, 0) + 1
                    )

    def record_rate_limit(self) -> None:
        """Record one HTTP 429 rate-limited request."""
        with self._lock:
            self._rate_limited_requests += 1

    def record_search(self) -> None:
        """Record one /api/search phrase-search execution."""
        with self._lock:
            self._search_queries += 1

    def reset(self) -> None:
        """Reset all in-memory counters and uptime start."""
        with self._lock:
            self._started_at = self._clock()
            self._total_queries = 0
            self._grounded_queries = 0
            self._ungrounded_queries = 0
            self._rate_limited_requests = 0
            self._total_latency_ms = 0.0
            self._search_queries = 0
            self._citations_by_doc.clear()

    def snapshot(self) -> AnalyticsResponse:
        """Return a thread-safe snapshot of current session metrics."""
        with self._lock:
            total = self._total_queries
            grounding_rate = round((self._grounded_queries / total) * 100.0, 1) if total > 0 else 0.0
            avg_latency = round(self._total_latency_ms / total, 1) if total > 0 else 0.0
            top_docs = [
                DocumentCitationStat(filename=fn, citations_count=cnt)
                for fn, cnt in sorted(
                    self._citations_by_doc.items(),
                    key=lambda item: (-item[1], item[0].lower()),
                )
            ]
            uptime = max(0, int(self._clock() - self._started_at))
            return AnalyticsResponse(
                total_queries=total,
                grounded_queries=self._grounded_queries,
                ungrounded_queries=self._ungrounded_queries,
                grounding_rate_pct=grounding_rate,
                rate_limited_requests=self._rate_limited_requests,
                search_queries=self._search_queries,
                avg_latency_ms=avg_latency,
                top_cited_documents=top_docs,
                uptime_seconds=uptime,
            )
