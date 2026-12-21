"""One-time first requests for exactly the reviewed destinations in one region."""

from . import errors, pages, person, records, regions, roster, storage, tracker


LOCATIONS = 'CN (mainland China), HK (Hong Kong), MO (Macao) or TW (Taiwan)'


def plan(state):
    """No writes, network calls or personal details in the preview."""
    profile = person.need_profile(state)
    if not regions.consistent(profile):
        raise errors.Oops(regions.CHECK if regions.region(profile) else
                          'Opt out of all is available only for ' + LOCATIONS + '. Keep your real location in setup.')
    place = profile['place']
    roster.load_regional(state)
    rows = regions.reviewed(place)
    if not rows:
        raise errors.Oops(regions.BLOCKED)
    result = dict(place=place, letters=[], forms=[], controls=[], skipped=[], unchanged=[])
    asked = {forms: tracker.asked_keys(state, forms) for forms in (False, True)}
    pending = {r['broker']: r['ref'] for r in records.forms_waiting(state)}
    drafts = {}
    for item in tracker.send_queue(state, len(state['requests'])):
        request = state['requests'][item['ref']]
        if item['label'] == 'request' and request['state'] == 'draft' and not request['sent_at']:
            drafts[request['broker']] = request['ref']

    for key, row in sorted(rows.items(), key=lambda pair: pair[1]['name'].casefold()):
        name = row['name']
        if key in state.get('skip', ()):
            result['skipped'].append(name)
        elif row['mode'] == 'manual':
            result['controls'].append(dict(name=name, url=row['rights_url'], kind=row['category']))
        elif key in pending:
            result['forms'].append(dict(key=key, name=name, ref=pending[key]))
        else:
            broker = state['brokers'][key]
            form = not row['email']
            ref = drafts.get(key)
            if ((key in asked[form] and not ref) or broker.get('unseen')
                    or not tracker.eligible_first(state, key, broker, name.lower(), form)):
                result['unchanged'].append(name)
            elif form:
                result['forms'].append(dict(key=key, name=name, ref=None))
            else:
                result['letters'].append(dict(key=key, name=name, ref=ref, to=row['email'],
                                              number_required=not ref and regions.number_email(row),
                                              includes_number=bool(ref) and regions.number_email(row)))
    return result


def prepare(state, review, number=''):
    """Reuse existing drafts. Defer only a missing number's request. Save before any delivery."""
    if review != plan(state):
        raise errors.Oops('The regional list changed. Review it again before continuing.')
    place = review['place']
    if number:
        if not any(item['number_required'] for item in review['letters']):
            raise errors.Oops('No request in this batch needs a phone number.')
        number = regions.own_number(place, number)
    refs, deferred = [], []
    for item in review['letters'] + review['forms']:
        key, ref = item['key'], item['ref']
        if item.get('number_required') and not number:
            deferred.append(item['name'])
            continue
        if not ref:
            made = tracker.prepare(state, 1, match=item['name'], forms='to' not in item, keys={key},
                                   my_number=number if item.get('number_required') else None)
            if not made:
                raise errors.Oops('This request is no longer eligible. Review the list again.')
            ref = made[0]['ref']
            made[0]['regional_batch'] = True
        if 'to' in item:
            # Keep these first letters out of unattended runs, including after a failed send.
            state['requests'][ref].update(regional_batch=True, regional_target=item['to'])
            refs.append(ref)
    storage.save(state)
    return dict(first_refs=refs, deferred=deferred, forms_page=pages.write_forms_page(state),
                send_page=pages.write_send_page(state) if refs else None)
