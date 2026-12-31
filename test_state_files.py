"""Failure-injection checks for records used to prevent duplicate submission."""
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from state_files import save_json


class StateFilesTests(unittest.TestCase):
    def test_failed_sync_preserves_previous_record_and_removes_partial_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'active.json'
            save_json(path, {'phase': 'submitted_unknown'})
            with patch.object(os, 'fsync', side_effect=OSError('disk full')):
                with self.assertRaises(OSError):
                    save_json(path, {'phase': 'closed'})
            self.assertEqual(json.loads(path.read_text()), {'phase': 'submitted_unknown'})
            self.assertEqual(list(Path(folder).iterdir()), [path])

    def test_record_is_private_from_creation_and_roundtrips_unicode(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'record.json'
            real_replace = os.replace
            def replace(source, destination):
                self.assertEqual(stat.S_IMODE(Path(source).stat().st_mode), 0o600)
                return real_replace(source, destination)
            with patch.object(os, 'replace', replace):
                save_json(path, {'prompt': '한글 😀'})
            self.assertEqual(json.loads(path.read_text()), {'prompt': '한글 😀'})
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
