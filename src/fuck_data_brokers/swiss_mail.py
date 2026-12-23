"""Read selected local exports. Never render mail, open attachments or resolve links."""
import hashlib
import re
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

MAX_BYTES = 8 * 1024 * 1024
MAX_TEXT = 256 * 1024
URL = re.compile(r"""https?://[^\s<>"']+""", re.I)


@dataclass(frozen=True)
class Message:
    fingerprint: str
    date: str
    sender: str
    unsubscribe: frozenset
    links: frozenset
    text: str


def host(url):
    try:
        parsed = urlsplit(url)
        if parsed.scheme in ('http', 'https') and parsed.username is None and '\\' not in parsed.netloc:
            return parsed.hostname or ''
    except ValueError:
        pass
    return ''


class Extract(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()
        self.words = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.links.add(host(dict(attrs).get('href') or ''))

    def handle_data(self, data):
        self.words.append(data)


def text_parts(part, depth=0):
    if depth > 12 or part.get_filename() or part.get_content_disposition() == 'attachment':
        return
    if part.get_content_maintype() == 'multipart':
        for child in part.iter_parts():
            yield from text_parts(child, depth + 1)
    elif part.get_content_type() in ('text/plain', 'text/html'):
        yield part


def parse(raw):
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    if not msg.keys():
        raise ValueError('Missing message headers')
    sender = ''
    if len(msg.get_all('From', [])) == 1:
        field = msg['From']
        if not field.defects and len(field.addresses) == 1:
            sender = (field.addresses[0].domain or '').lower()
    try:
        date = parsedate_to_datetime(str(msg['Date'])).date().isoformat()
    except (ValueError, TypeError, OverflowError, IndexError):
        date = ''
    unsub = set()
    for value in msg.get_all('List-Unsubscribe', []):
        unsub.update(host(url) for url in URL.findall(str(value)))
        unsub.update(re.findall(r'mailto:[^@\s<>]+@([a-z0-9.-]+)', str(value).lower()))
    links, parts, remaining = set(), [], MAX_TEXT
    for part in text_parts(msg):
        if not remaining:
            break
        try:
            text = part.get_content()[:remaining]
        except (LookupError, UnicodeError):
            text = (part.get_payload(decode=True) or b'')[:remaining].decode('utf8', 'replace')
        remaining -= len(text)
        if part.get_content_type() == 'text/html':
            parser = Extract()
            parser.feed(text)
            parser.close()
            links.update(parser.links)
            text = ' '.join(parser.words)
        links.update(host(url) for url in URL.findall(text))
        parts.append(text)
    body = ' '.join(' '.join(parts).split())
    # Ignore envelope lines and mutable export headers when deduplicating.
    material = [str(msg['Message-ID']), sender, date, body, *sorted(links | unsub)]
    fingerprint = hashlib.sha256('\0'.join(material).encode('utf8', 'replace')).hexdigest()
    return Message(fingerprint, date, sender, frozenset(unsub), frozenset(links), body)


def blocks(stream, mbox):
    """Bound memory even for a long line or oversized message. None means skipped."""
    buf = bytearray()
    beginning = True
    while True:
        line = stream.readline(65536)
        if not line:
            break
        if mbox and beginning and line.startswith(b'From '):
            if buf is None or buf.strip():
                yield buf
            buf = bytearray()
        elif buf is not None:
            if len(buf) + len(line) > MAX_BYTES:
                buf = None
            else:
                buf.extend(line)
        beginning = line.endswith(b'\n')
    if buf is None or buf.strip():
        yield buf


def messages(paths, counts):
    for source in paths:
        path = Path(source)
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in ('.eml', '.mbox'):
            raise ValueError('Choose regular local .eml or .mbox files.')
        with path.open('rb') as stream:
            for raw in blocks(stream, path.suffix.lower() == '.mbox'):
                counts['read'] += 1
                if raw is None:
                    counts['skipped'] += 1
                    continue
                try:
                    item = parse(bytes(raw))
                except (ValueError, TypeError, LookupError, AttributeError, AssertionError,
                        RecursionError, OverflowError):
                    counts['skipped'] += 1
                    continue
                yield item
