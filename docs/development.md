# WebUI development quick start

Use this guide to run, test, and change the WebUI. Run every command from the
`Waffle-WebUI` repository root unless the instructions say otherwise.

## Requirements

- Git.
- Python 3. The server and host tests use only the Python standard library.
- A Chromium-based browser with WebSerial support, such as Chrome or Edge.
- A Waffle pager and a data-capable USB cable for device tests.
- Docker or Podman only for container development.
- Internet access for firmware release features. Release lists use GitHub,
  assets can use GitHub or the local proxy, and `esptool-js` 0.8.3 loads from
  unpkg. Local file selectors do not remove the unpkg dependency.

WebSerial requires HTTPS or localhost. The browser connects directly to the
pager. The Python server and container do not access the USB device.

## macOS

1. Install Git and Python with Homebrew:

   ```bash
   brew install git python
   ```

2. Clone the repository:

   ```bash
   git clone https://github.com/Jankyneering/Waffle-WebUI.git
   cd Waffle-WebUI
   ```

3. Start the server:

   ```bash
   python3 tools/serve_webui.py --host 127.0.0.1 --port 8000
   ```

4. Open <http://127.0.0.1:8000/> in Chrome or Edge.

For the complete project, clone `waffle-project` with `--recursive` instead.
Then run the same commands from its `Waffle-WebUI` subdirectory.

## Linux

1. Install Git and Python with your package manager. For example:

   ```bash
   # Fedora, Rocky Linux, or RHEL
   sudo dnf install git python3
   ```

   ```bash
   # Debian or Ubuntu
   sudo apt update
   sudo apt install git python3
   ```

2. Clone and start the WebUI:

   ```bash
   git clone https://github.com/Jankyneering/Waffle-WebUI.git
   cd Waffle-WebUI
   python3 tools/serve_webui.py --host 127.0.0.1 --port 8000
   ```

3. Open <http://127.0.0.1:8000/> in Chrome or Edge.

The default listen address is `127.0.0.1`. Do not expose the unauthenticated
server directly to an untrusted network. Use an SSH tunnel or a trusted HTTPS
reverse proxy for remote access. See the
[container guide](../docker/webui/README.md) for host allowlist settings.

## Windows

The repository does not run Windows CI. These steps are provided for
convenience and are not verified by repository automation.

1. Install Git for Windows and Python 3 from python.org. Enable the Python `py`
   launcher during installation.
2. Install Chrome or Edge.
3. Open PowerShell, clone the repository, and start the server:

   ```powershell
   git clone https://github.com/Jankyneering/Waffle-WebUI.git
   cd Waffle-WebUI
   py -3 tools/serve_webui.py --host 127.0.0.1 --port 8000
   ```

4. Open <http://127.0.0.1:8000/> in Chrome or Edge.

Install the USB driver required by your board if Windows does not show the
pager's serial port. The repository does not include a board-specific driver.

## Connect a pager

1. Close PlatformIO Monitor, esptool, other serial terminals, and other browser
   tabs that use the pager.
2. Select **Connect Device**.
3. Select the pager's serial port. The WebUI opens it at 115200 baud.
4. Wait for `PONG`. The WebUI waits up to 15 seconds before it loads the
   configuration and messages.

Only one program can own the serial port at a time.

## Run the host tests

| Platform | Command |
|----------|---------|
| macOS | `python3 tests/host/run_tests.py` |
| Linux | `python3 tests/host/run_tests.py` |
| Windows PowerShell | `py -3 tests/host/run_tests.py` |

The tests cover the HTML controls, including handoff mode selection, legacy
configuration fallback, timeout validation, `WIFI_BEGIN` payloads, scrolling-
speed selection, Weather controls, strict legacy-aware backup validation,
Weather defaults and `CONFIG_BEGIN` serialization, per-RIC
priority/ringtone/vibration table controls and column order, low-frequency
sawtooth vibration previews, legacy defaulting, validation, and `CONFIG_BEGIN`
payloads.
They also check the shared 256-message full-backup limit, generation-aware
stored-message row/bulk/custom/clear wiring, validated stream boundaries,
writer-time fences, late-response drains, and flash guards, plus the updater,
persistence, failure recovery, HTTP API, security checks, and static container
configuration. They do not replace container, browser, WebSerial, or
pager-hardware tests. The separate `tools/test_client_update.py` real-Chromium
test exercises all 32 RIC rows' priority/ringtone/vibration round-trips, the
Ringtone/Vibration pattern column order, all five sawtooth rumble patterns, and
safe custom-name labels. Weather coverage includes all enable/idle
combinations, RIC 0 and 2097151, malformed integers, strict config-only/full
restore validation, legacy defaults, missing-readback warnings, and actual
`CONFIG_BEGIN` payloads. The suite also checks 256/257 validation, generation
rollover between bulk commands, legacy read-only streams, malformed rows and
generation mismatches, raw stream
errors, custom commands, stale-generation rejection, descending deletes,
external-delete and identity-mismatch bulk cancellation, uint32 generation
wrap, a delayed 256-row stream, timeout/late-response retry, a writer held
across a live event, and flash entry guards during a held mutation ACK. Auto handoff,
RF sleep/wake, rolling storage, and the new on-pager scrolling behavior still
require hardware verification.

