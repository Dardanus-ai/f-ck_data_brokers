import unittest
from unittest.mock import patch

from fuck_data_brokers import swiss_checks as checks


class ListingChecks(unittest.TestCase):
    def test_changes_do_not_imply_deletion(self):
        state = {'requests': {'one': {'state': 'sent'}}}
        first = checks.record(state, 'directory', 'https://example.org/profile', 'present')
        latest = checks.record(state, 'directory', '', 'absent')
        self.assertEqual(latest['history'][0]['url'], first['url'])
        self.assertEqual(latest['history'][0]['result'], 'present')
        checks.record(state, 'directory', '', 'uncertain')
        self.assertEqual(len(state['checks']['directory']['history']), 2)
        self.assertEqual(state['requests']['one']['state'], 'sent')

    def test_rejects_invalid_data_before_writing(self):
        state = {}
        for url in ['http://example.org', 'https://user:pw@example.org', 'https://example.org/?q=person',
                    'https://example.org/#private', 'file:///tmp/data', 'https://', 'https://a\nb.example']:
            with self.subTest(url=url), self.assertRaises(ValueError):
                checks.record(state, 'broker', url, 'present')
        with self.assertRaises(ValueError):
            checks.record(state, 'broker', '', 'deleted')
        self.assertEqual(state, {})
