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

    def test_scroll_speed_control_and_upload(self):
        self.assertEqual(self.html.count('id="scrollSpeed"'), 1)
        for value in (0, 1, 2, 3):
            self.assertIn(f'<option value="{value}"', self.html)
        self.assertIn('<option value="2" selected>Fast (current default)</option>', self.html)
        self.assertIn(
            "String([0, 1, 2, 3].includes(config.SCROLL_SPEED) ? config.SCROLL_SPEED : 2)",
            self.html,
        )
        self.assertIn("const scrollSpeed = Number($('scrollSpeed').value);", self.html)
        self.assertIn("!Number.isInteger(scrollSpeed) || scrollSpeed < 0 || scrollSpeed > 3", self.html)
        header = self.html.split("await send('CONFIG_BEGIN ' + JSON.stringify({", 1)[1].split(
            "}), 'OK:BEGIN');", 1
        )[0]
        self.assertIn("SCROLL_SPEED: scrollSpeed", header)
        self.assertIn("Button-driven menu movement is unchanged.", self.html)

    def test_ric_patterns_are_edited_in_the_address_table(self):
        self.assertIn("<summary>🎵 Ringtone editor</summary>", self.html)
        self.assertNotIn("RIC notification editor", self.html)
        self.assertIn(
            "<th>Comment</th><th>Priority</th><th>Ringtone</th><th>Vibration pattern</th>",
            self.html,
        )
        for element_id in (
            "notificationRic",
            "notificationRicLabel",
            "notificationPriority",
            "notificationRingtone",
            "notificationVibration",
            "btnPreviewRingtone",
            "btnPreviewVibration",
        ):
            self.assertNotIn(f'id="{element_id}"', self.html)
        for element_id in (
            "customRingtoneSlot",
            "notificationRingtoneName",
            "notificationNotes",
            "notificationNotesStatus",
            "notificationPreviewStatus",
            "ricPreviewStatus",
        ):
            self.assertEqual(self.html.count(f'id="{element_id}"'), 1)

        build = self.html.split("function buildAddressTable() {", 1)[1].split(
            "function getInvalidRicSlots", 1
        )[0]
        for control in ("pr", "rt", "vb"):
            self.assertIn(f'id="addr_${{i}}_{control}"', build)
            self.assertNotIn(f'type="hidden" id="addr_${{i}}_{control}"', build)
        self.assertIn("priorityOptionsHtml()", build)
        self.assertIn("ringtoneOptionsHtml()", build)
        self.assertIn("vibrationOptionsHtml()", build)
        self.assertIn("previewRicNotificationPattern(i, true)", build)
        self.assertIn("previewRicNotificationPattern(i, false)", build)
        self.assertLess(build.index('id="addr_${i}_vi"'), build.index('id="addr_${i}_bu"'))
        self.assertLess(build.index('id="addr_${i}_rt"'), build.index('id="addr_${i}_vb"'))
        refresh = self.html.split("function refreshRingtoneOptions() {", 1)[1].split(
            "function setNotificationNotesStatus", 1
        )[0]
        self.assertIn("selects.push($(`addr_${i}_rt`))", refresh)
        preview = self.html.split(
            "async function previewRicNotificationPattern(slot, ringtone) {", 1
        )[1].split("function readMidiVariableLength", 1)[0]
        self.assertIn(
            "const select = $(`addr_${slot}_${ringtone ? 'rt' : 'vb'}`);", preview
        )
        self.assertIn("const status = $('ricPreviewStatus');", preview)
        self.assertIn("scheduleVibrationRumble(context, cursor, onMs)", preview)
        self.assertIn("Browser vibration preview failed; continuing with audio", preview)
        self.assertIn("Vibration rumble preview playing", preview)
        self.assertNotIn("Vibration: ${vibrationPattern.join(' / ')} ms", preview)
        rumble = self.html.split("function scheduleVibrationRumble", 1)[1].split(
            "async function previewNotificationMelody", 1
        )[0]
        self.assertIn("oscillator.type = 'sawtooth'", rumble)
        self.assertIn("oscillator.frequency.value = 70", rumble)
        self.assertNotIn("refreshNotificationEditor", self.html)
        self.assertNotIn("refreshNotificationSlotList", self.html)

    def test_full_backup_message_limit_uses_one_shared_constant(self):
        self.assertEqual(self.html.count("const STORED_MESSAGE_LIMIT = 256;"), 1)
        validator = self.html.split("function validateFullBackup(backup) {", 1)[1].split(
            "function downloadFullBackup(backup)", 1
        )[0]
        self.assertIn("backup.messages.length > STORED_MESSAGE_LIMIT", validator)
        self.assertIn("at most ${STORED_MESSAGE_LIMIT} entries", validator)
        self.assertNotIn("backup.messages.length > 64", validator)
        self.assertNotIn("at most 64 entries", validator)
        # Full-backup creation and full restore both use this validator.
        self.assertEqual(self.html.count("validateFullBackup(backup);"), 2)
        # Unrelated display and ringtone limits intentionally remain 64.
        self.assertIn("const SCREEN_H = 64;", self.html)
        self.assertIn("const NOTIFICATION_MELODY_MAX_NOTES = 64;", self.html)

    def test_stored_message_actions_use_generations_and_common_refresh(self):
        for element_id in (
            "btnSelectAllMessages",
            "btnClearMessageSelection",
            "btnBulkMarkRead",
            "btnBulkMarkUnread",
            "btnBulkDeleteMessages",
            "messageSelectionStatus",
            "messageActionStatus",
        ):
            self.assertEqual(self.html.count(f'id="{element_id}"'), 1)
        self.assertIn("timestamp = 0, storedIndex = null)", self.html)
        self.assertIn("if (hasStoredIndex) entry.dataset.storedIndex", self.html)
        self.assertIn("`MSG_DELETE ${index} ${generation}`", self.html)
        self.assertIn("`MSG_READ ${index} ${readState} ${generation}`", self.html)
        self.assertIn("`MSG_CLEAR ${generation}`", self.html)
        self.assertIn("operation === 'delete' ? b - a : a - b", self.html)
        self.assertIn("if (position + 1 < orderedIndices.length)", self.html)
        self.assertIn("await refreshStoredMessageList(true);", self.html)
        self.assertIn("mutateStoredMessages([], 'clear')", self.html)
        self.assertIn("parseCustomMessageMutation(command)", self.html)
        self.assertIn("runCustomMessageMutation(command, messageMutation)", self.html)
        self.assertIn("Usage: MSG_DELETE <index> [generation]", self.html)
        self.assertIn("Usage: MSG_READ <index> <0|1> [generation]", self.html)
        self.assertIn("Usage: MSG_CLEAR [generation]", self.html)
        self.assertIn("await refreshStoredMessagesFromDevice();", self.html)
        self.assertIn("const messages = messageResult.messages;", self.html)
        connect = self.html.split("async function connect() {", 1)[1].split(
            "async function disconnect()", 1
        )[0]
        self.assertIn("await refreshStoredMessagesFromDevice();", connect)
        self.assertNotIn("sendCommand('MSG_GET'", connect)
        self.assertEqual(self.html.count("sendCommand('MSG_GET'"), 1)
        self.assertIn("Clear Feed above only clears this browser view", self.html)

    def test_bulk_continuation_revalidates_generation_and_identity(self):
        self.assertIn("let lastValidatedMessageRows = [];", self.html)
        render = self.html.split("function renderStoredMessageFeed(result) {", 1)[1].split(
            "function clearFeed", 1
        )[0]
        self.assertIn(
            "messages.map((message, index) => canonicalMessageRow(message, index))", render
        )
        self.assertIn("lastValidatedMessageRows = canonicalRows;", render)
        mutation = self.html.split("async function mutateStoredMessages(indices, operation) {", 1)[1].split(
            "function parseCustomMessageMutation", 1
        )[0]
        self.assertIn("if (orderedIndices.length > 1)", mutation)
        self.assertIn("snapshotBulkContinuationTargets(orderedIndices)", mutation)
        self.assertIn("parseBulkUint32Generation(lastValidatedMessageGeneration);", self.html)
        self.assertIn("return current === 4294967295 ? 0 : current + 1;", self.html)
        self.assertIn("value > 4294967295", self.html)
        self.assertIn("targets.slice(position + 1)", self.html)
        self.assertIn("lastValidatedMessageRows[target.index] !== target.identity", self.html)
        self.assertIn("bulkContinuationTargets, position, generation", mutation)
        refresh = mutation.split("if (position + 1 < orderedIndices.length) {", 1)[1]
        self.assertLess(refresh.index("await refreshStoredMessageList(true);"), refresh.index("validateBulkContinuation("))

    def test_validated_message_stream_generations_timeouts_and_drains(self):
        self.assertIn("const MSG_GET_TOTAL_TIMEOUT_MS = 30000;", self.html)
        self.assertIn("const MSG_GET_INACTIVITY_TIMEOUT_MS = 2500;", self.html)
        self.assertIn("const MSG_GET_DRAIN_TIMEOUT_MS = 30000;", self.html)
        self.assertIn("request.writeCompleted = true;", self.html)
        self.assertIn("armMessageRequestTimers(request);", self.html)
        self.assertIn("touchMessageRequest(request);", self.html)
        self.assertIn("parseMessageBoundary(line, 'MSGS_BEGIN')", self.html)
        self.assertIn("parseMessageBoundary(line, 'MSGS_END')", self.html)
        self.assertIn("MSGS_BEGIN/MSGS_END generation mismatch", self.html)
        self.assertIn("request.messages.length >= STORED_MESSAGE_LIMIT", self.html)
        self.assertIn("request.messages.push(message);", self.html)
        self.assertIn("result.epoch !== messageViewEpoch", self.html)
        self.assertIn("await waitForMessageDrain();", self.html)
        self.assertIn("error.code !== 'MSG_REQUEST_BUSY'", self.html)
        self.assertIn("function handleMessageDrainLine(line, begin, end)", self.html)
        self.assertIn("function fenceMessageDrain(drain)", self.html)
        self.assertIn("Legacy MSG_GET stream has no generation", self.html)
        for stale in (
            "messagePollActive",
            "messagePollNextIndex",
            "messageStorageGeneration",
            "settleMessageExport",
            "Ignored invalid stored message",
        ):
            self.assertNotIn(stale, self.html)

    def test_live_events_and_writer_fences_cancel_stale_mutations(self):
        handle_line = self.html.split("function handleLine(line) {", 1)[1].split(
            "// Serialized write queue", 1
        )[0]
        self.assertEqual(handle_line.count("invalidateStoredIndicesForLiveEvent();"), 2)
        invalidation = self.html.split("function invalidateStoredIndices(reason, advanceEpoch = true) {", 1)[1].split(
            "function invalidateStoredIndicesForLiveEvent()", 1
        )[0]
        self.assertIn("messageViewEpoch += 1;", invalidation)
        self.assertIn("messageIndicesStale = true;", invalidation)
        self.assertIn("messageMutationCancelEpoch = messageViewEpoch;", invalidation)
        writer = self.html.split("function messageMutationWriteBlockReason(pending) {", 1)[1].split(
            "function settlePing(value)", 1
        )[0]
        self.assertIn("pending.epoch !== messageViewEpoch", writer)
        self.assertIn("lastValidatedMessageGeneration !== pending.generation", writer)
        self.assertIn("options.messageMutation", writer)
        self.assertGreaterEqual(writer.count("fenceError = writeFenceError();"), 3)
        self.assertLess(writer.rindex("fenceError = writeFenceError();"), writer.index("localWriter.write(payload)"))
        self.assertIn("failMessageRequest(activeMessageRequest", self.html)

    def test_flash_entry_points_share_serial_operation_guards(self):
        guard = self.html.split("function serialOperationBlockReason() {", 1)[1].split(
            "function settleMessageMutation", 1
        )[0]
        for source in (
            "messageMutationActive || messageMutationPending",
            "messageExportActive || activeMessageRequest",
            "messageStreamDrain",
            "messageRestorePending",
            "configUploadActive || configUploadPending || configExportResolve",
            "fullBackupInProgress",
        ):
            self.assertIn(source, guard)
        self.assertGreaterEqual(self.html.count("const serialBlock = serialOperationBlockReason();"), 6)
        controls = self.html.split("function updateFlashOperationControls() {", 1)[1].split(
            "function setInstallReady()", 1
        )[0]
        self.assertIn("$('btnOpenUpdate').disabled = blocked;", controls)
        self.assertIn("$('btnEraseFlash').disabled = blocked;", controls)
        self.assertIn("if (!beginFlashOperation()) return;", self.html)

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

    def test_weather_controls_defaults_and_firmware_warning(self):
        for element_id in (
            "weatherSettingsCard",
            "weatherEnabled",
            "weatherRic",
            "weatherIdleViewEnabled",
            "weatherFirmwareWarning",
        ):
            self.assertEqual(self.html.count(f'id="{element_id}"'), 1)
        self.assertIn(
            'id="weatherRic" value="1080" min="0" max="2097151" step="1" required',
            self.html,
        )
        self.assertIn("Enable Weather decoding and the pager Weather menu", self.html)
        self.assertIn("Show Weather on idle screen", self.html)
        self.assertIn(
            "1235z EW9665/Ottignies: 3.9C h: 89% hPa: 1000.5 r: 0mm/h",
            self.html,
        )
        self.assertIn("station/locality, and temperature are required", self.html)
        self.assertIn("Up to 12 reports are held in RAM only", self.html)
        self.assertIn("decoding is additive", self.html)
        self.assertIn("Idle presentation is independent of Weather activation", self.html)

        loader = self.html.split("function applyConfigToForm(config) {", 1)[1].split(
            "function handleLine(line)", 1
        )[0]
        self.assertIn("validateWeatherConfigFields(config);", loader)
        self.assertIn("config.WEATHER_ENABLED === true", loader)
        self.assertIn("config.WEATHER_RIC ?? 1080", loader)
        self.assertIn("config.WEATHER_IDLE_VIEW_ENABLED ?? true", loader)
        received = self.html.split("} else if (line.startsWith('CONFIG:')) {", 1)[1].split(
            "} else if (handleMessageProtocolLine(line))", 1
        )[0]
        self.assertIn("setWeatherFirmwareWarning(", received)
        for key in ("WEATHER_ENABLED", "WEATHER_RIC", "WEATHER_IDLE_VIEW_ENABLED"):
            self.assertIn(f"config.{key} === undefined", received)
        self.assertIn("Older firmware ignores WEATHER_ENABLED", self.html)

    def test_weather_upload_validation_and_payload(self):
        validator = self.html.split("function weatherUploadSettings() {", 1)[1].split(
            "function applyHandoffConfigToForm", 1
        )[0]
        for source in (
            "const ricRaw = String($('weatherRic').value).trim()",
            "const ric = Number(ricRaw)",
            "/^\\d+$/.test(ricRaw)",
            "!Number.isInteger(ric)",
            "ric < 0",
            "ric > POCSAG_MAX_RIC",
            "enabled: $('weatherEnabled').checked === true",
            "idleViewEnabled: $('weatherIdleViewEnabled').checked === true",
        ):
            self.assertIn(source, validator)
        self.assertNotIn("parseInt($('weatherRic')", self.html)
        self.assertNotIn("parseInt($('weatherRic').value) ||", self.html)
        self.assertLess(
            self.html.index("const weatherUpload = weatherUploadSettings();"),
            self.html.index("await send('CONFIG_BEGIN '"),
        )
        header = self.html.split("await send('CONFIG_BEGIN ' + JSON.stringify({", 1)[1].split(
            "}), 'OK:BEGIN');", 1
        )[0]
        for source in (
            "WEATHER_ENABLED: weatherUpload.enabled",
            "WEATHER_RIC: weatherUpload.ric",
            "WEATHER_IDLE_VIEW_ENABLED: weatherUpload.idleViewEnabled",
        ):
            self.assertIn(source, header)

    def test_weather_backup_validation_is_shared_and_legacy_compatible(self):
        validator = self.html.split("function validateWeatherConfigFields(config", 1)[1].split(
            "function validateConfigUploadFields", 1
        )[0]
        self.assertIn("config[key] !== undefined && typeof config[key] !== 'boolean'", validator)
        self.assertIn("config.WEATHER_RIC !== undefined", validator)
        self.assertIn("!Number.isInteger(config.WEATHER_RIC)", validator)
        self.assertIn("config.WEATHER_RIC < 0", validator)
        self.assertIn("config.WEATHER_RIC > POCSAG_MAX_RIC", validator)
        full = self.html.split("function validateFullBackup(backup) {", 1)[1].split(
            "function downloadFullBackup", 1
        )[0]
        config_only = self.html.split("async function restoreConfigFromFile() {", 1)[1].split(
            "async function restoreFullBackup", 1
        )[0]
        self.assertIn("validateWeatherConfigFields(config, 'Invalid full backup');", full)
        self.assertIn("validateWeatherConfigFields(config, 'Invalid pager backup');", config_only)
        self.assertIn("backup.version !== 1", full)
        self.assertIn("version: 1,", self.html)
        self.assertNotIn("<th>Weather</th>", self.html)
        self.assertNotIn("addr_${i}_weather", self.html)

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
