"""Token bucket rate limiter par hôte — in-memory pour Sprint 2, Redis-backed en Sprint 4.

Interface : await limiter.acquire(host)  →  attend si nécessaire, puis retourne.
"""
import asyncio
import time
from collections import defaultdict
from dataclasses import dataclass, field
from src.config import settings


@dataclass
class _Bucket:
    tokens: float
    last_refill: float = field(default_factory=time.monotonic)


class InMemoryRateLimiter:
    """
    Token bucket : 1 jeton par `rate_seconds` secondes par hôte.
    Thread-safe pour asyncio (une seule boucle d'événements).
    """

    def __init__(self, rate_seconds: float | None = None) -> None:
        self._rate = rate_seconds or settings.http_rate_limit_per_host_seconds
        self._buckets: dict[str, _Bucket] = defaultdict(lambda: _Bucket(tokens=1.0))
        self._locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def acquire(self, host: str) -> None:
        async with self._locks[host]:
            bucket = self._buckets[host]
            now = time.monotonic()
            # Refill proportionnel au temps écoulé (cap à 1 jeton)
            elapsed = now - bucket.last_refill
            bucket.tokens = min(1.0, bucket.tokens + elapsed / self._rate)
            bucket.last_refill = now

            if bucket.tokens >= 1.0:
                bucket.tokens -= 1.0
            else:
                # Combien de temps attendre pour avoir 1 jeton
                wait = (1.0 - bucket.tokens) * self._rate
                await asyncio.sleep(wait)
                bucket.tokens = 0.0
                bucket.last_refill = time.monotonic()


# Instance globale partagée par tous les workers du processus
_limiter: InMemoryRateLimiter | None = None


def get_rate_limiter() -> InMemoryRateLimiter:
    global _limiter
    if _limiter is None:
        _limiter = InMemoryRateLimiter()
    return _limiter
