import unittest
from unittest.mock import patch
from fuck_data_brokers import swiss


class Routes(unittest.TestCase):
    def test_market(self):
        self.assertEqual(len(swiss.ROUTES), 13)
        self.assertTrue(set(swiss.ROUTES) <= set(swiss.directory()))

    def test_reject_retarget(self):
        with patch.object(swiss.coverage, 'reviewed', return_value={
                'ca-1052': {'email': 'new@example.org'}, 'unknown': {}}):
            self.assertFalse(set(swiss.directory()) & set(swiss.ROUTES))

    def test_each_draft_needs_approval(self):
        state = {}
        with patch('builtins.input', side_effect=['local', 'Example', 'a@example.org', 'az']), patch('builtins.print'):
            for _ in range(2):
                swiss.draft(state, 'local', 'de', 'access')
        self.assertEqual(len(state['drafts']['local']), 1)

    def test_credit_manual_access(self):
        for key in ['crif', 'dnb']:
            self.assertTrue(swiss.directory()[key][1].startswith('https://'))
            with self.assertRaises(ValueError):
                swiss.draft({}, key, 'de', 'deletion')
