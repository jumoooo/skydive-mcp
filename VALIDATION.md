# Validation

Checked on 2026-12-30, after the Windows code moved to `win/` and the experimental `mac/` backend was added.
No request was sent to Skydive in any of these checks.

| Check | Result |
|---|---|
| Python tests on Linux: task lifecycle, macOS helper, macOS logic with simulated Apple calls, Unix socket | 45 passed |
| Test that loads the real Apple frameworks | 1 skipped (needs macOS) |
| MCP server over stdio on Linux, no Windows client configured | 5 tools listed, status reports the missing setting |
| MCP server over stdio with the Windows client, before the later macOS fixes | 5 tools listed, status `standby`, no app opened |
| Windows text comparison cases, before the later macOS fixes | 9 passed |
| Windows invalid capture requests, before the later macOS fixes | 5 passed |

The later macOS fixes did not change any code file in `win/`.

## Not tested

- Anything on a real Mac: opening Skydive, typing, sending, capturing, finishing, permissions, Retina and multiple displays. The steps are in [live acceptance](mac/README.md#live-acceptance).
- The GitHub Actions template in [mac/platform-checks.workflow.yml](mac/platform-checks.workflow.yml). It is not active.
- A full Skydive task on Windows after the code moved to `win/`.
