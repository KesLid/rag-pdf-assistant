"""Thread-safe sliding-window per-IP rate limiter."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from typing import Callable, Optional

from fastapi import Request

from app.models import RateLimitInfo

MINUTE_WINDOW_SECONDS = 60.0
DAY_WINDOW_SECONDS = 86400.0


def extract_client_ip(request: Request) -> str:
    """Resolve real client IP, supporting reverse proxies (Render, HF Spaces, nginx)."""
    forwarded_for = request.headers.get("x-forwarded-for", "")
    if forwarded_for:
        first_ip = forwarded_for.split(",")[0].strip()
        if first_ip:
            return first_ip

    real_ip = request.headers.get("x-real-ip", "").strip()
    if real_ip:
        return real_ip

    if request.client and request.client.host:
        return request.client.host

    return "unknown"


class SlidingWindowRateLimiter:
    """Per-IP sliding-window limiter enforcing both per-minute and per-day quotas."""

    def __init__(
        self,
        limit_per_minute: int = 10,
        limit_per_day: int = 100,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if limit_per_minute < 1 or limit_per_day < 1:
            raise ValueError("Rate limits must be positive integers.")
        self.limit_per_minute = limit_per_minute
        self.limit_per_day = limit_per_day
        self._clock = clock
        self._lock = threading.Lock()
        self._minute_hits: dict[str, deque[float]] = {}
        self._day_hits: dict[str, deque[float]] = {}

    def _prune(self, client_ip: str, now: float) -> tuple[deque[float], deque[float]]:
        minute_q = self._minute_hits.setdefault(client_ip, deque())
        day_q = self._day_hits.setdefault(client_ip, deque())

        minute_cutoff = now - MINUTE_WINDOW_SECONDS
        while minute_q and minute_q[0] <= minute_cutoff:
            minute_q.popleft()

        day_cutoff = now - DAY_WINDOW_SECONDS
        while day_q and day_q[0] <= day_cutoff:
            day_q.popleft()

        return minute_q, day_q

    def _build_info(
        self,
        minute_q: deque[float],
        day_q: deque[float],
        now: float,
    ) -> RateLimitInfo:
        remaining_minute = max(0, self.limit_per_minute - len(minute_q))
        remaining_day = max(0, self.limit_per_day - len(day_q))

        reset_seconds = 0
        if remaining_minute == 0 and minute_q:
            reset_seconds = max(1, math.ceil(MINUTE_WINDOW_SECONDS - (now - minute_q[0])))
        elif remaining_day == 0 and day_q:
            reset_seconds = max(1, math.ceil(DAY_WINDOW_SECONDS - (now - day_q[0])))
        elif minute_q:
            reset_seconds = max(0, math.ceil(MINUTE_WINDOW_SECONDS - (now - minute_q[0])))

        return RateLimitInfo(
            limit_per_minute=self.limit_per_minute,
            remaining_minute=remaining_minute,
            limit_per_day=self.limit_per_day,
            remaining_day=remaining_day,
            reset_seconds=reset_seconds,
        )

    def peek(self, client_ip: str) -> RateLimitInfo:
        """Inspect current quota without consuming a request slot."""
        with self._lock:
            now = self._clock()
            minute_q, day_q = self._prune(client_ip, now)
            return self._build_info(minute_q, day_q, now)

    def check_and_consume(self, client_ip: str) -> tuple[bool, RateLimitInfo, int]:
        """Consume a quota slot if allowed; otherwise return (False, info, retry_after_seconds)."""
        with self._lock:
            now = self._clock()
            minute_q, day_q = self._prune(client_ip, now)

            minute_exceeded = len(minute_q) >= self.limit_per_minute
            day_exceeded = len(day_q) >= self.limit_per_day

            if minute_exceeded or day_exceeded:
                wait_candidates: list[float] = []
                if minute_exceeded and minute_q:
                    wait_candidates.append(MINUTE_WINDOW_SECONDS - (now - minute_q[0]))
                if day_exceeded and day_q:
                    wait_candidates.append(DAY_WINDOW_SECONDS - (now - day_q[0]))
                retry_after = max(1, math.ceil(max(wait_candidates) if wait_candidates else 1.0))

                info = RateLimitInfo(
                    limit_per_minute=self.limit_per_minute,
                    remaining_minute=max(0, self.limit_per_minute - len(minute_q)),
                    limit_per_day=self.limit_per_day,
                    remaining_day=max(0, self.limit_per_day - len(day_q)),
                    reset_seconds=retry_after,
                )
                return False, info, retry_after

            minute_q.append(now)
            day_q.append(now)
            info = self._build_info(minute_q, day_q, now)
            return True, info, 0

    def reset(self, client_ip: Optional[str] = None) -> None:
        """Clear rate-limit history for a single IP or all IPs."""
        with self._lock:
            if client_ip is None:
                self._minute_hits.clear()
                self._day_hits.clear()
            else:
                self._minute_hits.pop(client_ip, None)
                self._day_hits.pop(client_ip, None)

    @staticmethod
    def headers_for(info: RateLimitInfo, retry_after: Optional[int] = None) -> dict[str, str]:
        """Build standard HTTP rate-limit response headers."""
        headers = {
            "X-RateLimit-Limit": str(info.limit_per_minute),
            "X-RateLimit-Remaining": str(info.remaining_minute),
            "X-RateLimit-Reset": str(info.reset_seconds),
        }
        if retry_after is not None:
            headers["Retry-After"] = str(retry_after)
        return headers
