# Validation — v0.2.0-rc.2

Checked on 2026-12-31 after reports of process-path rejection through Muse/SSH.

| Current rc2 check | Result |
|---|---|
| Python 3.13 unit tests | 57 passed; 1 Apple-framework test skipped |
| Windows identity tests, including native lookup and simulated cold launch | 10 passed |
| Existing Windows lifecycle / draft / invalid capture tests | 15 / 9 / 5 passed |
| Focused Ruff and diff whitespace | Passed |
| Real read-only reuse of existing Skydive through updated administrator helper | Native path matched package; composer controls found; borrowed app preserved |
| Real MCP Notepad task with `reuse_existing=true` | One submission, selected-window image verified, reservation released, helper shutdown acknowledged; existing Skydive preserved |

## Reproduced defect and fix

On the running Skydive process, a 64-bit Windows PowerShell `Get-Process.Path` query returned null while `QueryFullProcessImageName` returned the exact installed `OpenAI.Codex_26.1218.14179.0` image path. The old code treated a null path as a mismatch. The new regression fails against rc1 and passes with native image lookup. This reproduces a defect consistent with the report; the old failed launches did not record their actual path, so their exact query outcome cannot be proved retrospectively.

The fix retains exact image-path/start-time checks, rejects multiple processes and different Windows desktop sessions, and waits through temporary identity-read failures without another launch. Tests cover a real path mismatch, unavailable query, bounded retry, and simulated cold start with a null .NET Path. Diagnostics now distinguish missing identity from a known mismatch.

The native query is documented by [Microsoft](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-queryfullprocessimagenamew). It uses `PROCESS_QUERY_LIMITED_INFORMATION`; no identity-validation bypass or privilege-policy change was added.

## Live rc2 evidence and limits

At 05:54:47 UTC, a selected Notepad-window image showed `SKYDIVE_RC2_IDENTITY_OK` once on one line and 23 characters. Finish recorded visual evidence, `borrowed_process_preserved` and `shutdown_acknowledged`; status then showed no task and helper standby. The app had already been opened during the remote tests, so it was preserved. Prior tabs remained visible, but their contents were not compared.

This validates local MCP use of the existing app. A fresh rc2 launch was tested with simulated processes, not by closing the user's existing app. Muse/Tailscale/SSH end-to-end acceptance is still pending. The earlier composer failure's exact cause is not established; its next occurrence will retain UI diagnostics. Mac remains untested on real hardware. No private screenshots or task records are published.

Run the new Windows regression alongside the existing checks:

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File win\test_identity.ps1
```

---

# Historical validation — v0.2.0-rc.1

Checked on 2026-12-31. Windows pilot only; Mac remains experimental.

| Check | Result |
|---|---|
| Python lifecycle, macOS simulations, Unix socket and durable state tests on Linux | 57 passed; 1 real-Apple-framework test skipped |
| Windows PowerShell lifecycle regressions with simulated processes/clock | 15 passed; no desktop actions |
| Windows PowerShell draft comparison / invalid capture requests | 9 / 5 passed |
| Actual Windows helper subprocess, diagnostic mode, 2-second idle timeout | Exited with code 0; no task submitted |
| Clean source export, new Python 3.11.16 environment, `uv sync --locked` | Install passed; 5 MCP tools; 57 tests passed / 1 Mac test skipped |
| Python 3.13 environment, compilation, focused Ruff and whitespace checks | Passed |
| Tracked-tree credential/path pattern and accidental artifact scan | No matches in 43 files; not a full history or security audit |
| New MCP stdio connection + updated Windows helper + real Notepad | Delivery, selected-window image verification, finish, helper shutdown and empty status confirmed |

## Windows lifecycle evidence

`win/test_lifecycle.ps1` failed against the previous implementation because an uncertain launch was recorded as `owned_process_exited`. It passes with the fixes. The tests also cover known pre-launch failure versus legacy/unknown launch, borrowed-process preservation, cleanup errors round-tripped through the real JSON writer in an isolated directory, readable health during failure, 30-second retry backoff, immediate explicit retry, automatic retry before the original lease expires, recovery after failure, PID-reuse rejection, durable intent before launch/send, and refusal to send twice after a lost response.

A simulated clock verifies that a helper older than 30 minutes remains alive for an active task or pending cleanup and exits only after an idle interval. This is not a 30-minute real desktop soak test. A real diagnostic helper subprocess separately confirms that the actual serving loop exits when idle.

Windows cleanup without a recorded process identity now says `launch_unconfirmed` and warns that Skydive may remain open. It does not claim termination or kill an unidentified process. A launch that has not been attempted is distinguished as `no_launch_attempted`.

## Actual Notepad acceptance

Windows ChatGPT package: `OpenAI.Codex_26.1218.14179.0`. MCP version: `0.2.0rc1`. One local Windows/WSL machine; fresh stdio connection, existing ChatGPT login.

- The first attempt at 04:53 UTC was rejected by the combined existing-draft/read-only input guard **before SetValue or Enter**. It was inspected and cancelled; no automatic resend occurred. Its exact UI cause was not determined. The diagnostic messages now distinguish those conditions without exposing draft contents.
- A distinct acceptance task at 04:55 UTC submitted successfully once. The input safety checks were retained.
- At 04:56:17 UTC, a selected Notepad-window image visibly showed `SKYDIVE_RC1_ACCEPTANCE_OK` once on one line. The status bar showed 25 characters and the title had an unsaved marker. Capture size: 2072 × 1064, not clipped. No full-monitor capture was requested.
- Finish recorded the calling agent's visual evidence, `owned_process_exited` and `shutdown_acknowledged`. Subsequent status showed no task and helper `standby`.
- The test document was left open. Another untitled tab was visible, but its contents were not compared before/after; preservation of every prior document is not claimed.

Local evidence is intentionally excluded from the public repository/release. This is one successful acceptance, not evidence of a general reliability rate. The observed first-run refusal remains a pilot limitation.

## Running the checks

```bash
uv run --locked python -m unittest discover -q -p 'test_*.py'
uv run --locked python test_bridge.py
```

The default stdio check lists the five tools and reads status; it does not submit a desktop task. Set `SKYDIVE_WINDOWS_CLIENT` to the actual Windows path to inspect that helper.

Run these in Windows PowerShell from the repository root (or copy the `win/` files together to a Windows temporary folder):

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File win\test_lifecycle.ps1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File win\test_windows.ps1
```

Python file-sync failure tests verify that failed writes preserve the previous record and prevent the next desktop action. Mac helper subprocess tests use simulated native calls. Neither test simulates physical power loss or native macOS UI behavior.

## Not verified

- Installation or real tasks on another teammate's PC; native Windows Python is unsupported (the client runs in WSL).
- Real macOS launch, typing, permissions, capture, Retina/multiple displays, finish and cancellation. See [Mac acceptance](mac/README.md#live-acceptance).
- Long unattended use, arbitrary app workflows, broader Windows app versions/languages, physical power loss, or a full independent security audit.
- Automatic GitHub CI. [The workflow template](mac/platform-checks.workflow.yml) is inactive; the publishing credential cannot modify workflows. The checks above were run locally.

See the [pilot guide](PILOT.md) before sharing with teammates.
