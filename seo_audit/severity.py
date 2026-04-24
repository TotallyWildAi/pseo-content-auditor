"""Severity scoring and finding deduplication."""

from __future__ import annotations

from collections import defaultdict

from .models import Finding, SEVERITY_ORDER, Severity

# Category precedence: a page in a near-duplicate cluster shouldn't also clutter
# the thin-content list (the cluster finding supersedes).
_CATEGORY_RANK = {
    "near_duplicate": 0,
    "template_collision": 1,
    "thin_content": 2,
    "orphan": 3,
    "core_web_vitals": 4,
}


def deduplicate_findings(findings: list[Finding]) -> list[Finding]:
    """Keep at most one finding per (url, category); near-duplicate suppresses thin-content."""
    by_url: dict[str, list[Finding]] = defaultdict(list)
    for f in findings:
        by_url[f.url].append(f)

    kept: list[Finding] = []
    for url, fs in by_url.items():
        # Dedupe within (url, category): keep highest severity.
        per_cat: dict[str, Finding] = {}
        for f in fs:
            cur = per_cat.get(f.category)
            if cur is None or SEVERITY_ORDER[f.severity] < SEVERITY_ORDER[cur.severity]:
                per_cat[f.category] = f

        # Cross-category suppression: if near_duplicate present, drop thin_content.
        if "near_duplicate" in per_cat and "thin_content" in per_cat:
            per_cat.pop("thin_content")

        kept.extend(per_cat.values())

    # Sort by severity then category for stable output.
    kept.sort(key=lambda f: (SEVERITY_ORDER[f.severity], _CATEGORY_RANK.get(f.category, 99), f.url))
    return kept


def summary_counts(findings: list[Finding]) -> dict[str, int]:
    out: dict[str, int] = {s.value: 0 for s in Severity}
    for f in findings:
        out[f.severity.value] += 1
    out["total"] = len(findings)
    return out
