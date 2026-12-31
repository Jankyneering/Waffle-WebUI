# Waffle WebUI

WebSerial configuration interface for the Waffle POCSAG pager. This repository
contains the browser HTML, Python server, Docker/Podman image, and host tests.

## Documentation

- [Development quick start](docs/development.md) — macOS, Linux, and Windows
  setup, local server, tests, and container builds.
- [WebUI user guide](docs/user-guide.md) — connection, Live, Settings, Update,
  Debug, backups, safety, and troubleshooting.
- [Visual view guide](docs/visual-guide.md) — screenshots rendered directly
  from the HTML connection view, every tab, and every collapsible card.
- [Container guide](docker/webui/README.md) — GHCR tags, Compose, Portainer,
  TrueNAS, Docker CLI, persistent settings, SSH tunnels, and HTTPS proxies.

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

Open <http://127.0.0.1:8000/>. WebSerial requires HTTPS
or localhost. Close other programs that use the pager before selecting
**Connect Device**.

Run the host tests with `python3 tests/host/run_tests.py` on macOS or Linux, or
`py -3 tests/host/run_tests.py` in Windows PowerShell. These host and static
tests do not replace an actual container build/run, interactive browser tests,
WebSerial or USB tests, or pager-hardware tests.

## Container

Use the prebuilt multi-architecture GHCR image; no source build is needed:

```bash
curl -fsSL https://raw.githubusercontent.com/Jankyneering/Waffle-WebUI/main/docker-compose.yml -o docker-compose.yml
docker compose pull
docker compose up -d
```

Open <http://127.0.0.1:8000/>. `/index.html` and
`/webserial_config.html` serve the same page. The default publishing address is
loopback only. See the [container guide](docker/webui/README.md) for the Docker
CLI command, Portainer and TrueNAS Custom YAML instructions, remote-access
allowlists, SSH tunnels, and NGINX `/webui` proxy configurations.

The image is `ghcr.io/jankyneering/waffle-webui:latest`. `main`, `dev`,
`nightly`, version, and commit-SHA tags are also published. Anonymous pulls
require a public package; private pulls require `docker login ghcr.io` with an
account that can read the package.

The host server defaults to scheduled auto-update **off**. The container defaults
to **Release**, with checks at startup and every 900 seconds. Release reads this
repository's `main`; Nightly reads `dev`; Disabled stops checks. Configure the
default with `WEBUI_CHANNEL` (an existing `settings.json` takes precedence); the
old browser settings write is disabled and returns HTTP 405. On a host server, data persists in `tools/.webui-data` by default. Set
`WEBUI_DATA_DIR` or `--data-dir` to override that path. In the container, data
persists in `/data`.

The **Update WebUI** card at the bottom of the page is separate. It downloads
HTML directly from GitHub into this browser's local storage, never calls the
container updater, and is limited to one action per minute. **Use container
version** clears the browser copy. Scheduled container updates affect only HTML;
a local image build includes the current local files. Firmware releases remain
in `Waffle_sw`. Rebuild and recreate the image after local HTML, server, or image
changes.

## License

WebUI software is published under **GNU AGPLv3**. See [LICENSE](LICENSE).
Firmware and hardware retain the licenses in their respective repositories.
