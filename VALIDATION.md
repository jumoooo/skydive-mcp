# Platform split validation — 2026-12-30

This change separates the Windows implementation into `win/` and adds an
experimental `mac/` adapter behind the same root MCP server. It does not establish
live macOS compatibility.

| Check | Result |
|---|---|
| Python lifecycle, macOS policy/supervisor/Unix-socket tests | 29 passed |
| Native macOS framework/event-construction test | 1 skipped on Linux |
| Python syntax and focused static checks | Passed |
| Windows stdio MCP discovery + status using existing helper path | 5 tools, `standby`, no task/app launch |
| Actual Windows text-comparison cases | 9 passed |
| Actual Windows invalid-capture rejection cases | 5 passed |
| Documentation relative links and whitespace checks | Passed |
| Docker container test | Not run: Docker Desktop reported running, but Linux engine named pipe was unavailable |
| Hosted macOS CI | Not run: available GitHub OAuth credential lacks `workflow` scope; inactive template supplied |
| Real macOS Skydive run/capture/finish, Retina/multi-display and permission flows | Not run; requires a Mac with signed-in Skydive |

The tests cover preventing duplicate submission after uncertainty, preserving
borrowed sessions and existing drafts, process-identity checks before termination,
launch-receipt recovery, lease-bounded native calls, capture bounds, and socket
error propagation. They use simulated native desktop actions except for the
separately listed read-only Windows checks.

No live desktop task was sent for this change. The user's currently registered
Windows checkout and client configuration were not replaced. A production macOS
support claim requires the [live acceptance cases](mac/README.md#live-acceptance).
