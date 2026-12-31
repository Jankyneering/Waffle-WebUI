#!/usr/bin/env python3
"""Render the WebUI's actual HTML views into a deterministic visual guide."""

import argparse
import base64
import hashlib
import http.client
import json
import socket
import struct
import subprocess
import sys
import tempfile
import time
from importlib.metadata import version as package_version
from pathlib import Path
from urllib.parse import unquote

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HTML_PATH = ROOT / "tools" / "webserial_config.html"
DEFAULT_OUTPUT = ROOT / "docs"
FIXTURE_VERSION = 1
FIXTURE_TAG = "alpha-docs-demo-20260102-030405"
FIXTURE_PUBLISHED = "2026-01-02T03:04:05Z"
VIEWPORT = {"width": 1100, "height": 900}
MAX_ANTIALIAS_PIXELS = 32
MAX_ANTIALIAS_CHANNEL_DELTA = 1
FACTORY_SPECS = (
    ("bootloader.bin", 0x0, 0x7000),
    ("partitions.bin", 0x8000, 0x1000),
    ("ota_data_initial.bin", 0xE000, 0x2000),
    ("firmware.bin", 0x10000, 0x120000),
    ("spiffs.bin", 0x210000, 0xF0000),
)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def asset_url(name):
    return (
        "https://github.com/Jankyneering/Waffle_sw/releases/download/"
        f"{FIXTURE_TAG}/{name}"
    )


def release_fixtures():
    names = ["manifest.json", *(item[0] for item in FACTORY_SPECS)]
    assets = [{"name": name, "browser_download_url": asset_url(name)} for name in names]
    release = {
        "tag_name": FIXTURE_TAG,
        "name": "Documentation fixture",
        "draft": False,
        "prerelease": True,
        "published_at": FIXTURE_PUBLISHED,
        "body": "Deterministic visual-guide fixture. No firmware will be installed.",
        "html_url": f"https://github.com/Jankyneering/Waffle_sw/releases/tag/{FIXTURE_TAG}",
        "assets": assets,
    }
    manifest = {
        "name": "Waffle",
        "version": FIXTURE_TAG,
        "channel": "alpha",
        "environment": "lolin-s3-mini-sx1278-debug",
        "chipFamily": "ESP32-S3",
        "firmwareOffset": 0x10000,
        "appSize": 0x200000,
        "spiffsOffset": 0x210000,
        "flashMode": "dio",
        "flashFreq": "80m",
        "flashSize": "4MB",
        "firmwareUrl": asset_url("firmware.bin"),
        "sha256": sha256_bytes(b"Waffle visual-guide firmware fixture"),
        "factoryImages": [],
    }
    for name, offset, size in FACTORY_SPECS:
        manifest["factoryImages"].append(
            {
                "name": name,
                "offset": offset,
                "size": size,
                "sha256": sha256_bytes(f"Waffle visual-guide {name}".encode()),
                "url": asset_url(name),
            }
        )
    return release, manifest


class WebUIServer:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.process = None
        self.port = None

    def __enter__(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.process = subprocess.Popen(
            [
                sys.executable,
                str(ROOT / "tools" / "serve_webui.py"),
                "--host", "127.0.0.1",
                "--port", str(self.port),
                "--data-dir", str(self.data_dir),
                "--channel", "off",
            ],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError("The WebUI server exited before becoming ready")
            try:
                connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=1)
                connection.request("GET", "/api/webui/status")
                response = connection.getresponse()
                response.read()
                connection.close()
                if response.status == 200:
                    return self
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("The WebUI server did not become ready within ten seconds")

    def __exit__(self, exc_type, exc_value, traceback):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}/"


def png_information(path):
    data = Path(path).read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) < 24:
        raise ValueError(f"Invalid PNG: {path}")
    width, height = struct.unpack(">II", data[16:24])
    if width < 1 or height < 1:
        raise ValueError(f"Empty PNG dimensions: {path}")
    return {"sha256": sha256_bytes(data), "width": width, "height": height}


def png_data_uri(path):
    encoded = base64.b64encode(Path(path).read_bytes()).decode("ascii")
    return "data:image/png;base64," + encoded


