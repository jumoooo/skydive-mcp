[English](README.md) | [한국어](README.ko.md)

# Skydive MCP

Let Claude Code or Codex open Skydive when needed, hand it one desktop task,
inspect the result, and close the session it started. Both platforms use the
same five MCP tools and shared task-reservation rules.

This is an unofficial UI automation bridge, not an OpenAI API integration.
Delivery is never proof of completion: the calling agent must inspect the screen
or a produced file before recording success.

## Choose your platform

| Folder | Environment | Status | Setup |
|---|---|---|---|
| `win/` | Windows desktop + MCP client in WSL | Previously tested live on Windows; adapter preserved | [Windows guide](win/README.md) |
| `mac/` | MCP client and Skydive on the same Mac | **Experimental: no live Mac/Skydive validation yet** | [macOS guide](mac/README.md) |

```text
server.py              Shared MCP tools, reservation, evidence and cleanup
platform_bridge.py     Selects Windows/WSL or macOS automatically
bridge_common.py       Shared transport errors
win/                   Windows bridge, PowerShell helper, capture code, examples
mac/                   macOS bridge, supervised helper, native APIs, examples
```

Start from the repository root: `uv sync --locked`, then register the root
`server.py` with your client using the platform guide. On macOS, dependencies for
Apple frameworks are installed automatically. Windows still requires the seven
files in `win/` to be copied together to the Windows helper directory. Existing
Windows registration paths can remain unchanged if the repository stays in the
same location and the helper files are recopied.

## Tools

| Tool | Purpose |
|---|---|
| `skydive_run` | Open Skydive on demand and submit one task; retain its `task_id` |
| `skydive_status` | Read the task/helper state without starting an app |
| `skydive_observe` | List possible capture targets, then capture an explicit target |
| `skydive_finish` | Record `verified`, `failed` or `unverified` with evidence; clean up |
| `skydive_cancel` | Stop the owned local session and release its reservation |

The usual flow is **run → observe → independently verify → finish**. Both clients
must share the same local user and state directory. Only one task is reserved at
a time; an uncertain submission is never automatically retried. Existing Skydive
sessions are refused unless explicitly borrowed, and borrowed processes are not
terminated. Cancellation does not undo changes or prove server-side cancellation.

## Platform differences

| Detail | Windows / WSL | macOS (experimental) |
|---|---|---|
| Native UI | Windows UI Automation | Accessibility / AppKit / Quartz via PyObjC |
| Helper transport | Local named pipe, elevated helper | Private Unix socket, same-user helper, no sudo |
| Permissions | UAC for helper | Accessibility/input posting and Screen Recording |
| Input | Up to 8,000 characters, multiline | One line, up to 500 UTF-16 units |
| Region coordinates | Physical screen pixels | Global screen **points**; Retina image dimensions reported separately |
| Selected window image | Visible client-area pixels, including overlaps | macOS selected-window capture, without shadow |
| Window spanning displays | Clipped to centre display | Refused; choose a region fitting one display |
| Task lease | 30–1,800 seconds; default 300 | Same; native calls bounded by the remaining lease |

A helper/process exit, a cleared input, or an idle panel never establishes task
completion. `native_completion` remains `unknown`. Prompts, evidence, and images
are retained locally and are not automatically deleted. Scoped captures limit
this MCP's evidence image; Skydive itself may share the screen with its service.

## Development checks

```bash
uv sync --locked
uv run --locked python -m unittest discover -v -p 'test_*.py'
uv run --locked python test_bridge.py
```

Tests use simulated desktop operations. On macOS an additional test loads the
real Apple frameworks and constructs, but does not post, a keyboard event.
Neither test command sends a Skydive task. The inactive [CI template](mac/platform-checks.workflow.yml) targets Linux and
macOS. An authorized maintainer must install it at `.github/workflows/test.yml`;
it is not active and no hosted macOS result is claimed. A Linux
Docker container can test shared logic, not macOS APIs or a real Skydive session.
See [macOS acceptance checks](mac/README.md#live-acceptance) for the remaining gate.

## Credits and license

[MIT](LICENSE). The Windows implementation is independent. The macOS UI contract
and conservative submission/startup policies are adapted from
[gulbaki/skydive-mcp](https://github.com/gulbaki/skydive-mcp); its copyright and MIT
notice are retained in [mac/THIRD_PARTY_NOTICES.md](mac/THIRD_PARTY_NOTICES.md).
