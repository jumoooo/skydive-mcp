# Windows team pilot — v0.2.0-rc.2

[한국어 운영 안내](PILOT.ko.md)

This prerelease is for 1–2 Windows + WSL developers supervising short desktop tasks. It is not validated for unattended or organization-wide use. Mac remains experimental and has never been run on real hardware.

## Install a pinned version

```bash
git clone --branch v0.2.0-rc.2 https://github.com/jumoooo/skydive-mcp.git ~/skydive-mcp-pilot
cd ~/skydive-mcp-pilot
uv sync --locked
```

Follow the [Windows guide](win/README.md), replacing its example server directory with `skydive-mcp-pilot`. Copy all seven Windows helper files. Keep the entire repository together. Reconnect your client; `skydive_status.server_version` must be `0.2.0rc2`. When the helper is running, `helper.helper_version` must match. Replacing disk files does not reload existing connections.

You need working Skydive access in the Windows ChatGPT app, WSL interop, the English Skydive UI, and UAC approval using the same Windows administrator account. Check [official availability](https://learn.chatgpt.com/docs/features/skydive); installing this bridge does not grant access.

## Acceptance task

Ask Claude/Codex to create one new Notepad tab/document, type `SKYDIVE_TEAM_OK` once on one line, and leave it unsaved. Preserve existing tabs/files. Never resend after uncertain delivery. List capture targets, select only Notepad, inspect its image, then finish with actual evidence. Leave the test document open.

Accept only after checking delivery, the visible text, the archived result, `cleanup.cleanup: owned_process_exited`, `helper_cleanup: shutdown_acknowledged`, and finally status with no task and helper `standby`. Delivery and cleanup alone do not prove task success. Claim existing content was preserved only if independently compared before and after.

## Recovery

- Failed startup before `begin`: cancel the returned ID; cancellation does not repeat a known failed helper start.
- Lost delivery response: status → observe the same ID → finish/cancel. Never submit the task again automatically.
- `cleanup_error` / `closing`: the helper remains available and retries every 30 seconds. Resolve the cause and cancel the same ID for an immediate retry. Do not delete the reservation to bypass cleanup.
- `launch_unconfirmed`: the reservation is closed, but no process identity was recorded and no process was killed. Inspect and close any remaining Skydive manually; this receipt does not claim termination.
- `borrowed_process_preserved`: a window explicitly reused remains open; stop its activity manually if necessary.
- Emergency: use Skydive **Stop**. [Official guidance](https://learn.chatgpt.com/docs/features/skydive) also describes pressing Esc twice within one second outside the Windows Skydive composer. Moving the mouse may pause temporarily, then resume. MCP cancellation does not undo work or prove remote cancellation.

## Data boundaries

Skydive's screen-sharing connection and MCP's verification capture are separate. Selecting one MCP window does not restrict Skydive's own screen access. A Windows capture can contain overlapping windows/notifications, and the window list includes other apps' titles.

The MCP stores prompts, outcomes, evidence and images under `~/.local/state/skydive-mcp/` without automatic deletion. Returned content also reaches Claude/Codex, subject to the calling service and organization's policies. Share the repository/release, not personal client settings, session/task files, screenshots or backups. Redact diagnostics before opening a public issue.

## Update or roll back

Stop new work in both clients. Finish/cancel the active ID and verify no reservation and no running helper. Record `git rev-parse HEAD`; privately back up the installation and seven Windows files. Fetch tags, switch to the reviewed tag with `git switch --detach v0.2.0-rc.2`, run `uv sync --locked`, and copy **all seven** Windows files again. Preserve `session.json`. Restart client connections and repeat the acceptance task. Never force over local changes.

To roll back, first stop tasks/helper, then restore the recorded previous revision, dependencies and Windows files together. Do not overwrite current state with old task/session records.

See [VALIDATION.md](VALIDATION.md) for measured results. Another teammate's PC, real Mac behavior, broader Windows/language coverage and unattended work remain unverified. Docker does not replace native GUI/permission tests.

## Identity and remote-client diagnostics (rc2)

Windows uses `QueryFullProcessImageName` with limited query rights instead of `Get-Process.Path`, which can be null for a valid running app. The exact installed path and process start time remain checked. Transient identity lookup waits up to 60 polls without relaunching or resending. A readable wrong path is still refused.

Inspect `session.identity_diagnostic` for expected/actual image path, query errors and helper/app Windows session IDs. A missing composer retains `session.ui_diagnostic`. Do not disable identity checks. The helper and Skydive must run in the same signed-in desktop session; remote SSH tool discovery alone does not prove GUI access. Use the same WSL user and state folder as other clients. UAC may still require local approval. Local rc2 acceptance passed with a borrowed app; the Muse/Tailscale/SSH path requires separate acceptance.
