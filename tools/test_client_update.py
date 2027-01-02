#!/usr/bin/env python3
"""Verify browser-only WebUI updates with mocked GitHub and a real Chromium."""

import json
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "tools" / "webserial_config.html").read_text()
ORIGINAL_TITLE = "Waffle POCSAG - Configuration Tool"
BROWSER_TITLE = "Browser Copy Test"
UPDATED_HTML = HTML.replace(
    f"<title>{ORIGINAL_TITLE}</title>", f"<title>{BROWSER_TITLE}</title>", 1
)
assert UPDATED_HTML != HTML


def verify_handoff_controls(page):
    result = page.evaluate(
        """() => {
            const loadCases = [
                [{}, 'rf_only', 600, true],
                [{WIFI_ENABLED: false}, 'rf_only', 600, true],
                [{WIFI_ENABLED: true}, 'wifi_rf', 600, true],
                [{WIFI_RF_MODE: 'auto', WIFI_RF_HANDOFF_TIMEOUT_SEC: 30, WIFI_ENABLED: false}, 'auto', 30, false],
                [{WIFI_RF_MODE: 'wifi_only', WIFI_RF_HANDOFF_TIMEOUT_SEC: 86400, WIFI_ENABLED: false}, 'wifi_only', 86400, true],
                [{WIFI_RF_MODE: 'auto', WIFI_RF_HANDOFF_TIMEOUT_SEC: 0}, 'auto', 0, false]
            ];
            const loaded = loadCases.map(([config]) => {
                applyHandoffConfigToForm(config);
                return {
                    mode: $('wifiRfMode').value,
                    timeout: Number($('wifiRfHandoffTimeoutSec').value),
                    disabled: $('wifiRfHandoffTimeoutSec').disabled
                };
            });
            const uploads = {};
            for (const mode of WIFI_RF_MODES) {
                $('wifiRfMode').value = mode;
                $('wifiRfHandoffTimeoutSec').value = '600';
                uploads[mode] = handoffUploadSettings();
            }
            const boundaries = [30, 86400].map(value => {
                $('wifiRfMode').value = 'auto';
                $('wifiRfHandoffTimeoutSec').value = String(value);
                return handoffUploadSettings().handoffTimeoutSec;
            });
            const invalidRejected = ['', ' ', '29', '86401', '30.5', 'Infinity'].map(value => {
                $('wifiRfHandoffTimeoutSec').value = value;
                try {
                    handoffUploadSettings();
                    return false;
                } catch (error) {
                    return true;
                }
            });
            $('wifiRfMode').value = 'not-a-mode';
            let invalidModeRejected = false;
            try {
                handoffUploadSettings();
            } catch (error) {
                invalidModeRejected = true;
            }
            setHandoffFirmwareWarning(true);
            const warningShown = $('wifiRfFirmwareWarning').style.display === 'block' &&
                $('wifiRfFirmwareWarning').textContent.includes('older firmware');
            setHandoffFirmwareWarning(false);
            const warningHidden = $('wifiRfFirmwareWarning').style.display === 'none';
            return {loaded, uploads, boundaries, invalidRejected, invalidModeRejected, warningShown, warningHidden};
        }"""
    )
    assert result["loaded"] == [
        {"mode": "rf_only", "timeout": 600, "disabled": True},
        {"mode": "rf_only", "timeout": 600, "disabled": True},
        {"mode": "wifi_rf", "timeout": 600, "disabled": True},
        {"mode": "auto", "timeout": 30, "disabled": False},
        {"mode": "wifi_only", "timeout": 86400, "disabled": True},
        {"mode": "auto", "timeout": 0, "disabled": False},
    ], result["loaded"]
    assert result["uploads"] == {
        "auto": {"mode": "auto", "handoffTimeoutSec": 600, "enabled": True},
        "wifi_rf": {"mode": "wifi_rf", "handoffTimeoutSec": 600, "enabled": True},
        "wifi_only": {"mode": "wifi_only", "handoffTimeoutSec": 600, "enabled": True},
        "rf_only": {"mode": "rf_only", "handoffTimeoutSec": 600, "enabled": False},
    }, result["uploads"]
    assert result["boundaries"] == [30, 86400]
    assert all(result["invalidRejected"]), result["invalidRejected"]
    assert result["invalidModeRejected"]
    assert result["warningShown"] and result["warningHidden"]


def verify_scroll_speed_control(page):
    result = page.evaluate(
        """() => {
            const values = [];
            for (const config of [
                {CALLSIGN: ''},
                {CALLSIGN: '', SCROLL_SPEED: 0},
                {CALLSIGN: '', SCROLL_SPEED: 3},
                {CALLSIGN: '', SCROLL_SPEED: 99}
            ]) {
                applyConfigToForm(config);
                values.push($('scrollSpeed').value);
            }
            return {
                values,
                options: Array.from($('scrollSpeed').options).map(option => option.value)
            };
        }"""
    )
    assert result["values"] == ["2", "0", "3", "2"], result["values"]
    assert result["options"] == ["0", "1", "2", "3"], result["options"]


def verify_weather_controls(page):
    result = page.evaluate(
        """() => {
            const loadCases = [
                {},
                {WEATHER_ENABLED: false, WEATHER_RIC: 0, WEATHER_IDLE_VIEW_ENABLED: false},
                {WEATHER_ENABLED: true, WEATHER_RIC: 2097151, WEATHER_IDLE_VIEW_ENABLED: true},
                {WEATHER_ENABLED: true},
                {WEATHER_IDLE_VIEW_ENABLED: false}
            ];
            const loaded = loadCases.map(config => {
                applyConfigToForm(config);
                return {
                    enabled: $('weatherEnabled').checked,
                    ric: Number($('weatherRic').value),
                    idle: $('weatherIdleViewEnabled').checked
                };
            });
            const invalidConfigs = [
                {WEATHER_ENABLED: 0},
                {WEATHER_ENABLED: 1},
                {WEATHER_ENABLED: 'true'},
                {WEATHER_ENABLED: null},
                {WEATHER_IDLE_VIEW_ENABLED: 0},
                {WEATHER_IDLE_VIEW_ENABLED: 'false'},
                {WEATHER_RIC: -1},
                {WEATHER_RIC: 2097152},
                {WEATHER_RIC: 1.5},
                {WEATHER_RIC: '1080'},
                {WEATHER_RIC: null}
            ];
            const invalidRejected = invalidConfigs.map(config => {
                try {
                    applyConfigToForm(config);
                    return false;
                } catch (error) {
                    return true;
                }
            });
            handleLine('CONFIG:' + JSON.stringify({CALLSIGN: 'N0CALL'}));
            const legacyWarningShown = $('weatherFirmwareWarning').style.display === 'block' &&
                $('weatherFirmwareWarning').textContent.includes('Older firmware ignores');
            const legacyDefaults = {
                enabled: $('weatherEnabled').checked,
                ric: Number($('weatherRic').value),
                idle: $('weatherIdleViewEnabled').checked
            };
            handleLine('CONFIG:' + JSON.stringify({
                CALLSIGN: 'N0CALL',
                WEATHER_ENABLED: false,
                WEATHER_RIC: 0,
                WEATHER_IDLE_VIEW_ENABLED: false
            }));
            const currentWarningHidden = $('weatherFirmwareWarning').style.display === 'none';
            const explicitFalseLoaded = !$('weatherEnabled').checked &&
                Number($('weatherRic').value) === 0 && !$('weatherIdleViewEnabled').checked;
            applyConfigToForm({});
            return {
                loaded,
                invalidRejected,
                legacyWarningShown,
                legacyDefaults,
                currentWarningHidden,
                explicitFalseLoaded
            };
        }"""
    )
    assert result["loaded"] == [
        {"enabled": False, "ric": 1080, "idle": True},
        {"enabled": False, "ric": 0, "idle": False},
        {"enabled": True, "ric": 2097151, "idle": True},
        {"enabled": True, "ric": 1080, "idle": True},
        {"enabled": False, "ric": 1080, "idle": False},
    ], result["loaded"]
    assert all(result["invalidRejected"]), result["invalidRejected"]
    assert result["legacyWarningShown"], result
    assert result["legacyDefaults"] == {"enabled": False, "ric": 1080, "idle": True}
    assert result["currentWarningHidden"] and result["explicitFalseLoaded"], result


