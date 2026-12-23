import unittest

from fuck_data_brokers.swiss_letters import render


class SwissLetters(unittest.TestCase):
    def test_access(self):
        for lang, word in [('de', 'Auskunft'), ('fr', 'accès'), ('it', 'accesso')]:
            subject, body = render('René Test', 'test@example.org', 'Probe AG', lang)
            self.assertIn(word, subject)
            for expected in ['25', 'René Test', 'test@example.org', 'Probe AG']:
                self.assertIn(expected, body)
            self.assertNotIn('30', body)
            self.assertNotIn('32', body)

    def test_invalid_fields(self):
        for i, value in enumerate([' ', 'x@y.ch,a@b.ch', 'X\nBcc: test', 'xx', 'erase']):
            args = ['Test', 'test@example.org', 'Organisation', 'de', 'access']
            args[i] = value
            with self.assertRaises(ValueError):
                render(*args)
