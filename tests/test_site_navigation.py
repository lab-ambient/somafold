"""Public routes must stay connected in the API and exported standalone site."""

from html.parser import HTMLParser
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "src/somafold/site"


class NavParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.nav = False
        self.links = []
        self.current = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "nav" and attrs.get("aria-label") == "Main":
            self.nav = True
        if tag == "a" and self.nav:
            self.links.append(attrs["href"])
            if attrs.get("aria-current") == "page":
                self.current.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag == "nav":
            self.nav = False


def test_all_public_pages_have_consistent_navigation_and_current_page():
    expected = ["/", "/validation", "/compatibility", "/demo", "/guide"]
    for name in ("index", "validation", "compatibility", "demo", "guide"):
        parser = NavParser()
        parser.feed((SITE / f"{name}.html").read_text())
        assert parser.links == expected
        assert parser.current == ["/" if name == "index" else f"/{name}"]


def test_home_prioritizes_logos_and_summary_over_detailed_evaluation():
    home = (SITE / "index.html").read_text()
    assert home.index("hero-integrations") < home.index("proof-overview") < home.index('id="how-it-works"')
    assert 'id="validation-content"' not in home
    assert 'id="compatibility-detail"' not in home
    assert 'id="validation-content"' in (SITE / "validation.html").read_text()
    assert 'id="compatibility-detail"' in (SITE / "compatibility.html").read_text()
