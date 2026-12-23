"""Local observations of public listings. An absent listing does not prove deletion."""

from urllib.parse import urlsplit

from . import clock

DEFAULT_DAYS = 30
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


def _days(value):
    if type(value) is not int or not 1 <= value <= 3650:
        raise ValueError('Choose a review interval of 1 to 3650 days.')
    return value


def record(state, key, url, result, days=None):
    """Record a manual observation separately from the broker's own reply."""
    if result not in RESULTS:
        raise ValueError('Choose present, absent or uncertain.')
    item = {'result': result, 'url': _listing_url(url), 'checked_at': clock.now()}
    previous = state.get('checks', {}).get(key)
    if days is None:
        days = (previous or {}).get('days', DEFAULT_DAYS)
    days = _days(days)
    history = []
    if previous:
        history = previous['history'] + [{field: previous[field] for field in item}]
    item['history'] = history
    item.update(days=days, due_at=item['checked_at'] + days * clock.DAY)
    state.setdefault('checks', {})[key] = item
    return item


def set_interval(state, key, days):
    """Change the reminder interval relative to the last observation."""
    item = state.get('checks', {}).get(key)
    if not item:
        raise ValueError('Record a check for this provider first.')
    item.update(days=_days(days), due_at=item['checked_at'] + days * clock.DAY)
    return item


def due(state):
    """Return overdue provider keys, oldest first. Only recording a check resets a reminder."""
    now = clock.now()
    pending = []
    for key, item in state.get('checks', {}).items():
        deadline = item.get('due_at', item['checked_at'] + DEFAULT_DAYS * clock.DAY)
        if deadline <= now:
            pending.append((deadline, key))
    return [key for _, key in sorted(pending)]