def verify_weather_upload(page):
    result = page.evaluate(
        """async () => {
            const originalSend = sendConfigUploadCommand;
            const commands = [];
            const uploads = [];
            sendConfigUploadCommand = async command => { commands.push(command); };
            const cases = [
                {WEATHER_ENABLED: false, WEATHER_RIC: 0, WEATHER_IDLE_VIEW_ENABLED: false},
                {WEATHER_ENABLED: false, WEATHER_RIC: 2097151, WEATHER_IDLE_VIEW_ENABLED: true},
                {WEATHER_ENABLED: true, WEATHER_RIC: 0, WEATHER_IDLE_VIEW_ENABLED: false},
                {WEATHER_ENABLED: true, WEATHER_RIC: 2097151, WEATHER_IDLE_VIEW_ENABLED: true},
                {}
            ];
            let invalidUpload;
            const invalidRejected = [];
            const runUpload = async () => {
                const status = $('configProgressText');
                status.textContent = '';
                $('btnSetConfig').disabled = false;
                $('btnSetConfig').click();
                const deadline = Date.now() + 15000;
                while ((configUploadActive || status.textContent === '') && Date.now() < deadline) {
                    await new Promise(resolve => setTimeout(resolve, 5));
                }
                if (configUploadActive || status.textContent === '') {
                    throw new Error('Timed out waiting for mocked config upload');
                }
                return !status.textContent.startsWith('Error:');
            };
            try {
                for (const weather of cases) {
                    applyConfigToForm({CALLSIGN: 'N0CALL', ...weather});
                    commands.length = 0;
                    const ok = await runUpload();
                    const begin = commands.find(command => command.startsWith('CONFIG_BEGIN '));
                    const header = begin ? JSON.parse(begin.substring('CONFIG_BEGIN '.length)) : {};
                    uploads.push({
                        ok,
                        enabled: header.WEATHER_ENABLED,
                        ric: header.WEATHER_RIC,
                        idle: header.WEATHER_IDLE_VIEW_ENABLED
                    });
                }
                for (const value of ['', ' ', '-1', '2097152', '1.5', '1e3', '12x', 'Infinity']) {
                    $('weatherRic').value = value;
                    try {
                        weatherUploadSettings();
                        invalidRejected.push(false);
                    } catch (error) {
                        invalidRejected.push(true);
                    }
                }
                applyConfigToForm({CALLSIGN: 'N0CALL'});
                $('weatherRic').value = '1e3';
                commands.length = 0;
                const ok = await runUpload();
                invalidUpload = {
                    ok,
                    beginCount: commands.filter(command => command.startsWith('CONFIG_BEGIN ')).length,
                    error: $('configProgressText').textContent
                };
            } finally {
                sendConfigUploadCommand = originalSend;
                applyConfigToForm({});
            }
            return {uploads, invalidRejected, invalidUpload};
        }"""
    )
    assert result["uploads"] == [
        {"ok": True, "enabled": False, "ric": 0, "idle": False},
        {"ok": True, "enabled": False, "ric": 2097151, "idle": True},
        {"ok": True, "enabled": True, "ric": 0, "idle": False},
        {"ok": True, "enabled": True, "ric": 2097151, "idle": True},
        {"ok": True, "enabled": False, "ric": 1080, "idle": True},
    ], result["uploads"]
    assert all(result["invalidRejected"]), result["invalidRejected"]
    assert not result["invalidUpload"]["ok"], result["invalidUpload"]
    assert result["invalidUpload"]["beginCount"] == 0, result["invalidUpload"]
    assert "Weather RIC" in result["invalidUpload"]["error"], result["invalidUpload"]


def verify_weather_restore(page):
    result = page.evaluate(
        """async () => {
            const input = $('configRestoreFile');
            const originalPort = port;
            const originalConfirm = window.confirm;
            const originalFiles = Object.getOwnPropertyDescriptor(input, 'files');
            const invalidConfigs = [
                {WEATHER_ENABLED: 0},
                {WEATHER_IDLE_VIEW_ENABLED: 'false'},
                {WEATHER_RIC: -1},
                {WEATHER_RIC: 2097152},
                {WEATHER_RIC: 1.5},
                {WEATHER_RIC: '1080'}
            ];
            const configOnlyRejected = [];
            const fullRejected = [];
            let confirmations = 0;
            let legacyConfigOnlyConfirmed = false;
            let legacyFullConfirmed = false;
            let freshVersionRetained = false;
            const setFile = config => {
                Object.defineProperty(input, 'files', {
                    configurable: true,
                    value: [{name: 'weather.json', text: async () => JSON.stringify(config)}]
                });
            };
            const fullBackup = config => ({
                format: 'waffle-full-backup',
                version: 1,
                pager_name: 'Waffle',
                callsign: 'N0CALL',
                created_at: '2026-01-01T00:00:00Z',
                config: {CALLSIGN: 'N0CALL', ...config},
                messages: []
            });
            port = {};
            flashInProgress = false;
            configUploadActive = false;
            configUploadPending = null;
            configExportResolve = null;
            fullBackupInProgress = false;
            window.confirm = () => { confirmations += 1; return false; };
            const runRestore = async () => {
                const before = confirmations;
                const status = $('configBackupStatus');
                status.textContent = '';
                $('btnRestoreConfig').disabled = false;
                $('btnRestoreConfig').click();
                const deadline = Date.now() + 5000;
                while (confirmations === before && status.textContent === '' && Date.now() < deadline) {
                    await new Promise(resolve => setTimeout(resolve, 5));
                }
                if (confirmations === before && status.textContent === '') {
                    throw new Error('Timed out waiting for mocked backup restore');
                }
            };
            try {
                for (const weather of invalidConfigs) {
                    let before = confirmations;
                    setFile({CALLSIGN: 'N0CALL', ...weather});
                    await runRestore();
                    configOnlyRejected.push(
                        confirmations === before &&
                        $('configBackupStatus').textContent.includes('Invalid pager backup')
                    );
                    before = confirmations;
                    setFile(fullBackup(weather));
                    await runRestore();
                    fullRejected.push(
                        confirmations === before &&
                        $('configBackupStatus').textContent.includes('Invalid full backup')
                    );
                }
                let before = confirmations;
                setFile({CALLSIGN: 'N0CALL'});
                await runRestore();
                legacyConfigOnlyConfirmed = confirmations === before + 1;
                before = confirmations;
                setFile(fullBackup({}));
                await runRestore();
                legacyFullConfirmed = confirmations === before + 1;
                const fresh = fullBackup({
                    WEATHER_ENABLED: false,
                    WEATHER_RIC: 0,
                    WEATHER_IDLE_VIEW_ENABLED: false
                });
                const validated = validateFullBackup(fresh);
                freshVersionRetained = fresh.version === 1 && validated.config.WEATHER_RIC === 0 &&
                    validated.config.WEATHER_ENABLED === false &&
                    validated.config.WEATHER_IDLE_VIEW_ENABLED === false;
            } finally {
                port = originalPort;
                window.confirm = originalConfirm;
                if (originalFiles) Object.defineProperty(input, 'files', originalFiles);
                else delete input.files;
                applyConfigToForm({});
            }
            return {
                configOnlyRejected,
                fullRejected,
                legacyConfigOnlyConfirmed,
                legacyFullConfirmed,
                freshVersionRetained
            };
        }"""
    )
    assert all(result["configOnlyRejected"]), result["configOnlyRejected"]
    assert all(result["fullRejected"]), result["fullRejected"]
    assert result["legacyConfigOnlyConfirmed"] and result["legacyFullConfirmed"], result
    assert result["freshVersionRetained"], result


