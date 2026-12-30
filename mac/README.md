[← All platforms](../README.md) · [한국어](README.ko.md)

# macOS backend — experimental

This implementation has **not been validated against a real Mac running
Skydive**. Automated policy/transport tests are separate from native framework
checks and live acceptance. Do not describe it as verified macOS support yet.

## Requirements and setup

- A Mac supported by Skydive, with the English Skydive interface installed and signed in.
- Python 3.11+ and uv on that Mac. WSL is not involved.
- Accessibility/input-posting permission for the app hosting the Python process
  (for example Terminal, Claude Code's terminal host, or Codex), and Screen
  Recording permission for capture. macOS decides which executable is responsible;
  grant access through System Settings and restart the client. This project does
  not modify TCC settings or bypass permission prompts.

Run Skydive once through ChatGPT so Launch Services can locate
`com.openai.sky.dive`. Then close it before the first MCP task.

```bash
git clone https://github.com/jumoooo/skydive-mcp.git ~/skydive-mcp
cd ~/skydive-mcp
uv sync --locked
```

The default branch may not contain this experimental backend until its pull
request is merged; check out the feature branch when testing a preview.

Register the **root** `server.py` with your client. Copy [codex-config.toml](codex-config.toml)
or [claude-config.json](claude-config.json), replacing `YOUR_MAC_USER` with your
actual username. No `SKYDIVE_WINDOWS_CLIENT`, PowerShell, sudo, or Windows file
copy is needed. Both client registrations must reference the same checkout and
state directory. Ask the client to call `skydive_status`; with no task, the
helper should be `standby` and no app should open.

Do not run another Skydive automation bridge alongside this one: other projects
use different locks and may not respect this server's reservation.

## Behavior

The same five tools are available: `run`, `status`, `observe`, `finish`, `cancel`
with the `skydive_` prefix. `run` automatically submits **one** authorized prompt.
This differs from the reference project's manual-draft default.

- Requests are limited to **one line and 500 UTF-16 units**. A non-BMP emoji
  counts as two units. Multiline input is rejected before starting the helper.
- Skydive is verified by its bundle identifier, OpenAI signing requirement,
  process ID, launch time and executable path. Input is posted only to that PID.
- Startup may briefly activate Skydive voice. The adapter can stop startup voice
  only in an instance it owns. Existing voice/tasks/drafts block submission.
- The composer must expose `Skydive Launcher`, `Instructions`, `Start Voice`,
  `Stop Voice`, `Show Composer`, `Hide Composer`, and `Stop Skydive` as expected.
  Unknown UI states fail without another submit attempt.
- The same-user helper listens on a mode-0600 Unix socket in a mode-0700 local
  directory. It runs on demand, not as a service. It survives MCP disconnection
  to enforce the task lease, then shuts down. No administrator rights are used.
- Each native subprocess is bounded by the remaining lease. Normal cleanup
  requests termination only of the exact owned Skydive process; borrowed apps
  are preserved. Cleanup failure retains the reservation for inspection.
- A launch receipt records identity before preparing the composer. If launch
  times out before a receipt exists, cleanup is deliberately **unverified**;
  inspect the Mac rather than killing a process merely by name. Killing the
  supervisor or shutting down macOS also prevents immediate lease enforcement.

## Captures

The first observation returns a target list, not an image. macOS may require
Screen Recording permission even to list windows reliably. Copy the returned
`target` object into `window` for the next observation.

- `window`: selected-window capture with no shadow. A window spanning displays
  is refused; there is no whole-monitor fallback.
- `region`: `left, top, width, height` are **macOS global screen points**, not
  Retina pixels. The origin is the Quartz upper-left display coordinate system;
  negative coordinates are allowed. The region must fit one display.
- `monitor`: explicit opt-in only, and only if Skydive has one unambiguous visible
  window from which to select the monitor.
- Output reports `coordinate_space=macos_screen_points`, bounds, and actual
  `pixel_size`. Limits apply to the final image: 8,192 pixels/side and 16,777,216
  total pixels. Display changes or target movement discard the capture.

## State and recovery

Default directory: `~/.local/state/skydive-mcp`. Set `SKYDIVE_STATE_DIR` to the
same short absolute path in both clients if needed (Unix socket path limit).

Common task JSON/JPEG files use the root server's formats. The helper adds
`mac-session.json`, `mac-launch-<task_id>.json`, `mac-helper.lock`, and `mac.sock`.
Files are private to the current user; archived records are retained. After an
uncertain outcome use status/observe and then finish/cancel. Never delete the
active state or resend solely because the calling client timed out.

## Live acceptance

A Mac with the real signed-in Skydive app is required for these checks. A hosted
macOS CI runner can check framework bindings but cannot prove this interaction.

1. With Skydive closed, read status: `standby`; no UI launches.
2. Request a short TextEdit task: create a new unsaved document containing
   `MAC_SKYDIVE_OK`; leave other documents untouched.
3. Observe without a target: no image; select TextEdit and inspect its image.
4. Confirm the exact text, finish with that evidence, and confirm owned Skydive
   and helper exit. Leave the TextEdit document open.
5. Check an explicit small region on a Retina display and a negative-origin
   secondary display; confirm coordinates/pixel sizes and no scope expansion.
6. Test reuse of an existing idle Skydive session; finish must preserve it.
7. Test a 30-second lease with no further MCP calls; owned Skydive must exit.
8. Check missing permissions, an existing draft, interruption during typing,
   changed focus, and an uncertain submission. No request may be duplicated.

Record macOS version, architecture, Skydive version, permission host and actual
observations. Avoid marking any case passed based only on idle UI or process exit.

## API references

- [Apple Accessibility API](https://developer.apple.com/documentation/applicationservices/axuielement)
- [Apple window enumeration](https://developer.apple.com/documentation/coregraphics/cgwindowlistcopywindowinfo(_:_:))
- [PyObjC ApplicationServices notes](https://pyobjc.readthedocs.io/en/latest/apinotes/ApplicationServices.html)
- [Reference macOS UI adapter](https://github.com/gulbaki/skydive-mcp)

## Hosted macOS checks

[platform-checks.workflow.yml](platform-checks.workflow.yml) is an inactive
GitHub Actions template for Linux and macOS. Copy it to
`.github/workflows/test.yml` using credentials allowed to publish workflows, then
inspect the job results. The credential available during this change lacked the
`workflow` scope, so no hosted run is claimed. The jobs do not launch Skydive.
