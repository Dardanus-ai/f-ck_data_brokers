"""Local observations of public listings. An absent listing does not prove deletion."""

from urllib.parse import urlsplit

from . import clock

RESULTS = ('present', 'absent', 'uncertain')


def _listing_url(url):
    """Store a public reference only. Never fetch, render or open it."""
    if url == '':
        return url
    if not isinstance(url, str) or len(url) > 2048 or not url.isprintable() or any(
            ch.isspace() or ch in '\\?#' for ch in url):
        raise ValueError('Use a public listing URL without a query or fragment, or leave it blank.')
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None
            or parsed.port not in (None, 443)):
        raise ValueError('Use an HTTPS listing URL without login details, or leave it blank.')
    return url


def record(state, key, url, result):
    """Record a manual observation separately from the broker's own reply."""
    if result not in RESULTS:
        raise ValueError('Choose present, absent or uncertain.')
    item = {'result': result, 'url': _listing_url(url), 'checked_at': clock.now()}
    checks = state.setdefault('checks', {})
    previous = checks.get(key)
    history = []
    if previous:
        history = previous['history'] + [{field: previous[field] for field in item}]
    item['history'] = history
    checks[key] = item
    return item
