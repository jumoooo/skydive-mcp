[← All platforms / 전체 플랫폼](../README.md)

[English](README.md) | [한국어](README.ko.md)

# Skydive MCP for Windows and WSL

A local MCP server that lets Claude Code or Codex, running in WSL, hand one task at a time to the Skydive app on Windows, look at the result, and close it again.
It drives the real app through Windows UI Automation and uses the ChatGPT/Skydive session you are already signed in to.
This is an unofficial project. It is not affiliated with OpenAI and does not use an official Skydive API.

> **Windows pilot v0.2.0-rc.1:** Start with the [team pilot guide](../PILOT.md) for acceptance, data handling and recovery.

## What it is for

Claude Code and Codex in WSL can run commands and edit files, but some Windows apps can only be operated on screen.
This server lets them hand that on-screen work to Skydive and check the result, so you do not have to copy the request into Skydive and report back yourself.

It suits short tasks whose result can be seen on screen or in a file. If a command, a file edit or an API can do the job, use that instead.

## Example

**An order is saved on a web page. Does it really show up in the Windows app?**

Say you run a small shop. Orders come in on a web page, and staff see them in an order app installed on Windows.
Claude Code fixed the code that connects the two, and the tests pass. Whether a real order reaches the Windows app is only known by using both screens.

**Without this server**, you save a test order in the browser, switch to the Windows app, press Refresh, look for the order, and describe what you saw to Claude Code.

**With this server**, you ask once:

> The order page and the Windows order app are both open. Use the skydive tools to save a test order for "Apples, 3" on the web page. Then switch to the order app, press Refresh, and check in a capture that the order appears. Leave other windows alone.

Then:

1. Claude Code sends the request to Skydive. If Windows shows an approval prompt, you approve it.
2. Skydive fills in the order in the browser window and saves it.
3. Skydive switches to the Windows order app and presses Refresh.
4. Claude Code captures the order app window and looks for "Apples, 3".
5. Claude Code records what it saw, closes Skydive, and tells you the result:

> I saved the order on the web page, but it does not appear in the Windows app after Refresh. The last order in the list is from yesterday.

Now you know that the tests passed but the order did not show up on the real screen. Claude Code can look at the code again and repeat the same check.

