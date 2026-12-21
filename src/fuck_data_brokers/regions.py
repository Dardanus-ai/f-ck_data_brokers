"""A positive list for places where generic registry coverage is not evidence.

Keep the global registry intact. The regional routes come only from the shipped
review, never a downloaded registry, a saved profile, a reply or a manual add.
"""

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from . import errors


PLACES = {'china': 'cn', 'hong_kong': 'hk', 'macao': 'mo', 'taiwan': 'tw'}
COUNTRIES = {
    'china': ('china', 'cn', 'chn', 'prc', 'mainlandchina', 'chinamainland', 'peoplesrepublicofchina',
              '中国', '中國', '中国大陆', '中國大陸', '中华人民共和国', '中華人民共和國', '大陆', '大陸'),
    'hong_kong': ('hongkong', 'hongkongsar', 'hongkongchina', 'hongkongsarchina', 'hksar', 'hk', 'hkg', '香港', '中国香港', '中國香港', '香港特別行政區', '香港特别行政区'),
    'macao': ('macao', 'macau', 'mo', 'mac', 'macaosar', 'macausar', 'macaosarchina', 'macaochina', 'macauchina', '澳門', '澳门', '中国澳门', '中國澳門', '澳門特別行政區', '澳门特别行政区'),
    'taiwan': ('taiwan', 'tw', 'twn', 'taiwanroc', 'taiwanprovinceofchina', '台灣', '臺灣', '台湾', '中華民國'),
}
TIP = ('Run find for reviewed brokers, evidence and separate self-service steps. '
       'Choose one with letters --match "Lusha Systems, Inc" or forms --match AroundDeal. '
       'Use business on only to include all current work-contact brokers. Named-only directories '
       'always require their full name. Never send an old exported draft.')
CHECK = 'Choose the correct location in setup before preparing or sending any requests.'
BLOCKED = 'No verified route for this request in your current region. No action was taken.'


@lru_cache(maxsize=128)
def alias(text):
    plain = re.sub(r'[\W_]+', '', unicodedata.normalize('NFKC', str(text)).casefold())
    return next((place for place, names in COUNTRIES.items() if plain in names), '')


def region(profile):
    """Old 'Anywhere else' profiles with a known country must not keep mailing the global list."""
    if not profile:
        return ''
    place = profile.get('place')
    if place in PLACES:
        return place
    return alias(place) or alias(profile.get('country', ''))


def select(data, place):
    """Project one region from the source. Missing proof means no route, even under an exact match."""
    if place not in PLACES:
        return {}
    excluded = {key for primary, item in data.get('left_out', {}).items() for key in (primary, *item.get('also', ()))}
    found = {}
    for key, row in data.get('regional', {}).items():
        links = row.get('coverage')
        evidence = links.get(place) if isinstance(links, dict) else None
        mode = row.get('mode')
        urls = [evidence, row.get('website'), row.get('rights_url'), row.get('contact_source')]
        if (key in excluded or not row.get('checked') or not row.get('name')
                or not all(isinstance(url, str) and url.startswith('https://') for url in urls)
                or not all(row.get('instructions', {}).get(lang) for lang in ('en', 'zh-Hans', 'zh-Hant', 'pt'))
                or mode not in ('work', 'named', 'manual') or row.get('email') in data.get('dead', {})
                or (mode == 'manual' and row.get('email')) or (mode == 'named' and row.get('category') not in ('listing', 'marketing'))):
            continue
        entry = {k: v for k, v in row.items() if k != 'coverage'}
        found[key] = dict(entry, evidence=evidence, only=[place], regional=True,
                          business=mode != 'manual', source='Reviewed regional coverage')
    return found


@lru_cache(maxsize=len(PLACES))
def reviewed(place):
    source = Path(__file__).with_name('data') / 'more_brokers.json'
    try:
        data = json.loads(source.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return select(data, place)


def exact(broker, want):
    return bool(want) and want in (broker['name'].lower(), broker.get('alias', '').lower())


def contains(broker, want):
    return want in broker['name'].lower() or want in broker.get('alias', '').lower()


def manual(place, text=''):
    """These controls never become broker records, requests, form sheets or email destinations."""
    want = str(text or '').lower().strip()
    return [entry for entry in reviewed(place).values() if entry['mode'] == 'manual' and contains(entry, want)]


def matches(place, key, broker):
    """Both the stable registry key and destination must still match the reviewed record."""
    expected = reviewed(place).get(key)
    return bool(expected and expected['mode'] != 'manual' and not broker.get('left_out') and not broker.get('same_as')
                and all(broker.get(field) == value for field, value in expected.items()))


def visible(state, key):
    profile = state.get('profile') or {}
    place = region(profile)
    broker = state['brokers'].get(key, {})
    if place:
        return place == profile.get('place') and matches(place, key, broker)
    return not broker.get('regional')


def allowed(state, request):
    """Previous drafts and pending replies cannot cross into or out of a regional campaign."""
    place = region(state.get('profile'))
    return request.get('regional_place', '') == place and visible(state, request['broker'])


def require(state, request):
    if not allowed(state, request):
        raise errors.Oops(BLOCKED)


def available(state):
    return {k: b for k, b in (state.get('brokers') or {}).items() if visible(state, k)}
