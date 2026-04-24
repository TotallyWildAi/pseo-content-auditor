# seo-audit

Audit a programmatic-SEO site (5k–50k templated landing pages) for quality issues
that hurt rankings in 2026. Given a sitemap URL, crawl a sampled subset and score
each page on:

- **Thin content** — word count + unique n-gram ratio vs. sibling pages.
- **Near-duplicate clusters** — MinHash/LSH over 5-word shingles (Jaccard ≥ 0.85).
- **Template collisions** — reused title / meta / H1 strings across many pages.
- **Internal-link orphans** — pages with 0 internal inlinks from the sampled set.
- **Core Web Vitals** — LCP / INP / CLS p75 from the CrUX History API (optional).

Emits a JSON report plus a Markdown executive summary grouped by issue severity.
Respects robots.txt and rate-limits to **2 rps per host** by default.

## Quick start

```bash
./verify.sh          # install, lint, test
seo-audit run --sitemap https://example.com/sitemap.xml --sample 2000 --rps 2
seo-audit serve      # FastAPI on :8000
```

Reports are written to `./artifacts/<audit_id>/report.json` and
`./artifacts/<audit_id>/executive_summary.md`.

## Architecture

```
CLI/API → Sitemap Resolver → Politeness Layer → Async Crawler
        → HTML Extractor → { thin-content, near-duplicate, template-collision,
                             link-graph, CrUX } scorers
        → Severity Engine → JSON + Markdown report
```

See `seo_audit/pipeline.py` for the orchestration entrypoint.

## Scope of this starter

This scaffold contains the domain logic (scorers, severity engine, report
renderer, CLI, FastAPI app) with an in-process pipeline. The ARQ + Redis + S3
upgrade path described in the design doc plugs in at `seo_audit/pipeline.py`
without changes to the scorers.
