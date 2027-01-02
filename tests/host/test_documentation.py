import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
DEVELOPMENT = ROOT / "docs" / "development.md"
USER_GUIDE = ROOT / "docs" / "user-guide.md"
CONTAINER_GUIDE = ROOT / "docker" / "webui" / "README.md"

LICENSE_BLOCK = """## License

WebUI software is published under **GNU AGPLv3**. See [LICENSE](LICENSE).
Firmware and hardware retain the licenses in their respective repositories."""


def documentation_files():
    return [README, *sorted((ROOT / "docs").glob("*.md")), CONTAINER_GUIDE]


def local_destination(source, target):
    target = target.strip()
    if target.startswith("<") and ">" in target:
        target = target[1 : target.index(">")]
    else:
        target = target.split(maxsplit=1)[0]
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc:
        return None
    if not parsed.path:
        return source.resolve()
    candidate = (source.parent / unquote(parsed.path)).resolve()
    try:
        candidate.relative_to(ROOT.resolve())
    except ValueError:
        raise AssertionError(
            f"{source.relative_to(ROOT)}: use an absolute GitHub URL for "
            f"cross-repository link {target!r}"
        )
    return candidate


class DocumentationTests(unittest.TestCase):
    def test_required_guides_exist(self):
        for path in (README, DEVELOPMENT, USER_GUIDE, CONTAINER_GUIDE):
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertTrue(path.is_file(), path)

    def test_local_markdown_links_resolve(self):
        pattern = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
        for source in documentation_files():
            for target in pattern.findall(source.read_text(encoding="utf-8")):
                with self.subTest(source=source.relative_to(ROOT), target=target):
                    destination = local_destination(source, target)
                    if destination is not None:
                        self.assertTrue(destination.exists(), destination)

    def test_no_stale_cross_repository_relative_links(self):
        pattern = re.compile(
            r"\]\((?:\.\./)+(?:Waffle_sw|Waffle-WebUI|waffle-project)(?:/|\))"
        )
        for source in documentation_files():
            with self.subTest(source=source.relative_to(ROOT)):
                self.assertIsNone(pattern.search(source.read_text(encoding="utf-8")))

    def test_required_safety_and_verification_notes_remain(self):
        readme = README.read_text(encoding="utf-8")
        development = DEVELOPMENT.read_text(encoding="utf-8")
        development_normalized = " ".join(development.split())
        guide = " ".join(USER_GUIDE.read_text(encoding="utf-8").split())
        container = CONTAINER_GUIDE.read_text(encoding="utf-8")
        self.assertIn("not verified by repository automation", development)
        self.assertIn("esptool-js", development)
        self.assertIn("unpkg", development)
        self.assertIn("docker compose -f docker/webui/compose.yaml down", development)
        self.assertIn("tools/.webui-data", development)
        self.assertIn("do not replace an actual container build/run", readme)
        self.assertIn("Clear Feed", guide)
        self.assertIn("clears only this browser view", guide)
        self.assertIn("it does not transmit POCSAG", guide)
        self.assertIn("new configuration may already be active", guide)
        self.assertIn("plaintext HTTP", guide)
        self.assertIn("0–2097151", guide)
        self.assertIn("WEATHER_ENABLED", guide)
        self.assertIn("WEATHER_RIC", guide)
        self.assertIn("WEATHER_IDLE_VIEW_ENABLED", guide)
        self.assertIn("Up to 12 reports are held in RAM only", guide)
        self.assertIn("Weather decoding is additive", guide)
        self.assertIn("at most 256 messages", guide)
        self.assertIn("newest 256 valid messages", guide)
        self.assertIn("replaces the oldest", guide)
        self.assertIn("disables selection and device actions until a fresh `MSG_GET`", guide)
        self.assertIn("later commands are cancelled", guide)
        self.assertIn("MSGS_BEGIN <generation>", guide)
        self.assertIn("matching begin/end generations", guide)
        self.assertIn("Exact legacy `MSGS_BEGIN`/`MSGS_END`", guide)
        self.assertIn("ERR:Stale message index", guide)
        self.assertIn("require either a freshly validated generation or an explicit generation", guide)
        self.assertIn("Firmware update, factory recovery, and erase entry points are disabled", guide)
        self.assertIn("30-second total limit", development_normalized)
        self.assertIn("2.5-second inactivity limit", development_normalized)
        self.assertIn("disconnect/reconnect", development_normalized)
        self.assertNotIn("at most 64 messages", guide)
        self.assertNotIn("truncate rows after the first 64", guide)
        self.assertNotIn("truncate rows after 64", guide)
        self.assertIn("does not read the flash back", guide)
        self.assertIn("tools/.webui-data", guide)
        self.assertIn("all 33 commands", guide)
        self.assertIn("visual-guide.md", guide)
        self.assertIn("one per minute", guide)
        self.assertIn("returns 405", guide)
        self.assertIn("browser's local storage", guide)
        self.assertIn("ghcr.io/jankyneering/waffle-webui:latest", readme)
        self.assertIn("docker compose up -d", container)
        self.assertIn("docker pull ghcr.io/jankyneering/waffle-webui:latest", container)
        self.assertIn("Portainer", container)
        self.assertIn("TrueNAS Custom YAML Apps", container)
        self.assertIn("docker compose version", container)

    def test_license_is_unchanged(self):
        self.assertEqual(README.read_text(encoding="utf-8").count(LICENSE_BLOCK), 1)


if __name__ == "__main__":
    unittest.main()
