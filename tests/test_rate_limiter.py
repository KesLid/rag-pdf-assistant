"""Unit tests for the thread-safe sliding-window per-IP rate limiter."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.rate_limiter import SlidingWindowRateLimiter, extract_client_ip


class FakeClock:
    """Deterministic monotonic clock for sliding-window tests."""

    def __init__(self, initial: float = 1000.0) -> None:
        self.now = initial

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_allows_up_to_minute_limit_then_blocks_with_retry_after() -> None:
    clock = FakeClock(1000.0)
    limiter = SlidingWindowRateLimiter(limit_per_minute=3, limit_per_day=20, clock=clock)

    for expected_remaining in (2, 1, 0):
        allowed, info, retry_after = limiter.check_and_consume("198.51.100.1")
        assert allowed is True
        assert retry_after == 0
        assert info.limit_per_minute == 3
        assert info.remaining_minute == expected_remaining

    # 4th request within the same minute must be rejected.
    clock.advance(5.0)
    allowed, info, retry_after = limiter.check_and_consume("198.51.100.1")
    assert allowed is False
    assert info.remaining_minute == 0
    assert retry_after == 55
    assert info.reset_seconds == 55

    headers = limiter.headers_for(info, retry_after=retry_after)
    assert headers == {
        "X-RateLimit-Limit": "3",
        "X-RateLimit-Remaining": "0",
        "X-RateLimit-Reset": "55",
        "Retry-After": "55",
    }


def test_tracks_separate_ips_independently() -> None:
    clock = FakeClock(2000.0)
    limiter = SlidingWindowRateLimiter(limit_per_minute=2, limit_per_day=10, clock=clock)

    assert limiter.check_and_consume("10.0.0.1")[0] is True
    assert limiter.check_and_consume("10.0.0.1")[0] is True
    assert limiter.check_and_consume("10.0.0.1")[0] is False

    # Different client IP still has its full quota.
    allowed, info, retry_after = limiter.check_and_consume("10.0.0.2")
    assert allowed is True
    assert retry_after == 0
    assert info.remaining_minute == 1
    assert info.remaining_day == 9


def test_sliding_window_recovers_after_minute_and_enforces_daily_limit() -> None:
    clock = FakeClock(5000.0)
    limiter = SlidingWindowRateLimiter(limit_per_minute=2, limit_per_day=3, clock=clock)

    assert limiter.check_and_consume("203.0.113.5")[0] is True
    clock.advance(10.0)
    assert limiter.check_and_consume("203.0.113.5")[0] is True
    assert limiter.check_and_consume("203.0.113.5")[0] is False

    # Advance 51 seconds (total 61s since first hit) -> oldest minute hit expires.
    clock.advance(51.0)
    allowed, info, retry_after = limiter.check_and_consume("203.0.113.5")
    assert allowed is True
    assert retry_after == 0
    assert info.remaining_day == 0

    # Even after another full minute passes, daily limit (3/day) still blocks.
    clock.advance(120.0)
    allowed, info, retry_after = limiter.check_and_consume("203.0.113.5")
    assert allowed is False
    assert info.remaining_day == 0
    assert retry_after > 60


def test_peek_does_not_consume_and_reset_clears_state() -> None:
    clock = FakeClock(100.0)
    limiter = SlidingWindowRateLimiter(limit_per_minute=2, limit_per_day=10, clock=clock)

    before = limiter.peek("127.0.0.1")
    assert before.remaining_minute == 2
    assert before.remaining_day == 10

    limiter.check_and_consume("127.0.0.1")
    limiter.check_and_consume("127.0.0.1")
    assert limiter.peek("127.0.0.1").remaining_minute == 0
    assert limiter.check_and_consume("127.0.0.1")[0] is False

    limiter.reset("127.0.0.1")
    after = limiter.peek("127.0.0.1")
    assert after.remaining_minute == 2
    assert after.remaining_day == 10

    # Global reset clears all IPs.
    limiter.check_and_consume("1.1.1.1")
    limiter.check_and_consume("2.2.2.2")
    limiter.reset()
    assert limiter.peek("1.1.1.1").remaining_minute == 2
    assert limiter.peek("2.2.2.2").remaining_minute == 2


def test_invalid_limits_raise_value_error() -> None:
    with pytest.raises(ValueError):
        SlidingWindowRateLimiter(limit_per_minute=0, limit_per_day=10)
    with pytest.raises(ValueError):
        SlidingWindowRateLimiter(limit_per_minute=10, limit_per_day=0)


def test_extract_client_ip_supports_reverse_proxy_headers() -> None:
    req_xff = SimpleNamespace(
        headers={"x-forwarded-for": "198.51.100.42, 10.0.0.1"},
        client=SimpleNamespace(host="127.0.0.1"),
    )
    assert extract_client_ip(req_xff) == "198.51.100.42"

    req_real_ip = SimpleNamespace(
        headers={"x-real-ip": "203.0.113.9"},
        client=SimpleNamespace(host="127.0.0.1"),
    )
    assert extract_client_ip(req_real_ip) == "203.0.113.9"

    req_direct = SimpleNamespace(
        headers={},
        client=SimpleNamespace(host="192.0.2.7"),
    )
    assert extract_client_ip(req_direct) == "192.0.2.7"

    req_none = SimpleNamespace(headers={}, client=None)
    assert extract_client_ip(req_none) == "unknown"