Validated `MSG_GET` requests have a 30-second total limit for 256 maximum-size
rows at 115200 baud and a 2.5-second inactivity limit. Both start after the
serial write; received rows reset only the inactivity timer. Late streams are
drained before a retry can write. The drain has a 30-second inactivity deadline,
after which the transport is fenced until disconnect/reconnect. Firmware should
therefore emit `MSGS_END <generation>` even when aborting a started stream. An
`ERR` before `MSGS_BEGIN` is treated as a complete negative response; firmware
must not follow that response with stream frames. Single-command generation
tokens are opaque non-whitespace strings to the WebUI. Bulk continuation also
requires a numeric uint32 generation so it can prove exactly one increment and
revalidate every remaining target identity; otherwise it stops before another
write.

## Run the prebuilt container

The recommended installation uses the root `docker-compose.yml` and pulls
`ghcr.io/jankyneering/waffle-webui:latest`; it does not build from source:

```bash
docker compose pull
docker compose up -d
```

Open <http://127.0.0.1:8000/>. To update the image, run
`docker compose pull` and `docker compose up -d` again. To stop it, run
`docker compose down` without `-v` so the named volume and its settings remain.

See the [container guide](../docker/webui/README.md) for the Docker CLI command,
Portainer stacks, TrueNAS Custom YAML Apps, image tags, remote-access
allowlists, and persistent-volume ownership.

## Publish the GHCR image

`.github/workflows/webui.yml` runs the host tests, browser-renders every view,
and starts and health-checks the container before it publishes. It then builds
`linux/amd64` and `linux/arm64` images with `packages: write` limited to the
publishing job.

- `main` publishes `latest`, `main`, and `sha-<full-commit>`.
- `dev` publishes `nightly`, `dev`, and `sha-<full-commit>`.
- A strict `vX.Y.Z` tag publishes that version, `latest`, and `sha-<full-commit>`.
- A manual run on another branch publishes only `sha-<full-commit>`; it does not
  replace `latest`.

Tags can be overwritten by a later run. Use the image digest
(`image@sha256:...`) for an immutable reference.

New GHCR packages are private by default, including packages first published by
Actions. After the first publish, the package maintainer must change the
package visibility to **Public** in its GitHub package settings if anonymous
pulls are intended. Verify with `docker pull
ghcr.io/jankyneering/waffle-webui:latest`. Later workflow runs retain the
existing package visibility.

## Build and run the container

