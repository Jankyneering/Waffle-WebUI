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
- Scrolling-speed options, legacy default `2`, invalid-value fallback and
  validation, and the `SCROLL_SPEED` field in `CONFIG_BEGIN` uploads.
- One shared 256-message full-backup/full-restore validation constant and error
  text, while preserving the unrelated 64-pixel and 64-note limits. Documentation
  checks require the rolling newest-256 behavior and reject stale claims that raw
  `MSG_DELETE`/`MSG_READ` truncate after 64 rows.
- Stored-message per-row, bulk, custom, and clear controls with validated
  generations, zero-based valid indices, confirmations, descending bulk deletes,
  fresh refreshes between mutations, exact-generation/full-row-identity bulk
  continuation checks, writer-time live fences, and stale-generation handling.
- Validated `MSGS_BEGIN`/`MSGS_END` generation matching, legacy read-only streams,
  complete-stream row parsing, 30-second total and 2.5-second inactivity limits,
  late-response drain/fencing, and shared flash serial-operation guards.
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
renders every HTML view with pinned Playwright and Chromium. The optional
`python tools/test_client_update.py` real-Chromium regression behaviorally proves
256 messages are accepted and 257 rejected. It covers generation-aware
row/bulk/custom/clear actions, malformed rows, raw stream errors, legacy streams,
external-delete and identity-mismatch bulk cancellation, uint32 generation wrap,
a delayed 256-row stream, timeout and late-response retry, a writer held across
a live event, stale-generation rejection, and held-ACK flash guards. See
`docs/development.md` for the optional local renderer setup and drain protocol
constraints. Auto handoff, RF sleep/wake, rolling storage,
and on-pager scrolling/device-action behavior still require hardware verification.
