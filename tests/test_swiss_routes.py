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
