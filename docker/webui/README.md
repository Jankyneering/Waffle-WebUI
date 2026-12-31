# Waffle WebUI container

A small, non-root Alpine/Python image that serves `tools/webserial_config.html`
and automatically updates that HTML from GitHub. It does not include PlatformIO,
the ESP-IDF toolchain, Node.js, or a web framework.

See the [development quick start](../../docs/development.md) for platform setup,
the [WebUI user guide](../../docs/user-guide.md) for browser workflows, and the
[visual view guide](../../docs/visual-guide.md) for rendered HTML views.

## Prerequisites

For Docker CLI or Compose, install Docker Desktop or Docker Engine with the
Compose plugin using the
[Docker installation guide](https://docs.docker.com/get-docker/) and
[Compose installation guide](https://docs.docker.com/compose/install/). Verify
both commands:

```bash
docker --version
docker compose version
```

Portainer and TrueNAS provide the container runtime for their apps; you do not
need to install Docker on your PC to paste the Compose YAML into those systems.
Podman is also supported, but its Compose provider and rootless UID/GID mapping
must be configured separately.

## Update behavior

- **Release** downloads `tools/webserial_config.html` from `main` in
  `Jankyneering/Waffle-WebUI`.
- **Nightly** downloads it from `dev` in `Jankyneering/Waffle-WebUI`.
- **Disabled** stops future checks but keeps the currently active HTML.
- The default is Release, with a check at startup and every **900 seconds**.
- `WEBUI_CHANNEL` supplies the default scheduled channel. The old browser settings
  write is disabled and returns HTTP 405; it cannot trigger an immediate check.
- Settings and the active HTML persist in `/data`. A saved setting takes precedence
  over `WEBUI_CHANNEL` when a container is recreated with the same volume.
- Downloads use ETag/Last-Modified validators when available. New HTML is UTF-8
  and size/content validated, written to a temporary file, then atomically renamed.
  A failed or truncated download leaves the current WebUI active. Downloads have a
  30-second total deadline and are cancelled when the channel changes or the
  container stops.
- Validators are reused only when the repository, channel, and saved HTML hash all
  match. If a crash interrupts the HTML/status writes, the last valid HTML remains
  available as a fallback without trusting stale metadata.
- Startup checks that `/data` is writable. An existing volume with incorrect
  ownership fails loudly instead of appearing healthy with non-persistent settings.

The **Update WebUI** card at the bottom of the page is a separate browser-only
mechanism. It downloads HTML directly from GitHub into local storage, renders it
in a same-origin frame with Web Serial access, and never calls the container
updater. Actions are limited to one per minute. **Use container version** clears
the browser copy. Other users and the container's scheduled channel are unchanged.

Only the HTML auto-updates. Changes to `serve_webui.py`, the Dockerfile, or other
image contents require building and recreating the image. Firmware releases and
release assets remain in `Jankyneering/Waffle_sw`; they are not moved to this
repository.

## Prebuilt GHCR image

The recommended image is `ghcr.io/jankyneering/waffle-webui:latest`. It is built
for `linux/amd64` and `linux/arm64`; you do not need to clone or build the
repository. The publishing workflow also produces:

- `main` and `latest` from the `main` branch;
- `dev` and `nightly` from the `dev` branch;
- `vX.Y.Z` and `latest` from a `vX.Y.Z` version tag;
- a `sha-<full-commit>` image tag for every published build.

Registry tags can be overwritten by a later run. Use the image digest
(`image@sha256:...`) when you need an immutable reference.

Anonymous pulls require a public GHCR package. If access is denied, sign in with
`docker login ghcr.io` using an account that can read the package, or ask the
package maintainer to make it public.

Pulling a new image and updating the WebUI HTML are separate operations. The
scheduled **Release/Nightly/Disabled** channel updates only the HTML in `/data`.
Pull and recreate the container when you want a new Python server or image
filesystem. A version or commit-SHA image tag identifies the image filesystem;
it does not freeze the served HTML while scheduled auto-update is enabled. Set
`WEBUI_CHANNEL=off` and remove any saved `settings.json` override when you need
fixed HTML as well as a fixed image.

## Run with Docker Compose (recommended)

Download the root Compose file, then start the prebuilt image:

```bash
curl -fsSL https://raw.githubusercontent.com/Jankyneering/Waffle-WebUI/main/docker-compose.yml -o docker-compose.yml
docker compose pull
docker compose up -d
```

If you already cloned the repository, run `docker compose up -d` from its root;
the download is unnecessary. Open
<http://127.0.0.1:8000/>.

The root `docker-compose.yml`:

- pulls `ghcr.io/jankyneering/waffle-webui:latest` and has no `build:` section;
- publishes only on `127.0.0.1:8000`, mapped to container port `8000`, by default;
- uses the persistent named volume `waffle-webui-data` at `/data`;
- runs with a read-only root filesystem, no capabilities, and no new privileges;
- defaults to HTML channel `release` and a 900-second check interval.

To update the image later, run `docker compose pull` followed by
`docker compose up -d`. To stop the app, run `docker compose down`. Do not add
`-v` unless you intend to delete the saved HTML and settings. Compose can prefix
the volume name with the project or stack name; keep that name unchanged when
you recreate the app.

For a local image build instead, use the existing development file:

```bash
docker compose -f docker/webui/compose.yaml up --build -d
```

### Portainer

1. Open **Stacks → Add stack** in Portainer.
2. Give the stack a stable name, such as `waffle-webui`.
3. Paste the contents of the root `docker-compose.yml` into the Web editor.
4. Deploy the stack. Portainer pulls the GHCR image; no build step is needed.

Portainer can supply the `${...}` values through its stack environment fields or
an environment file. See the
[Portainer stack documentation](https://docs.portainer.io/user/docker/stacks/add).
Keep the stack name unchanged so its named volume remains attached.

### TrueNAS Custom YAML Apps

1. Open the custom YAML application editor for your TrueNAS version.
2. Give the app a stable name and paste the root `docker-compose.yml` contents.
3. Deploy the app. The YAML has no `build:` section, so TrueNAS pulls the image.

TrueNAS versions differ in their app-editor field names. The
[TrueNAS custom-app guide](https://www.truenas.com/docs/scale/25.04/scaleuireference/apps/installcustomappscreens/)
describes the current editor and host-path storage controls.

A named volume works with Compose. TrueNAS can also use a host-path dataset.
For a bind mount, replace `waffle-webui-data:/data` with your dataset path, for
example:

```yaml
    volumes:
      - /mnt/POOL/waffle-webui:/data
```

Replace `POOL` and the directory with your actual dataset. Remove the unused
top-level named-volume declaration if your editor requires host-path volumes.
Create the dataset first and make it writable by the container's UID/GID
**10001**. On the TrueNAS host, the ownership command is:

```bash
sudo chown 10001:10001 /mnt/POOL/waffle-webui
```

## Run directly with Docker or Podman

No source checkout is needed for the prebuilt image:

```bash
docker pull ghcr.io/jankyneering/waffle-webui:latest
docker volume create waffle-webui-data
docker run -d --name waffle-webui --restart unless-stopped \
  -p 127.0.0.1:8000:8000 \
  -v waffle-webui-data:/data \
  --read-only --cap-drop=ALL --security-opt no-new-privileges:true \
  ghcr.io/jankyneering/waffle-webui:latest
```

Replace `docker` with `podman` for Podman. Useful operations:

```bash
docker logs -f waffle-webui
docker ps
docker stop waffle-webui
docker rm waffle-webui
```

To update the prebuilt image, pull it again, then stop and remove the old
container before running the same `docker run` command. Removing the container
does not remove the named volume or its saved channel.

For local development, build and use a local tag instead:

```bash
docker build -f docker/webui/Dockerfile -t waffle-webui:dev .
```

Replace `ghcr.io/jankyneering/waffle-webui:latest` with `waffle-webui:dev` in
the run command. Rebuild and recreate the container after source changes.

### Rootless Podman UID/GID mappings

Standard Linux images contain files owned by several UIDs/GIDs. Rootless Podman
therefore needs subordinate UID/GID ranges; a single-UID mapping cannot unpack the
base image and fails with `potentially insufficient UIDs or GIDs available`.
Check the active mapping before building:

```bash
podman unshare sh -c 'cat /proc/self/uid_map; cat /proc/self/gid_map'
```

The mapping should contain a range (normally 65536 IDs), not only a single `1`-ID
entry. Local accounts can usually be configured with:

```bash
sudo usermod --add-subuids 100000-165535 --add-subgids 100000-165535 "$USER"
podman system migrate
```

Network-managed accounts (LDAP/SSSD/FreeIPA) may require equivalent entries in
`/etc/subuid` and `/etc/subgid` or centralized subid configuration instead of
`usermod`. Use a range that does not overlap other users, then run
`podman system migrate` and check the mapping again.

### Existing volumes and bind mounts

The container runs as UID/GID **10001** (`waffle`). New named volumes inherit the
image's `/data` ownership. If an existing volume or bind mount was previously
written by root, assign it to that UID/GID before starting the container. For a
rootless Podman bind mount:

```bash
podman unshare chown 10001:10001 /path/to/waffle-webui-data
```

For an existing rootful/named volume, a one-off repair container can be used:

```bash
podman run --rm -v waffle-webui-data:/data alpine chown 10001:10001 /data
```

Replace `podman` with `docker` where appropriate. The server reports the exact
path and UID in its startup error if the directory is not writable.

## Open the WebUI with WebSerial

Chromium WebSerial requires HTTPS or localhost. The pager's USB connection is
made directly by the browser; **the container does not need USB passthrough**.

For a remote server, an SSH tunnel is sufficient:

```bash
ssh -L 8000:127.0.0.1:8000 user@server
```

Then open <http://127.0.0.1:8000/> on the local machine.
An existing HTTPS reverse proxy also works. Add its public hostname to
`WEBUI_ALLOWED_HOSTS`, while retaining `127.0.0.1` for the image healthcheck:

```yaml
WEBUI_ALLOWED_HOSTS: "127.0.0.1,localhost,::1,waffle.example.com"
```

The GET, HEAD, and POST handlers check Host and Origin headers to reduce
DNS-rebinding and cross-site request risk. The settings POST returns 405. A proxy
must preserve the public Host or set it explicitly to one of the allowed names.

The server and its read/status APIs are unauthenticated. Keep the default
localhost publishing, or put the container behind a trusted, authenticated HTTPS
proxy. Do not expose plain HTTP directly to an untrusted network.

### NGINX reverse proxy and `/webui`

The server returns the WebUI directly at `/`; `/index.html` and
`/webserial_config.html` are aliases. API and firmware-asset URLs in the HTML
are relative. Use a trailing-slash page URL such as
`https://waffle.example.com/webui/` so those URLs resolve below the prefix.

Choose **one** of the following methods. Do not combine them.

#### Option 1: preserve the prefix in the WebUI container

Create `.env` next to the root `docker-compose.yml`:

```dotenv
WAFFLE_WEBUI_PORT=8081
WEBUI_PORT=80
WEBUI_BASE_PATH=/webui
WEBUI_ALLOWED_HOSTS=127.0.0.1,localhost,::1,waffle.example.com
```

This publishes `127.0.0.1:8081` and maps it to container port `80`. Recreate the
container with `docker compose up -d`. In the HTTPS NGINX server on the Docker
host, use:

```nginx
location = /webui {
    return 308 /webui/;
}

location /webui/ {
    # No trailing slash: NGINX preserves /webui/ in the upstream request.
    proxy_pass http://127.0.0.1:8081;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

The container expects the preserved prefix because `WEBUI_BASE_PATH=/webui`.
Open `https://waffle.example.com/webui/`; `/webui` redirects to that URL.

#### Option 2: strip the prefix at NGINX

Use the same port settings, but leave the container base path empty:

```dotenv
WAFFLE_WEBUI_PORT=8081
WEBUI_PORT=80
WEBUI_BASE_PATH=
WEBUI_ALLOWED_HOSTS=127.0.0.1,localhost,::1,waffle.example.com
```

Recreate the container, then use a **trailing slash** on `proxy_pass`:

```nginx
location = /webui {
    return 308 /webui/;
}

location /webui/ {
    # The trailing slash replaces /webui/ with / in the upstream request.
    proxy_pass http://127.0.0.1:8081/;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

NGINX converts `/webui/api/webui/status` to `/api/webui/status`. The container
must use the default empty `WEBUI_BASE_PATH`. If the container also uses
`/webui`, it receives a path outside its configured base and returns 404.

These examples assume NGINX runs directly on the Docker host. If NGINX runs in
a container, `127.0.0.1` refers to the NGINX container, not the WebUI host. Use
the WebUI container or Compose service address on a shared Docker network
instead, and adjust the port and publishing configuration accordingly.

WebSerial requires HTTPS or localhost. Use a trusted, authenticated HTTPS
proxy for remote access; these NGINX fragments do not add authentication. The
browser connects directly to the pager USB device, so the container does not
need USB passthrough.

### Optional direct remote access

The Compose default is loopback only. For direct access on a trusted network,
set both the published bind address and the server's Host/Origin allowlist. For
example, create `.env` next to `docker-compose.yml`:

```dotenv
WAFFLE_WEBUI_BIND_ADDRESS=0.0.0.0
WAFFLE_WEBUI_PORT=8000
WEBUI_ALLOWED_HOSTS=127.0.0.1,localhost,::1,waffle.example.com
```

Replace `waffle.example.com` with the DNS name or IP address that users put in
the browser URL. Retain `127.0.0.1` for the container healthcheck. Run
`docker compose up -d` again after changing the file. Portainer can supply these
values through its stack-interpolation environment.

For TrueNAS Custom YAML, edit the literal values in the pasted YAML instead of
relying on app/container environment fields to resolve `${...}`. Those fields
are not a portable substitute for Compose-process interpolation. For example:

```yaml
    ports:
      - "0.0.0.0:8000:8000"
    environment:
      WEBUI_ALLOWED_HOSTS: "127.0.0.1,localhost,::1,waffle.example.com"
```

Keep the other environment values from the root Compose file.

This does not add authentication or HTTPS. Use an authenticated HTTPS reverse
proxy for WebSerial and for any untrusted network.

## Configuration

| Variable | Default | Purpose |
|----------|---------|---------|
| `WEBUI_HOST` | `0.0.0.0` in the image | Listen address inside the container |
| `WEBUI_PORT` | `8000` | Listen port inside the container; also the target port in root Compose |
| `WEBUI_BASE_PATH` | empty | Optional URL prefix such as `/webui`, without a trailing slash |
| `WEBUI_DATA_DIR` | `/data` | Persistent settings/status/HTML directory |
| `WEBUI_CHANNEL` | `release` | Initial channel: `release`, `nightly`, or `off` |
| `WEBUI_UPDATE_INTERVAL_SECONDS` | `900` | Delay between update checks |
| `WEBUI_REPOSITORY` | `Jankyneering/Waffle-WebUI` | GitHub `owner/name` used for HTML downloads |
| `WEBUI_ALLOWED_HOSTS` | `127.0.0.1,localhost,::1` | Comma-separated hostnames accepted in Host/Origin headers |

The root Compose file also accepts these interpolation variables:

| Variable | Default | Purpose |
|----------|---------|---------|
| `WAFFLE_WEBUI_IMAGE` | `ghcr.io/jankyneering/waffle-webui:latest` | Image reference; pin a version or SHA tag when needed |
| `WAFFLE_WEBUI_BIND_ADDRESS` | `127.0.0.1` | Host address used for the published port |
| `WAFFLE_WEBUI_PORT` | `8000` | Host port mapped to the container port selected by `WEBUI_PORT` |
| `WEBUI_PORT` | `8000` | Container listen port and published-port target; use `80` for an `8081:80` mapping |
| `WEBUI_BASE_PATH` | empty | Optional prefix preserved by the container, for example `/webui` |

The image build context is restricted to `tools/serve_webui.py` and
`tools/webserial_config.html` by the root `.dockerignore`; local updater data,
Python bytecode, firmware sources, and other repository files are not included.

## Host development

The server defaults to scheduled auto-update off for host development:

```bash
python3 tools/serve_webui.py --port 8000
```

Open `http://127.0.0.1:8000/`. To serve the same page below a prefix, run
`python3 tools/serve_webui.py --port 8000 --base-path /webui` and open
`http://127.0.0.1:8000/webui/`. The base path must start with `/` and must not
end with `/`.

To try the updater without a container:

```bash
python3 tools/serve_webui.py \
  --host 127.0.0.1 --port 8000 \
  --data-dir /tmp/waffle-webui-data \
  --channel release --update-interval 900
```

When binding to a non-loopback address, also pass `--allowed-hosts` with the
server's IP/hostname and the loopback names. For example:
`--host 0.0.0.0 --allowed-hosts 127.0.0.1,localhost,10.1.1.1`. This does not add
authentication; use a trusted tunnel or HTTPS proxy.

Run the host tests from the repository root:

```bash
python3 tests/host/run_tests.py
```