def verify_ric_ringtone_layout(page):
    result = page.evaluate(
        """() => {
            const headers = Array.from(
                document.querySelectorAll('#pocsagAddressesCard th')
            ).map(header => header.textContent.trim());
            const rows = Array.from(document.querySelectorAll('#addressTable tr')).map((row, i) => ({
                priorityTag: $(`addr_${i}_pr`).tagName,
                ringtoneTag: $(`addr_${i}_rt`).tagName,
                vibrationTag: $(`addr_${i}_vb`).tagName,
                vibrationEnabledInMethodColumn: row.cells[4].querySelector(`#addr_${i}_vi`) !== null,
                vibrationPatternAfterRingtone: row.cells[10].querySelector(`#addr_${i}_vb`) !== null,
                priorityOptions: Array.from($(`addr_${i}_pr`).options).map(option => option.value),
                ringtoneOptions: Array.from($(`addr_${i}_rt`).options).map(option => option.value),
                vibrationOptions: Array.from($(`addr_${i}_vb`).options).map(option => option.value),
                ringtonePreview: !!$(`addr_${i}_rt_preview`),
                vibrationPreview: !!$(`addr_${i}_vb_preview`)
            }));
            const config = {
                ADDRESSES: Array.from({length: MAX_RICS}, (_, i) => ({
                    a: 1000 + i, en: 1, no: 1, vi: i % 2, bu: 0, fl: 0,
                    pr: i % 6, rt: i % 16, vb: i % 5, c: `RIC ${i}`
                })),
                CUSTOM_RINGTONES: Array.from({length: CUSTOM_RINGTONE_COUNT}, (_, i) => ({
                    name: `Melody ${i + 1}`, notes: [{n: 60 + i, d: 100}]
                }))
            };
            applyConfigToForm(config);
            const selectedLabel = $('addr_6_rt').selectedOptions[0].textContent;
            $('customRingtoneSlot').value = '6';
            $('notificationRingtoneName').value = 'Morning <chime>';
            $('notificationNotes').value = 'C4:200';
            storeCustomRingtoneEditor();
            const roundTrip = getAddressesFromTable();
            const result = {
                headers,
                rows,
                selectedLabel,
                updatedLabel: $('addr_6_rt').options[6].textContent,
                customSlotLabel: $('customRingtoneSlot').options[0].textContent,
                injectedElements: $('addr_6_rt').querySelectorAll('chime').length,
                notesError: notificationNotesError,
                roundTrip: roundTrip.map(entry => ({
                    pr: entry.pr, rt: entry.rt, vi: entry.vi, vb: entry.vb
                })),
                oldControlsAbsent: [
                    'notificationRic', 'notificationRicLabel', 'notificationPriority',
                    'notificationRingtone', 'notificationVibration',
                    'btnPreviewRingtone', 'btnPreviewVibration'
                ].every(id => !$(id)),
                summary: document.querySelector('#notificationsCard summary').textContent.trim(),
                tableScroll: !!document.querySelector(
                    '#pocsagAddressesCard .table-scroll .ric-table'
                ),
                separatePreviewStatus: !!$('ricPreviewStatus') && !!$('notificationPreviewStatus') &&
                    $('ricPreviewStatus') !== $('notificationPreviewStatus')
            };
            applyConfigToForm({});
            return result;
        }"""
    )
    assert result["headers"][-4:] == ["Comment", "Priority", "Ringtone", "Vibration pattern"], result["headers"]
    assert len(result["rows"]) == 32, len(result["rows"])
    for index, row in enumerate(result["rows"]):
        assert row["priorityTag"] == "SELECT", (index, row)
        assert row["ringtoneTag"] == "SELECT", (index, row)
        assert row["vibrationTag"] == "SELECT", (index, row)
        assert row["vibrationEnabledInMethodColumn"], (index, row)
        assert row["vibrationPatternAfterRingtone"], (index, row)
        assert row["priorityOptions"] == ["0", "1", "2", "3", "4", "5"], (index, row)
        assert row["ringtoneOptions"] == [str(value) for value in range(16)], (index, row)
        assert row["vibrationOptions"] == ["0", "1", "2", "3", "4"], (index, row)
        assert row["ringtonePreview"] and row["vibrationPreview"], (index, row)
    for index, entry in enumerate(result["roundTrip"]):
        assert entry == {"pr": index % 6, "rt": index % 16, "vi": index % 2, "vb": index % 5}, (index, entry)
    assert result["selectedLabel"] == "6 — Melody 1", result["selectedLabel"]
    assert result["updatedLabel"] == "6 — Morning <chime>", result["updatedLabel"]
    assert result["customSlotLabel"] == "6 — Morning <chime>", result["customSlotLabel"]
    assert result["injectedElements"] == 0, result["injectedElements"]
    assert result["notesError"] == "", result["notesError"]
    assert result["oldControlsAbsent"], result["oldControlsAbsent"]
    assert result["summary"] == "🎵 Ringtone editor", result["summary"]
    assert result["tableScroll"] and result["separatePreviewStatus"], result


def verify_vibration_rumble_preview(page):
    results = page.evaluate(
        """async () => {
            const originalAudio = notificationAudio;
            const originalVibrate = Object.getOwnPropertyDescriptor(navigator, 'vibrate');
            let throwHaptics = false;
            Object.defineProperty(navigator, 'vibrate', {
                configurable: true,
                value: () => {
                    if (throwHaptics) throw new Error('haptics unavailable');
                }
            });
            const oscillators = [];
            const fakeContext = {
                currentTime: 1,
                destination: {},
                createOscillator() {
                    const oscillator = {
                        type: '',
                        frequency: {value: 0},
                        startTime: null,
                        stopTime: null,
                        connect() {},
                        start(start) { this.startTime = start; },
                        stop(stop) { this.stopTime = stop; }
                    };
                    oscillators.push(oscillator);
                    return oscillator;
                },
                createGain() {
                    return {
                        gain: {setValueAtTime() {}},
                        connect() {}
                    };
                }
            };
            const capture = async value => {
                oscillators.length = 0;
                $('addr_0_vb').value = String(value);
                await previewRicNotificationPattern(0, false);
                return {
                    value,
                    types: oscillators.map(oscillator => oscillator.type),
                    frequencies: oscillators.map(oscillator => oscillator.frequency.value),
                    durations: oscillators.map(oscillator => oscillator.stopTime - oscillator.startTime),
                    status: $('ricPreviewStatus').textContent
                };
            };
            const results = [];
            notificationAudio = async () => fakeContext;
            try {
                for (let value = 0; value < 5; value++) results.push(await capture(value));
                throwHaptics = true;
                results.push(await capture(0));
            } finally {
                notificationAudio = originalAudio;
                if (originalVibrate) Object.defineProperty(navigator, 'vibrate', originalVibrate);
                else delete navigator.vibrate;
                $('addr_0_vb').value = '0';
            }
            return results;
        }"""
    )
    expected_counts = [1, 2, 3, 1, 3]
    expected_durations = [[0.3], [0.15, 0.15], [0.1, 0.1, 0.1], [0.6], [0.1, 0.1, 0.35]]
    assert len(results) == 6, results
    for result, expected_count, durations in zip(results[:5], expected_counts, expected_durations):
        assert len(result["types"]) == expected_count, result
        assert result["types"] == ["sawtooth"] * expected_count, result
        assert result["frequencies"] == [70] * expected_count, result
        assert len(result["durations"]) == expected_count, result
        for actual, expected in zip(result["durations"], durations):
            assert abs(actual - expected) < 0.000001, (result, actual, expected)
        assert result["status"] == "Vibration rumble preview playing", result
        assert "ms" not in result["status"], result
    haptic_failure = results[5]
    assert haptic_failure["types"] == ["sawtooth"], haptic_failure
    assert haptic_failure["frequencies"] == [70], haptic_failure
    assert haptic_failure["status"] == "Vibration rumble preview playing", haptic_failure


