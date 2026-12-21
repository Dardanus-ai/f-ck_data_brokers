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
TIP = ('Only work-contact brokers with published coverage for your region are available. '
       'Choose one with letters --match "Lusha Systems, Inc" or forms --match AroundDeal. '
       'Use business on for both. Check find and more first. Never send an old exported draft.')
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


@lru_cache(maxsize=1)
def reviewed():
    source = Path(__file__).with_name('data') / 'more_brokers.json'
    try:
        data = json.loads(source.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    excluded = {key for primary, item in data.get('left_out', {}).items() for key in (primary, *item.get('also', ()))}
    return {
        key: dict(entry, source='Reviewed regional coverage', regional=True)
        for key, entry in data.get('regional', {}).items()
        if key not in excluded and entry.get('email') not in data.get('dead', {})
        and isinstance(entry.get('only'), list) and entry.get('checked') and entry.get('business') is True
        and all(entry.get(field, '').startswith('https://') for field in ('rights_url', 'website', 'evidence', 'contact_source'))
    }


def matches(place, key, broker):
    """Both the stable registry key and destination must still match the reviewed record."""
    expected = reviewed().get(key)
    return bool(expected and place in expected['only'] and not broker.get('left_out') and not broker.get('same_as')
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
