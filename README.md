# Waffle WebUI

WebSerial configuration interface for the Waffle POCSAG pager. This repository
contains the browser HTML, the standard-library Python server, the Docker/Podman
image, and WebUI-focused host tests.

## Repository layout

- [`Waffle-WebUI`](https://github.com/Jankyneering/Waffle-WebUI) — this WebUI,
  its server/container, and WebUI tests.
- [`Waffle_sw`](https://github.com/Jankyneering/Waffle_sw) — pager firmware and
  firmware releases. Firmware update manifests and assets remain here.
- [`waffle-project`](https://github.com/Jankyneering/waffle-project) — umbrella
  repository containing the hardware, firmware, and WebUI as submodules.

Clone the complete project with:

```bash
git clone --recursive https://github.com/Jankyneering/waffle-project.git
```

## Run locally

Python 3 and a Chromium-based browser with WebSerial support are sufficient;
there are no Python package dependencies:

```bash
python3 tools/serve_webui.py --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/webserial_config.html>. WebSerial requires HTTPS or
localhost, and the browser connects directly to the pager's USB serial port.
Close other programs using the pager before clicking **Connect Device**.

The host server defaults to auto-update **off**. The container defaults to
**Release**, checking at startup and every 900 seconds:

- **Release** reads `tools/webserial_config.html` from this repository's `main`.
- **Nightly** reads it from this repository's `dev`.
- **Disabled** keeps the current HTML and stops future checks.

These channels update only the WebUI. Firmware releases still come from
`Jankyneering/Waffle_sw`.

## Docker or Podman

```bash
podman build -f docker/webui/Dockerfile -t waffle-webui:dev .
podman volume create waffle-webui-data
podman run -d --name waffle-webui --restart unless-stopped \
  -p 127.0.0.1:8000:8000 \
  -v waffle-webui-data:/data \
  --read-only --cap-drop=ALL --security-opt no-new-privileges:true \
  waffle-webui:dev
```

Replace `podman` with `docker` for Docker Engine. See the
[container guide](docker/webui/README.md) for Compose, persistent settings,
SSH tunnels, HTTPS reverse proxies, volume ownership, and rootless Podman
UID/GID requirements. Only the HTML auto-updates; server or image changes
require rebuilding and recreating the container.

## Tests

The host tests use only the Python standard library:

```bash
python3 tests/host/run_tests.py
```

They cover the HTML controls, repository separation, updater persistence and
failure recovery, download deadlines/cancellation, HTTP API/security behavior,
and static container configuration. They do not replace deployment-machine
container, browser, WebSerial, or pager-hardware verification.

## License

WebUI software is published under **GNU AGPLv3**. See [LICENSE](LICENSE).
Firmware and hardware retain the licenses in their respective repositories.