def verify_full_backup_message_limit(page):
    result = page.evaluate(
        """() => {
            const message = {read: false, address: 123, rssi: -60, timestamp: 1, text: 'x'};
            const backup = {
                format: 'waffle-full-backup',
                version: 1,
                pager_name: 'Waffle',
                callsign: 'N0CALL',
                created_at: '2026-01-01T00:00:00Z',
                config: {CALLSIGN: 'N0CALL'},
                messages: Array.from({length: 256}, () => ({...message}))
            };
            let accepted = 0;
            let acceptanceError = '';
            try {
                accepted = validateFullBackup(backup).messages.length;
            } catch (error) {
                acceptanceError = error.message;
            }
            backup.messages.push({...message});
            let rejected = false;
            let rejectionError = '';
            try {
                validateFullBackup(backup);
            } catch (error) {
                rejected = true;
                rejectionError = error.message;
            }
            return {
                constant: STORED_MESSAGE_LIMIT,
                accepted,
                acceptanceError,
                rejected,
                rejectionError
            };
        }"""
    )
    assert result["constant"] == 256, result
    assert result["accepted"] == 256, result
    assert result["acceptanceError"] == "", result
    assert result["rejected"], result
    assert "at most 256 entries" in result["rejectionError"], result


def install_message_harness(page):
    page.evaluate(
        """() => {
            const waitFor = async (predicate, label, timeoutMs = 10000) => {
                const deadline = Date.now() + timeoutMs;
                while (Date.now() < deadline) {
                    if (predicate()) return;
                    await new Promise(resolve => setTimeout(resolve, 5));
                }
                throw new Error(`Timed out waiting for ${label}; status=${$('messageActionStatus').textContent}; commands=${state.commands().join('|')}`);
            };
            const makeRow = (index, read = false) =>
                `3,${read ? 1 : 0},${1000 + index},-50,${1700000000 + index},message ${index}`;
            const state = window.__msg = {
                writes: [],
                getCount: 0,
                generationCounter: 1,
                generation: '1',
                legacy: false,
                rows: [],
                confirmResult: true,
                confirmations: [],
                promptCalls: 0,
                onGet: null,
                onMutation: null,
                nextStream: null,
                failPrefix: null,
                holdAck: null,
                heldAck: null,
                heldCommand: null,
                afterAck: null,
                writeGate: null,
                releaseWrite: null
            };
            state.waitFor = waitFor;
            state.makeRow = makeRow;
            state.advanceGeneration = () => {
                state.generationCounter = (state.generationCounter + 1) % 4294967296;
                state.generation = String(state.generationCounter);
            };
            state.commands = () => state.writes.map(write => write.command);
            state.waitOperation = () => waitFor(() =>
                !messageMutationActive && !messageMutationPending && !activeMessageRequest &&
                /completed|failed|cancelled/.test($('messageActionStatus').textContent),
                'message operation'
            );
            state.emitDefaultStream = () => {
                const plan = state.nextStream || {};
                state.nextStream = null;
                const legacy = plan.legacy === undefined ? state.legacy : plan.legacy;
                const generation = plan.generation === undefined ? state.generation : plan.generation;
                handleLine(plan.begin || (legacy ? 'MSGS_BEGIN' : `MSGS_BEGIN ${generation}`));
                for (const row of plan.rows || state.rows) handleLine(row);
                if (plan.err) handleLine(plan.err);
                handleLine(plan.end || (legacy ? 'MSGS_END' : `MSGS_END ${generation}`));
            };
            state.applyMutation = command => {
                const parts = command.split(' ');
                const kind = parts[0];
                const generation = kind === 'MSG_READ'
                    ? (parts.length >= 4 ? parts[3] : null)
                    : kind === 'MSG_DELETE'
                        ? (parts.length >= 3 ? parts[2] : null)
                        : (parts.length >= 2 ? parts[1] : null);
                if (generation && generation !== state.generation) return 'ERR:Stale message index';
                if (state.failPrefix && command.startsWith(state.failPrefix)) return 'ERR:Injected mutation failure';
                if (kind === 'MSG_READ') {
                    const index = Number(parts[1]);
                    if (!state.rows[index]) return 'ERR:Invalid index';
                    const row = state.rows[index].split(',');
                    row[1] = parts[2];
                    state.rows[index] = row.join(',');
                } else if (kind === 'MSG_DELETE') {
                    const index = Number(parts[1]);
                    if (!state.rows[index]) return 'ERR:Invalid index';
                    state.rows.splice(index, 1);
                } else if (kind === 'MSG_CLEAR') {
                    state.rows = [];
                }
                state.advanceGeneration();
                return kind === 'MSG_READ' ? 'OK:Message updated'
                    : kind === 'MSG_DELETE' ? 'OK:Message deleted' : 'OK:Messages cleared';
            };
            state.emitAck = (acknowledgement, command) => {
                handleLine(acknowledgement);
                // Promise continuations run after this callback. An afterAck hook thus
                // models an external pager mutation after the ACK but before MSG_GET.
                const hook = state.afterAck;
                state.afterAck = null;
                if (hook) hook(command);
            };
            state.releaseAck = () => {
                const acknowledgement = state.heldAck;
                const command = state.heldCommand;
                state.heldAck = null;
                state.heldCommand = null;
                if (acknowledgement) state.emitAck(acknowledgement, command);
            };
            const fakePort = {
                writable: {
                    getWriter: () => ({
                        write: async payload => {
                            const command = new TextDecoder().decode(payload).trim();
                            state.writes.push({
                                command,
                                generation: state.generation,
                                stale: messageIndicesStale
                            });
                            if (state.writeGate === command) {
                                await new Promise(resolve => { state.releaseWrite = resolve; });
                                state.writeGate = null;
                                state.releaseWrite = null;
                            }
                            if (command === 'MSG_GET') {
                                state.getCount += 1;
                                const requestNumber = state.getCount;
                                setTimeout(() => {
                                    if (state.onGet) state.onGet(requestNumber);
                                    else state.emitDefaultStream();
                                }, 0);
                                return;
                            }
                            if (/^MSG_(READ|DELETE|CLEAR)( |$)/.test(command)) {
                                if (state.onMutation) {
                                    state.onMutation(command);
                                    return;
                                }
                                const acknowledgement = state.applyMutation(command);
                                if (state.holdAck && command.startsWith(state.holdAck)) {
                                    state.heldAck = acknowledgement;
                                    state.heldCommand = command;
                                    return;
                                }
                                setTimeout(() => state.emitAck(acknowledgement, command), 0);
                            }
                        },
                        releaseLock: () => {},
                        abort: async () => {}
                    })
                }
            };
            state.submitCustom = async command => {
                const before = state.writes.length;
                $('customCommand').value = command;
                $('customCommandForm').dispatchEvent(new Event('submit', {bubbles: true, cancelable: true}));
                await waitFor(() =>
                    !messageMutationActive && !activeMessageRequest && state.writes.length > before &&
                    ($('customCommand').value === '' || $('messageActionStatus').textContent.includes('failed')),
                    `custom ${command}`
                );
                return {
                    commands: state.commands(),
                    status: $('messageActionStatus').textContent,
                    input: $('customCommand').value
                };
            };
            state.reset = async (rowCount = 3) => {
                if (activeMessageRequest || messageStreamDrain) {
                    resetMessageProtocolState(new Error('Test reset'));
                }
                if (messageMutationPending) settleMessageMutation(new Error('Test reset'));
                messageMutationActive = false;
                messageMutationPending = null;
                messageMutationCancelEpoch = null;
                activeMessageRequest = null;
                messageExportActive = false;
                if (messageStreamDrain && messageStreamDrain.timer) clearTimeout(messageStreamDrain.timer);
                messageStreamDrain = null;
                messageDrainWaiters = [];
                messageTransportFenced = false;
                writeQueue = Promise.resolve();
                port = fakePort;
                connecting = false;
                disconnecting = false;
                rebooting = false;
                flashInProgress = false;
                configUploadActive = false;
                configUploadPending = null;
                configExportResolve = null;
                fullBackupInProgress = false;
                messageRestorePending = null;
                pongResolve = null;
                currentRelease = null;
                currentManifest = null;
                updateMode = false;
                messageViewEpoch = 0;
                lastValidatedMessageGeneration = null;
                lastValidatedMessageRows = [];
                messageIndicesStale = true;
                messageActionLimitation = 'Test reset';
                state.writes = [];
                state.getCount = 0;
                state.generationCounter = 1;
                state.generation = '1';
                state.legacy = false;
                state.rows = Array.from({length: rowCount}, (_, index) => makeRow(index, index === 1));
                state.confirmResult = true;
                state.confirmations = [];
                state.promptCalls = 0;
                state.onGet = null;
                state.onMutation = null;
                state.nextStream = null;
                state.failPrefix = null;
                state.holdAck = null;
                state.heldAck = null;
                state.heldCommand = null;
                state.afterAck = null;
                state.writeGate = null;
                state.releaseWrite = null;
                window.confirm = message => {
                    state.confirmations.push(message);
                    return state.confirmResult;
                };
                window.prompt = () => {
                    state.promptCalls += 1;
                    return null;
                };
                const refreshed = await refreshStoredMessagesFromDevice();
                if (!refreshed) throw new Error('Could not initialize message test view');
                state.writes = [];
                state.getCount = 0;
            };
        }"""
    )


