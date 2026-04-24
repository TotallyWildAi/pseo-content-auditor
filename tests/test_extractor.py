from seo_audit.extractor import extract_page, ngrams, shingles, tokenize

SAMPLE_HTML = """
<!doctype html>
<html>
<head>
  <title>Best Dentist in Boston | Smile Co</title>
  <meta name="description" content="Find the best dentist in Boston today.">
  <meta name="robots" content="index,follow">
  <link rel="canonical" href="https://smile.co/dentists/boston">
</head>
<body>
  <nav><a href="/">Home</a></nav>
  <h1>Best Dentist in Boston</h1>
  <p>We have been serving Boston families for over twenty years with modern dental care.</p>
  <a href="/dentists/cambridge">Cambridge office</a>
  <a href="https://othersite.com/elsewhere">External</a>
  <footer>© Smile Co</footer>
</body>
</html>
"""


def test_extract_basic_fields():
    r = extract_page(SAMPLE_HTML, "https://smile.co/dentists/boston")
    assert r.title == "Best Dentist in Boston | Smile Co"
    assert r.meta_description and "Boston" in r.meta_description
    assert r.meta_robots == "index,follow"
    assert r.canonical == "https://smile.co/dentists/boston"
    assert r.h1 == "Best Dentist in Boston"
    assert r.word_count > 10


def test_extract_internal_links_only():
    r = extract_page(SAMPLE_HTML, "https://smile.co/dentists/boston")
    assert "https://smile.co/dentists/cambridge" in r.internal_links
    assert not any("othersite.com" in link for link in r.internal_links)


def test_boilerplate_stripped_from_text():
    r = extract_page(SAMPLE_HTML, "https://smile.co/dentists/boston")
    assert "home" not in r.text.split()  # nav removed
    assert "smile" in r.text  # body content kept


def test_tokenize_and_ngrams():
    toks = tokenize("Hello, world! Hello again.")
    assert toks == ["hello", "world", "hello", "again"]
    assert ("hello", "world") in shingles(toks, k=2)
    assert ("hello", "world", "hello") in ngrams(toks, n=3)
