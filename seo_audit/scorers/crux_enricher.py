"""CrUX History API enrichment.

Degrades gracefully when no API key is configured or when a URL has no field
data (the common case for long-tail programmatic pages). We annotate PageRecords
in place and emit findings for pages that exceed the 2026 CWV thresholds.
"""

from __future__ import annotations

from typing import Iterable

import httpx

from ..models import Finding, PageRecord, Severity

CRUX_URL = "https://chromeuxreport.googleapis.com/v1/records:queryRecord"

# 2024+ Core Web Vitals "good" thresholds (p75, field).
LCP_GOOD_MS = 2500.0
LCP_POOR_MS = 4000.0
INP_GOOD_MS = 200.0
INP_POOR_MS = 500.0
CLS_GOOD = 0.1
CLS_POOR = 0.25


async def _query(client: httpx.AsyncClient, api_key: str, url: str) -> dict | None:
    try:
        resp = await client.post(
            CRUX_URL,
            params={"key": api_key},
            json={"url": url, "formFactor": "PHONE"},
            timeout=15,
        )
    except httpx.HTTPError:
        return None
    if resp.status_code == 404:
        return None
    if resp.status_code != 200:
        return None
    return resp.json()


def _extract_p75(payload: dict, metric: str) -> float | None:
    try:
        return float(payload["record"]["metrics"][metric]["percentiles"]["p75"])
    except (KeyError, TypeError, ValueError):
        return None


async def enrich_crux(
    records: Iterable[PageRecord],
    api_key: str | None,
    client: httpx.AsyncClient | None = None,
) -> list[Finding]:
    """Annotate records with CrUX metrics and return Findings for bad scores."""
    findings: list[Finding] = []
    if not api_key:
        return findings

    owns_client = client is None
    if owns_client:
        client = httpx.AsyncClient()

    try:
        for r in records:
            payload = await _query(client, api_key, r.url)
            if payload is None:
                continue
            r.lcp_ms = _extract_p75(payload, "largest_contentful_paint")
            r.inp_ms = _extract_p75(payload, "interaction_to_next_paint")
            r.cls = _extract_p75(payload, "cumulative_layout_shift")

            if r.lcp_ms is not None and r.lcp_ms > LCP_POOR_MS:
                findings.append(
                    Finding(
                        url=r.url,
                        category="core_web_vitals",
                        severity=Severity.HIGH,
                        message=f"LCP p75 {r.lcp_ms:.0f}ms exceeds poor threshold ({LCP_POOR_MS:.0f}ms).",
                        details={"metric": "lcp", "p75": r.lcp_ms},
                    )
                )
            if r.inp_ms is not None and r.inp_ms > INP_POOR_MS:
                findings.append(
                    Finding(
                        url=r.url,
                        category="core_web_vitals",
                        severity=Severity.HIGH,
                        message=f"INP p75 {r.inp_ms:.0f}ms exceeds poor threshold ({INP_POOR_MS:.0f}ms).",
                        details={"metric": "inp", "p75": r.inp_ms},
                    )
                )
            if r.cls is not None and r.cls > CLS_POOR:
                findings.append(
                    Finding(
                        url=r.url,
                        category="core_web_vitals",
                        severity=Severity.HIGH,
                        message=f"CLS p75 {r.cls:.3f} exceeds poor threshold ({CLS_POOR}).",
                        details={"metric": "cls", "p75": r.cls},
                    )
                )
    finally:
        if owns_client:
            await client.aclose()

    return findings