def verify_stored_message_actions(page):
    page.evaluate("window.__msg.reset()")
    result = page.evaluate(
        """async () => {
            const state = window.__msg;
            const check = (condition, message) => { if (!condition) throw new Error(message); };
            const rowButton = (selector, index) => document.querySelector(`${selector}[data-message-index="${index}"]`);
            const selectAll = () => $('btnSelectAllMessages').click();
            const selected = () => Array.from(document.querySelectorAll('#messageFeed .msg-select:checked'))
                .map(box => Number(box.dataset.messageIndex)).sort((a, b) => a - b);

            check(!messageIndicesStale && lastValidatedMessageGeneration === '1', 'generation-aware initial refresh');
            check(document.querySelectorAll('#messageFeed .msg-select').length === 3, 'stored checkboxes');
            check(rowButton('.msg-read-toggle', 0).textContent === 'Mark as read', 'unread label');
            check(rowButton('.msg-read-toggle', 1).textContent === 'Mark as unread', 'read label');
            addMessageToFeed(999, 'unsaved', -40, '', false, 1700000099);
            const unsaved = Array.from(document.querySelectorAll('#messageFeed .msg-entry'))
                .find(entry => entry.textContent.includes('unsaved'));
            check(unsaved && unsaved.dataset.storedIndex === undefined && !unsaved.querySelector('button, input'), 'live-only event controls');

            rowButton('.msg-read-toggle', 0).click();
            await state.waitOperation();
            check(state.commands().join('|') === 'MSG_READ 0 1 1|MSG_GET', `per-row read: ${state.commands()}`);
            check(lastValidatedMessageGeneration === '2' && rowButton('.msg-read-toggle', 0).textContent === 'Mark as unread', 'read refresh/generation');
            check(state.writes[0].stale, 'mutation must invalidate before actual write');

            state.writes = [];
            rowButton('.msg-read-toggle', 0).click();
            await state.waitOperation();
            check(state.commands().join('|') === 'MSG_READ 0 0 2|MSG_GET', `per-row unread: ${state.commands()}`);

            selectAll();
            check(selected().join(',') === '0,1,2' && !$('btnBulkMarkRead').disabled, 'select all');
            $('btnClearMessageSelection').click();
            check(selected().length === 0 && $('btnBulkMarkRead').disabled, 'clear selection');

            selectAll();
            state.writes = [];
            $('btnBulkMarkRead').click();
            await state.waitOperation();
            check(state.commands().join('|') === 'MSG_READ 0 1 3|MSG_GET|MSG_READ 1 1 4|MSG_GET|MSG_READ 2 1 5|MSG_GET', `bulk read generations: ${state.commands()}`);

            selectAll();
            state.writes = [];
            $('btnBulkMarkUnread').click();
            await state.waitOperation();
            check(state.commands().join('|') === 'MSG_READ 0 0 6|MSG_GET|MSG_READ 1 0 7|MSG_GET|MSG_READ 2 0 8|MSG_GET', `bulk unread generations: ${state.commands()}`);

            state.writes = [];
            state.confirmResult = false;
            rowButton('.msg-delete', 0).click();
            await new Promise(resolve => setTimeout(resolve, 20));
            check(state.writes.length === 0 && state.confirmations.length === 1 && !messageMutationActive, 'delete confirmation cancel');
            state.confirmResult = true;
            rowButton('.msg-delete', 0).click();
            await state.waitOperation();
            check(state.commands().join('|') === 'MSG_DELETE 0 9|MSG_GET', `per-row delete: ${state.commands()}`);

            await state.reset(4);
            selectAll();
            $('btnBulkDeleteMessages').click();
            await state.waitOperation();
            check(state.commands().join('|') === 'MSG_DELETE 3 1|MSG_GET|MSG_DELETE 2 2|MSG_GET|MSG_DELETE 1 3|MSG_GET|MSG_DELETE 0 4|MSG_GET', `descending bulk delete: ${state.commands()}`);
            check(state.rows.length === 0 && state.confirmations.length === 1, 'bulk delete confirmation/refresh');

            await state.reset(4);
            for (const index of [1, 2, 3]) {
                const box = rowButton('.msg-select', index);
                box.checked = true;
                box.dispatchEvent(new Event('change', {bubbles: true}));
            }
            state.failPrefix = 'MSG_DELETE 2 ';
            $('btnBulkDeleteMessages').click();
            await state.waitOperation();
            check(state.commands().join('|') === 'MSG_DELETE 3 1|MSG_GET|MSG_DELETE 2 2|MSG_GET', `failure stop: ${state.commands()}`);
            check(!state.commands().some(command => command.startsWith('MSG_DELETE 1 ')), 'failure must stop later commands');
            check($('messageActionStatus').className === 'error' && $('messageActionStatus').textContent.includes('List refreshed'), 'failure status/refresh');

            await state.reset(2);
            $('btnClearMessages').click();
            await state.waitOperation();
            check(state.commands().join('|') === 'MSG_CLEAR 1|MSG_GET' && state.rows.length === 0, `Clear Messages: ${state.commands()}`);
            return {bulkGenerations: true, descendingDelete: true, clearGeneration: true};
        }"""
    )
    assert result["bulkGenerations"] and result["descendingDelete"] and result["clearGeneration"], result


