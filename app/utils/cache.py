"""In-memory TTL cache for API responses."""

import hashlib
import json
from typing import Any

from cachetools import TTLCache


# Query results cache: 24 hour TTL, max 1000 entries
query_cache: TTLCache = TTLCache(maxsize=1000, ttl=86400)

# Source detail cache: 7 day TTL, max 5000 entries
source_cache: TTLCache = TTLCache(maxsize=5000, ttl=604800)


def make_cache_key(prefix: str, params: dict) -> str:
    """Generate a deterministic cache key from a prefix and params dict."""
    serialized = json.dumps(params, sort_keys=True, default=str)
    hash_digest = hashlib.sha256(serialized.encode()).hexdigest()[:16]
    return f"{prefix}:{hash_digest}"


def get_cached(cache: TTLCache, key: str) -> Any | None:
    """Get a value from cache, returning None on miss."""
    return cache.get(key)


def set_cached(cache: TTLCache, key: str, value: Any) -> None:
    """Store a value in cache."""
    cache[key] = value
