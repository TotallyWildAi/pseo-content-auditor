"""robots.txt + per-host token-bucket rate limiter.

Uses `urllib.robotparser` from the stdlib to keep the dependency surface small.
Swap in Protego for Google-REP-faithful parsing when needed — the interface
(`is_allowed`) is stable.
"""

from __future__ import annotations

import asyncio
import time
import urllib.robotparser
from dataclasses import dataclass, field
from urllib.parse import urlparse

import httpx


@dataclass
class TokenBucket:
    """Simple token bucket: `rate` tokens/sec, burst capped at `rate`."""

    rate: float
    tokens: float = 0.0
    last_refill: float = field(default_factory=time.monotonic)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def acquire(self) -> None:
        async with self.lock:
            while True:
                now = time.monotonic()
                elapsed = now - self.last_refill
                self.tokens = min(self.rate, self.tokens + elapsed * self.rate)
                self.last_refill = now
                if self.tokens >= 1.0:
                    self.tokens -= 1.0
                    return
                needed = (1.0 - self.tokens) / self.rate
                await asyncio.sleep(needed)


def _host(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"


class PolitenessLayer:
    """Per-host robots.txt cache plus token-bucket rate limiting."""

    def __init__(self, rps: float = 2.0, user_agent: str = "seo-audit/0.1"):
        self.rps = rps
        self.user_agent = user_agent
        self._buckets: dict[str, TokenBucket] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._lock = asyncio.Lock()

    def _bucket(self, host: str) -> TokenBucket:
        if host not in self._buckets:
            self._buckets[host] = TokenBucket(rate=self.rps, tokens=self.rps)
        return self._buckets[host]

    async def _load_robots(
        self, host: str, client: httpx.AsyncClient
    ) -> urllib.robotparser.RobotFileParser:
        async with self._lock:
            if host in self._robots:
                return self._robots[host]
            rp = urllib.robotparser.RobotFileParser()
            try:
                resp = await client.get(f"{host}/robots.txt", timeout=10, follow_redirects=True)
                if resp.status_code == 200:
                    rp.parse(resp.text.splitlines())
                else:
                    # No robots.txt -> allow all (RFC 9309).
                    rp.parse([])
            except httpx.HTTPError:
                rp.parse([])
            self._robots[host] = rp
            return rp

    async def is_allowed(self, url: str, client: httpx.AsyncClient) -> bool:
        rp = await self._load_robots(_host(url), client)
        # Empty/missing robots means allow.
        try:
            return rp.can_fetch(self.user_agent, url)
        except Exception:
            return True

    async def acquire(self, url: str) -> None:
        await self._bucket(_host(url)).acquire()
