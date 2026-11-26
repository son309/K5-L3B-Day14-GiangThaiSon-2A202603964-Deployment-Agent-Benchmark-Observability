"""Atomic sliding-window rate limit shared by every agent instance."""

from hashlib import sha256
from uuid import uuid4

from fastapi import HTTPException

from .config import settings
from .redis_client import r

# One atomic script keeps parallel requests from claiming the same free slot.
consume_slot = r.register_script("""
local key = KEYS[1]
local window = 60000
local limit = tonumber(ARGV[1])
if limit < 1 then return 60 end
local clock = redis.call('TIME')
local now = clock[1] * 1000 + math.floor(clock[2] / 1000)
redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
if redis.call('ZCARD', key) >= limit then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    return math.max(1, math.ceil((oldest[2] + window - now) / 1000))
end
redis.call('ZADD', key, now, ARGV[2])
redis.call('PEXPIRE', key, window)
return 0
""")


def check_rate_limit(key: str) -> None:
    fingerprint = sha256(key.encode()).hexdigest()
    retry_after = consume_slot(
        keys=[f"day14:rate:{fingerprint}"],
        args=[settings.rate_limit_per_minute, uuid4().hex],
    )
    if retry_after:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(retry_after)},
        )
