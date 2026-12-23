import unittest
from fuck_data_brokers import swiss, swiss_domains as db, swiss_mail


class Indicators(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(set(swiss.directory()), set(db.INDEX))
        self.assertEqual(db.owner('Mail.LOCAL.ch.'), 'local')
        for value in ('notlocal.ch', 'local.ch.example.org', 'x..local.ch', 'local.ch@other.ch'):
            self.assertIsNone(db.owner(value))

    def test_exact_signals(self):
        msg = swiss_mail.parse(b'From: "CRIF AG" <sender@other.ch>\n'
                               b'List-Unsubscribe: <https://news.az-direct.ch/x>\n\n'
                               b'KuenzlerBachmann and https://search.ch/people')
        self.assertEqual(db.matches(msg), {'az': ['unsubscribe'], 'kb': ['mention'], 'local': ['link']})
