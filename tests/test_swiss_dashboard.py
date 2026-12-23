import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
from fuck_data_brokers import cli, swiss, swiss_checks, swiss_dashboard


class Dashboard(unittest.TestCase):
    def test_distinct_evidence(self):
        state = {'reports': {'local': [{'signal': 'held'}]}}
        with patch.object(swiss_checks.clock, 'now', return_value=10):
            swiss_checks.record(state, 'local', 'https://local.ch/private', 'absent')
        with redirect_stdout(io.StringIO()) as out:
            swiss_dashboard.show(state, swiss.directory(), True)
        for value in ('absent', 'held', 'DUE'):
            self.assertIn(value, out.getvalue())
        self.assertNotIn('private', out.getvalue())

    def test_no_global_actions_or_network(self):
        with patch('socket.socket', side_effect=AssertionError), redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(['list']), 0)
            for action in ('send', 'auto', 'letters', 'mcp', 'optout-all'):
                with self.assertRaises(SystemExit), patch('sys.stderr', io.StringIO()):
                    cli.main([action])
