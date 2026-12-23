import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fuck_data_brokers.swiss_vault import Oops, vault


class SwissVaultTest(unittest.TestCase):
    password = 'a long test passphrase'
    record = {'name': 'Test Müller', 'contacts': ['fiction@example.com']}

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'records.bin'

    def create(self):
        with vault(self.path, self.password) as state:
            self.assertEqual(state, {})
            state.update(self.record)
        return self.path.read_bytes()

    def test_round_trip_and_read_only(self):
        raw = self.create()
        self.assertNotIn(b'fiction@example.com', raw)
        with vault(self.path, self.password) as state:
            self.assertEqual(state, self.record)
        self.assertEqual(raw, self.path.read_bytes())
        with vault(self.path, self.password) as state:
            state['contacts'].append('other@example.org')
        self.assertNotEqual(raw, self.path.read_bytes())
        with vault(self.path, self.password) as state:
            self.assertEqual(len(state['contacts']), 2)

    def test_corruption_and_incorrect_password(self):
        raw = self.create()
        for data, password in [(raw, 'wrong'), (raw[:-1], self.password), (b'', self.password)]:
            self.path.write_bytes(data)
            with self.assertRaises(Oops), vault(self.path, password):
                self.fail('vault unexpectedly opened')
            self.assertEqual(data, self.path.read_bytes())

    def test_rollback(self):
        with self.assertRaises(Oops), vault(self.path, ' '):
            pass
        with self.assertRaises(RuntimeError), vault(self.path, self.password) as state:
            state['name'] = 'Test'
            raise RuntimeError
        self.assertFalse(self.path.exists())
        raw = self.create()
        with patch('os.replace', side_effect=OSError), self.assertRaises(OSError):
            with vault(self.path, self.password) as state:
                state.clear()
        self.assertEqual(raw, self.path.read_bytes())
        self.assertEqual(len(list(self.path.parent.iterdir())), 2)

    def test_concurrent_change(self):
        with self.assertRaisesRegex(Oops, 'changed'):
            with vault(self.path, self.password) as state:
                with self.assertRaisesRegex(Oops, 'lock'), vault(self.path, self.password):
                    self.fail('second session opened')
                self.path.write_bytes(b'external change')
                state.update(self.record)
        self.assertEqual(self.path.read_bytes(), b'external change')
