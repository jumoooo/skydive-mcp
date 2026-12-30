"""Unix-socket client; starts a short-lived helper only for authorized work."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys

from bridge_common import BridgeError
from mac.policy import NATIVE_SECONDS, reply_timeout

ROOT = Path(__file__).resolve().parents[1]
STATE = Path(os.environ.get('SKYDIVE_STATE_DIR', str(Path.home() / '.local/state/skydive-mcp'))).resolve()
SOCKET = STATE / 'mac.sock'
MAX_PACKET = 64 * 1024 * 1024
HELPER_START_SECONDS = NATIVE_SECONDS['terminate'] + 5


async def call_backend(action, **fields):
    if len(os.fsencode(SOCKET)) > 100:
        raise BridgeError('SKYDIVE_STATE_DIR is too long for a macOS Unix socket; use a shorter absolute path.', 'configuration_error')
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_unix_connection(str(SOCKET), limit=MAX_PACKET), 3)
    except (FileNotFoundError, ConnectionRefusedError):
        raise BridgeError('macOS helper is not running.', 'helper_unavailable') from None
    except (OSError, TimeoutError) as exc:
        raise BridgeError('Cannot connect to macOS helper.', 'helper_connection_error') from exc
    try:
        writer.write(json.dumps({'action': action, **fields}).encode() + b'\n')
        await writer.drain()
        response = await asyncio.wait_for(reader.readline(), reply_timeout(action))
        result = json.loads(response)
    except (OSError, TimeoutError, ValueError) as exc:
        raise BridgeError('macOS bridge interrupted; outcome unknown. Inspect status, never resend.') from exc
    finally:
        writer.close()
        await writer.wait_closed()
    if not result.get('ok'):
        raise BridgeError(result.get('error', 'macOS action failed.'), result.get('code', 'action_failed'))
    return result


async def ensure_helper():
    try:
        return await call_backend('health')
    except BridgeError as exc:
        if exc.code != 'helper_unavailable':
            raise
    # No shell, sudo, launch agent, or network listener. The daemon owns its lock.
    process = subprocess.Popen(
        [sys.executable, '-m', 'mac.helper', '--state', str(STATE)], cwd=ROOT,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True, close_fds=True,
    )
    # Restart recovery may spend a full termination timeout on an expired task
    # before opening the socket. Give it time to become reachable.
    for _ in range(HELPER_START_SECONDS * 10):
        await asyncio.sleep(.1)
        try:
            return await call_backend('health')
        except BridgeError as exc:
            if exc.code != 'helper_unavailable':
                raise
        if process.poll() is not None:
            break
    raise BridgeError('macOS helper did not start. Check state-directory permissions and native dependencies.', 'helper_start_failed')
