# Waffle WebUI

WebSerial configuration interface for the Waffle POCSAG pager. This repository
contains the browser HTML, Python server, Docker/Podman image, and host tests.

## Documentation

- [Development quick start](docs/development.md) — macOS, Linux, and Windows
  setup, local server, tests, and container builds.
- [WebUI user guide](docs/user-guide.md) — connection, Live, Settings, Update,
  Debug, backups, safety, and troubleshooting.
- [Container guide](docker/webui/README.md) — persistent settings, SSH tunnels,
  HTTPS proxies, volumes, and rootless Podman requirements.

## Repository layout

- [`Waffle-WebUI`](https://github.com/Jankyneering/Waffle-WebUI) — this WebUI,
  its server/container, and WebUI tests.
- [`Waffle_sw`](https://github.com/Jankyneering/Waffle_sw) — pager firmware and
  firmware releases. Firmware manifests and assets remain here.
- [`waffle-project`](https://github.com/Jankyneering/waffle-project) — umbrella
  repository with hardware, firmware, and WebUI submodules.

Clone the complete project with:

```bash
git clone --recursive https://github.com/Jankyneering/waffle-project.git
```

## Quick start

Requirements: Git, Python 3, and a current Chrome or Edge browser. The server
and tests need no third-party Python packages.

### macOS or Linux

```bash
git clone https://github.com/Jankyneering/Waffle-WebUI.git
cd Waffle-WebUI
python3 tools/serve_webui.py --host 127.0.0.1 --port 8000
```

### Windows PowerShell

```powershell
git clone https://github.com/Jankyneering/Waffle-WebUI.git
cd Waffle-WebUI
py -3 tools/serve_webui.py --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/webserial_config.html>. WebSerial requires HTTPS
or localhost. Close other programs that use the pager before selecting
**Connect Device**.

Run the host tests with `python3 tests/host/run_tests.py` on macOS or Linux, or
`py -3 tests/host/run_tests.py` in Windows PowerShell. These host and static
tests do not replace an actual container build/run, interactive browser tests,
WebSerial or USB tests, or pager-hardware tests.

## Container

```bash
docker build -f docker/webui/Dockerfile -t waffle-webui:dev .
docker volume create waffle-webui-data
docker run -d --name waffle-webui --restart unless-stopped -p 127.0.0.1:8000:8000 -v waffle-webui-data:/data --read-only --cap-drop=ALL --security-opt no-new-privileges:true waffle-webui:dev
```

Replace `docker` with `podman` for Podman. See the
[development guide](docs/development.md#build-and-run-the-container) for
platform requirements and Compose.

The host server defaults to auto-update **off**. The container defaults to
**Release**, with checks at startup and every 900 seconds. Release reads this
repository's `main`; Nightly reads `dev`; Disabled stops checks. On a host
server, settings persist in `tools/.webui-data` by default. Set
`WEBUI_DATA_DIR` or `--data-dir` to override that path. In the container,
settings persist in `/data`.

Only HTML auto-updates from the selected GitHub branch. A local image build
includes the current local files. Firmware releases remain in `Waffle_sw`.
Rebuild and recreate the image after local HTML, server, or image changes.

## License

WebUI software is published under **GNU AGPLv3**. See [LICENSE](LICENSE).
Firmware and hardware retain the licenses in their respective repositories.