def compare_pixel_outputs(checked_output, fresh_output, checked_manifest, fresh_manifest):
    """Reject substantive changes while allowing tiny rounded-edge raster variation."""
    checked_output = Path(checked_output)
    fresh_output = Path(fresh_output)
    checked_images = checked_manifest["images"]
    fresh_images = fresh_manifest["images"]
    errors = []
    differing = []
    if set(checked_images) != set(fresh_images):
        errors.append("Fresh PNG file set differs; regenerate the visual guide")
    for relative, expected in checked_images.items():
        fresh = fresh_images.get(relative)
        if fresh is None:
            continue
        if (expected["width"], expected["height"]) != (fresh["width"], fresh["height"]):
            errors.append(f"Fresh PNG dimensions differ for {relative}")
        elif expected["sha256"] != fresh["sha256"]:
            differing.append(relative)
    if not differing:
        return errors

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            for relative in differing:
                result = page.evaluate(
                    """async ({expectedUri, freshUri}) => {
                        const load = uri => new Promise((resolve, reject) => {
                            const image = new Image();
                            image.onload = () => resolve(image);
                            image.onerror = () => reject(new Error('PNG decode failed'));
                            image.src = uri;
                        });
                        const [expectedImage, freshImage] = await Promise.all([
                            load(expectedUri), load(freshUri),
                        ]);
                        if (expectedImage.naturalWidth !== freshImage.naturalWidth ||
                            expectedImage.naturalHeight !== freshImage.naturalHeight) {
                            return {changed: 0, maxDelta: 255, dimensionsDiffer: true};
                        }
                        const canvas = document.createElement('canvas');
                        canvas.width = expectedImage.naturalWidth;
                        canvas.height = expectedImage.naturalHeight;
                        const context = canvas.getContext('2d', {willReadFrequently: true});
                        context.drawImage(expectedImage, 0, 0);
                        const expectedPixels = context.getImageData(0, 0, canvas.width, canvas.height);
                        context.clearRect(0, 0, canvas.width, canvas.height);
                        context.drawImage(freshImage, 0, 0);
                        const freshPixels = context.getImageData(0, 0, canvas.width, canvas.height);
                        let changed = 0;
                        let maxDelta = 0;
                        for (let offset = 0; offset < expectedPixels.data.length; offset += 4) {
                            let pixelChanged = false;
                            for (let channel = 0; channel < 4; channel++) {
                                const delta = Math.abs(
                                    expectedPixels.data[offset + channel] -
                                    freshPixels.data[offset + channel]
                                );
                                if (delta !== 0) pixelChanged = true;
                                if (delta > maxDelta) maxDelta = delta;
                            }
                            if (pixelChanged) changed++;
                        }
                        return {changed, maxDelta, dimensionsDiffer: false};
                    }""",
                    {
                        "expectedUri": png_data_uri(checked_output / relative),
                        "freshUri": png_data_uri(fresh_output / relative),
                    },
                )
                if (
                    result["dimensionsDiffer"]
                    or result["changed"] > MAX_ANTIALIAS_PIXELS
                    or result["maxDelta"] > MAX_ANTIALIAS_CHANNEL_DELTA
                ):
                    errors.append(
                        f"Fresh PNG pixels differ for {relative}: "
                        f"{result['changed']} changed pixels, "
                        f"maximum channel delta {result['maxDelta']}"
                    )
        finally:
            browser.close()
    return errors


def discover_views(page):
    views = page.evaluate(
        """() => ({
            tabs: Array.from(document.querySelectorAll('.tab-btn[data-tab]')).map(button => ({
                id: button.dataset.tab,
                title: button.textContent.trim().replace(/\\s+/g, ' ')
            })),
            details: Array.from(document.querySelectorAll('details.card')).map(detail => {
                const panel = detail.closest('.tab-panel');
                return {
                    id: detail.id,
                    tab: panel ? panel.id.replace(/^tab-/, '') : 'page',
                    title: detail.querySelector('summary').textContent.trim().replace(/\\s+/g, ' ')
                };
            })
        })"""
    )
    if not views["tabs"]:
        raise RuntimeError("No HTML tab views were found")
    for tab in views["tabs"]:
        if page.locator(f"#tab-{tab['id']}").count() != 1:
            raise RuntimeError(f"Missing panel for tab {tab['id']}")
    detail_ids = [detail["id"] for detail in views["details"]]
    if any(not detail_id for detail_id in detail_ids):
        raise RuntimeError("Every collapsible card needs an id for the visual guide")
    if len(detail_ids) != len(set(detail_ids)):
        raise RuntimeError("Collapsible card ids must be unique for the visual guide")
    return views


def install_fixture_routes(page, release, manifest):
    def external_route(route):
        url = route.request.url
        if url.startswith("https://api.github.com/repos/Jankyneering/Waffle_sw/releases"):
            route.fulfill(
                status=200,
                content_type="application/json",
                headers={"Access-Control-Allow-Origin": "*"},
                body=json.dumps([release]),
            )
        else:
            route.abort()

    def asset_route(route):
        name = unquote(route.request.url.rsplit("/", 1)[-1])
        if name == "manifest.json":
            route.fulfill(status=200, content_type="application/json", body=json.dumps(manifest))
        else:
            route.fulfill(status=200, content_type="application/octet-stream", body=b"fixture")

    page.route("https://**/*", external_route)
    page.route("**/release-assets/**", asset_route)


