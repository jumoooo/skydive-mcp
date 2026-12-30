"""Private per-user supervisor. Native calls are bounded by the task lease.

The MCP process may exit without stopping this helper. A durable launch receipt
lets recovery identify an app even if the caller disconnects during startup.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time

from bridge_common import BridgeError
from mac.policy import NATIVE_DEFAULT, NATIVE_SECONDS
from state_files import save_json as save

ROOT = Path(__file__).resolve().parents[1]
MAX_REQUEST = 128 * 1024
CLEANUP_RETRY_SECONDS = 30
IDLE_SECONDS = 60


def native(action, timeout=20, **fields):
    # The supervisor owns temporary images and the native process group, so a
    # timeout also cleans a child screencapture process and its temporary output.
    with tempfile.TemporaryDirectory(prefix='skydive-native-') as temporary:
        process = subprocess.Popen(
            [sys.executable, '-m', 'mac.native'], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT,
            env={**os.environ, 'SKYDIVE_NATIVE_TMP': temporary}, start_new_session=True,
        )
        try:
            output, _ = process.communicate(json.dumps({'action': action, **fields}), timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.communicate()
            raise BridgeError('Native action timed out; outcome unknown. Never resend.') from exc
    try:
        data = json.loads(output)
    except ValueError as exc:
        raise BridgeError('Native helper failed. Check macOS dependencies and permissions.', 'native_failed') from exc
    if not data.get('ok'):
        raise BridgeError(data.get('error', 'Native action failed'), data.get('code', 'native_failed'))
    return data


class Controller:
    def __init__(self, root, invoke=native, clock=time.time):
        self.root, self.invoke, self.clock = Path(root), invoke, clock
        self.path = self.root / 'mac-session.json'
        self.session = json.loads(self.path.read_text()) if self.path.exists() else None
        self.stopping = False
        self.cleanup_retry_at = 0
        self.recover_receipt()

    def persist(self):
        save(self.path, self.session)

    def active(self):
        return bool(self.session and self.session['phase'] != 'closed')

    def receipt(self):
        return self.root / ('mac-launch-' + self.session['task_id'] + '.json')

    def recover_receipt(self):
        if not self.session or self.session.get('pid'):
            return
        receipt = self.receipt()
        if receipt.exists():
            identity = json.loads(receipt.read_text())
            if identity.get('task_id') != self.session['task_id']:
                raise BridgeError('Launch receipt does not match the reservation.')
            self.session.update({k: identity[k] for k in ('pid', 'started', 'path', 'owned')})
            self.persist()

    def close(self, reason):
        if not self.active():
            return
        self.recover_receipt()
        self.session['phase'] = 'closing'
        self.persist()
        if self.session.get('owned') is True:
            self.invoke('terminate', session=self.session, timeout=NATIVE_SECONDS['terminate'])
            cleanup = 'owned_process_exited'
        elif self.session.get('owned') is False:
            cleanup = 'borrowed_process_preserved'
        elif not self.session.get('launch_attempted'):
            cleanup = 'no_launch_attempted'
        else:
            # Without a receipt the session never became ready, so nothing was submitted.
            # No process can be proven ours: terminate none, and say so.
            cleanup = 'launch_unconfirmed'
            self.session['warning'] = ('Skydive may still be open: a launch was attempted but not confirmed. '
                                       'No app was terminated and nothing was submitted. Check the Mac and close Skydive yourself if needed.')
        self.session.pop('cleanup_error', None)
        self.session.update(phase='closed', cleanup=cleanup, end_reason=reason)
        self.persist()

    def expire(self):
        if self.active() and self.clock() >= self.session['expires_epoch']:
            self.close('lease_expired')
            self.stopping = True

    def enforce_lease(self):
        # A failed cleanup must not stop the helper: finish/cancel needs it to retry.
        if self.clock() < self.cleanup_retry_at:
            return
        try:
            self.expire()
        except BridgeError as exc:
            self.session['cleanup_error'] = str(exc)
            self.persist()
            self.cleanup_retry_at = self.clock() + CLEANUP_RETRY_SECONDS

    def bounded(self, action, **fields):
        remaining = self.session['expires_epoch'] - self.clock()
        if remaining <= 0:
            self.expire()
            raise BridgeError('Task lease expired.', 'lease_expired')
        return self.invoke(action, session=self.session, timeout=min(NATIVE_SECONDS.get(action, NATIVE_DEFAULT), remaining), **fields)

    def request(self, request):
        action = request.get('action')
        if action not in ('health', 'end'):  # These must work while an expired cleanup is failing.
            self.expire()
        if action == 'health':
            return {'ok': True, 'status': 'ready', 'protocol': 1, 'session': self.session, 'platform': 'macos', 'experimental': True}
        if action == 'shutdown':
            if self.active():
                raise BridgeError('Cannot stop the helper while a task remains active.')
            self.stopping = True
            return {'ok': True}
        if action == 'begin':
            if self.active():
                raise BridgeError('Another Skydive task is reserved.')
            task_id, ttl = request.get('task_id', ''), request.get('ttl_seconds', 300)
            if not re.fullmatch('[a-f0-9]{32}', task_id) or type(ttl) is not int or not 30 <= ttl <= 1800:
                raise BridgeError('Invalid task ID or lease.')
            # Permission and app-identity checks do not launch anything.
            self.invoke('preflight', reuse_existing=request.get('reuse_existing') is True, timeout=NATIVE_SECONDS['preflight'])
            self.session = {'task_id': task_id, 'phase': 'starting', 'owned': None,
                            'expires_epoch': self.clock() + ttl, 'launch_attempted': True}
            self.persist()
            receipt = self.receipt()
            try:
                self.bounded('begin', reuse_existing=request.get('reuse_existing') is True, receipt=str(receipt))
            except BridgeError:
                # The native process has ended. It records an attempt before it launches,
                # so no record means that nothing was launched.
                if self.active() and not receipt.with_suffix('.attempt').exists():
                    self.session['launch_attempted'] = False
                    self.persist()
                raise
            finally:
                self.recover_receipt()
            if not self.session.get('pid'):
                raise BridgeError('No launch receipt; inspect before retrying.')
            self.bounded('prepare')
            self.session['phase'] = 'ready'
            self.persist()
            return {'ok': True, 'session': self.session}
        if not self.session or request.get('task_id') != self.session['task_id']:
            raise BridgeError('No matching active Skydive reservation.')
        if action == 'end':
            self.close(request.get('reason', 'finished'))
            return {'ok': True, 'session': self.session}
        if not self.active():
            raise BridgeError('Task already closed.')
        if action == 'run':
            if self.session['phase'] != 'ready':
                raise BridgeError('Submission already attempted or session not ready. Never resend.')
            prompt = request.get('prompt', '')
            from mac.policy import validate_prompt
            validate_prompt(prompt)
            self.session['phase'] = 'submitted_unknown'
            self.persist()  # Never reset this to ready after an uncertain response.
            return self.bounded('run', prompt=prompt)
        if action in ('inspect', 'capture_targets', 'capture'):
            return self.bounded(action, **{k: v for k, v in request.items() if k not in ('action', 'task_id')})
        raise BridgeError('Unsupported macOS helper action.')


def serve(root):
    os.umask(0o077)
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    info = root.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise BridgeError('State directory must belong to this user and have mode 0700.')
    endpoint = root / 'mac.sock'
    with (root / 'mac-helper.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if endpoint.exists():
            if not stat.S_ISSOCK(endpoint.lstat().st_mode):
                raise BridgeError('Refusing to replace a non-socket state file.')
            endpoint.unlink()
        controller = Controller(root)
        controller.enforce_lease()
        controller.stopping = False  # Stay reachable so the caller can read a recovery result.
        last_request = time.monotonic()
        with socket.socket(socket.AF_UNIX) as listener:
            listener.bind(str(endpoint))
            listener.listen(4)
            listener.settimeout(.25)
            try:
                while not controller.stopping:
                    controller.enforce_lease()
                    if controller.stopping:
                        break
                    # An idle helper may stop, but its age must never shorten a
                    # task lease or abandon a failed cleanup that needs retrying.
                    if not controller.active() and time.monotonic() - last_request >= IDLE_SECONDS:
                        break
                    try:
                        connection, _ = listener.accept()
                    except socket.timeout:
                        continue
                    with connection:
                        connection.settimeout(2)
                        try:
                            stream = connection.makefile('rb')
                            packet = stream.readline(MAX_REQUEST + 1)
                            if len(packet) > MAX_REQUEST or not packet.endswith(b'\n'):
                                raise BridgeError('Invalid request frame.')
                            request = json.loads(packet)
                            if not isinstance(request, dict):
                                raise BridgeError('Expected request object.')
                            result = controller.request(request)
                        except Exception as exc:
                            result = {'ok': False, 'error': str(exc), 'code': getattr(exc, 'code', 'action_failed')}
                        try:
                            connection.settimeout(5)
                            connection.sendall(json.dumps(result).encode() + b'\n')
                        except OSError:
                            pass  # Caller gone: retain state and enforce the lease.
                        last_request = time.monotonic()
            finally:
                try:
                    controller.close('helper_exit')
                finally:
                    endpoint.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--state', required=True)
    serve(parser.parse_args().state)
