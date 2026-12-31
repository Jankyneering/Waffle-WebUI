# WebUI host tests

Run from the repository root:

```bash
python3 tests/host/run_tests.py
```

The runner uses the active Python interpreter and only the standard library.
Coverage includes:

- WebUI raw commands, firmware release filtering, manifest validation, and
  deferred logger writes.
- Handoff mode controls, legacy `WIFI_ENABLED` fallback, timeout editing and
  validation, derived `WIFI_BEGIN` payloads, and missing-mode firmware warnings.
- Simulator RIC validation and distinct pre-flash hash checking and
  write-completion logging.
- Separation between `Jankyneering/Waffle-WebUI` HTML updates and
  `Jankyneering/Waffle_sw` firmware assets.
- Updater downloads, total watchdog deadlines, cancellation, independent
  overlapping connections, stale-write prevention, and truncated-response
  recovery.
- Conditional requests, crash-safe restart recovery, same-channel persistence,
  volume writability, atomic-write directory fsync, and worker wake-up.
- Dynamic HEAD routing, anti-framing headers, Host/Origin validation, settings
  API validation, and out-of-order browser request guards.
- Static Dockerfile, development and GHCR Compose files, minimal build-context,
  multi-architecture publishing, and container smoke-workflow checks.
- Visual-guide source hashes, coverage of every HTML tab and collapsible card,
  PNG integrity, dimensions, and guide links.
- Documentation links, required guides, safety notes, cross-repository link
  style, and the unchanged License block.

These are host and static checks only. They do not verify an actual container
build/run, interactive browser behavior, WebSerial, or pager hardware. The
GitHub Actions workflow separately performs a real container smoke test and
renders every HTML view with pinned Playwright and Chromium. See
`docs/development.md` for the optional local renderer setup.