def capture(page, locator, output, view_id, kind, title, selector, images, views, tab=None):
    relative = f"webui/{view_id}.png"
    destination = output / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    if locator is None:
        page.screenshot(path=destination, full_page=True, animations="disabled")
    else:
        locator.screenshot(path=destination, animations="disabled")
    images[relative] = png_information(destination)
    view = {
        "id": view_id,
        "kind": kind,
        "title": " ".join(title.split()),
        "selector": selector,
        "image": relative,
    }
    if tab is not None:
        view["tab"] = tab
    views.append(view)


def render(output):
    output = Path(output)
    release, manifest_fixture = release_fixtures()
    source_hash = sha256_bytes(HTML_PATH.read_bytes())
    renderer_hash = sha256_bytes(Path(__file__).read_bytes())
    views = []
    images = {}

    with tempfile.TemporaryDirectory(prefix="waffle-visual-guide-") as temporary:
        with WebUIServer(Path(temporary) / "data") as server:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)
                context = browser.new_context(
                    viewport=VIEWPORT,
                    device_scale_factor=1,
                    locale="en-US",
                    timezone_id="UTC",
                    reduced_motion="reduce",
                )
                context.add_init_script(
                    """if (!('serial' in navigator)) {
                        Object.defineProperty(navigator, 'serial', {value: {}});
                    }"""
                )
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                install_fixture_routes(page, release, manifest_fixture)
                page.goto(server.url, wait_until="load")
                page.wait_for_function(
                    "document.querySelector('#addressTable').children.length > 0 && "
                    "document.querySelector('#wifiTable').children.length > 0"
                )
                page.wait_for_timeout(150)

                capture(
                    page, page.locator(".container"), output, "connection", "connection",
                    "Connection", ".container", images, views,
                )
                page.click("#btnOpenUpdate")
                page.wait_for_function("currentManifest !== null", timeout=10000)
                page.wait_for_selector("#webuiAutoUpdateCard")
                discovered = discover_views(page)

                for tab in discovered["tabs"]:
                    page.click(f".tab-btn[data-tab='{tab['id']}']")
                    page.eval_on_selector_all(
                        ".tab-panel.active details",
                        "elements => elements.forEach(element => element.open = false)",
                    )
                    page.wait_for_timeout(75)
                    capture(
                        page, page.locator("#configPanel"), output, f"tab-{tab['id']}",
                        "tab", tab["title"], "#configPanel", images, views, tab=tab["id"],
                    )

                for detail in discovered["details"]:
                    if detail["tab"] != "page":
                        page.click(f".tab-btn[data-tab='{detail['tab']}']")
                    page.eval_on_selector_all(
                        ".tab-panel.active details",
                        "elements => elements.forEach(element => element.open = false)",
                    )
                    locator = page.locator(f"#{detail['id']}")
                    locator.evaluate("element => element.open = true")
                    page.wait_for_timeout(75)
                    capture(
                        page, locator, output, f"details-{detail['id']}", "details",
                        detail["title"], f"#{detail['id']}", images, views, tab=detail["tab"],
                    )
                    locator.evaluate("element => element.open = false")

                if errors:
                    raise RuntimeError("Browser script errors: " + "; ".join(errors))
                context.close()
                browser.close()

    manifest = {
        "format": "waffle-webui-visual-guide",
        "version": 1,
        "source": "tools/webserial_config.html",
        "source_sha256": source_hash,
        "renderer": "tools/render_visual_guide.py",
        "renderer_sha256": renderer_hash,
        "renderer_playwright_version": package_version("playwright"),
        "fixture_version": FIXTURE_VERSION,
        "viewport": VIEWPORT,
        "views": views,
        "images": images,
    }
    return manifest, guide_markdown(manifest)


