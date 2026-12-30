import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEBUI = ROOT / "tools" / "webserial_config.html"


class WebUiHtmlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = WEBUI.read_text()

    def test_python_sources_parse(self):
        paths = list((ROOT / "tools").glob("*.py")) + list(
            (ROOT / "tests" / "host").glob("*.py")
        )
        for path in paths:
            with self.subTest(path=path.relative_to(ROOT)):
                ast.parse(path.read_text(), filename=str(path))

    def test_custom_command_form_uses_existing_serial_guard(self):
        for element_id in ("customCommandForm", "customCommand"):
            self.assertEqual(self.html.count(f'id="{element_id}"'), 1)
        self.assertLess(
            self.html.index('id="customCommandForm"'), self.html.index('id="log"')
        )
        self.assertIn('maxlength="4095"', self.html)
        self.assertIn('placeholder="Custom command, e.g. VERSION"', self.html)

        handler = self.html[
            self.html.index("$('customCommandForm').addEventListener"):
        ]
        self.assertIn("event.preventDefault()", handler)
        self.assertIn("input.value.trim()", handler)
        self.assertIn("new TextEncoder().encode(command).length", handler)
        self.assertIn("byteLength > SERIAL_CMD_MAX_BYTES", handler)
        self.assertIn("await sendCommand(command)", handler)
        self.assertIn("input.value = ''", handler)

    def test_release_channel_filtering_and_manifest_validation(self):
        for element_id in ("releaseChannel", "releaseSelect"):
            self.assertEqual(self.html.count(f'id="{element_id}"'), 1)
        for source in (
            "let allReleaseCache = []",
            "let releasesLoaded = false",
            "function releaseChannelFor(release)",
            "async function applyReleaseChannel()",
            "matching.slice(0, 5)",
            "releases?per_page=100",
            "const UPDATE_ENVIRONMENTS",
            "channel: releaseChannel",
            "UPDATE_ENVIRONMENTS.includes(manifest.environment)",
        ):
            self.assertIn(source, self.html)

    def test_firmware_releases_remain_in_waffle_sw(self):
        self.assertIn(
            "const GITHUB_REPOSITORY = 'Jankyneering/Waffle_sw';", self.html
        )
        self.assertIn(
            "https://api.github.com/repos/${GITHUB_REPOSITORY}/releases?per_page=100",
            self.html,
        )

    def test_logger_switches_are_deferred_to_config_upload(self):
        self.assertNotIn("const loggerControls", self.html)
        self.assertNotIn("LOGGERS: { [logger]", self.html)
        self.assertIn(
            "Firmware logger switches are saved with <strong>Write to Device</strong>",
            self.html,
        )
        self.assertIn("LOGGERS: {", self.html)

    def test_tx_controls_are_absent(self):
        for identifier in (
            "POCSAG_TX",
            "POCSAG_CW",
            "POCSAG_BRIDGE_ENABLED",
            "pocsagTx",
            "pocsagBridge",
            "settlePocsagTx",
            "tab-pocsag",
        ):
            with self.subTest(identifier=identifier):
                self.assertNotIn(identifier, self.html)


if __name__ == "__main__":
    unittest.main()
