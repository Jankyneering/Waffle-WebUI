#!/usr/bin/env python3
"""Verify browser-only WebUI updates with mocked GitHub and a real Chromium."""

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
        "PASS: client update, persistent cache, rate limit, container restore, "
        "invalid-download rejection, Web Serial, base path, and zero container writes"
    )


if __name__ == "__main__":
    main()
