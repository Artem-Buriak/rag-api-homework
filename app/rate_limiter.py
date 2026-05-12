import time
from fastapi import HTTPException

# tokens per minute per tier
TIER_LIMITS = {
    "demo-free": 5_000,
    "demo-pro": 20_000,
    "demo-enterprise": 100_000,
}

# bucket state per api key: {api_key: {"tokens": float, "last_refill": float}}
_buckets: dict[str, dict] = {}


def _get_bucket(api_key: str) -> dict:
    if api_key not in _buckets:
        limit = TIER_LIMITS.get(api_key, 5_000)
        _buckets[api_key] = {"tokens": limit, "last_refill": time.monotonic(), "limit": limit}
    return _buckets[api_key]


def _refill(bucket: dict):
    now = time.monotonic()
    elapsed = now - bucket["last_refill"]
    refill = elapsed * (bucket["limit"] / 60)  # tokens per second
    bucket["tokens"] = min(bucket["limit"], bucket["tokens"] + refill)
    bucket["last_refill"] = now


def check_rate_limit(api_key: str):
    """Call before request. Raises 429 if bucket is empty."""
    bucket = _get_bucket(api_key)
    _refill(bucket)

    if bucket["tokens"] < 100:
        retry_after = int((100 - bucket["tokens"]) / (bucket["limit"] / 60)) + 1
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(retry_after)},
        )


def consume_tokens(api_key: str, tokens: int):
    """Call after request with actual token count used."""
    bucket = _get_bucket(api_key)
    bucket["tokens"] = max(0, bucket["tokens"] - tokens)