def verify_bulk_continuation_validation(page):
    page.evaluate("window.__msg.reset()")
    result = page.evaluate(
        """async () => {
            const state = window.__msg;
            const check = (condition, message) => { if (!condition) throw new Error(message); };
            const box = index => document.querySelector(`.msg-select[data-message-index="${index}"]`);
            const select = indices => {
                for (const index of indices) {
                    box(index).checked = true;
                    box(index).dispatchEvent(new Event('change', {bubbles: true}));
                }
            };
            const mutations = () => state.commands().filter(command =>
                /^MSG_(READ|DELETE|CLEAR)( |$)/.test(command)
            );
            const status = () => $('messageActionStatus').textContent;

            // External delete after the first ACK but before its continuation MSG_GET:
            // [A,B,C] -> delete B -> [A,C] -> external delete A -> [C], generation +2.
            await state.reset(3);
            select([1, 0]);
            state.afterAck = command => {
                if (command === 'MSG_DELETE 1 1') {
                    state.rows.splice(0, 1);
                    state.advanceGeneration();
                }
            };
            $('btnBulkDeleteMessages').click();
            await state.waitOperation();
            const externalDeleteCommands = state.commands();
            const externalDeleteStatus = status();
            check(mutations().join('|') === 'MSG_DELETE 1 1',
                `external delete must stop before saved index 0: ${externalDeleteCommands}`);
            check(!externalDeleteCommands.some(command => command.startsWith('MSG_DELETE 0 ')),
                `saved index 0 must not delete C: ${externalDeleteCommands}`);
            check(state.rows.length === 1 && state.rows[0].endsWith(',message 2'),
                `C must remain after aborted bulk delete: ${state.rows}`);
            check(lastValidatedMessageGeneration === '3' && externalDeleteStatus.includes('generation 1 advanced to 3; expected 2'),
                `generation +2 must be reported: ${externalDeleteStatus}`);
            check($('messageActionStatus').className === 'error', 'external delete failure status');

            // The same descending delete with exactly +1 and unchanged remaining
            // identities must continue and complete normally.
            await state.reset(3);
            select([1, 0]);
            $('btnBulkDeleteMessages').click();
            await state.waitOperation();
            const unchangedCommands = state.commands();
            check(mutations().join('|') === 'MSG_DELETE 1 1|MSG_DELETE 0 2',
                `expected +1 unchanged identities should complete: ${unchangedCommands}`);
            check(state.rows.length === 1 && state.rows[0].endsWith(',message 2') &&
                lastValidatedMessageGeneration === '3' && $('messageActionStatus').className === 'success',
                'expected +1 final reconciliation');

            // Ascending read leaves remaining indices in place. Change the remaining
            // row without changing the expected generation to prove identity checking
            // independently rejects continuation; completed row 0 is intentionally excluded.
            await state.reset(3);
            select([0, 1]);
            state.afterAck = command => {
                if (command === 'MSG_READ 0 1 1') {
                    const parts = state.rows[1].split(',');
                    parts[5] = 'external replacement';
                    state.rows[1] = parts.join(',');
                }
            };
            $('btnBulkMarkRead').click();
            await state.waitOperation();
            const identityMismatchCommands = state.commands();
            check(mutations().join('|') === 'MSG_READ 0 1 1',
                `identity mismatch must stop ascending read: ${identityMismatchCommands}`);
            check(lastValidatedMessageGeneration === '2' && status().includes('remaining stored message 1') &&
                status().includes('changed identity'), `identity mismatch status: ${status()}`);

            // Numeric uint32 generation wrap is a valid single step.
            await state.reset(2);
            state.generationCounter = 4294967295;
            state.generation = '4294967295';
            check(await refreshStoredMessagesFromDevice(), 'uint32 max refresh');
            state.writes = [];
            select([0, 1]);
            $('btnBulkMarkRead').click();
            await state.waitOperation();
            const wrapCommands = state.commands();
            check(mutations().join('|') === 'MSG_READ 0 1 4294967295|MSG_READ 1 1 0',
                `4294967295 -> 0 must continue: ${wrapCommands}`);
            check(lastValidatedMessageGeneration === '1' && $('messageActionStatus').className === 'success',
                'uint32 wrap final generation');

            // An opaque token arriving after an acknowledged command cannot be
            // compared numerically, so no later bulk mutation may be written.
            await state.reset(2);
            select([0, 1]);
            state.afterAck = command => {
                if (command === 'MSG_READ 0 1 1') state.generation = 'opaque';
            };
            $('btnBulkMarkRead').click();
            await state.waitOperation();
            const opaqueAfterAckCommands = state.commands();
            check(mutations().join('|') === 'MSG_READ 0 1 1',
                `opaque refreshed generation must stop bulk: ${opaqueAfterAckCommands}`);
            check(status().includes('numeric uint32 generation') && status().includes('opaque'),
                `opaque refreshed generation status: ${status()}`);

            // Bulk operations also reject an opaque starting token before their first
            // write. A single command retains the existing opaque-token compatibility.
            await state.reset(2);
            state.generation = 'opaque';
            check(await refreshStoredMessagesFromDevice(), 'opaque starting generation refresh');
            state.writes = [];
            select([0, 1]);
            $('btnBulkMarkRead').click();
            await state.waitOperation();
            const opaqueInitialCommands = state.commands();
            check(opaqueInitialCommands.length === 0 && !messageMutationActive,
                `opaque initial bulk generation must not write: ${opaqueInitialCommands}`);
            check(status().includes('numeric uint32 generation'), `opaque initial status: ${status()}`);

            document.querySelector('.msg-read-toggle[data-message-index="0"]').click();
            await state.waitOperation();
            const singleOpaqueCommands = state.commands();
            check(singleOpaqueCommands.join('|') === 'MSG_READ 0 1 opaque|MSG_GET',
                `single opaque generation compatibility: ${singleOpaqueCommands}`);
            check($('messageActionStatus').className === 'success', 'single opaque command completes');

            return {
                checks: {
                    externalDelete: true,
                    unchangedPlusOne: true,
                    identityMismatch: true,
                    uint32Wrap: true,
                    opaqueAfterAck: true,
                    opaqueInitialBulk: true,
                    singleOpaqueCompatibility: true
                },
                externalDeleteCommands,
                externalDeleteStatus,
                unchangedCommands,
                identityMismatchCommands,
                wrapCommands,
                opaqueAfterAckCommands,
                opaqueInitialCommands,
                singleOpaqueCommands
            };
        }"""
    )
    assert all(result["checks"].values()), result
    return result


