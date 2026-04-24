"""End-to-end audit pipeline.

`run_audit` is synchronous at the top level (wraps the async crawler in
asyncio.run) so it's trivially callable from the CLI, tests, or a future ARQ
worker — the worker just skips the run_audit wrapper and awaits the async
primitives directly.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Iterable

import httpx

from .config import Settings, get_settings
from .crawler import crawl_urls
from .extractor import extract_page
from .models import AuditReport, Finding, PageRecord
from .politeness import PolitenessLayer
from .scorers.crux_enricher import enrich_crux
from .scorers.link_graph import build_link_graph, find_orphans
from .scorers.near_duplicate import cluster_near_duplicates
from .scorers.template_collision import detect_template_collisions
from .scorers.thin_content import score_thin_content
from .severity import deduplicate_findings, summary_counts
from .sitemap import resolve_sitemap, stratified_sample


async def _crawl_and_extract(
    urls: list[str], politeness: PolitenessLayer, concurrency: int, user_agent: str
) -> list[PageRecord]:
    records: list[PageRecord] = []
    async for result in crawl_urls(
        urls, politeness, concurrency=concurrency, user_agent=user_agent
    ):
        if result.error or not result.html or result.status >= 400:
            continue
        records.append(extract_page(result.html, result.final_url, status=result.status))
    return records


def score_records(
    records: list[PageRecord], settings: Settings
) -> tuple[list[Finding], list]:
    findings: list[Finding] = []
    findings.extend(
        score_thin_content(records, min_words=settings.thin_content_min_words)
    )
    clusters, dup_findings = cluster_near_duplicates(
        records, threshold=settings.near_dup_jaccard
    )
    findings.extend(dup_findings)
    findings.extend(
        detect_template_collisions(
            records, min_pages=settings.template_collision_min_pages
        )
    )
    graph = build_link_graph(records)
    findings.extend(find_orphans(graph, records))
    return deduplicate_findings(findings), clusters


async def run_audit_async(
    sitemap_url: str,
    sample_size: int | None = None,
    rps: float | None = None,
    settings: Settings | None = None,
    urls_override: Iterable[str] | None = None,
) -> AuditReport:
    settings = settings or get_settings()
    sample_size = sample_size or settings.default_sample_size
    rps = rps or settings.default_rps

    politeness = PolitenessLayer(rps=rps, user_agent=settings.user_agent)

    async with httpx.AsyncClient(headers={"User-Agent": settings.user_agent}) as client:
        if urls_override is not None:
            all_urls = list(urls_override)
        else:
            all_urls = await resolve_sitemap(sitemap_url, client)
        sampled = stratified_sample(all_urls, sample_size) if all_urls else []

    records = await _crawl_and_extract(
        sampled, politeness, settings.crawl_concurrency, settings.user_agent
    )

    findings, clusters = score_records(records, settings)

    if settings.crux_api_key and records:
        findings.extend(await enrich_crux(records, settings.crux_api_key))
        findings = deduplicate_findings(findings)

    report = AuditReport(
        audit_id=uuid.uuid4().hex[:12],
        sitemap_url=sitemap_url,
        pages_scanned=len(records),
        findings=findings,
        clusters=clusters,
        summary_counts=summary_counts(findings),
    )
    return report


def run_audit(
    sitemap_url: str,
    sample_size: int | None = None,
    rps: float | None = None,
    settings: Settings | None = None,
) -> AuditReport:
    return asyncio.run(
        run_audit_async(sitemap_url, sample_size=sample_size, rps=rps, settings=settings)
    )


def build_report_from_records(
    records: list[PageRecord],
    sitemap_url: str = "",
    settings: Settings | None = None,
) -> AuditReport:
    """Score an already-fetched set of records. Useful for tests and re-scoring."""
    settings = settings or get_settings()
    findings, clusters = score_records(records, settings)
    return AuditReport(
        audit_id=uuid.uuid4().hex[:12],
        sitemap_url=sitemap_url,
        pages_scanned=len(records),
        findings=findings,
        clusters=clusters,
        summary_counts=summary_counts(findings),
    )
