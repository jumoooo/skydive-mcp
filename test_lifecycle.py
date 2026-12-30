"""Deterministic boundary tests; never control a live desktop."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import server as bridge
from mcp.server.mcpserver.exceptions import ToolError


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = bridge.Store(self.temp.name)
        self.store_patch = patch.object(bridge, 'store', self.store)
        self.store_patch.start()

    def tearDown(self):
        self.store_patch.stop()
        self.temp.cleanup()

    async def test_uncertain_submission_keeps_reservation_and_prevents_duplicate(self):
        async def windows(action, **fields):
            if action == 'begin':
                return {'session': {'task_id': fields['task_id'], 'owned': True}}
            if action == 'run':
                persisted = self.store.read()
                self.assertTrue(persisted['submission_attempted'])
                raise bridge.BridgeError('timeout')
            self.fail(action)
        with patch.object(bridge, 'ensure_helper', AsyncMock()), patch.object(bridge, 'call_backend', windows):
            result = await bridge.skydive_run('authorized test')
            self.assertFalse(result['ok'])
            self.assertEqual(self.store.read()['phase'], 'needs_review')
            with self.assertRaises(ToolError):
                await bridge.skydive_run('authorized test')

    async def test_wrong_id_never_reaches_windows(self):
        self.store.save({'task_id': 'correct'})
        call = AsyncMock()
        with patch.object(bridge, 'call_backend', call):
            with self.assertRaises(ToolError):
                await bridge.skydive_cancel('wrong')
        call.assert_not_called()

    async def test_missing_remote_after_delivery_is_not_fake_cleanup(self):
        self.store.save({'task_id': 'a', 'phase': 'needs_review', 'submission_attempted': True})
        with patch.object(bridge, 'ensure_helper', AsyncMock(return_value={'session': None})):
            result = await bridge.skydive_cancel('a')
        self.assertFalse(result['ok'])
        self.assertIsNotNone(self.store.read())

    async def test_finish_records_client_evidence_and_retains_cleanup_failure(self):
        task = {'task_id': 'a', 'phase': 'submitted_unknown', 'session': {'owned': False}}
        self.store.save(task)
        async def windows(action, **fields):
            if action == 'end':
                return {'session': {'task_id': 'a', 'phase': 'closed', 'cleanup': 'borrowed_process_preserved'}}
            raise bridge.BridgeError('shutdown timeout')
        with patch.object(bridge, 'ensure_helper', AsyncMock(return_value={'session': {'task_id':'a','phase':'submitted_unknown'}})), patch.object(bridge, 'call_backend', windows):
            result = await bridge.skydive_finish('a', 'verified', 'Observed expected text in screenshot')
        self.assertTrue(result['ok'])
        self.assertIsNone(self.store.read())
        saved = json.loads((self.store.root / 'a.json').read_text())
        self.assertEqual(saved['verified_by'], 'calling_agent')
        self.assertEqual(saved['helper_cleanup'], 'shutdown timeout')
        self.assertEqual(saved['cleanup']['cleanup'], 'borrowed_process_preserved')

    async def test_absent_helper_is_standby_only_without_reserved_task(self):
        unavailable = AsyncMock(side_effect=bridge.BridgeError('connect timeout', 'helper_unavailable'))
        with patch.object(bridge, 'call_backend', unavailable):
            result = await bridge.skydive_status()
            self.assertEqual(result['helper']['status'], 'standby')
            self.assertNotIn('error', result['helper'])
            self.store.save({'task_id': 'a', 'phase': 'submitted_unknown'})
            result = await bridge.skydive_status()
            self.assertEqual(result['helper']['status'], 'unavailable_with_task')

    async def test_real_connection_errors_are_not_hidden_as_standby(self):
        for code in ('helper_connection_error', 'outcome_unknown'):
            with patch.object(bridge, 'call_backend', AsyncMock(side_effect=bridge.BridgeError('failure', code))):
                result = await bridge.skydive_status()
                self.assertEqual(result['helper']['status'], 'error')
                self.assertEqual(result['helper']['code'], code)

    async def test_default_observation_never_captures_or_saves_an_image(self):
        self.store.save({'task_id': 'a', 'observations': []})
        async def windows(action, **fields):
            if action == 'inspect': return {'ok': True, 'nodes': []}
            if action == 'capture_targets': return {'windows': [{'title': 'Notepad'}], 'coordinate_space': 'physical_screen_pixels'}
            self.fail('Unexpected capture: ' + action)
        with patch.object(bridge, 'ensure_helper', AsyncMock()), patch.object(bridge, 'call_backend', windows):
            result = await bridge.skydive_observe('a')
        self.assertFalse(result.is_error)
        self.assertEqual(result.structured_content['capture']['status'], 'selection_required')
        self.assertFalse(any(c.type == 'image' for c in result.content))
        self.assertEqual(list(self.store.root.glob('*.jpg')), [])

    async def test_selection_message_names_the_platform_region_unit(self):
        for space, expected in (('physical_screen_pixels', 'physical-pixel region'), ('macos_screen_points', 'screen-point region')):
            self.store.save({'task_id': 'a', 'observations': []})
            async def backend(action, **fields):
                return {'ok': True, 'nodes': []} if action == 'inspect' else {'windows': [], 'coordinate_space': space}
            with patch.object(bridge, 'ensure_helper', AsyncMock()), patch.object(bridge, 'call_backend', backend):
                result = await bridge.skydive_observe('a')
            self.assertIn(expected, result.structured_content['capture']['message'])

    async def test_region_is_explicit_and_not_expanded(self):
        self.store.save({'task_id': 'a', 'observations': []})
        async def windows(action, **fields):
            if action == 'inspect': return {'ok': True, 'nodes': []}
            self.assertEqual(action, 'capture')
            self.assertEqual(fields['capture_mode'], 'region')
            self.assertEqual(fields['region'], {'left': -2500, 'top': 100, 'width': 320, 'height': 160})
            return {'ok': True, 'image': 'dGVzdA==', 'mime_type': 'image/jpeg'}
        region = bridge.CaptureRegion(left=-2500, top=100, width=320, height=160)
        with patch.object(bridge, 'ensure_helper', AsyncMock()), patch.object(bridge, 'call_backend', windows):
            result = await bridge.skydive_observe('a', capture_mode='region', region=region)
        self.assertTrue(any(c.type == 'image' for c in result.content))

    async def test_failed_window_capture_never_falls_back_to_monitor(self):
        self.store.save({'task_id': 'a', 'observations': []})
        calls = []
        async def windows(action, **fields):
            calls.append((action, fields))
            if action == 'inspect': return {'ok': True, 'nodes': []}
            raise bridge.BridgeError('Selected window changed')
        with patch.object(bridge, 'ensure_helper', AsyncMock()), patch.object(bridge, 'call_backend', windows):
            result = await bridge.skydive_observe('a', window=bridge.WindowTarget(handle=5, pid=10, started='time'))
        self.assertTrue(result.is_error)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[-1][1]['capture_mode'], 'window')
        self.assertEqual(list(self.store.root.glob('*.jpg')), [])

    async def test_capture_validation_before_any_windows_request(self):
        call = AsyncMock()
        with patch.object(bridge, 'call_backend', call):
            with self.assertRaises(ToolError):
                await bridge.skydive_observe('a', capture_mode='region')
        call.assert_not_called()
        for width, height in ((0, 10), (-1, 10), (8193, 1), (8192, 8192)):
            with self.assertRaises(ValueError):
                bridge.CaptureRegion(left=0, top=0, width=width, height=height)

    async def test_shared_lock_excludes_another_process(self):
        with self.store.lock():
            code = '''import sys
from server import Store
from mcp.server.mcpserver.exceptions import ToolError
try:
 with Store(sys.argv[1]).lock(): pass
except ToolError: sys.exit(0)
sys.exit(1)
'''
            result = subprocess.run([sys.executable, '-c', code, self.temp.name], cwd=bridge.ROOT, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    async def test_validation_before_side_effects(self):
        with self.assertRaises(ToolError):
            await bridge.skydive_run(' ', 300)
        with self.assertRaises(ToolError):
            await bridge.skydive_run('test', 10)
        self.assertIsNone(self.store.read())

    async def test_failed_helper_start_can_be_cancelled_without_starting_it_again(self):
        unavailable = bridge.BridgeError('Missing client configuration', 'configuration_error')
        start = AsyncMock(side_effect=unavailable)
        backend = AsyncMock(side_effect=unavailable)
        with patch.object(bridge, 'ensure_helper', start), patch.object(bridge, 'call_backend', backend):
            failed = await bridge.skydive_run('authorized test')
            self.assertFalse(failed['ok'])
            cancelled = await bridge.skydive_cancel(failed['task']['task_id'])
        self.assertTrue(cancelled['ok'], cancelled)
        self.assertIsNone(self.store.read())
        self.assertEqual(start.await_count, 1)
        self.assertTrue(all(call.args == ('health',) for call in backend.await_args_list))

    async def test_begin_intent_is_persisted_before_a_lost_begin_response(self):
        async def backend(action, **fields):
            self.assertEqual(action, 'begin')
            self.assertTrue(self.store.read().get('begin_attempted'))
            raise bridge.BridgeError('Lost begin response')
        with patch.object(bridge, 'ensure_helper', AsyncMock()), patch.object(bridge, 'call_backend', backend):
            failed = await bridge.skydive_run('authorized test')
        with patch.object(bridge, 'ensure_helper', AsyncMock(side_effect=bridge.BridgeError('unavailable'))):
            cancelled = await bridge.skydive_cancel(failed['task']['task_id'])
        self.assertFalse(cancelled['ok'])
        self.assertIsNotNone(self.store.read())

    async def test_failed_storage_sync_prevents_starting_the_helper(self):
        start = AsyncMock()
        with patch.object(bridge, 'ensure_helper', start), patch.object(os, 'fsync', side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):
                await bridge.skydive_run('authorized test')
        start.assert_not_called()

    async def test_legacy_setup_failure_keeps_conservative_recovery(self):
        self.store.save({'task_id': 'a', 'submission_attempted': False})
        with patch.object(bridge, 'ensure_helper', AsyncMock(side_effect=bridge.BridgeError('unavailable'))):
            result = await bridge.skydive_cancel('a')
        self.assertFalse(result['ok'])
        self.assertIsNotNone(self.store.read())

    async def test_cancelling_unstarted_task_preserves_another_remote_session(self):
        self.store.save({'task_id': 'a', 'begin_attempted': False, 'submission_attempted': False})
        backend = AsyncMock(return_value={'ok': True, 'session': {'task_id': 'other', 'phase': 'ready'}})
        with patch.object(bridge, 'call_backend', backend), patch.object(bridge, 'ensure_helper', AsyncMock()) as start:
            result = await bridge.skydive_cancel('a')
        self.assertTrue(result['ok'])
        self.assertEqual(result['task']['helper_cleanup'], 'other_session_preserved')
        backend.assert_awaited_once_with('health')
        start.assert_not_called()

    async def test_submission_sync_failure_retains_reservation_without_sending(self):
        calls = []
        async def backend(action, **fields):
            calls.append(action)
            return {'session': {'task_id': fields['task_id'], 'owned': True}}
        real_sync = os.fsync
        synced = 0
        def sync(descriptor):
            nonlocal synced
            synced += 1
            if synced == 5:  # File + directory for initial state and begin intent precede submission.
                raise OSError('disk failure before submission')
            real_sync(descriptor)
        with patch.object(bridge, 'ensure_helper', AsyncMock()), patch.object(bridge, 'call_backend', backend), \
                patch.object(os, 'fsync', sync):
            result = await bridge.skydive_run('authorized test')
        self.assertFalse(result['ok'])
        self.assertEqual(calls, ['begin'])
        self.assertIsNotNone(self.store.read())

    async def test_transport_shutdown_oserror_does_not_undo_confirmed_app_cleanup(self):
        self.store.save({'task_id': 'a', 'submission_attempted': True})
        with patch.object(bridge, 'ensure_helper', AsyncMock(return_value={'session': {'task_id': 'a', 'phase': 'closed'}})), \
                patch.object(bridge, 'call_backend', AsyncMock(side_effect=OSError('shutdown connection lost'))):
            result = await bridge.skydive_cancel('a')
        self.assertTrue(result['ok'])
        self.assertIn('connection lost', result['task']['helper_cleanup'])
        self.assertIsNone(self.store.read())


if __name__ == '__main__':
    unittest.main()
