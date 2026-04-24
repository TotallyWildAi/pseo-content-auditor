"""Async HTTP crawler with politeness and bounded concurrency."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import AsyncIterator, Iterable

import httpx

from .politeness import PolitenessLayer


@dataclass
class CrawlResult:
    url: str
    final_url: str
    status: int
    html: str
    elapsed_ms: float
    error: str | None = None


async def _fetch_one(
    url: str,
    client: httpx.AsyncClient,
    politeness: PolitenessLayer,
    semaphore: asyncio.Semaphore,
) -> CrawlResult:
    async with semaphore:
        try:
            if not await politeness.is_allowed(url, client):
                return CrawlResult(url, url, 0, "", 0.0, error="disallowed_by_robots")
            await politeness.acquire(url)
            start = asyncio.get_event_loop().time()
            resp = await client.get(url, follow_redirects=True, timeout=30)
            elapsed = (asyncio.get_event_loop().time() - start) * 1000
            return CrawlResult(
                url=url,
                final_url=str(resp.url),
                status=resp.status_code,
                html=resp.text,
                elapsed_ms=elapsed,
            )
        except httpx.HTTPError as e:
            return CrawlResult(url, url, 0, "", 0.0, error=str(e))


async def crawl_urls(
    urls: Iterable[str],
    politeness: PolitenessLayer,
    concurrency: int = 8,
    user_agent: str = "seo-audit/0.1",
    client: httpx.AsyncClient | None = None,
) -> AsyncIterator[CrawlResult]:
    semaphore = asyncio.Semaphore(concurrency)
    owns_client = client is None
    if owns_client:
        client = httpx.AsyncClient(
            headers={"User-Agent": user_agent},
            http2=False,  # stay on HTTP/1.1 so `h2` stays an optional dep
        )
    try:
        tasks = [
            asyncio.create_task(_fetch_one(u, client, politeness, semaphore)) for u in urls
        ]
        for task in asyncio.as_completed(tasks):
            yield await task
    finally:
        if owns_client:
            await client.aclose()