def guide_markdown(manifest):
    lines = [
        "# WebUI visual guide",
        "",
        "This guide is generated from `tools/webserial_config.html` by",
        "`tools/render_visual_guide.py`. Do not edit it manually.",
        "",
        "Chromium renders the actual HTML, CSS, and JavaScript. No pager is connected.",
        "Release details are fixed demonstration fixtures. No serial, flash, erase, or",
        "settings-write buttons are clicked. Only Firmware Update / Recovery, tab, and",
        "collapsible-card navigation controls are used to select the views.",
        "",
        f"HTML SHA-256: `{manifest['source_sha256']}`.",
        "",
        "Regenerate with `python3 tools/render_visual_guide.py`. See the",
        "[development guide](development.md#render-the-visual-guide) for the one-time",
        "browser setup. Use the [complete user guide](user-guide.md) for operating",
        "instructions and safety warnings.",
        "",
        "## Connection",
        "",
    ]
    connection = next(view for view in manifest["views"] if view["kind"] == "connection")
    lines.extend([f"![{connection['title']}]({connection['image']})", ""])
    lines.extend(["## Tab views", ""])
    for view in (item for item in manifest["views"] if item["kind"] == "tab"):
        lines.extend([f"### {view['title']}", "", f"![{view['title']}]({view['image']})", ""])
    details = [item for item in manifest["views"] if item["kind"] == "details"]
    if details:
        lines.extend(["## Collapsible cards", ""])
        tab_titles = {
            view["tab"]: view["title"]
            for view in manifest["views"] if view["kind"] == "tab"
        }
        for tab, title in tab_titles.items():
            tab_details = [item for item in details if item.get("tab") == tab]
            if not tab_details:
                continue
            lines.extend([f"### {title}", ""])
            for view in tab_details:
                lines.extend([f"#### {view['title']}", "", f"![{view['title']}]({view['image']})", ""])
        page_details = [item for item in details if item.get("tab") == "page"]
        if page_details:
            lines.extend(["### Page footer", ""])
            for view in page_details:
                lines.extend([f"#### {view['title']}", "", f"![{view['title']}]({view['image']})", ""])
    return "\n".join(lines).rstrip() + "\n"


def validate_output(output, manifest, guide):
    output = Path(output)
    errors = []
    expected_images = set(manifest["images"])
    actual_images = {
        path.relative_to(output).as_posix() for path in (output / "webui").glob("*.png")
    }
    if actual_images != expected_images:
        errors.append("PNG file set differs from the manifest")
    for relative, expected in manifest["images"].items():
        path = output / relative
        try:
            actual = png_information(path)
            if actual != expected:
                errors.append(f"PNG metadata differs for {relative}")
        except (OSError, ValueError) as error:
            errors.append(str(error))
    for view in manifest["views"]:
        if f"]({view['image']})" not in guide:
            errors.append(f"Guide does not link {view['image']}")
    return errors


def write_output(output, manifest, guide):
    output = Path(output)
    image_dir = output / "webui"
    image_dir.mkdir(parents=True, exist_ok=True)
    expected_names = {Path(item).name for item in manifest["images"]}
    for old_image in image_dir.glob("*.png"):
        if old_image.name not in expected_names:
            old_image.unlink()
    (output / "visual-guide.md").write_text(guide, encoding="utf-8")
    (image_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    errors = validate_output(output, manifest, guide)
    if errors:
        raise RuntimeError("Generated output validation failed: " + "; ".join(errors))


def check_output(fresh_output, fresh_manifest, fresh_guide, compare_pixels=False):
    output = DEFAULT_OUTPUT
    checked_manifest = json.loads((output / "webui" / "manifest.json").read_text(encoding="utf-8"))
    checked_guide = (output / "visual-guide.md").read_text(encoding="utf-8")
    errors = validate_output(output, checked_manifest, checked_guide)
    for key in (
        "source_sha256",
        "renderer_sha256",
        "renderer_playwright_version",
        "fixture_version",
        "viewport",
    ):
        if checked_manifest.get(key) != fresh_manifest.get(key):
            errors.append(f"Manifest {key} is stale; regenerate the visual guide")
    if checked_manifest.get("views") != fresh_manifest.get("views"):
        errors.append("Rendered view structure differs; regenerate the visual guide")
    if compare_pixels:
        errors.extend(
            compare_pixel_outputs(output, fresh_output, checked_manifest, fresh_manifest)
        )
    if checked_guide != fresh_guide:
        errors.append("visual-guide.md differs; regenerate the visual guide")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Render in a temporary directory and check structure without comparing PNG pixels",
    )
    parser.add_argument(
        "--check-pixels",
        action="store_true",
        help="Also compare fresh PNG dimensions and pixels with a strict antialiasing tolerance",
    )
    args = parser.parse_args()
    if args.check or args.check_pixels:
        with tempfile.TemporaryDirectory(prefix="waffle-visual-check-") as temporary:
            fresh_output = Path(temporary) / "docs"
            fresh_manifest, fresh_guide = render(fresh_output)
            write_output(fresh_output, fresh_manifest, fresh_guide)
            errors = check_output(
                fresh_output, fresh_manifest, fresh_guide, compare_pixels=args.check_pixels
            )
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        mode = "pixel" if args.check_pixels else "structure"
        print(f"Visual guide {mode} check passed: {len(fresh_manifest['views'])} HTML views rendered.")
        return 0

    manifest, guide = render(args.output_dir)
    write_output(args.output_dir, manifest, guide)
    print(f"Rendered {len(manifest['views'])} HTML views into {args.output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