Start Docker Desktop or Podman Desktop on macOS or Windows. On Windows, Docker
Desktop uses the WSL2 backend. On Linux, start Docker Engine or configure
rootless Podman. Rootless Podman needs subordinate UID/GID ranges; see the
[container guide](../docker/webui/README.md#rootless-podman-uidgid-mappings).

These commands work in bash and PowerShell. Replace `docker` with `podman` if
you use Podman:

```bash
docker build -f docker/webui/Dockerfile -t waffle-webui:dev .
docker volume create waffle-webui-data
docker run -d --name waffle-webui --restart unless-stopped -p 127.0.0.1:8000:8000 -v waffle-webui-data:/data --read-only --cap-drop=ALL --security-opt no-new-privileges:true waffle-webui:dev
```

Open <http://127.0.0.1:8000/>. The browser still connects
directly to the pager USB port. Do not pass USB through to the container.

You can also use Compose:

```bash
docker compose -f docker/webui/compose.yaml up --build -d
```

Podman Compose requires a separate Compose provider. Cleanup depends on how
you started the container. For the direct-run container:

```bash
docker stop waffle-webui
docker rm waffle-webui
```

For Compose:

```bash
docker compose -f docker/webui/compose.yaml down
```

The direct-run command uses the `waffle-webui-data` volume. The Compose file
declares `webui-data`; Compose can prefix the actual volume name with the
project name. These cleanup commands preserve named volumes and their settings
and active HTML. Do not add `-v` unless you intend to delete the volume.

## Change the WebUI

- Edit `tools/webserial_config.html` for browser behavior and layout.
- Edit `tools/serve_webui.py` for the server, updater, and release-asset proxy.
- Edit `docker/webui/` for the image and Compose configuration.
- Run the host tests after every change.
- Run `python tools/test_client_update.py` after changing the browser updater or
  configuration controls.
- Reload the browser after an HTML change. Restart the Python server after a
  server change.
- Rebuild and recreate the container after an HTML, server, or image change.

The host server defaults to scheduled auto-update **off**. The container defaults
to **Release** and checks at startup and every 900 seconds. Release reads `main`;
Nightly reads `dev`; Disabled stops checks. `WEBUI_CHANNEL` supplies the default;
an existing `settings.json` still takes precedence. The HTTP settings write is
disabled and returns 405, so browser requests cannot wake this updater. On a host
server, data persists in `tools/.webui-data` by default. Set `WEBUI_DATA_DIR` or
`--data-dir` to override that path. In the container, data persists in `/data`.

The scheduled auto-updater downloads only HTML from the selected GitHub branch.
It does not install uncommitted local changes or new server code. A local image
build does include the current local HTML, server, and image files. Push HTML to
the selected branch for scheduled auto-update. Rebuild and recreate the image
after local HTML, server, or image changes.

The footer's **Update WebUI** action is independent. It fetches HTML directly
from GitHub, validates it, and stores it only in browser local storage. A
same-origin frame renders that copy and retains Web Serial access. The action
is limited to once per minute and makes no container settings request. **Use
container version** clears the browser copy. The browser regression test mocks
GitHub and checks updates, reloads, rate limiting, restore, invalid HTML, Web
Serial, and the `/webui` base path. It also checks handoff, scrolling-speed,
and Weather configuration loading, validation, upload payloads, legacy defaults,
restores, and firmware-warning behavior. Its message-protocol coverage includes
generation rollover, custom delete/read/clear, complete-stream validation, legacy
read-only behavior, malformed rows, raw stream errors, long streams, late
responses, writer-time live fencing, stale-generation rejection, and flash
guards, in addition to the updater scenarios above.

Firmware release channels are independent. Firmware manifests and assets stay
in [`Waffle_sw`](https://github.com/Jankyneering/Waffle_sw).

## Render the visual guide

The visual guide uses the actual `tools/webserial_config.html`, not firmware
framebuffers or manually drawn mockups. It captures the connection view, every
HTML tab, and every collapsible card. Release data is a fixed fixture, no pager
is connected, and no serial or flash operation is run.

One-time setup on macOS or Linux:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r tools/requirements-visual-guide.txt
python -m playwright install chromium
```

On Windows PowerShell, activate the environment with
`.venv\Scripts\Activate.ps1` instead of `. .venv/bin/activate`, then run the
same Python commands. On Debian or Ubuntu, install the browser's system
libraries with `python -m playwright install --with-deps chromium`. On other
Linux distributions, install the equivalent Chromium and font packages with
the system package manager.

Render and validate the guide:

```bash
python tools/render_visual_guide.py
python tools/render_visual_guide.py --check
python tools/render_visual_guide.py --check-pixels
```

The renderer writes `docs/visual-guide.md`, `docs/webui/manifest.json`, and the
PNG files referenced by the guide. Commit all of them after an intentional HTML
or renderer change. `--check` renders in a temporary directory and compares the
source and renderer hashes, Playwright version, viewport, view structure, guide
text, and committed PNG integrity without replacing the screenshots. Browser
pixel output can vary by operating system, so this mode does not compare fresh
PNG pixels. `--check-pixels` also compares fresh PNG dimensions and decoded
pixels; use it in the pinned CI container or an equivalent local environment.
Exact hashes still validate the committed PNG files. The fresh comparison allows
at most 32 changed pixels per image with a maximum channel difference of 1, which
covers rounded-edge antialiasing variation. Substantive pixel changes still fail.

Visual CI uses the pinned `mcr.microsoft.com/playwright/python:v1.66.1-noble`
container. It uploads a `visual-guide-<full-commit>-<run-attempt>` artifact and
uses `python tools/render_visual_guide.py --check-pixels` to enforce that strict
antialiasing tolerance. If your local pixels differ substantively, review and use
the CI artifact rather than weakening the check.

The normal host tests need only the Python standard library. Playwright is
needed only to regenerate or browser-check the visual guide.
