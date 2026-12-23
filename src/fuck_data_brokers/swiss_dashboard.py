"""Offline review. Broker statements and public observations are independent."""
from . import clock, swiss_checks, swiss_evidence

SIGNALS = ('unknown', 'mail-clue', 'held', 'no-match', 'blocked', 'deleted-claimed')


def configure(actions, routes):
    actions.add_parser('dashboard', help='Show evidence, drafts and review dates')
    actions.add_parser('due', help='Show outstanding reviews')
    for action in ('check', 'interval', 'report', 'history'):
        command = actions.add_parser(action)
        command.add_argument('broker', choices=routes)
        if action == 'check':
            command.add_argument('result', choices=swiss_checks.RESULTS)
            command.add_argument('--days', type=int)
        if action == 'interval':
            command.add_argument('days', type=int)
        if action == 'report':
            command.add_argument('signal', choices=SIGNALS)


def show(state, routes, only_due=False):
    pending = swiss_checks.due(state)
    print(f'SWISS REVIEW   {len(routes)} providers   {len(pending)} due   Offline')
    print(f'{"Provider":15} {"Listing":11} {"Report":17} {"Assessment":16} {"Mail":5} {"Drafts":7} Next check (UTC)')
    for key in pending if only_due else routes:
        observed = state.get('checks', {}).get(key)
        report = state.get('reports', {}).get(key, [])
        evidence = report[-1]['signal'] if report else 'unknown'
        assessment, _ = swiss_evidence.classify(state, key)
        matches = len(state.get('mail', {}).get(key, {}))
        count = len(state.get('drafts', {}).get(key, []))
        date = clock.day(observed['due_at']) if observed else '-'
        status = observed['result'] if observed else '-'
        print(f'{key:15} {status:11} {evidence:17} {assessment:16} {matches:5} {count:6}  {date}', 'DUE' if key in pending else '')
    print('A missing listing or a negative search does not establish deletion.')


def run(args, state, routes):
    key = getattr(args, 'broker', None)
    if args.action == 'check':
        url = input('Public HTTPS listing URL without query (optional): ').strip()
        swiss_checks.record(state, key, url, args.result, args.days)
    elif args.action == 'interval':
        swiss_checks.set_interval(state, key, args.days)
    elif args.action == 'report':
        state.setdefault('reports', {}).setdefault(key, []).append(
            dict(signal=args.signal, date=clock.day(clock.now())))
    elif args.action == 'history':
        print(routes[key][0])
        swiss_evidence.explain(state, key)
        check = state.get('checks', {}).get(key)
        if check:
            for item in check['history'] + [check]:
                print(clock.day(item['checked_at']), item['result'], item['url'])
        for report in state.get('reports', {}).get(key, []):
            print(report['date'], report['signal'])
        for row in state.get('drafts', {}).get(key, []):
            print(row['date'], row['kind'], row['language'], row['target'])
            if input('Show private draft? Type yes: ') == 'yes':
                print(row['subject'], row['body'], sep='\n')
        return
    show(state, routes, args.action == 'due')
