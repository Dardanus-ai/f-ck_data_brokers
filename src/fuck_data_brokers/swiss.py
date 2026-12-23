"""Swiss-only offline workflow. No global queue, web requests or mail access."""
import argparse

from . import coverage

# A change to the market list cannot introduce a new recipient or change a destination.
ROUTES = {
    'lusha': ('ca-1052', 'privacy@lusha.com'),
    'amazinghiring': ('more-amazinghiring', 'https://amazinghiring.com/gdpr-form'),
    'az': ('more-az-direct-ag', 'datenschutz@az-direct.ch'),
    'coresignal': ('more-binary-house-coresignal', 'https://coresignal.com/privacy-rights/'),
    'kb': ('more-k-nzlerbachmann-directmarketing-ag', 'datenschutz@kbdirect.ch'),
    'kompass': ('more-kompass-international-sasu', 'dpo@kompass.com'),
    'leadsblue': ('more-leadsblue-leadsblue-com', 'contact@leadsblue.com'),
    'legend': ('more-legendmarketing', 'datenschutz@legendmarketing.ch'),
    'moltsets': ('more-moltsets', 'https://moltsets.com/privacy-policy/'),
    'moneyhouse': ('more-moneyhouse-neue-z-rcher-zeitung-ag', 'contact@moneyhouse.ch'),
    'win4win': ('more-oneline-ag-win4win', 'management@win4win.ch'),
    'saz': ('more-saz-services-ag', 'datenschutz.ch@saz.com'),
    'local': ('more-swisscom-directories-ag-localsearch', 'dataprivacy@localsearch.ch'),
}


def directory():
    reviewed = coverage.reviewed('CH')
    result = {}
    for key, (ref, destination) in ROUTES.items():
        row = reviewed.get(ref)
        if row and (row['email'] or row['rights_url']) == destination:
            result[key] = (row['name'], destination, row['evidence'])
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description='Swiss broker review, offline')
    parser.add_argument('action', nargs='?', default='list', choices=['list'])
    parser.parse_args(argv)
    for key, (name, destination, source) in directory().items():
        print(f'{key:14} {name} | {destination}\n  {source}')
