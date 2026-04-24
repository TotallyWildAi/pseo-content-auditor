"""Internal link graph: orphan detection + PageRank for prioritization."""

from __future__ import annotations

import networkx as nx

from ..models import Finding, PageRecord, Severity


def build_link_graph(records: list[PageRecord]) -> nx.DiGraph:
    g: nx.DiGraph = nx.DiGraph()
    urls = {r.url for r in records}
    for r in records:
        g.add_node(r.url)
    for r in records:
        for target in r.internal_links:
            if target in urls and target != r.url:
                g.add_edge(r.url, target)
    return g


def find_orphans(
    graph: nx.DiGraph,
    records: list[PageRecord],
    near_orphan_threshold: int = 3,
) -> list[Finding]:
    findings: list[Finding] = []
    if graph.number_of_nodes() == 0:
        return findings

    try:
        pr = nx.pagerank(graph, alpha=0.85, max_iter=50)
    except nx.PowerIterationFailedConvergence:
        pr = dict.fromkeys(graph.nodes, 0.0)

    for r in records:
        indeg = graph.in_degree(r.url) if r.url in graph else 0
        if indeg == 0:
            findings.append(
                Finding(
                    url=r.url,
                    category="orphan",
                    severity=Severity.HIGH,
                    message="Orphan page: 0 internal inlinks from sampled set.",
                    details={"in_degree": 0, "pagerank": round(pr.get(r.url, 0.0), 6)},
                )
            )
        elif indeg < near_orphan_threshold:
            findings.append(
                Finding(
                    url=r.url,
                    category="orphan",
                    severity=Severity.MEDIUM,
                    message=f"Near-orphan: only {indeg} internal inlinks.",
                    details={"in_degree": indeg, "pagerank": round(pr.get(r.url, 0.0), 6)},
                )
            )
    return findings
