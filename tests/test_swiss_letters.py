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

    def test_each_draft_has_one_purpose(self):
        articles = {'access': '25', 'suppression': '30', 'deletion': '32'}
        for language in ('de', 'fr', 'it'):
            for kind, article in articles.items():
                with self.subTest(language=language, kind=kind):
                    subject, body = render('Test', 'test@example.org', 'Probe AG', language, kind)
                    for text in (subject, body):
                        self.assertIn(article, text)
                        for other in set(articles.values()) - {article}:
                            self.assertNotIn(other, text)