The server itself does not know whether the work succeeded. That is why the request says what to look for.
The shop and its messages are made up for this example, and a check across two apps like this has not been tested yet. To try the server yourself, start with Notepad in [First use](#first-use).

## How it differs from Playwright

- [Playwright](https://playwright.dev/) works in the browser. For a web page alone, it is faster and easier to repeat.
- Skydive works on the Windows screen, so it can use desktop apps as well as the browser.

So it can check a web page and a Windows app together, as in the example above. Playwright alone can do only the web part.
In a few runs on one PC, a short Notepad task took 34 to 93 seconds, and a similar task on a web page with Playwright took about 10 seconds.

## Requirements

- Windows with WSL. WSL must be able to run `powershell.exe` and reach the Windows drive at `/mnt/c`.
- The ChatGPT desktop app for Windows with Skydive, installed and signed in. The code looks for the package named `OpenAI.Codex`.
- Skydive showing its English interface. See [Behaviour and limits](#behaviour-and-limits).
- A Windows account that is itself an administrator. The helper needs administrator rights, and Windows asks for approval through a UAC prompt. If you approve with a different account, the server cannot find the helper.
- [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.11 or later in WSL.
- Claude Code or Codex, running inside WSL.

Tested on 2026-12-30 with the Windows package `OpenAI.Codex_26.1218.14179.0`.

## Install

Run every command in a WSL terminal. Replace `YOUR_WSL_USER` and `YOUR_WINDOWS_USER` with your own names.

### 1. Get the code and its dependencies

```bash
git clone --branch v0.2.0-rc.1 https://github.com/jumoooo/skydive-mcp.git ~/skydive-mcp
cd ~/skydive-mcp
uv sync --locked
```

### 2. Copy the Windows files

The server runs in WSL, but the part that controls Skydive runs in Windows PowerShell. Put its seven files together in one Windows folder.

If you do not know your Windows user folder, this prints the local app data path:

```bash
powershell.exe -NoProfile -Command '$env:LOCALAPPDATA'
```

Then copy the files:

```bash
WIN_DIR="/mnt/c/Users/YOUR_WINDOWS_USER/AppData/Local/SkydiveMcp"
mkdir -p "$WIN_DIR"
cp win/client.ps1 win/helper.ps1 win/lifecycle.ps1 win/windows.ps1 win/pipe-common.ps1 win/text-common.ps1 win/CaptureNative.cs "$WIN_DIR/"
```

### 3. Register the server

`SKYDIVE_WINDOWS_CLIENT` is the full Windows path of `client.ps1`. The server looks for `helper.ps1` in the same folder. Register one client or both.

**Claude Code**

```bash
claude mcp add --scope user skydive \
  -e 'SKYDIVE_WINDOWS_CLIENT=C:\Users\YOUR_WINDOWS_USER\AppData\Local\SkydiveMcp\client.ps1' \
  -- "$HOME/skydive-mcp/.venv/bin/python" "$HOME/skydive-mcp/server.py"
```

[claude-config.json](claude-config.json) holds the same settings as JSON.

**Codex**

Add this to `~/.codex/config.toml`. The same text is in [codex-config.toml](codex-config.toml).

```toml
[mcp_servers.skydive]
command = "/home/YOUR_WSL_USER/skydive-mcp/.venv/bin/python"
args = ["/home/YOUR_WSL_USER/skydive-mcp/server.py"]
startup_timeout_sec = 20
tool_timeout_sec = 120

[mcp_servers.skydive.env]
SKYDIVE_WINDOWS_CLIENT = 'C:\Users\YOUR_WINDOWS_USER\AppData\Local\SkydiveMcp\client.ps1'
```

### 4. Check the connection

Restart Claude Code or Codex and ask it to call `skydive_status`. This does not open Skydive or start the helper. With nothing running, `helper.status` is `standby`.

### Updating

Finish or cancel any open task first. Then run the commands below, repeat step 2, and restart the clients. A running server does not reload its code.

```bash
cd ~/skydive-mcp
git fetch --tags origin
git switch --detach v0.2.0-rc.1
uv sync --locked
```

## First use

Close Skydive if it is open, then ask Claude Code or Codex something like this:

> Use the skydive tools to open Notepad and type "hello from skydive". Do not save the file. Check the result in a capture before you finish.

The client should make calls in this order:

```text
skydive_run(prompt="Open Notepad and type: hello from skydive. Do not save the file.")
  -> task_id
skydive_observe(task_id)
  -> list of windows, no image
skydive_observe(task_id, window={"handle": ..., "pid": ..., "started": "..."})
  -> image of the chosen window
skydive_finish(task_id, outcome="verified", evidence="Notepad shows: hello from skydive")
  -> Skydive closed, record saved
```

1. Windows shows a UAC prompt the first time, because the helper is not running yet. Approve it within about a minute.
2. Skydive opens and receives the task. Leave the keyboard and mouse alone while the text is being entered.
3. The first `skydive_observe` returns a list of windows. The client copies the `target` object of the one it wants into `window` and calls the tool again to get an image.
4. `skydive_finish` closes Skydive. To stop early, use `skydive_cancel`.

## Tools

| Tool | Arguments | What it does |
|---|---|---|
| `skydive_run` | `prompt` (1 to 8,000 characters), `ttl_seconds` (30 to 1,800, default 300), `reuse_existing` (default `false`) | Starts the helper and Skydive if needed, submits one task, and returns a `task_id`. |
| `skydive_status` | none | Shows the current task and the helper state. Starts nothing. |
| `skydive_observe` | `task_id`, `screenshot` (default `true`), `capture_mode` (`window`, `region` or `monitor`), `window`, `region` | Reads Skydive's UI information. Lists windows, or returns an image of the area you choose. |
| `skydive_finish` | `task_id`, `outcome` (`verified`, `failed` or `unverified`), `evidence` | Records the result and closes the Skydive process this server started. |
| `skydive_cancel` | `task_id`, `reason` (optional) | Closes the Skydive process this server started and records the task as cancelled. |

## Behaviour and limits

### Tasks

- Only one task can be open at a time. Claude Code and Codex share it when they run as the same WSL user.
- A successful `skydive_run` means the text was submitted, not that the work is done. Skydive's own completion state is not available, so `native_completion` is always `unknown`. `verified` is the judgement of the client that called `skydive_finish`.
- The attempt is written to disk before the text is sent. If the outcome is unclear, the server does not send it again. Check with `skydive_status` or `skydive_observe`, then finish or cancel.
- Cancelling does not undo changes Skydive has already made. Closing the app does not prove that work on OpenAI's side has stopped.

### Time limit and closing

- When `ttl_seconds` runs out, the helper closes the Skydive process it started, even if the MCP client is gone. Allow enough time to check the result as well.
- If Skydive was already open, `skydive_run` refuses to start. With `reuse_existing=true` it uses that window and leaves it open afterwards.
- ChatGPT itself is not closed.
- The helper is normally told to stop when you finish or cancel, and exits after 60 seconds with no active reservation or requests. Active leases and pending cleanup keep it alive. Starting it again shows the UAC prompt again. Finish and cancel also need the helper.
- Cleanup errors stay in `session.cleanup_error`; automatic retries wait 30 seconds. Status remains readable and finish/cancel can retry immediately. An unknown launch returns `launch_unconfirmed`, not proof of termination. See the [recovery guide](../PILOT.md#recovery).
- If the helper is killed or Windows stops, the time limit is not enforced until the helper runs again.

### Submitting text

- The code matches on Skydive's English UI text: `Control computer`, `Stop Skydive`, `Expand voice input`, and the input hint `Enter to share your screen and send`. It also looks for the control IDs `Rest` and `TaskText`. If another display language or an app update changes these, submission stops with an error.
- As that hint says, submitting a task shares your screen with Skydive.
- Text already in the Skydive input box is not overwritten. Submission is refused instead.

### Captures

- The default `skydive_observe` call takes no image. It returns the visible, titled windows of all apps, not only Skydive.
- `window` captures the visible client area of the window you choose. If the window spans monitors, the image is cut to the monitor that holds its centre and marked `clipped`.
- `region` takes `left`, `top`, `width` and `height` in physical screen pixels. The area must fit in one monitor. Negative origins are allowed.
- `monitor` captures the whole monitor that Skydive is on.
- Images are limited to 8,192 pixels per side and about 16.7 million pixels in total. A failed capture never switches to a larger area.
- Captures are copied from the screen. Notifications and other windows that overlap the chosen area appear in the image, and the image is returned to the MCP client.

## Where records are kept

| Location | Contents |
|---|---|
| `~/.local/state/skydive-mcp/active.json` | The open task, including its prompt |
| `~/.local/state/skydive-mcp/<task_id>.json` | Finished and cancelled tasks: prompt, capture details, outcome and evidence |
| `~/.local/state/skydive-mcp/<task_id>-<id>.jpg` | Captured images |
| `%LOCALAPPDATA%\SkydiveMcp\session.json` | The helper's latest session: task ID, process, time limit and how it ended |

Prompts and images are stored on your computer and are not deleted automatically. Remove old files yourself when no task is open.
Set `SKYDIVE_STATE_DIR` in the server's environment to change the WSL folder. Use the same value for both clients.

## Troubleshooting

After a failed `skydive_run`, the task usually stays open. Fix the cause, then call `skydive_cancel` before trying again.

| Message contains | What to do |
|---|---|
| `Set SKYDIVE_WINDOWS_CLIENT to the absolute Windows path of client.ps1.` | The variable did not reach the server. Fix the registration and restart the client. |
| `Invalid Windows response` | Check that the path is right and that all seven files are in the Windows folder. |
| `Administrator helper did not become available.` | Check the copied files, and approve UAC with the same Windows account you are signed in to. |
| `Bridge interrupted; outcome unknown.` | A step timed out. This also happens when the UAC prompt is not answered within 65 seconds. Check `skydive_status` before anything else. |
| `Another Claude/Codex request is operating Skydive` | Another call is in progress. Wait and check `skydive_status`. |
| `remains reserved. Inspect then finish/cancel it first.` | An earlier task is still open. Finish or cancel the ID shown. |
| `Skydive is already open.` | Close Skydive, or use `reuse_existing=true`. |
| `Installed ChatGPT package not found.` | Install the ChatGPT desktop app for the Windows account you are signed in to. |
| `Skydive did not expose a ready composer` | Open Skydive by hand and check that it is signed in and shows its input. |
| `Skydive input submission contract changed.` | The input hint is not the expected English text. The display language or the app version may differ. |
| `Existing Skydive draft preserved` / `Skydive input is read-only` | Clear the text in the Skydive input box. |
| `Release modifier keys before submission.` | Shift, Ctrl, Alt or a Windows key was held down. Release it. |
| `Selected window changed or is unavailable` | Call `skydive_observe` without `window` and choose again. |
| `No matching active Skydive reservation.` | The time limit may have run out. Close the task with `skydive_finish` or `skydive_cancel`. |

`skydive_status` reports the helper as `standby` when it is off and no task is open, `unavailable_with_task` when it is off but a task is still open, and `error` for other connection problems.

## Tests

These do not submit a task to Skydive.

```bash
cd ~/skydive-mcp
.venv/bin/python test_lifecycle.py
.venv/bin/python test_bridge.py
```

- `test_lifecycle.py` checks locking, task state and capture rules with the Windows side replaced by stand-ins.
- `test_bridge.py` checks tool discovery and reads status without launching an app. It forwards `SKYDIVE_WINDOWS_CLIENT` and `SKYDIVE_STATE_DIR` when set. Without the Windows client path, it reports `configuration_error`.

`test_windows.ps1` checks text comparison in Windows PowerShell and confirms that invalid capture requests are rejected:

```bash
cp win/test_windows.ps1 "/mnt/c/Users/YOUR_WINDOWS_USER/AppData/Local/SkydiveMcp/"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File 'C:\Users\YOUR_WINDOWS_USER\AppData\Local\SkydiveMcp\test_windows.ps1'
```

[test_lifecycle.ps1](test_lifecycle.ps1) exercises launch uncertainty, cleanup failures/backoff, process identity, submission deduplication and idle lifetime with simulated processes and clock. Run it in Windows PowerShell with `-ExecutionPolicy RemoteSigned -File win\test_lifecycle.ps1` from the repository root. It does not control the desktop.


## Files

| File | Role |
|---|---|
| [server.py](../server.py) | MCP server in WSL: tools, shared lock, records, helper start |
| [client.ps1](client.ps1) | Passes one request from the server to the helper |
| [helper.ps1](helper.ps1) | Administrator process that receives requests over a Windows named pipe |
| [lifecycle.ps1](lifecycle.ps1) | Starts and closes Skydive, applies the time limit |
| [windows.ps1](windows.ps1) | Reads the Skydive UI and submits text |
| [CaptureNative.cs](CaptureNative.cs) | Lists windows and captures the screen |
| [pipe-common.ps1](pipe-common.ps1), [text-common.ps1](text-common.ps1) | Shared pipe and text comparison functions |
| [claude-config.json](claude-config.json), [codex-config.toml](codex-config.toml) | Example client settings |
| [test_lifecycle.py](../test_lifecycle.py), [test_bridge.py](../test_bridge.py), [test_windows.ps1](test_windows.ps1) | Tests |

## Credits

The ideas of reserving a task and of never resending after an uncertain delivery come from [gulbaki/skydive-mcp](https://github.com/gulbaki/skydive-mcp), an experimental macOS server under the MIT license. No code was copied from it.

Further reading:

- [Meet Skydive](https://openai.com/index/meet-skydive/) (OpenAI)
- [Using Skydive on Mac and Windows](https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows) (OpenAI Help Center)
- [MCP in Claude Code](https://code.claude.com/docs/en/mcp)
- [MCP in Codex](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)
- [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/)
- [Windows UI Automation security overview](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-securityoverview)

## License

[MIT](../LICENSE)
