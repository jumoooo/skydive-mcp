"""macOS supervision and transport tests; no desktop actions."""
import asyncio
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from bridge_common import BridgeError
from mac.helper import Controller, save
from mac.policy import chunks, region, validate_prompt
from mac import bridge, native

TASK = 'a' * 32


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.now = 100.0
        self.calls = []
        self.identity = {'task_id': TASK, 'pid': 123, 'started': '100.000000', 'path': '/Applications/Skydive.app/Contents/MacOS/Skydive', 'owned': True}
        self.fail = None
        self.controller = Controller(self.root, invoke=self.native, clock=lambda: self.now)

    def tearDown(self):
        self.directory.cleanup()

    def native(self, action, **fields):
        self.calls.append((action, fields))
        if action == 'begin':
            save(Path(fields['receipt']), self.identity)
        if action == self.fail:
            raise BridgeError('Outcome uncertain')
        return {'ok': True}

    def begin(self, ttl=30):
        return self.controller.request({'action': 'begin', 'task_id': TASK, 'ttl_seconds': ttl})

    def test_owned_process_is_closed_at_lease_and_identity_is_forwarded(self):
        self.begin()
        self.now = 131
        self.controller.expire()
        self.assertEqual(self.calls[-1][0], 'terminate')
        self.assertEqual(self.calls[-1][1]['session']['pid'], 123)
        self.assertEqual(self.controller.session['cleanup'], 'owned_process_exited')
        self.assertTrue(self.controller.stopping)

    def test_borrowed_process_is_never_terminated(self):
        self.identity['owned'] = False
        self.begin()
        self.now = 131
        self.controller.expire()
        self.assertNotIn('terminate', [action for action, _ in self.calls])
        self.assertEqual(self.controller.session['cleanup'], 'borrowed_process_preserved')

    def test_uncertain_submission_survives_restart_and_cannot_be_resent(self):
        self.begin()
        self.fail = 'run'
        with self.assertRaises(BridgeError):
            self.controller.request({'action': 'run', 'task_id': TASK, 'prompt': 'Open Clock'})
        recovered = Controller(self.root, invoke=self.native, clock=lambda: self.now)
        with self.assertRaises(BridgeError):
            recovered.request({'action': 'run', 'task_id': TASK, 'prompt': 'Open Clock'})
        self.assertEqual(sum(a == 'run' for a, _ in self.calls), 1)
        self.assertEqual(recovered.session['phase'], 'submitted_unknown')

    def test_launch_receipt_allows_cleanup_after_begin_response_is_lost(self):
        self.fail = 'begin'
        with self.assertRaises(BridgeError):
            self.begin()
        recovered = Controller(self.root, invoke=self.native, clock=lambda: self.now)
        self.assertEqual(recovered.session['pid'], 123)
        recovered.close('failed')
        self.assertEqual(self.calls[-1][0], 'terminate')

    def failing_begin(self, attempted):
        def native(action, **fields):
            self.calls.append((action, fields))
            if action == 'begin':
                if attempted:
                    save(Path(fields['receipt']).with_suffix('.attempt'), {})
                raise BridgeError('Native helper failed.')
            return {'ok': True}
        self.controller = Controller(self.root, invoke=native, clock=lambda: self.now)
        with self.assertRaises(BridgeError):
            self.begin()

    def test_begin_failure_before_launch_releases_the_reservation(self):
        self.failing_begin(attempted=False)
        self.controller.request({'action': 'end', 'task_id': TASK, 'reason': 'cancelled'})
        self.assertEqual(self.controller.session['phase'], 'closed')
        self.assertEqual(self.controller.session['cleanup'], 'no_launch_attempted')
        self.assertNotIn('warning', self.controller.session)
        self.assertNotIn('terminate', [a for a, _ in self.calls])

    def test_launch_without_receipt_releases_with_warning_and_never_terminates(self):
        self.failing_begin(attempted=True)
        self.controller.request({'action': 'end', 'task_id': TASK, 'reason': 'cancelled'})
        self.assertEqual(self.controller.session['phase'], 'closed')
        self.assertEqual(self.controller.session['cleanup'], 'launch_unconfirmed')
        self.assertIn('may still be open', self.controller.session['warning'])
        self.assertNotIn('terminate', [a for a, _ in self.calls])

    def test_failed_begin_cannot_be_submitted(self):
        self.failing_begin(attempted=True)
        with self.assertRaises(BridgeError):
            self.controller.request({'action': 'run', 'task_id': TASK, 'prompt': 'Open Clock'})
        self.assertNotIn('run', [a for a, _ in self.calls])

    def test_expired_cleanup_failure_keeps_helper_reachable_and_cancel_can_retry(self):
        self.begin()
        self.now = 131
        self.fail = 'terminate'
        self.controller.enforce_lease()
        self.controller.enforce_lease()  # Retries are spaced out, not made on every loop pass.
        self.assertEqual([a for a, _ in self.calls].count('terminate'), 1)
        self.assertFalse(self.controller.stopping)
        self.assertTrue(self.controller.active())
        health = self.controller.request({'action': 'health'})
        self.assertIn('uncertain', health['session']['cleanup_error'])
        self.fail = None  # The user closed the app, for example.
        self.controller.request({'action': 'end', 'task_id': TASK, 'reason': 'cancelled'})
        self.assertEqual(self.controller.session['cleanup'], 'owned_process_exited')
        self.assertNotIn('cleanup_error', self.controller.session)

    def test_begin_time_budget_fits_the_client_wait(self):
        self.begin(ttl=1800)
        spent = sum(fields['timeout'] for action, fields in self.calls if action in ('preflight', 'begin', 'prepare'))
        self.assertLess(spent, bridge.reply_timeout('begin'))
        self.controller.request({'action': 'inspect', 'task_id': TASK})
        self.assertLess(self.calls[-1][1]['timeout'], bridge.reply_timeout('inspect'))

    def test_native_timeout_cannot_extend_the_lease(self):
        self.begin()
        self.now = 129
        self.controller.request({'action': 'inspect', 'task_id': TASK})
        self.assertEqual(self.calls[-1][1]['timeout'], 1)

    def test_failed_termination_keeps_reservation(self):
        self.begin()
        self.fail = 'terminate'
        with self.assertRaises(BridgeError):
            self.controller.close('failed')
        self.assertEqual(self.controller.session['phase'], 'closing')
        self.assertTrue(self.controller.active())

    def test_wrong_task_and_active_shutdown_do_not_reach_native(self):
        self.begin()
        count = len(self.calls)
        for request in ({'action': 'end', 'task_id': 'b' * 32}, {'action': 'shutdown'}, {'action': 'begin', 'task_id': 'b' * 32}):
            with self.assertRaises(BridgeError):
                self.controller.request(request)
        self.assertEqual(len(self.calls), count)

    def test_invalid_prompt_does_not_change_ready_state(self):
        self.begin()
        with self.assertRaises(BridgeError):
            self.controller.request({'action': 'run', 'task_id': TASK, 'prompt': 'line1\nline2'})
        self.assertEqual(self.controller.session['phase'], 'ready')


