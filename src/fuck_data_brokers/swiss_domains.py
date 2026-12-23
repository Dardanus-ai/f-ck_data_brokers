"""Curated indicators for discovery only. These never supply contact destinations."""
import re

# Provider key, related domains, distinctive names. Avoid short generic names.
INDEX = {
    'az': (('az-direct.ch',), ('AZ Direct',)),
    'kb': (('kbdirect.ch',), ('KünzlerBachmann', 'KuenzlerBachmann', 'Künzler Bachmann')),
    'legend': (('legendmarketing.ch',), ('Legendmarketing',)),
    'moneyhouse': (('moneyhouse.ch',), ('Moneyhouse',)),
    'win4win': (('win4win.ch',), ('Win4Win', 'ONELINE AG')),
    'saz': (('saz.com',), ('SAZ Services',)),
    'local': (('localsearch.ch', 'local.ch', 'search.ch', 'localcities.ch'),
              ('Swisscom Directories', 'localsearch')),
    'lusha': (('lusha.com',), ('Lusha Systems',)),
    'amazinghiring': (('amazinghiring.com',), ('AmazingHiring',)),
    'coresignal': (('coresignal.com',), ('Coresignal', 'Binary House LLC')),
    'kompass': (('kompass.com',), ('Kompass International',)),
    'leadsblue': (('leadsblue.com',), ('LeadsBlue',)),
    'moltsets': (('moltsets.com',), ('MoltSets',)),
    'crif': (('crif.ch', 'crif.com', 'mycrifdata.ch'), ('CRIF AG', 'MyCRIFdata')),
    'dnb': (('dnb.com',), ('Dun & Bradstreet', 'Dun and Bradstreet')),
}
DOMAINS = {domain: key for key, (domains, _) in INDEX.items() for domain in domains}
NAMES = {name.casefold(): key for key, (_, names) in INDEX.items() for name in names}
MENTION = re.compile(r'(?<!\w)(?:' + '|'.join(map(re.escape, NAMES)) + r')(?!\w)')


def owner(domain):
    labels = domain.lower().rstrip('.').split('.')
    if len(domain) > 254 or not all(re.fullmatch('[a-z0-9-]{1,63}', x) for x in labels):
        return None
    return DOMAINS.get('.'.join(labels[-2:]))


def matches(message):
    clues = {}
    for reason, domains in [('sender', [message.sender]), ('unsubscribe', message.unsubscribe),
                            ('link', message.links)]:
        for domain in domains:
            key = owner(domain)
            if key:
                clues.setdefault(key, set()).add(reason)
    for match in MENTION.finditer(message.text.casefold()):
        clues.setdefault(NAMES[match.group()], set()).add('mention')
    return {key: sorted(tags) for key, tags in clues.items()}
