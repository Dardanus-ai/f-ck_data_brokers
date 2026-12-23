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


CREDIT = {
    'crif': ('CRIF AG', 'https://www.crif.ch/privatpersonen/selbstauskunft/selbstauskunft-beantragen/'),
    'dnb': ('Dun & Bradstreet Schweiz AG', 'https://www.dnb.com/de-ch/warum-dnb/datenschutz/'
            'ihre-rechte-als-betroffener/selbstauskunft-widerspruch/selbstauskunft-privatperson.html'),
}


def directory():
    reviewed = coverage.reviewed('CH')
    result = {}
    for key, (ref, destination) in ROUTES.items():
        row = reviewed.get(ref)
        if row and (row['email'] or row['rights_url']) == destination:
            result[key] = (row['name'], destination, row['evidence'])
    for key, (name, url) in CREDIT.items():
        result[key] = (name, url, 'Manual credit report request only. Verify identity on the official site.')
    return result


def draft(state, key, language, kind):
    from .swiss_letters import render
    from datetime import date

    if key in CREDIT and kind != 'access':
        raise ValueError('Use access first. Review the credit report before requesting corrections.')
    name, target, source = directory()[key]
    print(f'{name}\nDestination: {target}\nSource: {source}\nRequest: {kind} / {language}')
    print('The recipient may have no prior record of you. Check the destination first.')
    if input(f'Type {key} to prepare one local draft: ').strip() != key:
        print('Cancelled.')
        return
    subject, body = render(input('Full name: '), input('One known email address: '),
                           name, language, kind)
    state.setdefault('drafts', {}).setdefault(key, []).append(
        dict(date=date.today().isoformat(), target=target, kind=kind, language=language,
             subject=subject, body=body))
    print(f'Unsent draft for {target}\n{subject}\n\n{body}')


def main(argv=None):
    import getpass
    import sys
    import warnings
    from pathlib import Path
    from .errors import Oops
    parser = argparse.ArgumentParser(description='Swiss broker review, offline')
    actions = parser.add_subparsers(dest='action')
    actions.add_parser('list')
    routes = directory()
    request = actions.add_parser('draft', help='Approve one recipient and print a draft')
    request.add_argument('broker', choices=routes)
    request.add_argument('--language', choices=['de', 'fr', 'it'], default='de')
    request.add_argument('--kind', choices=['access', 'suppression', 'deletion'], default='access')
    from . import swiss_dashboard
    swiss_dashboard.configure(actions, routes)
    scan = actions.add_parser('scan', help='Preview local mail indicators without saving')
    scan.add_argument('files', nargs='+', type=Path)
    scan.add_argument('--save', action='store_true', help='Offer to merge indicators into the vault')
    forget = actions.add_parser('forget-mail', help='Remove saved scan evidence for one broker')
    forget.add_argument('broker', choices=routes)
    args = parser.parse_args(argv)
    if args.action in (None, 'list'):
        for key, (name, destination, source) in routes.items():
            print(f'{key:14} {name} | {destination}\n  {source}')
        return 0
    path = Path.home() / '.broker-review-ch' / 'records.enc'
    try:
        from . import swiss_evidence
        if args.action == 'scan':
            print('Email indicators are unverified. No links will open.')
            found = swiss_evidence.scan(args.files, routes)
            if not args.save or not found:
                print('Nothing saved.')
                return 0
        from .swiss_vault import vault
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            raise Oops('Use an interactive terminal without output redirection.')
        with warnings.catch_warnings():
            warnings.simplefilter('error', getpass.GetPassWarning)
            password = getpass.getpass('Vault passphrase: ')
            if not path.exists():
                if len(password.strip()) < 14 or getpass.getpass('Repeat passphrase: ') != password:
                    raise Oops('Choose at least 14 characters and enter the same passphrase twice.')
        with vault(path, password) as state:
            if args.action == 'scan':
                if input('Type save to keep dates, reason codes and fingerprints: ') == 'save':
                    count = swiss_evidence.merge(state, found)
                    print('New matches:', count)
                    swiss_dashboard.show(state, routes)
                else:
                    print('Nothing saved.')
            elif args.action == 'forget-mail':
                if input('Type the provider key to remove its mail clues: ') == args.broker:
                    state.get('mail', {}).pop(args.broker, None)
                    print('Removed mail clues for', args.broker)
            elif args.action == 'draft':
                draft(state, args.broker, args.language, args.kind)
            else:
                swiss_dashboard.run(args, state, routes)
        return 0
    except ImportError:
        print('Install cryptography with python -m pip install "cryptography>=44".')
    except (Oops, ValueError, OSError, getpass.GetPassWarning) as problem:
        print(problem)
    except (EOFError, KeyboardInterrupt):
        print('Cancelled.')
    return 1
