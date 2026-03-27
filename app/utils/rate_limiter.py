"""Async token bucket rate limiter."""

import asyncio
import time


class TokenBucketRateLimiter:
    """Token bucket algorithm for rate limiting async API calls.

    Args:
        tokens_per_second: Rate at which tokens are replenished.
        max_tokens: Maximum bucket capacity.
    """

    def __init__(self, tokens_per_second: float, max_tokens: float | None = None):
        self.tokens_per_second = tokens_per_second
        self.max_tokens = max_tokens or tokens_per_second
        self._tokens = self.max_tokens
        self._last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    def _refill(self) -> None:
        """Add tokens based on elapsed time."""
        now = time.monotonic()
        elapsed = now - self._last_refill
        self._tokens = min(self.max_tokens, self._tokens + elapsed * self.tokens_per_second)
        self._last_refill = now

    async def acquire(self) -> None:
        """Wait until a token is available, then consume one."""
        async with self._lock:
            self._refill()
            if self._tokens < 1:
                wait_time = (1 - self._tokens) / self.tokens_per_second
                await asyncio.sleep(wait_time)
                self._refill()
            self._tokens -= 1


# Pre-configured rate limiters
clinicaltrials_limiter = TokenBucketRateLimiter(
    tokens_per_second=50 / 60,  # 50 requests per minute ≈ 0.83/s
    max_tokens=5,
)

pubmed_limiter = TokenBucketRateLimiter(
    tokens_per_second=10,  # 10 requests per second with API key
    max_tokens=10,
)
