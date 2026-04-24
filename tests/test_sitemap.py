from seo_audit.sitemap import parse_sitemap_xml, stratified_sample

URLSET_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://example.com/a/1</loc></url>
  <url><loc>https://example.com/a/2</loc></url>
  <url><loc>https://example.com/b/1</loc></url>
</urlset>
"""

INDEX_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <sitemap><loc>https://example.com/sitemap-1.xml</loc></sitemap>
  <sitemap><loc>https://example.com/sitemap-2.xml</loc></sitemap>
</sitemapindex>
"""


def test_parse_urlset():
    urls, children = parse_sitemap_xml(URLSET_XML)
    assert len(urls) == 3
    assert children == []
    assert "https://example.com/a/1" in urls


def test_parse_index():
    urls, children = parse_sitemap_xml(INDEX_XML)
    assert urls == []
    assert len(children) == 2


def test_stratified_sample_proportional():
    # 10 /city/ pages + 2 /about/ pages. A sample of 6 should include both groups.
    urls = [f"https://example.com/city/{i}" for i in range(10)] + [
        "https://example.com/about/team",
        "https://example.com/about/careers",
    ]
    sampled = stratified_sample(urls, n=6, seed=1)
    assert len(sampled) == 6
    assert any("/about/" in u for u in sampled)
    assert any("/city/" in u for u in sampled)


def test_stratified_sample_small_input_returns_all():
    urls = ["https://example.com/a", "https://example.com/b"]
    assert set(stratified_sample(urls, n=10)) == set(urls)
