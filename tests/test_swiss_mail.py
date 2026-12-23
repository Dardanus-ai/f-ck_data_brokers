import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from fuck_data_brokers import swiss_mail as mail


class Mail(unittest.TestCase):
    def test_mbox(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'sample.mbox'
            path.write_bytes(b'From test\nFrom: a@example.org\n\nhello\nFrom test\nbroken\n'
                             b'From test\nFrom: b@example.org\n\n' + b'a'*200 +
                             b'\nFrom test\nFrom: c@example.org\n\nend')
            stats = Counter()
            with patch.object(mail, 'MAX_BYTES', 100):
                self.assertEqual([m.text for m in mail.messages([path], stats)], ['hello', 'end'])
            self.assertEqual(stats, {'read': 4, 'skipped': 2})

    def test_no_remote_or_attachment(self):
        with patch('socket.socket', side_effect=AssertionError):
            message = mail.parse(b'From: Example <a@EXAMPLE.org>\nList-Unsubscribe: <mailto:a@opt.example.org>\n'
                                 b'Content-Type: multipart/mixed; boundary=b\n\n--b\nContent-Type: text/html\n\n'
                                 b'<a href="https://links.example.org/a">test</a><img src="https://pixel.org">\n'
                                 b'--b\nContent-Disposition: attachment\n\nsecret\n--b--')
        self.assertEqual(message.sender, 'example.org')
        self.assertEqual(message.links, {'links.example.org'})
        self.assertEqual(message.unsubscribe, {'opt.example.org'})
        self.assertNotIn('secret', message.text)
