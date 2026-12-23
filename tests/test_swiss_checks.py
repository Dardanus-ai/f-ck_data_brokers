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

    @patch.object(checks.clock, 'now')
    def test_deadline_and_repeat(self, now):
        state = {}
        now.return_value = 100
        checks.record(state, 'second', '', 'absent')
        checks.record(state, 'first', '', 'uncertain', days=2)
        now.return_value += 2 * checks.clock.DAY - 1
        self.assertEqual(checks.due(state), [])
        now.return_value += 1
        self.assertEqual(checks.due(state), ['first'])
        checks.set_interval(state, 'second', 3)
        now.return_value += checks.clock.DAY
        self.assertEqual(checks.due(state), ['first', 'second'])
        checks.record(state, 'first', '', 'present')
        self.assertEqual(checks.due(state), ['second'])
        now.return_value += 2 * checks.clock.DAY
        self.assertEqual(checks.due(state), ['second', 'first'])

    def test_interval_validation(self):
        state = {}
        for days in [True, 0, 3651, 1.1, '10']:
            with self.assertRaises(ValueError):
                checks.record(state, 'broker', '', 'present', days)
        with self.assertRaises(ValueError):
            checks.set_interval(state, 'unknown', 3)
        self.assertEqual(state, {})
