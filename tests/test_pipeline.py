import json

from seo_audit.models import PageRecord
from seo_audit.pipeline import build_report_from_records
from seo_audit.report import render_executive_summary, render_json, save_report


def _pages():
    # 10 near-duplicate "city" pages + 2 normal pages.
    base = "the quick brown fox jumps over the lazy dog " * 30
    records = [
        PageRecord(
            url=f"https://ex.com/city/{i}",
            title=f"Best Plumber in City{i} | Acme",
            meta_description=f"Top plumbers in City{i}, available 24/7.",
            h1=f"Best Plumber in City{i}",
            word_count=len(base.split()),
            text=base,
            internal_links=[],
        )
        for i in range(12)
    ]
    records.append(
        PageRecord(
            url="https://ex.com/about",
            title="About Acme Plumbing",
            h1="About Us",
            word_count=400,
            text="founded in 1998 acme has served thousands of customers " * 40,
            internal_links=["https://ex.com/city/0"],
        )
    )
    return records


def test_pipeline_end_to_end_produces_report(tmp_path):
    records = _pages()
    report = build_report_from_records(records, sitemap_url="https://ex.com/sitemap.xml")

    assert report.pages_scanned == len(records)
    assert report.summary_counts["total"] == len(report.findings)
    assert report.clusters, "expected near-duplicate clusters"

    # Save artifacts.
    json_path, md_path = save_report(report, tmp_path)
    assert json_path.exists() and md_path.exists()
    data = json.loads(json_path.read_text())
    assert data["audit_id"] == report.audit_id
    assert "findings" in data


def test_render_executive_summary_has_sections():
    records = _pages()
    report = build_report_from_records(records, sitemap_url="https://ex.com/sitemap.xml")
    md = render_executive_summary(report)
    assert "Executive Summary" in md
    assert "Findings by severity" in md
    # At least one non-zero bucket should render a section header.
    assert any(h in md for h in ("Critical", "High", "Medium"))


def test_render_json_is_parseable():
    records = _pages()
    report = build_report_from_records(records)
    parsed = json.loads(render_json(report))
    assert parsed["pages_scanned"] == len(records)
