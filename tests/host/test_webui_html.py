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

    def test_simulator_ric_default_and_validation(self):
        self.assertIn(
            'id="simRic" value="123" min="0" max="2097151" step="1" required',
            self.html,
        )
        self.assertNotIn('value="6205009"', self.html)
        handler = self.html[self.html.index("$('btnSimMsg').addEventListener"):]
        self.assertIn("const ricValue = $('simRic').value.trim()", handler)
        self.assertIn("Number(ricValue)", handler)
        self.assertIn("ricValue === ''", handler)
        self.assertIn("Number.isInteger(ric)", handler)
        self.assertIn("ric < 0 || ric > POCSAG_MAX_RIC", handler)

    def test_flash_log_distinguishes_hash_check_from_write(self):
        self.assertIn("updateLog('Verifying firmware SHA-256…')", self.html)
        self.assertIn("updateLog('Flash write complete. Resetting device…')", self.html)
        self.assertNotIn("Flash write and verification complete", self.html)

    def test_repeater_name_sync_control_and_upload(self):
        self.assertEqual(self.html.count('id="repeaterNameSyncRic"'), 1)
        self.assertIn('id="repeaterNameSyncRic" value="8" min="0" max="2097151"', self.html)
        self.assertIn("config.REPEATER_NAME_SYNC_RIC ?? 8", self.html)
        self.assertIn("const repeaterNameSyncRicRaw = $('repeaterNameSyncRic').value.trim()", self.html)
        self.assertIn("const repeaterNameSyncRic = Number(repeaterNameSyncRicRaw)", self.html)
        self.assertIn("repeaterNameSyncRicRaw === ''", self.html)
        self.assertIn("!Number.isInteger(repeaterNameSyncRic)", self.html)
        header = self.html.split("await send('CONFIG_BEGIN ' + JSON.stringify({", 1)[1].split("}), 'OK:BEGIN');", 1)[0]
        self.assertIn("REPEATER_NAME_SYNC_RIC: repeaterNameSyncRic", header)
        self.assertIn("They are not stored and do not trigger notifications or wake the display.", self.html)
        self.assertIn("RF-learned names expire when the RSSI bars decay", self.html)
        self.assertIn("WiFi-learned names expire on WiFi disconnect or AP loss.", self.html)

    def test_handoff_controls_and_legacy_config_fallback(self):
        for element_id in ("wifiRfMode", "wifiRfHandoffTimeoutSec", "wifiRfModeHelp"):
            self.assertEqual(self.html.count(f'id="{element_id}"'), 1)
        self.assertNotIn('id="wifiEnabled"', self.html)
        for mode in ("auto", "wifi_rf", "wifi_only", "rf_only"):
            self.assertIn(f'<option value="{mode}"', self.html)
        self.assertIn(
            'id="wifiRfHandoffTimeoutSec" value="600" min="30" max="86400" step="1"',
            self.html,
        )
        loader = self.html.split("function applyHandoffConfigToForm(config) {", 1)[1].split(
            "function handoffUploadSettings()", 1
        )[0]
        self.assertIn("config.WIFI_ENABLED === true ? 'wifi_rf' : 'rf_only'", loader)
        self.assertIn("config.WIFI_RF_HANDOFF_TIMEOUT_SEC ?? 600", loader)
        self.assertIn("$('wifiRfHandoffTimeoutSec').disabled = mode !== 'auto'", self.html)
        self.assertIn("setHandoffFirmwareWarning(config.WIFI_RF_MODE === undefined)", self.html)
        self.assertIn("those selections degrade to WiFi + RF on older firmware", self.html)

    def test_handoff_upload_validation_and_payload(self):
        validator = self.html.split("function handoffUploadSettings() {", 1)[1].split(
            "function applyConfigToForm(config)", 1
        )[0]
        for source in (
            "timeoutRaw === ''",
            "!Number.isInteger(handoffTimeoutSec)",
            "handoffTimeoutSec < 30",
            "handoffTimeoutSec > 86400",
            "enabled: mode !== 'rf_only'",
        ):
            self.assertIn(source, validator)
        self.assertLess(
            self.html.index("const handoffUpload = handoffUploadSettings();"),
            self.html.index("await send('CONFIG_BEGIN '"),
        )
        header = self.html.split("await send('WIFI_BEGIN ' + JSON.stringify({", 1)[1].split(
            "}), 'OK:WIFI_BEGIN');", 1
        )[0]
        for source in (
            "mode: handoffUpload.mode",
            "handoffTimeoutSec: handoffUpload.handoffTimeoutSec",
            "enabled: handoffUpload.enabled",
        ):
            self.assertIn(source, header)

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
