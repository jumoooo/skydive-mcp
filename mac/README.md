[← All platforms](../README.md)

[English](README.md) | [한국어](README.ko.md)

# Skydive MCP for macOS

**Experimental. This backend has never been run on a real Mac with Skydive.**
Automated tests check its logic with simulated macOS calls. Whether it can open Skydive, type, send and capture on a real Mac is unknown until the [live acceptance](#live-acceptance) steps are done.

This is an unofficial project, not affiliated with OpenAI, and it does not use an official Skydive API.

## Requirements

- A Mac that can run Skydive, with Skydive signed in and showing its English interface.
- [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.11 or later on that Mac.
- The MCP client (Claude Code or Codex) running on the same Mac.

## Setup

1. Open Skydive once from ChatGPT so that macOS can locate the app, then close it.
2. Install the server.

   ```bash
   git clone https://github.com/jumoooo/skydive-mcp.git ~/skydive-mcp
   cd ~/skydive-mcp
   uv sync --locked
   ```

3. Copy [codex-config.toml](codex-config.toml) or [claude-config.json](claude-config.json) into your client settings and replace `YOUR_MAC_USER` with your username. The server file is `server.py` in the repository root.
4. In System Settings, allow the app that starts the Python process (your terminal or client app) under **Accessibility** and **Screen Recording**. Accessibility also covers sending key input. If the app is not listed, add it with the + button.
5. Restart the client and ask it to call `skydive_status`. With no task, the helper is `standby` and no app opens.

All of these permissions are checked before Skydive is opened. A missing one stops the task with `accessibility_required`, `input_permission_required` or `screen_recording_required`, and nothing is sent.

Do not run another Skydive automation project at the same time. It uses a different lock and does not know about this server's reservation.

## Behaviour and limits

The five tools and the order run, observe, verify, finish are the same as on Windows.

- A request is **one line of up to 500 UTF-16 units**. Some emoji count as two units.
- Each request is sent once. If the focus or the draft changes while typing, Return is not pressed and the draft stays.
- After typing, the server waits up to 10 seconds for Skydive to become idle. If it does not, Return is not pressed.
- If Skydive is already open, the task is refused unless `reuse_existing` is true. A reused Skydive is not closed at the end.
- Skydive may start voice when it opens. The server switches to text input only in a Skydive it opened itself.
- A task has a time limit of 30 to 1,800 seconds, 300 by default. A helper process enforces it even if the client disconnects, and closes the Skydive it opened. If the helper is killed or the Mac shuts down, the limit is applied the next time the helper starts.
- With no active task, the helper exits after 60 seconds without requests. Its own age never shortens an active task's limit. If closing Skydive fails, it stays reachable and retries cleanup every 30 seconds.
- `skydive_run` can take a few minutes in the slowest case. The Codex example sets `tool_timeout_sec = 180` for this reason.

### Required UI labels

The server finds controls by these English labels. If Skydive changes them or uses another language, the task stops with an error.

| Where | Labels |
|---|---|
| Window title | `Skydive Launcher` |
| Input field description | `Instructions` |
| Menu items | `Start Voice`, `Stop Voice`, `Show Composer`, `Hide Composer`, `Stop Skydive` |

## Captures

The first `skydive_observe` call returns a list of windows and no image. Pass a listed `target` as `window` in the next call.

| Mode | What is captured |
|---|---|
| `window` | The selected window without its shadow. A window that spans two displays is refused. |
| `region` | `left`, `top`, `width`, `height` in **macOS screen points**, not Retina pixels. Negative coordinates are allowed. The region must fit in one display. |
| `monitor` | The whole display that contains Skydive, only when `capture_mode=monitor` is given. Exactly one Skydive window must be found. |

- The result reports `coordinate_space=macos_screen_points`, the bounds and the actual `pixel_size`.
- An image can be at most 8,192 pixels per side and 16,777,216 pixels in total.
- If the window moves or the display layout changes during a capture, the image is discarded. A failed capture is not replaced with a wider one.
- The window list contains only normal-level windows (window layer 0). If Skydive draws its launcher as a floating panel on another layer, `monitor` mode will not find it. This is untested. Use `window` or `region` in that case.

## State files and recovery

The default folder is `~/.local/state/skydive-mcp`. To change it, set `SKYDIVE_STATE_DIR` to the same short absolute path in every client. The folder must have mode 0700.

| File | Contents |
|---|---|
| `active.json` | The current task |
| `<task_id>.json` | A closed task with its outcome and evidence |
| `<task_id>-<id>.jpg` | A captured image |
| `operation.lock` | Lock shared by the clients |
| `mac-session.json` | Phase, time limit and cleanup result of the latest Skydive session |
| `mac-launch-<task_id>.attempt` | Written just before Skydive is opened |
| `mac-launch-<task_id>.json` | Process ID, start time and path of the Skydive in use |
| `mac-helper.lock`, `mac.sock` | Lock and local socket of the helper |

Requests, results and images are not deleted automatically.

Task and launch records are written to private temporary files, flushed to disk and atomically replaced before the next desktop action. If saving fails, the next action is not sent. Keep the state folder on a local filesystem that supports file locking and file/directory syncing.

After an error, call `skydive_status`, then `skydive_finish` or `skydive_cancel`. Do not send the same request again. The `cleanup` value in the result says what happened to Skydive:

| `cleanup` | Meaning |
|---|---|
| `owned_process_exited` | The Skydive opened for this task has exited. |
| `borrowed_process_preserved` | A reused Skydive was left open. |
| `no_launch_attempted` | The task failed before Skydive was opened. |
| `launch_unconfirmed` | Opening Skydive was attempted but not confirmed. No app was closed, nothing was sent, and Skydive may still be open. Check the Mac and close it yourself if needed. |

If the Skydive opened for the task cannot be closed, the task stays reserved. Close Skydive yourself and call `skydive_cancel` again.

If the helper could not start and no app-start request was attempted, cancellation releases the local reservation without trying to start the helper again (`cleanup.status=no_begin_attempted`). Its availability may still be unknown; `helper_cleanup` records that separately. A lost app-start response or an older record without this distinction still requires helper recovery. On restart, the client allows up to 15 seconds for an expired session's cleanup before declaring helper startup failed.

## Live acceptance

These steps need a real Mac with Skydive signed in. None of them has been done.

1. With Skydive closed, call `skydive_status`. It reports `standby` and no app opens.
2. Ask for a new TextEdit document that contains `MAC_SKYDIVE_OK`, leaving other documents alone.
3. Observe without a target and confirm that no image is returned. Then select the TextEdit window and look at the image.
4. Confirm the exact text and finish. Skydive and the helper exit, and the TextEdit document stays open.
5. Capture a small region on a Retina display and on a second display with negative coordinates. Check the position and the pixel size.
6. Try `monitor` mode and record whether the Skydive window is found.
7. Reuse a Skydive that is already open and idle. It stays open after finish.
8. Run a task with a 30-second limit and make no further calls. The Skydive opened for the task exits.
9. Turn off each permission in turn. The task stops with the matching error before Skydive opens.
10. Try an existing draft, a key press during typing, a focus change and a lost response. No request is sent twice.
11. Make opening Skydive fail, then cancel. The next task can start without deleting any file.

Record the macOS version, Mac model, Skydive version, the app that holds the permissions, and what you saw.

## Hosted checks

[platform-checks.workflow.yml](platform-checks.workflow.yml) is a GitHub Actions template for Linux and macOS. It is not active and has not been run. To use it, copy it to `.github/workflows/test.yml`. On macOS it also loads the Apple frameworks, but it does not open Skydive.

## References

- [gulbaki/skydive-mcp](https://github.com/gulbaki/skydive-mcp) (MIT): the UI labels, signature check, startup steps, read retries and submission checks are adapted from this project. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- [Apple Accessibility API](https://developer.apple.com/documentation/applicationservices/axuielement)
- [Apple window list API](https://developer.apple.com/documentation/coregraphics/cgwindowlistcopywindowinfo(_:_:))
- [PyObjC ApplicationServices notes](https://pyobjc.readthedocs.io/en/latest/apinotes/ApplicationServices.html)
