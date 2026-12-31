import hashlib
import json
import struct
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
HTML = ROOT / "tools" / "webserial_config.html"
RENDERER = ROOT / "tools" / "render_visual_guide.py"


class HtmlViews(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tabs = set()
        self.details = set()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        classes = set(attributes.get("class", "").split())
        if "tab-btn" in classes and attributes.get("data-tab"):
            self.tabs.add(attributes["data-tab"])
        if tag == "details" and "card" in classes:
            self.details.add(attributes.get("id"))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class VisualGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((DOCS / "webui" / "manifest.json").read_text(encoding="utf-8"))
        cls.guide = (DOCS / "visual-guide.md").read_text(encoding="utf-8")
        cls.parser = HtmlViews()
        cls.parser.feed(HTML.read_text(encoding="utf-8"))

    def test_manifest_sources_are_current(self):
        self.assertEqual(self.manifest["format"], "waffle-webui-visual-guide")
        self.assertEqual(self.manifest["source_sha256"], sha256(HTML))
        self.assertEqual(self.manifest["renderer_sha256"], sha256(RENDERER))
        self.assertIn(self.manifest["source_sha256"], self.guide)

    def test_every_html_tab_and_collapsible_card_is_rendered(self):
        self.assertNotIn(None, self.parser.details)
        expected = {
            "connection",
            *(f"tab-{tab}" for tab in self.parser.tabs),
            *(f"details-{detail}" for detail in self.parser.details),
        }
        actual = {view["id"] for view in self.manifest["views"]}
        self.assertEqual(actual, expected)
        self.assertTrue(self.parser.tabs)
        self.assertTrue(self.parser.details)

    def test_png_integrity_dimensions_and_guide_links(self):
        views = self.manifest["views"]
        expected_images = {view["image"] for view in views}
        self.assertEqual(set(self.manifest["images"]), expected_images)
        actual_images = {
            path.relative_to(DOCS).as_posix() for path in (DOCS / "webui").glob("*.png")
        }
        self.assertEqual(actual_images, expected_images)
        for relative, expected in self.manifest["images"].items():
            with self.subTest(image=relative):
                data = (DOCS / relative).read_bytes()
                self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
                self.assertEqual(hashlib.sha256(data).hexdigest(), expected["sha256"])
                self.assertEqual(struct.unpack(">II", data[16:24]), (expected["width"], expected["height"]))
                self.assertGreater(expected["width"], 0)
                self.assertGreater(expected["height"], 0)
                self.assertIn(f"]({relative})", self.guide)

    def test_pixel_comparison_has_strict_antialias_tolerance(self):
        source = RENDERER.read_text(encoding="utf-8")
        self.assertIn("MAX_ANTIALIAS_PIXELS = 32", source)
        self.assertIn("MAX_ANTIALIAS_CHANNEL_DELTA = 1", source)
        self.assertIn("getImageData", source)
        self.assertIn("compare_pixel_outputs(output, fresh_output", source)
        development = (DOCS / "development.md").read_text(encoding="utf-8")
        self.assertIn("at most 32 changed pixels per image", development)
        self.assertIn("maximum channel difference of 1", development)

    def test_regeneration_and_user_guide_links_are_documented(self):
        development = (DOCS / "development.md").read_text(encoding="utf-8")
        user_guide = (DOCS / "user-guide.md").read_text(encoding="utf-8")
        for source in (
            "tools/requirements-visual-guide.txt",
            "python -m playwright install chromium",
            "python tools/render_visual_guide.py",
            "python tools/render_visual_guide.py --check",
            "python tools/render_visual_guide.py --check-pixels",
        ):
            with self.subTest(source=source):
                self.assertIn(source, development)
        self.assertIn("visual-guide.md", user_guide)
        for tab in self.parser.tabs:
            self.assertIn(f"webui/tab-{tab}.png", user_guide)


if __name__ == "__main__":
    unittest.main()
