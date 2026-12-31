[English](README.md) | [한국어](README.ko.md)

# Skydive MCP for Windows and Mac

A local MCP server that lets Claude Code or Codex hand one task at a time to the Skydive app, look at the result, and close it again.
It drives the real app on your screen and uses the ChatGPT/Skydive session you are already signed in to.
This is an unofficial project. It is not affiliated with OpenAI and does not use an official Skydive API.

> **Mac support is experimental.** It has never been run on a real Mac with Skydive. Only automated tests with simulated desktop actions have been run. Expect it to need fixes.

> **Windows pilot v0.2.0-rc.1:** [Team installation, acceptance and recovery](PILOT.md). Limited supervised testing; see [validation evidence](VALIDATION.md).

| Platform | Status | Setup |
|---|---|---|
| Windows, with Claude Code or Codex in WSL | Used on a real PC | [Windows guide](win/README.md) |
| Mac, with Claude Code or Codex on the same Mac | **Experimental, not run on a real Mac** | [Mac guide](mac/README.md) |

## What it is for

Claude Code and Codex can run commands and edit files, but some desktop apps can only be operated on screen.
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
The shop and its messages are made up for this example, and a check across two apps like this has not been tested yet. To try the server yourself, start with the Notepad task in the [Windows guide](win/README.md#first-use).

## How it differs from Playwright

- [Playwright](https://playwright.dev/) works in the browser. For a web page alone, it is faster and easier to repeat.
- Skydive works on the computer screen, so it can use desktop apps as well as the browser.

So it can check a web page and a Windows app together, as in the example above. Playwright alone can do only the web part.
In a few runs on one Windows PC, a short Notepad task took 34 to 93 seconds, and a similar task on a web page with Playwright took about 10 seconds.

## Install

Get the code and its dependencies, then follow the guide for your computer. On Windows, run this in WSL.

```bash
git clone --branch v0.2.0-rc.1 https://github.com/jumoooo/skydive-mcp.git ~/skydive-mcp
cd ~/skydive-mcp
uv sync --locked
```

- **Windows**: [win/README.md](win/README.md) covers the files to copy to Windows, registration, first use and troubleshooting.
- **Mac (experimental)**: [mac/README.md](mac/README.md) covers permissions, registration and what still has to be checked.

Keep the whole folder together. `win/` and `mac/` do not work on their own.

**If you installed an earlier version on Windows**: the helper files moved into `win/`. Your registration can stay as it is, because `server.py` is in the same place and the variable points to the copy in your Windows folder. Finish or cancel any open task, follow the [versioned update procedure](PILOT.md#update-or-roll-back), copy all seven Windows files again, then restart the client.

## Tools

Both platforms have the same five tools.

| Tool | What it does |
|---|---|
| `skydive_run` | Opens Skydive if needed, submits one task, and returns a `task_id`. |
| `skydive_status` | Shows the current task and the helper state. Starts nothing. |
| `skydive_observe` | Lists windows, or returns an image of the area you choose. |
| `skydive_finish` | Records the result and closes the Skydive this server started. |
| `skydive_cancel` | Closes the Skydive this server started and records the task as cancelled. |

- The usual order is run, observe, check, finish.
- A successful `skydive_run` means the text was submitted, not that the work is done. The client judges the result from the screen or a file.
- Only one task can be open at a time. If it is unclear whether a request was sent, the server does not send it again.
- Cancelling does not undo changes Skydive has already made.
- If helper setup failed before an app-start request, cancellation releases that reservation without repeating the failed startup. If an app-start or submission response was lost, recovery still checks the helper before releasing the reservation.

## Windows and Mac differences

| | Windows | Mac (experimental) |
|---|---|---|
| Where the client runs | WSL | The same Mac |
| Permission to approve | Windows UAC prompt | Accessibility and Screen Recording |
| Request text | Up to 8,000 characters, several lines | One line, up to 500 characters (some emoji count as two) |
| Time limit | 30 seconds to 30 minutes, 5 minutes by default | Same |
| Region coordinates | Screen pixels | Screen points |
| Image of a chosen window | What is visible there, including windows on top | The chosen window only |
| Window across two displays | Cut to the display that holds its centre | Refused. Choose a region on one display. |

## Files

| Path | Role |
|---|---|
| [server.py](server.py) | The MCP server: tools, shared lock, records |
| [platform_bridge.py](platform_bridge.py) | Chooses `win/` or `mac/` for the computer it runs on |
| [win/](win/) | Windows connection, helper scripts and example settings |
| [mac/](mac/) | Mac connection, helper and example settings (experimental) |
| [VALIDATION.md](VALIDATION.md) | What has been tested and what has not |

## Tests

```bash
uv run --locked python -m unittest discover -v -p 'test_*.py'
uv run --locked python test_bridge.py
```

These use simulated desktop actions and do not send a task to Skydive. Passing them does not show that the Mac version works on a real Mac.

## Credits and license

[MIT](LICENSE). The ideas of reserving a task and of never resending after an uncertain delivery come from [gulbaki/skydive-mcp](https://github.com/gulbaki/skydive-mcp).
The Mac version also adapts its rules for finding the Skydive controls, starting the app and submitting text. Its copyright and MIT notice are in [mac/THIRD_PARTY_NOTICES.md](mac/THIRD_PARTY_NOTICES.md).
