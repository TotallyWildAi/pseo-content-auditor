import asyncio
import time

import pytest

from seo_audit.politeness import TokenBucket


@pytest.mark.asyncio
async def test_token_bucket_enforces_rate():
    bucket = TokenBucket(rate=5.0, tokens=0.0)
    start = time.monotonic()
    # 3 acquisitions from empty bucket should take ~3/5 = 0.6s.
    for _ in range(3):
        await bucket.acquire()
    elapsed = time.monotonic() - start
    assert elapsed >= 0.4, f"expected rate limiting, got {elapsed:.3f}s"


@pytest.mark.asyncio
async def test_token_bucket_allows_initial_burst():
    bucket = TokenBucket(rate=10.0, tokens=10.0)
    start = time.monotonic()
    await asyncio.gather(*(bucket.acquire() for _ in range(5)))
    assert time.monotonic() - start < 0.2
