"""Sitemap fetching and stratified sampling."""

from __future__ import annotations

import gzip
import random
import xml.etree.ElementTree as ET
from collections import defaultdict
from typing import Iterable
from urllib.parse import urlparse

import httpx

NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def parse_sitemap_xml(data: bytes) -> tuple[list[str], list[str]]:
    """Return (urls, child_sitemap_urls) found in the given sitemap XML payload.

    Transparently handles gzipped bytes as well.
    """
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)

    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return [], []

    tag = root.tag.lower()
    urls: list[str] = []
    children: list[str] = []

    if tag.endswith("sitemapindex"):
        for sm in root.findall("sm:sitemap/sm:loc", NS):
            if sm.text:
                children.append(sm.text.strip())
    else:
        for loc in root.findall("sm:url/sm:loc", NS):
            if loc.text:
                urls.append(loc.text.strip())

    return urls, children


async def resolve_sitemap(url: str, client: httpx.AsyncClient, max_depth: int = 3) -> list[str]:
    """Recursively resolve a sitemap (index or URL set) into a flat URL list."""
    seen: set[str] = set()
    out: list[str] = []
    queue: list[tuple[str, int]] = [(url, 0)]

    while queue:
        current, depth = queue.pop(0)
        if current in seen or depth > max_depth:
            continue
        seen.add(current)
        try:
            resp = await client.get(current, follow_redirects=True, timeout=30)
            resp.raise_for_status()
        except httpx.HTTPError:
            continue
        urls, children = parse_sitemap_xml(resp.content)
        out.extend(urls)
        for child in children:
            queue.append((child, depth + 1))

    return out


def _prefix(url: str, depth: int = 2) -> str:
    """Group URLs by the first `depth` path segments to approximate a template family."""
    parsed = urlparse(url)
    parts = [p for p in parsed.path.split("/") if p]
    return parsed.netloc + "/" + "/".join(parts[:depth])


def stratified_sample(urls: Iterable[str], n: int, seed: int | None = 42) -> list[str]:
    """Sample `n` URLs with proportional representation per path-prefix cluster."""
    rng = random.Random(seed)
    urls = list(urls)
    if n >= len(urls):
        return list(urls)

    buckets: dict[str, list[str]] = defaultdict(list)
    for u in urls:
        buckets[_prefix(u)].append(u)

    total = len(urls)
    sampled: list[str] = []
    for bucket_urls in buckets.values():
        # Proportional allocation, minimum 1 per non-empty bucket.
        share = max(1, round(n * len(bucket_urls) / total))
        share = min(share, len(bucket_urls))
        sampled.extend(rng.sample(bucket_urls, share))

    # Trim or pad to exactly n.
    if len(sampled) > n:
        sampled = rng.sample(sampled, n)
    elif len(sampled) < n:
        remaining = [u for u in urls if u not in set(sampled)]
        extra = rng.sample(remaining, min(n - len(sampled), len(remaining)))
        sampled.extend(extra)

    return sampled
