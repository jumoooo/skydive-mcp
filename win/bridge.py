"""Windows named-pipe transport and on-demand elevated helper."""
import asyncio
import base64
import json
import os
from bridge_common import BridgeError

CLIENT = os.environ.get('SKYDIVE_WINDOWS_CLIENT', '')

async def powershell(arguments, payload=None, timeout=25):
    process = await asyncio.create_subprocess_exec(
        'powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'RemoteSigned', *arguments,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, _ = await asyncio.wait_for(process.communicate(payload), timeout)
    except (TimeoutError, asyncio.CancelledError) as exc:
        if process.returncode is None:
            process.kill()
        await process.wait()
        raise BridgeError('Bridge interrupted; outcome unknown. Recover with status, never repeat the task.') from exc
    try:
        result = json.loads(stdout.decode('utf-8-sig'))
    except (ValueError, UnicodeError) as exc:
        raise BridgeError(f'Invalid Windows response (exit {process.returncode}).') from exc
    if not result.get('ok'):
        raise BridgeError(result.get('error', 'Windows bridge failed.'), result.get('code', 'action_failed'))
    return result


async def call_backend(action, **fields):
    if not CLIENT:
        raise BridgeError('Set SKYDIVE_WINDOWS_CLIENT to the absolute Windows path of client.ps1.', 'configuration_error')
    return await powershell(['-File', CLIENT], json.dumps({'action': action, **fields}, ensure_ascii=True).encode())


async def ensure_helper():
    try:
        return await call_backend('health')
    except BridgeError as exc:
        if exc.code != 'helper_unavailable':
            raise
    helper = CLIENT.rsplit('\\', 1)[0] + r'\helper.ps1'
    # Encode fixed script and quote the local path as a PowerShell literal.
    literal = helper.replace("'", "''")
    code = """$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
try { Start-Process powershell.exe -Verb RunAs -WindowStyle Minimized -ArgumentList ('-NoProfile -ExecutionPolicy RemoteSigned -File "' + '%s' + '"') | Out-Null
@{ok=$true} | ConvertTo-Json -Compress } catch { @{ok=$false;code='helper_start_failed';error=$_.Exception.Message} | ConvertTo-Json -Compress }
""" % literal
    encoded = base64.b64encode(code.encode('utf-16le')).decode()
    await powershell(['-EncodedCommand', encoded], timeout=65)
    for _ in range(12):
        try:
            return await call_backend('health')
        except BridgeError as exc:
            if exc.code != 'helper_unavailable':
                raise
            await asyncio.sleep(.25)
    raise BridgeError('Administrator helper did not become available.', 'helper_unavailable')

