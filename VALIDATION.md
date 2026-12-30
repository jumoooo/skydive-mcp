# Validation

Checked on 2026-12-30, including the follow-up recovery and persistence fixes after PR #1 was merged.
No request was sent to the Skydive app in any of these checks. The failure-recovery integration check called the MCP run tool with the desktop backend deliberately unconfigured.

| Check | Result |
|---|---|
| Python tests on Linux: task lifecycle, macOS helper, simulated Apple calls, Unix socket and state-file failures | 57 passed |
| Test that loads the real Apple frameworks | 1 skipped (needs macOS) |
| MCP server over stdio on Linux, no Windows client configured | 5 tools listed, status reports the missing setting |
| MCP setup failure → cancel → status, using an isolated state folder and no Windows client | Cancellation succeeded, reservation released, no desktop action |
| MCP server over stdio with the existing Windows client, after the recovery fixes | 5 tools listed, status `standby`, no app opened |
| Python compilation, focused Ruff checks and diff whitespace | Passed |
| Windows text comparison cases, before the later macOS fixes | 9 passed |
| Windows invalid capture requests, before the later macOS fixes | 5 passed |

No code file in `win/` changed in these follow-up fixes. Shared MCP persistence and cancellation did change.

## Recovery regression checks

The new tests cover cancellation after helper startup failure, retaining reservations after an uncertain app-start response, conservative recovery of old records, preserving another remote session, and recording helper shutdown errors separately from confirmed app cleanup.

File-sync failure injection verifies that a failed write preserves the previous record, removes its temporary file and prevents the next desktop action. A new record has mode 0600 before replacement. File and parent-directory syncs are requested before continuing; these tests do not simulate a physical power failure.

Real helper subprocesses and Unix sockets, with simulated native calls, verify that a helper older than 30 minutes stays reachable for an active task or failed cleanup, that an idle helper exits, and that startup waits through a five-second recovery cleanup. The helper-age test uses a simulated monotonic clock. None of these subprocess tests needs Apple frameworks or launches Skydive.

Run the automated checks with:

```bash
uv run --locked python -m unittest discover -q -p 'test_*.py'
uv run --locked python test_bridge.py
```

## Not tested

- Anything on a real Mac: opening Skydive, typing, sending, capturing, finishing, permissions, Retina and multiple displays. The steps are in [live acceptance](mac/README.md#live-acceptance).
- The GitHub Actions template in [mac/platform-checks.workflow.yml](mac/platform-checks.workflow.yml). It is not active.
- A full Skydive task on Windows after the code moved to `win/`.
