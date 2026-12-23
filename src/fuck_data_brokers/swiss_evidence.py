"""Conservative local triage. Email alone never proves that a company holds a record."""
from collections import Counter
import re

from . import swiss_domains, swiss_mail

NOTICE = re.compile(
    r'privacy notice|source of your data|obtained your (?:data|address)|data provider|'
    r'datenschutz(?:information|hinweis)|datenquelle|herkunft (?:ihrer|der) daten|adresslieferant|'
    r'provenance (?:de vos|des) données|source des données|avis de confidentialité|'
    r'origine dei dati|fonte dei dati|informativa sulla privacy', re.I)


def scan(paths, routes):
    totals = Counter()
    found = {}
    for number, message in enumerate(swiss_mail.messages(paths, totals), 1):
        clues = swiss_domains.matches(message)
        if not clues:
            continue
        notice = bool(NOTICE.search(message.text))
        for key, reasons in clues.items():
            if key not in routes:
                continue
            if notice:
                reasons.append('notice-context')
            found.setdefault(key, {}).setdefault(message.fingerprint, {
                'date': message.date, 'reasons': reasons, 'ordinal': number})
    print(f"Messages read: {totals['read']}   Skipped: {totals['skipped']}")
    print('Message numbers refer to this scan across all input files. Dates come from headers.')
    for key, hits in sorted(found.items()):
        print(key, len(hits), 'distinct matches')
        for item in list(hits.values())[:5]:
            print(' ', item['ordinal'], item['date'] or 'undated', ', '.join(item['reasons']))
    if not found:
        print('No matching indicators. This does not rule out a record.')
    return found


def merge(state, found):
    count = 0
    for key, items in found.items():
        dest = state.setdefault('mail', {}).setdefault(key, {})
        for fingerprint, item in items.items():
            if fingerprint not in dest:
                dest[fingerprint] = {'date': item['date'], 'reasons': item['reasons']}
                count += 1
    return count


def classify(state, key):
    reports = state.get('reports', {}).get(key, [])
    signal = reports[-1]['signal'] if reports else 'unknown'
    listing = state.get('checks', {}).get(key, {}).get('result')
    items = state.get('mail', {}).get(key, {}).values()
    if listing == 'present' and signal in ('no-match', 'deleted-claimed'):
        return 'review conflict', 'Compare the listing and the reply dates and identifiers.'
    if signal == 'held':
        return 'reported held', 'Review the reply and choose whether to request removal.'
    if listing == 'present':
        return 'listed', 'Verify the identity and listing source before taking action.'
    if signal in ('no-match', 'blocked', 'deleted-claimed'):
        return 'review reply', 'Check what was searched or blocked. Verify any deletion claim.'
    if any('sender' in item['reasons'] for item in items):
        return 'sender clue', 'Check the original sender, date and purpose before requesting access.'
    if items or signal == 'mail-clue':
        return 'indirect clue', 'Inspect the context. A link or mention can be unrelated.'
    return 'unknown', 'No direct evidence. Avoid speculative requests.'


def explain(state, key):
    label, hint = classify(state, key)
    print(label, '-', hint)
    items = state.get('mail', {}).get(key, {}).values()
    counts = Counter(tag for item in items for tag in item['reasons'])
    dates = [item['date'] for item in items if item['date']]
    if counts:
        print('Distinct messages:', len(items), 'Latest dated match:', max(dates, default='unknown'))
        print('Indicators:', ', '.join(f'{tag} ({n})' for tag, n in sorted(counts.items())))
