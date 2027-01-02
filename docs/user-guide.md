# WebUI user guide

The Waffle WebUI configures a pager, mirrors its display, reads messages, and
installs firmware. Use a current Chromium-based browser, such as Chrome or
Edge. WebSerial requires HTTPS or localhost. Firmware release features also
require internet access to GitHub and to unpkg for `esptool-js` 0.8.3.

See the [visual view guide](visual-guide.md) for screenshots rendered directly
from the actual HTML. It includes the connection view, every tab, and every
collapsible card. The images use fixed demonstration data and no connected
pager.

## Safety and privacy

- Backups contain WiFi, DAPNET, and ntfy credentials. Full backups also contain
  private message text. Store backup files securely.
- **Clear Feed** clears only the browser's message list. It does not erase the
  pager.
- **Clear Messages** requests erasure of all stored messages after confirmation.
  Verify the result with **Read All Messages**. The firmware can return `OK`
  even if opening the message file for truncation fails.
- **Factory recovery** and **Erase Entire Flash** erase the full 4 MB flash.
  Read the warnings before you continue.
- The server APIs are not authenticated. WebUI settings writes are disabled and
  return 405. Use localhost, an SSH tunnel, or a trusted HTTPS reverse proxy.

## Open the WebUI

Open the server's root URL, such as `http://127.0.0.1:8000/`. The server also
provides `/index.html` and `/webserial_config.html` as aliases. When a reverse
proxy uses a prefix, open the trailing-slash URL, such as
`https://waffle.example.com/webui/`. The page uses relative API and firmware-
asset URLs so the same HTML works at the root or under a prefix. See the
[container guide](../docker/webui/README.md#nginx-reverse-proxy-and-webui) for
the two supported NGINX configurations.

## Connect the pager

![Connection view rendered from the HTML](webui/connection.png)

1. Start the WebUI with the provided Python server or container.
2. Close other programs and browser tabs that use the pager's serial port.
3. Select **Connect Device** and select the pager's port.
4. Wait for `PONG`. The connection opens at 115200 baud. The WebUI waits up to
   15 seconds for the pager.
5. After `PONG`, the WebUI requests the version, configuration, messages, and
   screen contents.

Select **Disconnect** before you open another serial program. If the pager
resets, select **Connect Device** again and select the port again.

## Live tab

![Live tab rendered from the HTML](webui/tab-live.png)

### Screen mirror

The canvas shows the pager's 128 × 64 display. Screen updates arrive when the
pager reports a redraw. **Capture Screen** requests a manual capture.

The virtual buttons send the same commands as the pager buttons:

- **▲** sends `BTN_UP`.
- **▼** sends `BTN_DOWN`.
- **●** sends `BTN_OK`.

**Show Splash** sends `SPLASH`. The splash remains on the pager until a button
event, including a virtual-button command.

### Message feed

New messages appear in the feed when the pager reports them. Normal storage
keeps the **newest 256 valid messages**; when the store is full, a new message
**replaces the oldest**. **Refresh Messages** requests the stored rows with
`MSG_GET` and assigns their zero-based valid-message indices. Generation-aware
firmware returns `MSGS_BEGIN <generation>` and `MSGS_END <generation>`. The WebUI
parses the complete stream and requires matching begin/end generations before
rendering it or enabling device actions. Exact legacy `MSGS_BEGIN`/`MSGS_END`
streams remain readable, but their lack of a generation disables device actions
with an explanation.

Each stored row has a selection checkbox, a **Mark as read** or **Mark as
unread** control appropriate to its current state, and **Delete**. **Select
all** and **Clear selection** manage the checkboxes. Bulk **Mark read**, **Mark
unread**, and **Delete selected** act on the checked rows. Every delete asks for
confirmation, and bulk deletion sends indices from highest to lowest so row
shifts do not change the remaining targets. Conflicting controls are disabled
while an operation is active. Every mutation carries the latest validated
generation and is followed by a validated refresh, including between bulk
commands so a changed firmware generation is never reused. Between bulk
commands, the generation must advance exactly one uint32 step and every
remaining target must keep its full-row identity at the expected index. Any
other change aborts the operation before another write; review the refreshed
list and select the remaining messages again. An error stops later commands and
reports the result instead of showing false success. Firmware rejects a supplied
stale generation with `ERR:Stale message index` without mutating the store.

Pushed live events do not have a stored-message index and therefore have no
device controls. Every live event marks existing stored indices as stale,
because a rolling replacement can shift them, and disables selection and device
actions until a fresh `MSG_GET`. A live event also fences a queued command
before its actual serial write. If a live event arrives during a bulk operation,
an already-written command is allowed to settle, later commands are cancelled,
and the WebUI refreshes and reports the partial result. Firmware's generation
check is the final guard if a store change races with a write.

**Clear Feed** clears only this browser view. It does not send `MSG_CLEAR` and
does not delete messages from the pager.

## Settings tab

![Settings tab rendered from the HTML](webui/tab-settings.png)

Changes in this tab do not all apply in the same way. Read the action that is
next to each control.

### Device settings

Edit the pager name, callsign, frequency, frequency offset, message order,
backlight timeout, LCD sleep timeout, and automatic scrolling speed. Select
**Actions → Write to Device** to save these settings.

The effective frequency is `frequency + offset`. Use a range supported by your
radio and your local frequency rules. Reboot after a frequency change to apply
it.

Backlight time is 10–120 seconds. LCD sleep is 10–300 seconds, or `0` to keep
the display awake. Buttons and enabled non-XTIME messages wake the display.
Status redraws and the message ticker do not wake it.

**Automatic text scrolling speed** has four options. **Fast** is the default,
preserves the previous timing, and is the second-fastest option. The setting
changes automatic timers only; button-driven menu movement is unchanged.

| Automatic display area | Slow | Normal | Fast (default) | Fastest |
|------------------------|-----:|-------:|---------------:|--------:|
| Message detail and popup | 6000 ms | 4500 ms | 3000 ms | 1500 ms |
| Idle Last Message | 400 ms | 300 ms | 200 ms | 100 ms |
| Idle identity banner | 600 ms | 450 ms | 300 ms | 150 ms |
| Network name | 400 ms | 300 ms | 200 ms | 100 ms |

**Write to Device** saves the selection as `SCROLL_SPEED`. An older backup
without this field loads as Fast. Older firmware ignores the new field. On the
pager, **Settings → Scroll speed** cycles through Slow, Normal, Fast, and Fastest
and saves the selected value.

### Time settings

Select the automatic clock source:

- **Time RIC** uses only the configured time RIC address.
- **WiFi / NTP** uses NTP when WiFi is available. Optional fallback permits the
  time RIC when WiFi or NTP is unavailable.

RIC 200 and 216 are treated as UTC. RIC 208 and 224 are treated as local wall
time. The fixed UTC offset supports fractions, but the firmware rounds the
saved value to the nearest whole minute. Daylight saving time is not automatic.

**Set time from WebUI** sends the browser's Unix time immediately. If browser
offset detection is enabled, it also sends and saves the detected fixed offset.
Use **Write to Device** to apply changes to the source, time RIC, fallback, or
offset. After a daylight-saving change, set the time again or edit the offset.

### Repeater name sync

Set the RIC that carries repeater-name status. The default is `8`; valid values
are `0`–`2097151`. Older backups without this field default to `8`. Select
**Write to Device** to apply the change.

Sync messages update only the runtime name. They are not stored and do not
trigger notifications or display wakeups. Payloads are trimmed to 31 bytes of
printable ASCII, and empty payloads are ignored. Changing the RIC clears the
old name. Keep this RIC distinct from the time RIC and normal message RICs.

The pager shows the name in its idle identity ticker and **Network** screen.
RF-learned names expire with RF RSSI decay; WiFi-learned names expire on WiFi
disconnect or AP loss. The name is not saved in SPIFFS.

![Repeater name sync settings](webui/details-repeaterSettingsCard.png)

### Weather settings

**Enable Weather decoding and the pager Weather menu** independently activates
both Weather decoding and the pager's **Weather** menu. Weather is disabled by
default. For example:

```text
1235z EW9665/Ottignies: 3.9C h: 89% hPa: 1000.5 r: 0mm/h
```

UTC `HHMMz`, station/locality, and temperature in Celsius are required. Humidity
(`h:`), pressure (`hPa:`), and rainfall rate (`r:`) are optional and may appear
in any order. Missing metrics remain gaps in graphs; malformed reports do not
replace the last valid report. Up to 12 reports are held in RAM only and are
lost when the pager reboots.

The Weather RIC defaults to `1080` and accepts a complete integer from
`0`–`2097151`. It may overlap a normal **POCSAG Addresses (RICs)** slot: Weather
decoding is additive, so that slot's normal storage, notifications, and
ringtone behavior are unchanged. Weather has its own settings card and does not
add a column to the RIC table.

**Show Weather on idle screen** is independent of Weather activation and
defaults to enabled. It affects only idle presentation; it does not enable
decoding or the Weather menu.

Select **Actions → Write to Device** to validate and upload `WEATHER_ENABLED`,
`WEATHER_RIC`, and `WEATHER_IDLE_VIEW_ENABLED` in `CONFIG_BEGIN`. Legacy
backups with none of these fields load the defaults `false`, `1080`, and `true`.
Config-only and full-backup restores reject present fields with non-boolean
values or a non-integer/out-of-range RIC, while allowing all three to be absent.
Fresh backups retain the existing format version.

Older firmware ignores unknown configuration keys. If a fresh `CONFIG_GET` does
not return all three Weather fields, the card displays a compatibility warning;
read the configuration back after writing to verify Weather support. This
warning does not interrupt the normal upload flow.

### RF/WiFi mode and Auto handoff

The **WiFi / DAPNET / ntfy** card has a four-mode **RF / WiFi mode** selector:

| Selection | Behavior |
|-----------|----------|
| **Auto (RF + delayed WiFi)** | Keep RF receiving; enable runtime WiFi after the no-RF timeout, then disable it and restart the full timer when a valid RF message arrives |
| **WiFi + RF** | Enable WiFi and RF reception |
| **WiFi only (RF asleep)** | Enable WiFi and sleep the RF receiver |
| **RF only (WiFi off)** | Enable RF reception and disable WiFi |

Auto starts a full no-RF timer at boot or when the mode is applied. It enables
runtime WiFi at the exact timeout. Any valid decoded RF POCSAG message disables
runtime WiFi and resets the full timer. Carrier noise, RSSI alone, and `SIM_MSG`
do not count as RF activity. Auto runtime transitions do not write flash.
There are no priority variants because the firmware does not arbitrate or
deduplicate messages across RF and WiFi transports.

**Auto handoff timeout** defaults to 600 seconds and accepts only whole numbers
from 30 through 86400 seconds. The WebUI disables timeout editing outside Auto.
**Write to Device** validates the mode and timeout before upload, then sends
`mode`, `handoffTimeoutSec`, and derived `enabled` in `WIFI_BEGIN`. Derived
`enabled` is `true` for Auto, WiFi + RF, and WiFi only, and `false` for RF only.
A supplied mode takes precedence over legacy `enabled` on the pager.

Old backups without `WIFI_RF_MODE` load through the legacy fallback:
`WIFI_ENABLED=true` selects WiFi + RF, and `false` selects RF only. A missing
timeout loads as 600 seconds. A fresh `CONFIG_GET` that lacks `WIFI_RF_MODE`
displays a firmware-compatibility warning. Older firmware ignores the new keys;
Auto and WiFi only degrade to legacy WiFi + RF because that firmware cannot
sleep RF.

DAPNET, ntfy, and NTP operate only while runtime WiFi is enabled. Blocking scan,
connect, HTTP, or NTP operations can delay the physical disconnect. Late push
messages are ignored after runtime WiFi is disabled. On the pager, **Settings →
WiFi** cycles through Auto, WiFi+RF, WiFi only, and RF only when OK is pressed.
The row shows the configured mode; the status icon shows live runtime WiFi.
Auto handoff and RF sleep/wake hardware verification is still pending.

### WiFi, DAPNET, and ntfy

Configure up to 32 known WiFi networks, the DAPNET account, and the ntfy
server, topic, credentials, and poll interval. Select **Write to Device** to
save them. **Check ntfy Status** requests the current ntfy state.

Current DAPNET requests use Basic Auth with the hardcoded
`http://hampager.de/api/calls` endpoint. This sends credentials over plaintext
HTTP. Use DAPNET only on a trusted network. For a configurable ntfy endpoint,
use HTTPS when credentials are set.

DAPNET 401 means that the credentials were rejected. DAPNET 403 means that the
account lacks read permission for `/api/calls`.

### POCSAG addresses (RICs)

Each row configures one RIC slot:

- **Address** is a RIC in 0–2097151, or `-1` to disable the slot.
- **On** enables message storage for that RIC.
- **Notify** enables popup alerts.
- **Vib**, **Buzz**, and **Flash** select notification methods when Notify is
  on. Vib enables the vibration method; its pattern is selected separately.
- **Comment** gives the slot a readable name.
- **Priority** is 0–5, with 5 highest. A strictly higher-priority message
  replaces the current popup. Equal or lower-priority messages remain pending.
- **Ringtone** selects preset rhythms 0–4, the triple frequency sweep at 5, or
  one of the ten shared custom melodies at 6–15.
- **Vibration pattern**, immediately to the right of Ringtone, selects vibration
  patterns 0–4.

Use the ▶ buttons to preview a row's ringtone or vibration pattern. Ringtone
previews use Web Audio. Vibration previews play a low-frequency sawtooth rumble
and, when available, also use the browser vibration API.

Use **Write to Device** to save the table. Out-of-range values are preserved
with a warning, but they cannot match over-the-air messages.

### Ringtone editor

The custom melody editor maintains the ten melodies shared by all RICs. Assign
them to RIC rows in **POCSAG Addresses (RICs)**. It accepts note tokens such as
`C4:200`, `F#4:150`, and `R:100`. A melody can contain up to 64 notes or rests.
Each duration is 20–2000 ms, and the total is at most 5000 ms. MIDI import
converts a melody to the same bounded format and flattens chords in time order.

A pager buzzer requires a passive piezo buzzer on the BUZZER pin. Presets 0–4
use fixed-frequency rhythms, preset 5 plays three rising frequency sweeps, and
blank custom slots are silent. Select **Write to Device** to save both the RIC
assignments and the shared custom ringtone library.

### Actions

- **Read from Device** requests the current configuration.
- **Write to Device** validates and writes the edited configuration.
- **Save Config to File** downloads a fresh configuration only.
- **Save Full Backup** downloads fresh configuration and all stored messages
  when the store contains at most 256 messages. A larger store fails validation;
  the WebUI does not truncate the backup.
- **Restore Backup from File** accepts a config-only or full backup. A full
  backup can contain at most 256 messages.
- **Read All Messages** requests every valid stored row (up to the rolling
  256-message store).
- **List SPIFFS Files** requests the pager's file list.
- **Clear Messages** requests generation-checked erasure after confirmation,
  then validates a fresh `MSG_GET` before re-enabling device actions.
- **Reboot Device** restarts the pager. Reconnect after it restarts.

A full restore writes configuration before it restores messages. If the message
restore fails, the new configuration may already be active. An incoming message
or another store mutation cancels the active staged message restore; subsequent
restore commands report that no restore is active. Reconnect, refresh, and
inspect the pager before you retry.

## Update tab

![Update tab rendered from the HTML](webui/tab-update.png)

### Browser-only WebUI update (page footer)

The **Update WebUI** card is at the very bottom of the page, outside all tabs.
It controls only the copy in this browser:

- **Release — main** downloads HTML directly from `Waffle-WebUI/main` on GitHub.
- **Nightly — dev** downloads HTML directly from `Waffle-WebUI/dev` on GitHub.
- **Update WebUI** validates the download and saves it in this browser's local
  storage. A same-origin frame renders it with Web Serial access.
- **Use container version** clears the saved browser copy and reloads the page
  from the container.

The browser copy survives reloads until you clear it or clear the site's browser
data. Update actions are limited to one per minute. They do not call the
container updater, write container files, change other users' pages, or select a
firmware release. Downloads require access to `raw.githubusercontent.com` and
available browser storage.

![Browser-only WebUI update card](webui/details-webuiAutoUpdateCard.png)

### Scheduled container HTML updates

Scheduled container updates are independent of the footer controls. The host
server defaults to **off**; the container defaults to **Release**, with checks at
startup and every 900 seconds. `WEBUI_CHANNEL` supplies the default channel, and
an existing `settings.json` takes precedence. The old HTTP settings write is
disabled and returns 405, so a browser request cannot start a container check.

On a host server, updater data persists in `tools/.webui-data` by default. Set
`WEBUI_DATA_DIR` or `--data-dir` to override that path. In the container, data
persists in `/data`. Scheduled updates download only committed HTML. Rebuild and
recreate the image after local HTML, server, or image changes.

### Firmware update

Firmware releases come from `Waffle_sw`. Select a channel:

- **Alpha** contains feature-branch builds.
- **Release** contains stable builds from `main`.
- **Nightly / RC** contains the five newest nightly or RC builds from `dev`.

Select **Refresh Releases**, select a build, and load its manifest. **Check
Device Version** requests the installed version.

Firmware update, factory recovery, and erase entry points are disabled while a
message mutation/export/restore, configuration operation, backup, connection,
or late message-stream drain is active. This prevents flashing from overlapping
an active serial transaction.

To install a normal update:

1. Select **Install Selected Release** and confirm.
2. Keep the pager connected. Do not reset or unplug it during the write.
3. Wait for the flash write to finish.
4. Reconnect and select **Check Device Version**.

A normal update writes only the application partition with `eraseAll: false`.
It preserves SPIFFS configuration and messages. An older selection rolls back
the application firmware.

The updater accepts only the documented Lolin S3 Mini SX1278 images for
ESP32-S3 with 4 MB flash. It checks the manifest, image layout, and SHA-256
before flashing. Write completion is not post-write read-back verification;
the updater does not read the flash back. Reconnect, check the version, and
test the pager hardware after the update.

### Factory recovery

Factory recovery installs the bootloader, partition table, initial otadata,
application, and default SPIFFS image. It first erases the entire 4 MB flash.
All configuration, messages, custom ringtones, and NVS data are removed.

Select a release with a complete factory image set, select **Erase & Factory
Flash**, and type `FACTORY` to confirm. Reconnect and check the version after
the reset.

### Erase entire flash

**Erase Entire Flash** wipes firmware, bootloader, NVS, otadata, and SPIFFS.
Type `ERASE` to confirm. The pager will not boot Waffle until you perform
factory recovery.

The local file selectors are emergency fallbacks. The provided server downloads
the selected manifests and images automatically.

## Debug tab

![Debug tab rendered from the HTML](webui/tab-console.png)

### Message simulator

The simulator sends `SIM_MSG` through the pager's normal message path. The
default RIC is `123`. Enter an integer RIC in 0–2097151, an RSSI, and text, then
select **Simulate**. Configure and enable that RIC first to test storage,
popups, and notifications. It injects a received message; it does not transmit
POCSAG.

### Console

Enter one serial command without a newline and select **Send**. Leading and
trailing whitespace is removed. The command limit is 4095 UTF-8 bytes.
Destructive commands are not confirmed automatically by this field. Custom
`MSG_GET` uses the same validated stream reader as **Refresh Messages**. Custom
`MSG_DELETE`, `MSG_READ`, and `MSG_CLEAR` require either a freshly validated
generation or an explicit generation argument. The WebUI appends a fresh
generation when omitted, preserves an explicit argument, invalidates stored
actions before writing, and requires a validated refresh afterward. On legacy
firmware, an omitted generation is rejected rather than bypassing read-only
mode.

Read the [firmware serial command reference](https://github.com/Jankyneering/Waffle_sw/blob/main/docs/reference.md#serial-interface)
for all 33 commands and their safety behavior. Most handlers use prefix
matching, so do not append comments to a command. `MSG_DELETE` and `MSG_READ`
use the zero-based valid-message indices returned by `MSG_GET`; streamed message
edits do not truncate rows after a fixed small buffer. Configuration staging is
not atomic.

**Hide automatic screen-capture messages** filters automatic capture traffic
in the browser. Manual captures and errors remain visible. This preference
does not change firmware logging.

The browser saves the console log across disconnects and page reloads. **Clear**
clears the browser log.

### Logging

**Received RIC logging** controls decoded RIC and message detail and applies
immediately. The firmware logger switches control the individual ESP-IDF,
Main, Radio, WiFi, LED, UI, and SPIFFS loggers. Firmware logger changes are
saved with **Write to Device**.

## Troubleshooting

| Symptom | Action |
|---------|--------|
| WebSerial is unavailable | Use a current Chrome or Edge browser. Open the page through HTTPS or localhost, not as a local file. |
| No `PONG` | Wait for boot to finish. Disconnect and reconnect. Close other serial programs. |
| The port is busy | Close PlatformIO Monitor, esptool, serial terminals, and other browser tabs. |
| The page is unreachable | Check the Python/container process and the URL. For a remote server, check the SSH tunnel or reverse proxy. |
| A browser WebUI update fails | Check access to `raw.githubusercontent.com`, browser storage, and the one-minute wait. The container copy is unchanged. |
| A firmware update fails | Read the update log. Check the selected release, manifest, image hash, cable, and power. Reconnect before retrying. |
| Settings do not change | Select **Actions → Write to Device** and check the console for an acknowledgement or error. |
