"""Detect title/meta/H1 template collisions across many pages."""

from __future__ import annotations

import re
from collections import defaultdict

from ..models import Finding, PageRecord, Severity

_NUM = re.compile(r"\d+")
_CAP = re.compile(r"\b[A-Z][a-zA-Z]+\b")


def _normalize(s: str) -> str:
    """Mask likely template slots: numbers and capitalized tokens → {SLOT}."""
    s = _NUM.sub("{N}", s)
    s = _CAP.sub("{X}", s)
    return " ".join(s.split()).lower()


def _collect(
    records: list[PageRecord], attr: str, min_pages: int
) -> list[tuple[str, list[str]]]:
    groups: dict[str, list[str]] = defaultdict(list)
    for r in records:
        raw = getattr(r, attr) or ""
        if not raw.strip():
            continue
        key = _normalize(raw)
        if not key:
            continue
        groups[key].append(r.url)
    return [(key, urls) for key, urls in groups.items() if len(urls) >= min_pages]


def detect_template_collisions(
    records: list[PageRecord], min_pages: int = 10
) -> list[Finding]:
    findings: list[Finding] = []
    for attr, label in (("title", "title"), ("meta_description", "meta description"), ("h1", "H1")):
        for key, urls in _collect(records, attr, min_pages):
            sev = Severity.HIGH if len(urls) >= 50 else Severity.MEDIUM
            for u in urls:
                findings.append(
                    Finding(
                        url=u,
                        category="template_collision",
                        severity=sev,
                        message=(
                            f"Repeated {label} template across {len(urls)} pages: '{key[:80]}'"
                        ),
                        details={
                            "field": attr,
                            "normalized_template": key,
                            "collision_count": len(urls),
                        },
                    )
                )
    return findings