def verify_message_stream_protocol(page):
    page.evaluate("window.__msg.reset()")
    result = page.evaluate(
        """async () => {
            const state = window.__msg;
            const check = (condition, message) => { if (!condition) throw new Error(message); };

            state.legacy = true;
            check(await refreshStoredMessagesFromDevice(), 'legacy read should succeed');
            check(messageIndicesStale && lastValidatedMessageGeneration === null, 'legacy generation must be unavailable');
            check($('btnClearMessages').disabled && document.querySelector('#messageFeed .msg-select').disabled, 'legacy actions disabled');
            check($('messageActionStatus').textContent.includes('no generation'), 'legacy explanation');

            await state.reset(2);
            const originalFeed = $('messageFeed').textContent;
            state.nextStream = {generation: '8', rows: [state.makeRow(8), 'malformed-row']};
            check(!await refreshStoredMessagesFromDevice(), 'malformed row must reject refresh');
            check($('messageFeed').textContent === originalFeed, 'partial stream must not render');
            check(messageIndicesStale, 'malformed stream stale');
            check(document.querySelector('#messageFeed .msg-select').disabled, 'malformed stream disables actions');
            check(await refreshStoredMessagesFromDevice(), 'refresh remains usable after malformed row');
            check(!messageIndicesStale, 'valid retry re-enables actions');

            state.nextStream = {begin: 'MSGS_BEGIN 7', end: 'MSGS_END 8', rows: []};
            check(!await refreshStoredMessagesFromDevice(), 'begin/end mismatch must fail');
            check($('messageActionStatus').textContent.includes('generation mismatch'), 'mismatch error');
            check(messageIndicesStale && !messageStreamDrain, 'mismatch remains stale without a late drain');
            check(await refreshStoredMessagesFromDevice(), 'refresh after mismatch');

            await state.reset(1);
            let releaseDrain = null;
            state.onGet = requestNumber => {
                if (requestNumber === 1) {
                    handleLine('MSGS_BEGIN 20');
                    handleLine(state.makeRow(20));
                    handleLine('ERR:raw-stream-failure');
                    releaseDrain = () => handleLine('MSGS_END 20');
                } else {
                    state.emitDefaultStream();
                }
            };
            check(!await refreshStoredMessagesFromDevice(), 'raw stream ERR must fail');
            const retry = refreshStoredMessagesFromDevice();
            const concurrentRetry = refreshStoredMessagesFromDevice();
            await new Promise(resolve => setTimeout(resolve, 40));
            check(state.getCount === 1, 'retry must wait for raw-stream drain');
            check(releaseDrain, 'raw stream drain handler installed');
            releaseDrain();
            const retryResults = await Promise.all([retry, concurrentRetry]);
            check(retryResults[0] && !retryResults[1], 'concurrent retry must not cancel the winning request');
            check(state.getCount === 2 && !messageIndicesStale, 'retry writes only after drain');
            state.onGet = null;
            return {legacyReadOnly: true, malformedAtomic: true, mismatchRejected: true, rawErrorDrain: true};
        }"""
    )
    assert all(result.values()), result


def verify_message_timeouts_and_writer_fences(page):
    page.evaluate("window.__msg.reset()")
    result = page.evaluate(
        """async () => {
            const state = window.__msg;
            const check = (condition, message) => { if (!condition) throw new Error(message); };

            state.rows = Array.from({length: 256}, (_, index) => state.makeRow(index, index % 2 === 0));
            state.onGet = () => {
                (async () => {
                    handleLine(`MSGS_BEGIN ${state.generation}`);
                    for (const row of state.rows) {
                        await new Promise(resolve => setTimeout(resolve, 25));
                        handleLine(row);
                    }
                    handleLine(`MSGS_END ${state.generation}`);
                })();
            };
            const started = Date.now();
            check(await refreshStoredMessagesFromDevice(), 'delayed 256-row stream');
            const elapsed = Date.now() - started;
            check(elapsed >= 6000, `256-row stream finished too quickly: ${elapsed}`);
            check(document.querySelectorAll('#messageFeed .msg-select').length === 256 && !messageIndicesStale, '256 rows rendered/validated');
            state.onGet = null;

            await state.reset(1);
            state.onGet = requestNumber => {
                if (requestNumber > 1) state.emitDefaultStream();
                // First request deliberately produces no response and hits inactivity timeout.
            };
            check(!await refreshStoredMessagesFromDevice(), 'inactivity timeout must fail');
            const retry = refreshStoredMessagesFromDevice();
            await new Promise(resolve => setTimeout(resolve, 40));
            check(state.getCount === 1, 'timeout retry must be fenced before late BEGIN');
            handleLine('MSGS_BEGIN 99');
            handleLine(state.makeRow(99));
            handleLine('MSGS_END 99');
            check(await retry, 'timeout retry after late response drain');
            check(state.getCount === 2 && lastValidatedMessageGeneration === '1', 'late generation must not contaminate retry');
            check(!$('messageFeed').textContent.includes('message 99'), 'late row must not render');
            state.onGet = null;

            await state.reset(2);
            state.writeGate = 'VERSION';
            const heldWrite = sendCommand('VERSION');
            await state.waitFor(() => state.releaseWrite && state.commands().includes('VERSION'), 'held predecessor write');
            state.writes = [];
            const operation = mutateStoredMessages([0], 'read');
            await new Promise(resolve => setTimeout(resolve, 30));
            check(messageMutationPending && !state.commands().some(command => command.startsWith('MSG_READ')), 'mutation must still be queued');
            state.advanceGeneration();
            state.rows.shift();
            state.rows.push(state.makeRow(99));
            handleLine('EVT:MSG3,999,-40,,1700000100,live event');
            check(!state.commands().some(command => command.startsWith('MSG_READ')), 'live event before writer release');
            state.releaseWrite();
            check(await heldWrite, 'held predecessor write releases');
            check(!await operation, 'live-fenced mutation reports failure');
            check(!state.commands().some(command => command.startsWith('MSG_READ')), 'stale mutation was actually written');
            check(state.commands().includes('MSG_GET'), 'fence failure still refreshes');
            return {elapsed, timeoutRetry: true, writerFenceCommands: state.commands()};
        }"""
    )
    assert result["elapsed"] >= 6000 and result["timeoutRetry"], result
    assert not any(command.startswith("MSG_READ") for command in result["writerFenceCommands"]), result


def verify_custom_message_commands_and_flash_guards(page):
    page.evaluate("window.__msg.reset()")
    result = page.evaluate(
        """async () => {
            const state = window.__msg;
            const check = (condition, message) => { if (!condition) throw new Error(message); };

            let custom = await state.submitCustom('MSG_READ 0 1');
            check(custom.commands.join('|') === 'MSG_READ 0 1 1|MSG_GET' && custom.input === '', `custom read: ${custom.commands}`);
            check(state.writes[0].stale, 'custom read invalidates before write');
            state.writes = [];
            custom = await state.submitCustom('MSG_DELETE 1');
            check(custom.commands.join('|') === 'MSG_DELETE 1 2|MSG_GET', `custom delete: ${custom.commands}`);
            state.writes = [];
            custom = await state.submitCustom('MSG_CLEAR');
            check(custom.commands.join('|') === 'MSG_CLEAR 3|MSG_GET' && state.rows.length === 0, `custom clear: ${custom.commands}`);

            await state.reset(1);
            custom = await state.submitCustom('MSG_DELETE 0 999');
            check(custom.commands.join('|') === 'MSG_DELETE 0 999|MSG_GET', `explicit stale generation: ${custom.commands}`);
            check(custom.status.includes('Stale message index') && custom.input === 'MSG_DELETE 0 999', 'stale rejection reported/retained');
            check(state.rows.length === 1 && state.generation === '1', 'stale command did not mutate fixture');

            await state.reset(1);
            state.legacy = true;
            check(await refreshStoredMessagesFromDevice(), 'legacy view for raw compatibility');
            state.writes = [];
            $('customCommand').value = 'MSG_READ 0 1';
            $('customCommandForm').dispatchEvent(new Event('submit', {bubbles: true, cancelable: true}));
            await state.waitFor(() => $('messageActionStatus').textContent.includes('requires a validated generation'), 'legacy omitted-generation rejection');
            check(state.writes.length === 0 && messageIndicesStale, 'legacy omitted generation must not write');
            custom = await state.submitCustom('MSG_READ 0 1 1');
            check(custom.commands.join('|') === 'MSG_READ 0 1 1|MSG_GET', `explicit legacy raw generation: ${custom.commands}`);
            check(custom.status.includes('completed') && messageIndicesStale, 'explicit raw completion remains read-only');

            await state.reset(1);
            currentRelease = {tag_name: 'test'};
            currentManifest = {};
            updateFlashOperationControls();
            check(!$('btnFlashRelease').disabled && !$('btnOpenUpdate').disabled && !$('btnEraseFlash').disabled, 'flash controls baseline');
            const generation = lastValidatedMessageGeneration;
            state.holdAck = `MSG_READ 0 1 ${generation}`;
            const operation = mutateStoredMessages([0], 'read');
            await state.waitFor(() => state.heldAck && messageMutationPending, 'held mutation ACK');
            check($('btnFlashRelease').disabled && $('btnOpenUpdate').disabled && $('btnEraseFlash').disabled && $('btnFactoryFlash').disabled, 'flash controls disabled during held ACK');
            const promptCalls = state.promptCalls;
            await flashSelectedRelease();
            await flashFactoryRelease();
            await eraseEntireFlash();
            openUpdatePanel();
            check(state.promptCalls === promptCalls && !flashInProgress, 'flash entry points rejected during held ACK');
            state.releaseAck();
            check(await operation, 'held mutation completes after ACK');
            return {customRead: true, customDelete: true, customClear: true, staleRejected: true, flashGuard: true};
        }"""
    )
    assert all(result.values()), result


