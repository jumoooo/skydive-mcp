"""macOS supervision and transport tests; no desktop actions."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from bridge_common import BridgeError
from mac.helper import Controller, save
from mac.policy import chunks, region, validate_prompt
from mac import bridge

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

    def begin(self):
        return self.controller.request({'action': 'begin', 'task_id': TASK, 'ttl_seconds': 30})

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

    def test_no_receipt_does_not_claim_cleanup_or_terminate_an_unknown_app(self):
        self.controller.session = {'task_id': TASK, 'phase': 'starting', 'launch_attempted': True, 'expires_epoch': 130, 'owned': None}
        self.controller.persist()
        with self.assertRaises(BridgeError):
            self.controller.close('failed')
        self.assertEqual(self.calls, [])
        self.assertNotEqual(self.controller.session['phase'], 'closed')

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


@unittest.skipUnless(sys.platform == 'darwin', 'Requires native macOS frameworks')
class NativeBindingTests(unittest.TestCase):
    def test_native_api_bindings_without_permissions_or_desktop_mutations(self):
        from mac import native
        native.frameworks()
        self.assertIsNotNone(native.signing_requirement())
        for module, names in (
            (native.AX, ['AXIsProcessTrusted', 'AXUIElementCopyAttributeValue', 'AXUIElementSetMessagingTimeout']),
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
        from mac import native
        from unittest.mock import MagicMock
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
        from mac import native
        composer = native.Composer.__new__(native.Composer)
        with patch.object(composer, 'menu', return_value=object()), patch.object(native, 'attr', return_value=None):
            self.assertIsNone(composer.enabled('Stop Skydive'))
            self.assertFalse(composer.idle())

    def test_existing_draft_is_not_overwritten_or_submitted(self):
        from mac import native
        from unittest.mock import MagicMock
        composer = native.Composer.__new__(native.Composer)
        quartz = MagicMock()
        quartz.CGPreflightPostEventAccess.return_value = True
        with patch.object(native, 'Quartz', quartz, create=True), patch.object(composer, 'idle', return_value=True), patch.object(composer, 'field', return_value=object()), patch.object(native, 'attr', return_value='user draft'), patch.object(composer, 'post') as post:
            with self.assertRaises(BridgeError):
                composer.submit('Open Clock')
            post.assert_not_called()


if __name__ == '__main__':
    unittest.main()