class PolicyTests(unittest.TestCase):
    def test_unicode_chunking_preserves_surrogate_pairs_and_combining_marks(self):
        text = ('한글😀e\u0301\u200d' * 20)
        pieces = list(chunks(text))
        self.assertEqual(''.join(pieces), text)
        self.assertTrue(all(len(s.encode('utf-16-le')) // 2 <= 20 for s in pieces))

    def test_prompt_limits_count_utf16_and_reject_control_characters(self):
        validate_prompt('😀' * 250)
        validate_prompt('한국어 테스트')
        for text in ('😀' * 251, 'a' * 501, '', '  ', 'a\nb', 'a\rb', 'a\tb', 'a\x00b', 'a\u2028b'):
            with self.assertRaises(BridgeError):
                validate_prompt(text)

    def test_region_handles_negative_origins_and_retina_limits_without_expansion(self):
        displays = [{'left': -2000, 'top': 0, 'width': 2000, 'height': 1000, 'scale': 2}]
        self.assertEqual(region({'left': -1800, 'top': 10, 'width': 100, 'height': 100}, displays), displays[0])
        for rect in ({'left': -10, 'top': 0, 'width': 20, 'height': 10},
                     {'left': -2000, 'top': 0, 'width': 0, 'height': 10},
                     {'left': float('nan'), 'top': 0, 'width': 1, 'height': 1}):
            with self.assertRaises(BridgeError):
                region(rect, displays)
        with self.assertRaises(BridgeError):
            region({'left': 0, 'top': 0, 'width': 5000, 'height': 100},
                   [{'left': 0, 'top': 0, 'width': 6000, 'height': 2000, 'scale': 2}])


class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_helper_is_standby_and_status_does_not_spawn(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(bridge, 'SOCKET', Path(folder) / 'absent.sock'), patch.object(bridge.subprocess, 'Popen') as spawn:
            with self.assertRaises(BridgeError) as error:
                await bridge.call_backend('health')
            self.assertEqual(error.exception.code, 'helper_unavailable')
            spawn.assert_not_called()

    async def test_native_error_survives_actual_unix_socket_roundtrip(self):
        received = []
        async def respond(reader, writer):
            received.append(json.loads(await reader.readline()))
            writer.write(b'{"ok":false,"code":"accessibility_required","error":"Grant Accessibility"}\n')
            await writer.drain()
            writer.close()
            await writer.wait_closed()
        with tempfile.TemporaryDirectory() as folder:
            endpoint = Path(folder) / 'test.sock'
            listener = await asyncio.start_unix_server(respond, path=str(endpoint))
            try:
                with patch.object(bridge, 'SOCKET', endpoint):
                    with self.assertRaises(BridgeError) as error:
                        await bridge.call_backend('inspect', task_id=TASK)
                    self.assertEqual(error.exception.code, 'accessibility_required')
                self.assertEqual(received, [{'action': 'inspect', 'task_id': TASK}])
            finally:
                listener.close()
                await listener.wait_closed()


class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_ensure_helper_waits_for_expired_session_cleanup_during_startup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            save(root / 'mac-session.json', {'task_id': TASK, 'phase': 'ready', 'owned': True,
                                             'pid': 123, 'expires_epoch': 1})
            code = '''import sys, time
from unittest.mock import patch
from mac import helper
original = helper.Controller
def invoke(*args, **kwargs):
    time.sleep(5)
    return {'ok': True}
with patch.object(helper, 'Controller', lambda root: original(root, invoke=invoke)):
    helper.serve(sys.argv[1])
'''
            processes = []
            popen = subprocess.Popen
            def spawn(arguments, **kwargs):
                process = popen([sys.executable, '-c', code, folder], **kwargs)
                processes.append(process)
                return process
            with patch.object(bridge, 'STATE', root), patch.object(bridge, 'SOCKET', root / 'mac.sock'), \
                    patch.object(bridge.subprocess, 'Popen', spawn):
                try:
                    health = await bridge.ensure_helper()
                    self.assertEqual(health['session']['phase'], 'closed')
                    self.assertEqual(len(processes), 1)
                    await bridge.call_backend('shutdown')
                    self.assertEqual(processes[0].wait(5), 0)
                finally:
                    for process in processes:
                        if process.poll() is None:
                            process.kill()
                        process.wait()

    async def test_unused_helper_exits_without_launching_an_app(self):
        with tempfile.TemporaryDirectory() as folder:
            code = '''import sys
from mac import helper
helper.IDLE_SECONDS = 0.15
helper.serve(sys.argv[1])
'''
            process = await asyncio.create_subprocess_exec(sys.executable, '-c', code, folder, cwd=bridge.ROOT,
                                                           stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            try:
                _, error = await asyncio.wait_for(process.communicate(), 5)
                self.assertEqual(process.returncode, 0, error.decode())
                self.assertFalse((Path(folder) / 'mac.sock').exists())
                self.assertFalse((Path(folder) / 'mac-session.json').exists())
            finally:
                if process.returncode is None:
                    process.kill()
                    await process.wait()

    async def test_old_helper_keeps_active_lease_and_failed_cleanup_reachable(self):
        for expired in (False, True):
            with self.subTest(expired=expired), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                import time
                save(root / 'mac-session.json', {'task_id': TASK, 'phase': 'ready', 'owned': True,
                                                 'pid': 123, 'expires_epoch': time.time() + (-1 if expired else 60)})
                # Simulate a helper older than 30 minutes, without a desktop or a long wait.
                code = '''import sys
from unittest.mock import patch
from mac import helper
from bridge_common import BridgeError
clock = iter([0.0])
def invoke(*args, **kwargs):
    raise BridgeError('termination unavailable')
original = helper.Controller
with patch.object(helper, 'Controller', lambda root: original(root, invoke=invoke)), \\
     patch.object(helper.time, 'monotonic', lambda: next(clock, 1801.0)):
    helper.serve(sys.argv[1])
'''
                process = subprocess.Popen([sys.executable, '-c', code, folder], cwd=bridge.ROOT,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                try:
                    for _ in range(100):
                        if (root / 'mac.sock').exists() or process.poll() is not None:
                            break
                        await asyncio.sleep(.02)
                    await asyncio.sleep(.35)
                    self.assertIsNone(process.poll(), 'Helper abandoned an active task at its own lifetime limit.')
                    with patch.object(bridge, 'SOCKET', root / 'mac.sock'):
                        health = await bridge.call_backend('health')
                    self.assertEqual(health['session']['task_id'], TASK)
                    if expired:
                        self.assertIn('cleanup_error', health['session'])
                finally:
                    if process.poll() is None:
                        process.kill()
                    process.communicate(timeout=5)

    async def test_cancel_succeeds_through_a_new_helper_after_expiry_without_receipt(self):
        import server
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            save(root / 'mac-session.json', {'task_id': TASK, 'phase': 'starting', 'owned': None,
                                             'expires_epoch': 1, 'launch_attempted': True})
            store = server.Store(root)
            store.save({'task_id': TASK, 'phase': 'needs_review', 'submission_attempted': False})
            helper = subprocess.Popen([sys.executable, '-m', 'mac.helper', '--state', folder], cwd=bridge.ROOT,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                for _ in range(100):
                    if (root / 'mac.sock').exists():
                        break
                    await asyncio.sleep(.05)
                await asyncio.sleep(.6)  # A helper that quits after recovery would be gone by now.
                self.assertIsNone(helper.poll(), 'Helper exited before anyone could reach it.')
                with patch.object(bridge, 'SOCKET', root / 'mac.sock'), patch.object(server, 'store', store), \
                        patch.object(server, 'ensure_helper', lambda: bridge.call_backend('health')), \
                        patch.object(server, 'call_backend', bridge.call_backend):
                    result = await server.skydive_cancel(TASK)
                self.assertTrue(result['ok'], result)
                self.assertEqual(result['task']['cleanup']['cleanup'], 'launch_unconfirmed')
                self.assertIsNone(store.read())
                self.assertEqual(helper.wait(5), 0)
            finally:
                if helper.poll() is None:
                    helper.kill()
                    helper.wait()


@unittest.skipUnless(sys.platform == 'darwin', 'Requires native macOS frameworks')
class NativeBindingTests(unittest.TestCase):
    def test_native_api_bindings_without_permissions_or_desktop_mutations(self):
        native.frameworks()
        self.assertIsNotNone(native.signing_requirement())
        for module, names in (
            (native.AX, ['AXIsProcessTrusted', 'AXUIElementCopyAttributeValue', 'AXUIElementSetMessagingTimeout', 'AXUIElementCreateSystemWide']),
            (native.Quartz, ['CGPreflightPostEventAccess', 'CGPreflightScreenCaptureAccess', 'CGEventPostToPid', 'CGGetActiveDisplayList']),
            (native.Security, ['SecCodeCopyGuestWithAttributes', 'SecCodeCheckValidity', 'SecStaticCodeCheckValidity']),
        ):
            for name in names:
                self.assertTrue(callable(getattr(module, name)))
        event = native.Quartz.CGEventCreateKeyboardEvent(None, 0, True)
        self.assertIsNotNone(event)
        # Build an event but NEVER post it. Checks the PyObjC UTF-16 binding.
        native.Quartz.CGEventKeyboardSetUnicodeString(event, 4, 'a😀b')

class NativeGuardTests(unittest.TestCase):
    def test_reused_pid_cannot_be_terminated(self):
        appkit = MagicMock()
        app = appkit.NSRunningApplication.runningApplicationWithProcessIdentifier_.return_value
        app.isTerminated.return_value = False
        session = {'pid': 123, 'started': 'old', 'path': '/Skydive'}
        with patch.object(native, 'AppKit', appkit, create=True), patch.object(native, 'identity', return_value={**session, 'started': 'new'}), patch.object(native, 'trusted') as trusted:
            with self.assertRaises(BridgeError):
                native.dispatch({'action': 'terminate', 'session': session})
            app.terminate.assert_not_called()
            app.forceTerminate.assert_not_called()
            trusted.assert_not_called()

    def test_missing_menu_enabled_attribute_is_unknown_not_idle(self):
        composer = native.Composer.__new__(native.Composer)
        with patch.object(composer, 'menu', return_value=object()), patch.object(native, 'attr', return_value=None):
            self.assertIsNone(composer.enabled('Stop Skydive'))
            self.assertFalse(composer.idle())

    def test_existing_draft_is_not_overwritten_or_submitted(self):
        composer = native.Composer.__new__(native.Composer)
        quartz = MagicMock()
        quartz.CGPreflightPostEventAccess.return_value = True
        with patch.object(native, 'Quartz', quartz, create=True), patch.object(composer, 'idle', return_value=True), patch.object(composer, 'field', return_value=object()), patch.object(native, 'attr', return_value='user draft'), patch.object(composer, 'post') as post:
            with self.assertRaises(BridgeError):
                composer.submit('Open Clock')
            post.assert_not_called()

class NativeTimingTests(unittest.TestCase):
    """Simulated Apple APIs and clock. Nothing here proves behaviour on a real Mac."""
    def setUp(self):
        self.now = 0.0
        self.ax = MagicMock(kAXErrorAttributeUnsupported=-25205, kAXErrorNoValue=-25212, kAXErrorCannotComplete=-25204)
        self.quartz = MagicMock()
        self.appkit = MagicMock()
        patches = [patch.object(native, 'AX', self.ax, create=True), patch.object(native, 'Quartz', self.quartz, create=True),
                   patch.object(native, 'AppKit', self.appkit, create=True), patch.object(native, 'CoreFoundation', MagicMock(), create=True),
                   patch.object(native, 'pause', self.advance), patch.object(native.time, 'monotonic', lambda: self.now)]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)

    def advance(self, seconds):
        self.now += seconds

    def composer(self, owned=True):
        composer = native.Composer.__new__(native.Composer)
        composer.session, composer.app, composer.root = {'pid': 1, 'owned': owned}, MagicMock(), object()
        return composer

    def test_transient_ax_error_is_retried(self):
        self.ax.AXUIElementCopyAttributeValue.side_effect = [(-25204, None), (-25204, None), (0, 'value')]
        self.assertEqual(native.attr(object(), 'AXValue'), 'value')

    def test_persistent_and_other_ax_errors_fail_after_bounded_reads(self):
        for code, reads in ((-25204, 3), (-25202, 1)):
            self.ax.AXUIElementCopyAttributeValue.reset_mock()
            self.ax.AXUIElementCopyAttributeValue.return_value = (code, None)
            with self.assertRaises(BridgeError):
                native.attr(object(), 'AXValue')
            self.assertEqual(self.ax.AXUIElementCopyAttributeValue.call_count, reads)

    def test_prepare_waits_for_launch_and_retries_reads_only_until_its_deadline(self):
        composer = self.composer()
        composer.app.isFinishedLaunching.side_effect = lambda: self.now >= 3
        def read(*_):
            self.assertGreaterEqual(self.now, 3)
            return (-25204, None)
        self.ax.AXUIElementCopyAttributeValue.side_effect = read
        with patch.object(native, 'target'), self.assertRaises(BridgeError):
            composer.prepare()
        self.assertGreater(self.now, 10)
        self.assertLess(self.now, 20)
        # The longer startup allowance must not leak into later reads.
        self.ax.AXUIElementCopyAttributeValue.reset_mock()
        with self.assertRaises(BridgeError):
            native.attr(object(), 'AXValue')
        self.assertEqual(self.ax.AXUIElementCopyAttributeValue.call_count, 3)

    def submit(self, idle_after, change_at=None):
        composer, typed = self.composer(), []
        self.quartz.CGPreflightPostEventAccess.return_value = True
        self.quartz.CGEventSourceFlagsState.return_value = 0
        for name in ('Shift', 'Control', 'Alternate', 'Command'):
            setattr(self.quartz, 'kCGEventFlagMask' + name, 1)
        def value(*_):
            if change_at is not None and self.now >= change_at:
                return 'edited by user'
            return ''.join(typed)
        def post(key, text):
            if key == 36:
                self.returns.append(self.now)
            else:
                typed.append(text)
        self.returns = []
        with patch.object(native, 'target'), patch.object(native, 'attr', value), patch.object(composer, 'focused', return_value=True), \
                patch.object(composer, 'field', return_value=object()), patch.object(composer, 'post', post), \
                patch.object(composer, 'idle', lambda: not typed or self.now >= idle_after):
            return composer.submit('Open Clock')

    def test_submit_waits_for_idle_after_typing_and_sends_one_return(self):
        self.submit(idle_after=4)
        self.assertEqual(len(self.returns), 1)
        self.assertGreaterEqual(self.returns[0], 4)

    def test_submit_gives_up_when_idle_never_returns_without_pressing_return(self):
        with self.assertRaises(BridgeError):
            self.submit(idle_after=1000)
        self.assertEqual(self.returns, [])
        self.assertGreater(self.now, 9)
        self.assertLess(self.now, 13)

    def test_draft_change_while_waiting_for_idle_stops_the_submission(self):
        with self.assertRaises(BridgeError):
            self.submit(idle_after=5, change_at=2)
        self.assertEqual(self.returns, [])
        self.assertLess(self.now, 3)

    def test_missing_screen_recording_permission_fails_preflight(self):
        self.quartz.CGPreflightScreenCaptureAccess.return_value = False
        with patch.object(native, 'Security', MagicMock(), create=True), patch.object(native, 'running', return_value=[]), \
                patch.object(native, 'signing_requirement'), self.assertRaises(BridgeError) as error:
            native.preflight()
        self.assertEqual(error.exception.code, 'screen_recording_required')

    def test_launch_attempt_is_recorded_before_launch_services_is_called(self):
        with tempfile.TemporaryDirectory() as folder:
            receipt = Path(folder) / 'mac-launch-x.json'
            seen = []
            def launch(*_):
                seen.append(receipt.with_suffix('.attempt').exists())
                return None, 'error'
            self.appkit.NSWorkspace.sharedWorkspace.return_value.launchApplicationAtURL_options_configuration_error_ = launch
            with patch.object(native, 'preflight'), patch.object(native, 'running', return_value=[]), self.assertRaises(BridgeError):
                native.begin({'receipt': str(receipt), 'session': {'task_id': TASK}})
            self.assertEqual(seen, [True])
            self.assertFalse(receipt.exists())

    def window_bounds(self, value):
        self.quartz.kCGWindowLayer, self.quartz.kCGWindowOwnerPID, self.quartz.kCGWindowNumber = 'layer', 'pid', 'number'
        self.quartz.kCGWindowBounds, self.quartz.kCGWindowName, self.quartz.kCGWindowOwnerName = 'bounds', 'name', 'owner'
        self.quartz.CGWindowListCopyWindowInfo.return_value = [
            {'layer': 0, 'pid': 1, 'number': 2, 'bounds': {'X': value, 'Y': value, 'Width': PyObjCFloat(100), 'Height': PyObjCFloat(50)}}]
        app = self.appkit.NSRunningApplication.runningApplicationWithProcessIdentifier_.return_value
        app.isTerminated.return_value = False
        with patch.object(native, 'identity', return_value={'started': '1'}):
            return native.window_list()[0]['bounds']

    def test_float_subclass_window_bounds_are_accepted_for_capture(self):
        display = {'left': 0, 'top': 0, 'width': 1000, 'height': 800, 'scale': 2}
        self.assertEqual(region(self.window_bounds(PyObjCFloat(10)), [display]), display)

    def test_bool_and_non_finite_native_bounds_are_rejected(self):
        for value in (True, float('nan'), float('inf')):
            with self.assertRaises(BridgeError):
                self.window_bounds(value)
            with self.assertRaises(BridgeError):
                region({'left': value, 'top': 0, 'width': 1, 'height': 1}, [])


class PyObjCFloat(float):
    """Same shape as objc.OC_PythonFloat, which CGWindowListCopyWindowInfo returns."""


if __name__ == '__main__':
    unittest.main()
