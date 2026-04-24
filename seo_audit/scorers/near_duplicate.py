"""Near-duplicate clustering via datasketch MinHash + LSH."""

from __future__ import annotations

from collections import defaultdict, deque

from datasketch import MinHash, MinHashLSH

from ..extractor import shingles, tokenize
from ..models import DuplicateCluster, Finding, PageRecord, Severity


def _minhash_for(text: str, num_perm: int, k: int) -> MinHash:
    m = MinHash(num_perm=num_perm)
    for shingle in shingles(tokenize(text), k=k):
        m.update(" ".join(shingle).encode("utf-8"))
    return m


def cluster_near_duplicates(
    records: list[PageRecord],
    threshold: float = 0.85,
    num_perm: int = 128,
    shingle_k: int = 5,
) -> tuple[list[DuplicateCluster], list[Finding]]:
    """Return (clusters, findings). Each cluster has ≥2 members.

    Canonical candidate = page with the most internal inlinks (ties broken by URL).
    """
    if not records:
        return [], []

    lsh = MinHashLSH(threshold=threshold, num_perm=num_perm)
    minhashes: dict[str, MinHash] = {}
    for r in records:
        mh = _minhash_for(r.text, num_perm=num_perm, k=shingle_k)
        minhashes[r.url] = mh
        lsh.insert(r.url, mh)

    # Build adjacency from LSH query results → connected components.
    adj: dict[str, set[str]] = defaultdict(set)
    for r in records:
        for neighbor in lsh.query(minhashes[r.url]):
            if neighbor != r.url:
                adj[r.url].add(neighbor)
                adj[neighbor].add(r.url)

    seen: set[str] = set()
    components: list[list[str]] = []
    for r in records:
        if r.url in seen or not adj[r.url]:
            continue
        queue: deque[str] = deque([r.url])
        comp: list[str] = []
        while queue:
            u = queue.popleft()
            if u in seen:
                continue
            seen.add(u)
            comp.append(u)
            queue.extend(adj[u] - seen)
        if len(comp) >= 2:
            components.append(comp)

    # Inlink counts for canonical selection.
    inlinks: dict[str, int] = defaultdict(int)
    for r in records:
        for link in r.internal_links:
            inlinks[link] += 1

    clusters: list[DuplicateCluster] = []
    findings: list[Finding] = []
    for i, comp in enumerate(components):
        canonical = max(comp, key=lambda u: (inlinks.get(u, 0), -len(u), u))
        clusters.append(
            DuplicateCluster(cluster_id=i, members=sorted(comp), canonical_candidate=canonical)
        )
        # One finding per non-canonical cluster member.
        severity = Severity.CRITICAL if len(comp) >= 50 else Severity.HIGH
        for url in comp:
            if url == canonical:
                continue
            findings.append(
                Finding(
                    url=url,
                    category="near_duplicate",
                    severity=severity,
                    message=(
                        f"Near-duplicate of {canonical} (cluster of {len(comp)} pages, "
                        f"Jaccard ≥ {threshold})."
                    ),
                    details={
                        "cluster_id": i,
                        "cluster_size": len(comp),
                        "canonical_candidate": canonical,
                    },
                )
            )

    return clusters, findings
