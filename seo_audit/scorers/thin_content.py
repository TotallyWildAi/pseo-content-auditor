"""Thin-content scorer.

Two complementary signals:

1. Absolute word count below `min_words` → a basic thin-content flag.
2. Unique-trigram ratio vs. sibling pages (same URL path prefix). A page whose
   trigrams are almost entirely shared with siblings is "the same page with a
   city swapped in" — severity scales with how far below the sibling p20 it falls.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from urllib.parse import urlparse

from ..extractor import ngrams, tokenize
from ..models import Finding, PageRecord, Severity


def _cluster_key(url: str, depth: int = 2) -> str:
    parsed = urlparse(url)
    parts = [p for p in parsed.path.split("/") if p]
    return parsed.netloc + "/" + "/".join(parts[:depth])


def score_thin_content(
    records: list[PageRecord],
    min_words: int = 250,
    ngram_n: int = 3,
) -> list[Finding]:
    findings: list[Finding] = []

    # Group by path-prefix cluster so "same template" pages are compared fairly.
    clusters: dict[str, list[PageRecord]] = defaultdict(list)
    for r in records:
        clusters[_cluster_key(r.url)].append(r)

    # Pre-compute trigram sets per record.
    trigrams: dict[str, set[tuple[str, ...]]] = {
        r.url: ngrams(tokenize(r.text), ngram_n) for r in records
    }

    for cluster_urls in clusters.values():
        if len(cluster_urls) < 2:
            ratios = {r.url: 1.0 for r in cluster_urls}
        else:
            # For each page, unique-trigram ratio = |own - union(others)| / |own|.
            ratios = {}
            for r in cluster_urls:
                own = trigrams[r.url]
                if not own:
                    ratios[r.url] = 0.0
                    continue
                others: set[tuple[str, ...]] = set()
                for other in cluster_urls:
                    if other.url != r.url:
                        others |= trigrams[other.url]
                unique = own - others
                ratios[r.url] = len(unique) / len(own)

        # Cluster baseline: p20 of ratios. Pages below half of baseline are flagged.
        ratio_values = list(ratios.values())
        if len(ratio_values) >= 5:
            sorted_r = sorted(ratio_values)
            baseline = sorted_r[max(0, int(0.2 * len(sorted_r)) - 1)]
        else:
            baseline = statistics.median(ratio_values) if ratio_values else 0.0

        for r in cluster_urls:
            ratio = ratios[r.url]
            if r.word_count < min_words:
                sev = Severity.HIGH if r.word_count < min_words // 2 else Severity.MEDIUM
                findings.append(
                    Finding(
                        url=r.url,
                        category="thin_content",
                        severity=sev,
                        message=f"Low word count: {r.word_count} words (<{min_words}).",
                        details={"word_count": r.word_count, "threshold": min_words},
                    )
                )
                continue

            if baseline > 0 and ratio < 0.5 * baseline:
                findings.append(
                    Finding(
                        url=r.url,
                        category="thin_content",
                        severity=Severity.MEDIUM,
                        message=(
                            f"Low unique-content ratio {ratio:.2f} vs. sibling p20 "
                            f"baseline {baseline:.2f}."
                        ),
                        details={
                            "unique_ngram_ratio": round(ratio, 3),
                            "cluster_baseline_p20": round(baseline, 3),
                        },
                    )
                )

    return findings
