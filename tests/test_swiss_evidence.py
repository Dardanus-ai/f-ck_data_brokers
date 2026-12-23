import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from fuck_data_brokers import swiss, swiss_evidence as ev


class Evidence(unittest.TestCase):
    def test_preview_and_merge(self):
        with tempfile.TemporaryDirectory() as folder, patch('socket.socket', side_effect=AssertionError):
            path = Path(folder) / 'private.eml'
            path.write_bytes(b'From: private@example.az-direct.ch\nDate: Wed, 02 Dec 2026 12:00:00 +0100\n'
                             b'Subject: secret\n\nDatenquelle: CRIF AG secret')
            box = path.with_suffix('.mbox')
            box.write_bytes(b'From envelope\n' + path.read_bytes() + b'\n')
            out = io.StringIO()
            with redirect_stdout(out), patch('getpass.getpass', side_effect=AssertionError):
                self.assertEqual(swiss.main(['scan', str(path)]), 0)
                scan = ev.scan([path, box], swiss.directory())
            state = {}
            self.assertEqual(ev.merge(state, scan), 2)
            self.assertEqual(ev.merge(state, scan), 0)
            self.assertEqual(ev.classify(state, 'az')[0], 'sender clue')
            self.assertEqual(ev.classify(state, 'crif')[0], 'indirect clue')
            self.assertIn('notice-context', out.getvalue())
            self.assertIn('2026-12-02', out.getvalue())
            for word in ('private', 'secret', 'example.az-direct.ch', 'Datenquelle'):
                self.assertNotIn(word, json.dumps(state) + out.getvalue())

    def test_priority(self):
        state = {'checks': {'local': {'result': 'absent'}}}
        self.assertEqual(ev.classify(state, 'local')[0], 'unknown')
        state['reports'] = {'local': [{'signal': 'held'}]}
        self.assertEqual(ev.classify(state, 'local')[0], 'reported held')
        state['checks']['local']['result'] = 'present'
        state['reports']['local'].append({'signal': 'deleted-claimed'})
        self.assertEqual(ev.classify(state, 'local')[0], 'review conflict')
