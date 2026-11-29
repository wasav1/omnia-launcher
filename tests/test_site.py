"""Web de Omnia (GitHub Pages, carpeta site/): capturas en los dos idiomas, textos en español e inglés y su publicación."""
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


class Langs(HTMLParser):
    """Cuenta los textos marcados con lang dentro de cada bloque que los agrupa."""
    def __init__(self):
        super().__init__()
        self.langs = []

    def handle_starttag(self, tag, attrs):
        lang = dict(attrs).get("lang")
        if tag == "span" and lang:
            self.langs.append(lang)


class Site(unittest.TestCase):
    def setUp(self):
        self.html = (SITE / "index.html").read_text(encoding="utf-8")

    def test_every_screenshot_exists_in_both_languages(self):
        shots = set(re.findall(r'data-shot="([a-z0-9-]+)"', self.html))
        self.assertGreaterEqual(len(shots), 6)
        for shot in shots:
            for lang in ("es", "en"):
                self.assertTrue((SITE / "img" / f"{shot}-{lang}.webp").is_file(), f"{shot}-{lang}.webp")

    def test_every_text_has_spanish_and_english(self):
        p = Langs()
        p.feed(self.html)
        self.assertEqual(p.langs.count("es"), p.langs.count("en"))
        self.assertGreater(p.langs.count("es"), 40)

    def test_local_files_exist(self):
        for ref in re.findall(r'(?:src|href)="([^"#:]+)"', self.html):
            self.assertTrue((SITE / ref).exists(), ref)
        css = (SITE / "style.css").read_text(encoding="utf-8")
        for ref in re.findall(r'url\("([^"]+)"\)', css):
            self.assertTrue((SITE / ref).exists(), ref)

    def test_published_by_github_actions_when_present(self):
        wf = ROOT / ".github/workflows/pages.yml"
        if not wf.exists():
            self.skipTest("la web se publica desde la rama gh-pages")
        text = wf.read_text(encoding="utf-8")
        self.assertIn("path: site", text)
        self.assertIn("actions/deploy-pages", text)

if __name__ == "__main__":
    unittest.main()
