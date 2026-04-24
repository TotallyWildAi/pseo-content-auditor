from seo_audit.models import PageRecord
from seo_audit.scorers.link_graph import build_link_graph, find_orphans
from seo_audit.scorers.near_duplicate import cluster_near_duplicates
from seo_audit.scorers.template_collision import detect_template_collisions
from seo_audit.scorers.thin_content import score_thin_content
from seo_audit.severity import deduplicate_findings


def _rec(url, text="", title=None, meta=None, h1=None, links=None, wc=None):
    words = text.split()
    return PageRecord(
        url=url,
        title=title,
        meta_description=meta,
        h1=h1,
        word_count=wc if wc is not None else len(words),
        text=text,
        internal_links=links or [],
    )


def test_thin_content_flags_short_pages():
    records = [_rec(f"https://ex.com/x/{i}", text="word " * 100) for i in range(3)]
    records.append(_rec("https://ex.com/x/tiny", text="word " * 20))
    findings = score_thin_content(records, min_words=250)
    urls = {f.url for f in findings if f.category == "thin_content"}
    assert "https://ex.com/x/tiny" in urls


def test_near_duplicate_cluster_detected():
    base = "the quick brown fox jumps over the lazy dog " * 30
    # Three nearly identical pages + one distinct.
    records = [
        _rec("https://ex.com/a", text=base),
        _rec("https://ex.com/b", text=base + " extra words here"),
        _rec("https://ex.com/c", text=base + " another minor tweak here"),
        _rec(
            "https://ex.com/d",
            text="completely different content about sailing ships and open ocean waters " * 20,
        ),
    ]
    clusters, findings = cluster_near_duplicates(records, threshold=0.6)
    assert clusters, "expected at least one cluster"
    members = set(clusters[0].members)
    assert {"https://ex.com/a", "https://ex.com/b", "https://ex.com/c"}.issubset(members)
    assert "https://ex.com/d" not in members
    assert any(f.category == "near_duplicate" for f in findings)


def test_template_collision_flags_repeated_titles():
    # 12 pages sharing the same templated title pattern.
    records = [
        _rec(
            f"https://ex.com/city/{i}",
            title=f"Best Plumber in City{i} | Acme",
            text="content " * 200,
        )
        for i in range(12)
    ]
    findings = detect_template_collisions(records, min_pages=10)
    assert findings
    assert all(f.category == "template_collision" for f in findings)


def test_link_graph_orphan_detection():
    records = [
        _rec("https://ex.com/hub", links=["https://ex.com/a", "https://ex.com/b"]),
        _rec("https://ex.com/a", links=["https://ex.com/b"]),
        _rec("https://ex.com/b", links=[]),
        _rec("https://ex.com/orphan", links=[]),  # nobody links to it
    ]
    g = build_link_graph(records)
    findings = find_orphans(g, records)
    orphan_urls = {f.url for f in findings if f.severity.value == "high"}
    assert "https://ex.com/orphan" in orphan_urls
    assert "https://ex.com/hub" in orphan_urls  # also has 0 inlinks in this tiny sample


def test_dedup_suppresses_thin_when_near_dup_present():
    base = "the quick brown fox jumps over the lazy dog " * 30
    records = [
        _rec("https://ex.com/a", text=base, wc=10),  # thin + near-dup candidate
        _rec("https://ex.com/b", text=base, wc=10),
        _rec("https://ex.com/c", text=base, wc=10),
    ]
    thin = score_thin_content(records, min_words=250)
    _, dup = cluster_near_duplicates(records, threshold=0.6)
    combined = deduplicate_findings(thin + dup)
    # For any URL that got a near_duplicate finding, there should be no thin_content finding.
    dup_urls = {f.url for f in combined if f.category == "near_duplicate"}
    thin_urls = {f.url for f in combined if f.category == "thin_content"}
    assert not (dup_urls & thin_urls)
