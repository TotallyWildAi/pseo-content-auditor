"""HTML → PageRecord extraction using selectolax."""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

from selectolax.parser import HTMLParser

from .models import PageRecord

_WORD_RE = re.compile(r"\b\w+\b", re.UNICODE)


def _text_of(node) -> str:
    return (node.text(strip=True) if node is not None else "") or ""


def _same_host(a: str, b: str) -> bool:
    return urlparse(a).netloc == urlparse(b).netloc


def extract_page(html: str | bytes, url: str, status: int = 200) -> PageRecord:
    """Parse `html` into a PageRecord.

    - Strips <script>, <style>, <nav>, <footer>, <header> before text extraction
      as a cheap, deterministic stand-in for the DOM-shingle template mask.
    - Collects internal anchor hrefs (same-host) into `internal_links`.
    """
    if isinstance(html, bytes):
        try:
            html = html.decode("utf-8", errors="replace")
        except Exception:
            html = html.decode("latin-1", errors="replace")

    tree = HTMLParser(html)

    title = _text_of(tree.css_first("title")) or None
    meta_desc = None
    md_node = tree.css_first('meta[name="description"]')
    if md_node is not None:
        meta_desc = md_node.attributes.get("content") or None

    meta_robots = None
    mr_node = tree.css_first('meta[name="robots"]')
    if mr_node is not None:
        meta_robots = mr_node.attributes.get("content") or None

    canonical = None
    canon_node = tree.css_first('link[rel="canonical"]')
    if canon_node is not None:
        canonical = canon_node.attributes.get("href") or None

    h1_node = tree.css_first("h1")
    h1 = _text_of(h1_node) or None

    # Strip boilerplate/chrome before extracting body text.
    for sel in ("script", "style", "nav", "footer", "header", "noscript"):
        for node in tree.css(sel):
            node.decompose()

    body = tree.body
    text = _text_of(body) if body is not None else _text_of(tree.root)
    words = _WORD_RE.findall(text.lower())

    internal: list[str] = []
    for a in tree.css("a[href]"):
        href = a.attributes.get("href")
        if not href:
            continue
        if href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        absolute = urljoin(url, href)
        if _same_host(absolute, url):
            internal.append(absolute.split("#")[0])

    return PageRecord(
        url=url,
        status=status,
        title=title,
        meta_description=meta_desc,
        h1=h1,
        canonical=canonical,
        meta_robots=meta_robots,
        word_count=len(words),
        text=" ".join(words),
        internal_links=internal,
    )


def tokenize(text: str) -> list[str]:
    return _WORD_RE.findall((text or "").lower())


def shingles(tokens: list[str], k: int = 5) -> set[tuple[str, ...]]:
    if len(tokens) < k:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


def ngrams(tokens: list[str], n: int = 3) -> set[tuple[str, ...]]:
    if len(tokens) < n:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}
