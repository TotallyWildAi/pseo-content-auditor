"""Shared domain models (pydantic v2)."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


SEVERITY_ORDER: dict[Severity, int] = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
}


class PageRecord(BaseModel):
    """A fetched and parsed page."""

    url: str
    status: int = 200
    title: str | None = None
    meta_description: str | None = None
    h1: str | None = None
    canonical: str | None = None
    meta_robots: str | None = None
    word_count: int = 0
    text: str = ""
    internal_links: list[str] = Field(default_factory=list)
    # CrUX metrics (p75, field data) — None if not available
    lcp_ms: float | None = None
    inp_ms: float | None = None
    cls: float | None = None


class Finding(BaseModel):
    """A single issue detected by a scorer."""

    url: str
    category: Literal[
        "thin_content",
        "near_duplicate",
        "template_collision",
        "orphan",
        "core_web_vitals",
    ]
    severity: Severity
    message: str
    # Free-form details surfaced in the JSON report.
    details: dict = Field(default_factory=dict)


class DuplicateCluster(BaseModel):
    cluster_id: int
    members: list[str]
    canonical_candidate: str


class AuditRequest(BaseModel):
    sitemap_url: str
    sample_size: int = 2000
    rps: float = 2.0
    crux_api_key: str | None = None


class AuditReport(BaseModel):
    audit_id: str
    sitemap_url: str
    pages_scanned: int
    findings: list[Finding]
    clusters: list[DuplicateCluster] = Field(default_factory=list)
    summary_counts: dict[str, int] = Field(default_factory=dict)