def main():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}/webui/"

    with tempfile.TemporaryDirectory() as temporary:
        process = subprocess.Popen(
            [
                sys.executable,
                str(ROOT / "tools" / "serve_webui.py"),
                "--host", "127.0.0.1",
                "--port", str(port),
                "--data-dir", temporary,
                "--channel", "off",
                "--base-path", "/webui",
            ],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            deadline = time.monotonic() + 10
            while True:
                try:
                    with urlopen(base + "api/webui/status", timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    if time.monotonic() > deadline:
                        raise
                    time.sleep(0.05)

            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)
                context = browser.new_context()
                page = context.new_page()
                errors = []
                container_writes = []
                github_requests = []
                invalid_download = False
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on(
                    "request",
                    lambda request: container_writes.append(request.url)
                    if request.method == "POST" or "/api/webui/settings" in request.url
                    else None,
                )

                def github_route(route):
                    github_requests.append(route.request.url)
                    body = (
                        "<html><body>not a WebUI</body></html>"
                        if invalid_download
                        else UPDATED_HTML
                    )
                    route.fulfill(
                        status=200,
                        content_type="text/html; charset=utf-8",
                        headers={"Access-Control-Allow-Origin": "*"},
                        body=body,
                    )

                page.route(
                    "https://raw.githubusercontent.com/Jankyneering/Waffle-WebUI/*/tools/webserial_config.html",
                    github_route,
                )

                def browser_frame():
                    return next(frame for frame in page.frames if frame != page.main_frame)

                page.goto(base, wait_until="load")
                assert page.title() == ORIGINAL_TITLE, page.title()
                verify_handoff_controls(page)
                verify_scroll_speed_control(page)
                verify_weather_controls(page)
                verify_weather_upload(page)
                verify_weather_restore(page)
                verify_ric_ringtone_layout(page)
                verify_vibration_rumble_preview(page)
                verify_full_backup_message_limit(page)
                install_message_harness(page)
                verify_stored_message_actions(page)
                bulk_continuation = verify_bulk_continuation_validation(page)
                print(
                    "PASS bulk continuation race/identity/wrap/opaque guards "
                    + json.dumps(bulk_continuation, sort_keys=True)
                )
                verify_message_stream_protocol(page)
                verify_message_timeouts_and_writer_fences(page)
                verify_custom_message_commands_and_flash_guards(page)
                page.eval_on_selector("#webuiAutoUpdateCard", "element => element.open = true")
                page.click("#btnWebuiUpdate")
                page.wait_for_function(
                    f"document.title === {BROWSER_TITLE!r}", timeout=15000
                )
                frame = browser_frame()
                frame.wait_for_function(
                    "document.querySelector('#addressTable').children.length > 0"
                )
                assert page.evaluate("window.__waffleWebuiBrowserCopy") is True
                assert frame.evaluate("window.__waffleWebuiBrowserCopy") is True
                assert frame.evaluate(
                    "document.querySelectorAll('#webuiUpdateStatus').length"
                ) == 1
                assert BROWSER_TITLE in page.evaluate(
                    "localStorage.getItem('waffleWebuiBrowserHtml')"
                )
                assert len(github_requests) == 1, github_requests
                assert not container_writes, container_writes
                capabilities = frame.evaluate(
                    "({secure: isSecureContext, serial: 'serial' in navigator, base: document.baseURI})"
                )
                assert capabilities["secure"] and capabilities["serial"], capabilities
                assert capabilities["base"].startswith(base), capabilities
                expect(frame.locator("#webuiUpdateStatus")).to_contain_text(
                    "Downloaded browser copy active"
                )

                frame.eval_on_selector(
                    "#webuiAutoUpdateCard", "element => element.open = true"
                )
                frame.click("#btnWebuiUpdate")
                expect(frame.locator("#webuiUpdateStatus")).to_contain_text("Wait ")
                assert len(github_requests) == 1, github_requests
                assert not container_writes, container_writes

                page.reload(wait_until="load")
                page.wait_for_function(f"document.title === {BROWSER_TITLE!r}")
                frame = browser_frame()
                assert page.evaluate("window.__waffleWebuiBrowserCopy") is True
                assert frame.evaluate("window.__waffleWebuiBrowserCopy") is True
                assert len(github_requests) == 1, github_requests

                frame.evaluate(
                    "webuiLastUpdateAttempt = 0; "
                    "localStorage.removeItem('waffleWebuiBrowserLastAttempt')"
                )
                frame.eval_on_selector(
                    "#webuiAutoUpdateCard", "element => element.open = true"
                )
                frame.click("#btnWebuiUseContainer")
                page.wait_for_function(f"document.title === {ORIGINAL_TITLE!r}")
                assert page.evaluate(
                    "localStorage.getItem('waffleWebuiBrowserHtml')"
                ) is None
                assert not container_writes, container_writes

                invalid_download = True
                page.evaluate(
                    "webuiLastUpdateAttempt = 0; "
                    "localStorage.removeItem('waffleWebuiBrowserLastAttempt')"
                )
                page.eval_on_selector(
                    "#webuiAutoUpdateCard", "element => element.open = true"
                )
                page.click("#btnWebuiUpdate")
                page.wait_for_function(
                    "document.querySelector('#webuiUpdateStatus').textContent.includes('WebUI update failed')"
                )
                assert page.title() == ORIGINAL_TITLE
                assert page.evaluate(
                    "localStorage.getItem('waffleWebuiBrowserHtml')"
                ) is None
                assert not container_writes, container_writes
                assert not errors, errors
                context.close()
                browser.close()
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

    print(
        "PASS: handoff/scrolling, Weather defaults/validation/restores/all upload combinations and RIC boundaries, RIC priority/ringtone/vibration table round-trips and column order, five sawtooth rumble previews, 256/257 backups, generation-aware row/bulk/custom/clear "
        "actions, bulk continuation race/identity/wrap guards, validated streams, malformed/legacy handling, long streams, timeout drain "
        "and retry, writer-time live fencing, flash guards, updater/cache/rate-limit/restore, "
        "Web Serial, base path, and zero container writes"
    )


if __name__ == "__main__":
    main()
