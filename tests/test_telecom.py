"""Phone companies (tel-*): written to only once they are yours, with a letter that keeps the account and service;
their own forms get a fill bookmark; the shipped list is checked and dated."""

import contextlib
import io
import json
import re
import urllib.parse
from pathlib import Path

from fuck_data_brokers import cli, errors, laws, mcp_server, pages, records, registry, roster, storage, telecom, templates, tracker

from .support import FdbCase

SAMPLE = {'carriers': [
    {'name': 'Example Mobile', 'country': 'us', 'email': 'privacy@mobile.example', 'website': 'https://www.mobile.example', 'brands': ['Sample Talk'],
     'steps': [['Turn off the ad program while signed in.', 'https://www.mobile.example/privacy']], 'evidence': 'https://www.mobile.example/privacy', 'checked': '2026-12-19'},
    {'name': 'Example Wireless', 'country': 'us', 'website': 'https://www.wireless.example', 'rights_url': 'https://www.wireless.example/optout',
     'form_needs': 'the account owner\'s name and ZIP code', 'evidence': 'https://www.wireless.example/optout', 'checked': '2026-12-19'},
    {'name': 'Example Canada', 'country': 'ca', 'email': 'privacy@canada.example', 'request_subject': 'Advertising IDs Opt-out', 'website': 'https://www.canada.example',
     'evidence': 'https://www.canada.example/privacy', 'checked': '2026-12-19'}],
    'looked_at': [{'name': 'Example Refused', 'country': 'us', 'why': 'its pages refused automated readers'}]}
PHONE = '+1 555 0100'  # not a shape the repository's leak check looks for


class TelecomTests(FdbCase):
    def setUp(self):
        super().setUp()
        registry.TEL_LIST = Path(self.folder.name, 'telecom.json')
        registry.TEL_LIST.write_text(json.dumps(SAMPLE), encoding='utf-8')

    def carriers(self, place='california'):
        self.person(place)
        roster.take(self.state, registry.read_more())

    def test_the_shipped_list_is_complete_dated_and_read_on_the_companies_own_pages(self):
        shipped = json.loads(self.telecom.read_text(encoding='utf-8'))
        others = {registry.name_key(entry['name']) for file, group in ((self.platforms, 'platforms'), (self.more, 'brokers'))
                  for entry in json.loads(file.read_text(encoding='utf-8')).get(group, [])}
        keys = [telecom.key_of(carrier['name']) for carrier in shipped['carriers']]
        self.assertEqual(len(keys), len(set(keys)))
        for carrier in shipped['carriers']:
            self.assertIn(carrier['country'], registry.COUNTRY_PLACES)
            self.assertTrue(carrier.get('email') or carrier.get('rights_url'), carrier['name'] + ' has no way in')
            self.assertTrue(carrier['evidence'].startswith('https://'))
            self.assertRegex(carrier['checked'], r'^\d{4}-\d\d-\d\d$')
            self.assertNotIn(registry.name_key(carrier['name']), others, carrier['name'] + ' is also a platform or broker: one company, one entry')
            for step in carrier.get('steps', []):
                self.assertEqual(len(step), 2)
                self.assertTrue(step[1].startswith('https://'))
        for entry in shipped['looked_at']:
            self.assertEqual(sorted(entry), ['country', 'name', 'why'])

    def test_a_carrier_joins_the_list_for_its_own_country_only(self):
        found = registry.read_more()
        self.assertEqual(found['tel-example-mobile']['only'], sorted(laws.US_PLACES))
        self.assertEqual(found['tel-example-canada']['only'], ['canada_other', 'quebec'])
        self.assertEqual(found['tel-example-canada']['request_subject'], 'Advertising IDs Opt-out')
        self.assertEqual(found['tel-example-mobile']['source'], 'phone company, read on its own pages')
        self.carriers('canada_other')
        self.assertEqual([row['name'] for row in telecom.listing(self.state)['carriers']], ['Example Canada'])
        self.assertEqual(telecom.listing(self.state)['not_on_the_list_yet'], [])

    def test_no_carrier_is_written_to_until_one_is_yours(self):
        self.carriers()
        written = tracker.prepare(self.state, 100) + tracker.prepare_forms(self.state, 100)
        self.assertTrue(written)
        self.assertFalse([r for r in written if telecom.is_tel(r['broker'])])
        self.assertEqual(roster.find_brokers(self.state, 'Example Mobile')['brokers'][0]['status'], roster.TEL_STATUS)

    def test_a_brand_finds_the_company_that_answers_for_it(self):
        self.carriers()
        self.assertEqual(telecom.one(self.state, 'sample talk'), 'tel-example-mobile')
        self.assertEqual(telecom.one(self.state, 'Example Wireless'), 'tel-example-wireless')
        with self.assertRaisesRegex(errors.Oops, 'More than one'):
            telecom.one(self.state, 'Example')
        with self.assertRaisesRegex(errors.Oops, 'No phone company'):
            telecom.one(self.state, 'Example Canada')  # not for someone in California
        with self.assertRaisesRegex(errors.Oops, 'Name your phone company'):
            telecom.one(self.state, ' ')

    def test_a_phone_number_is_checked_and_kept(self):
        self.assertEqual(telecom.clean_phone('  +1  555 0100 '), PHONE)
        self.assertEqual(telecom.clean_phone(''), '')
        for bad in ('call me', '12', '+1 555 0100 0000 0000 0'):
            with self.assertRaises(errors.Oops):
                telecom.clean_phone(bad)
        self.carriers()
        telecom.choose(self.state, 'tel-example-mobile', PHONE)
        telecom.choose(self.state, 'tel-example-mobile')
        self.assertEqual(self.state['telecom'], {'tel-example-mobile': {'phone': PHONE}})

    def test_your_carrier_gets_a_letter_that_keeps_the_account_and_gives_your_number(self):
        self.carriers()
        telecom.choose(self.state, 'tel-example-mobile', PHONE)
        request = tracker.telecom_letter(self.state, 'tel-example-mobile')
        self.assertEqual(request['state'], 'draft')
        self.assertIn('not asking you to close my account', request['body'])
        self.assertIn('Phone number I have with you: ' + PHONE, request['body'])
        self.assertIn('CPNI', request['body'])
        self.assertNotIn(templates.BROKER_ASK, request['body'])
        self.assertIs(tracker.telecom_letter(self.state, 'tel-example-mobile'), request, 'asked once')
        # no other company gets a letter because of it
        self.assertEqual({r['broker'] for r in self.state['requests'].values()}, {'tel-example-mobile'})

    def test_a_canadian_carrier_letter_has_no_us_terms(self):
        self.assertNotIn('CPNI', templates.tel_keep({'only': ['canada_other', 'quebec']}))
        self.assertIn('CPNI', templates.tel_keep({'only': sorted(laws.US_PLACES)}))

    def test_a_carrier_with_no_privacy_email_gets_a_form_sheet_with_a_fill_bookmark(self):
        self.carriers()
        telecom.choose(self.state, 'tel-example-wireless', PHONE)
        request = tracker.telecom_letter(self.state, 'tel-example-wireless')
        self.assertTrue(records.form_waiting(request))
        self.assertIn('Keep my account and service', request['body'])
        page = Path(pages.write_forms_page(self.state)).read_text(encoding='utf-8')
        self.assertIn('It needs:</b> the account owner&#x27;s name and ZIP code.', page)
        self.assertIn('data-copy="' + PHONE + '">Copy phone', page)
        self.assertIn('Fill with my details', page)

    def test_the_fill_bookmark_carries_only_your_details_and_each_number_only_to_its_carrier(self):
        self.carriers()
        self.state['profile']['name'] = 'Avery "Ace" O\'Exampleton 100%'
        telecom.choose(self.state, 'tel-example-wireless', PHONE)
        link = pages.fill_link(self.state)
        self.assertTrue(link.startswith('javascript:'))
        self.assertNotRegex(link[len('javascript:'):], r'[\s"\'<>]', 'every character that could end the link or the page is encoded')
        script = urllib.parse.unquote(link[len('javascript:'):])
        details = json.loads(re.search(r'\}\)\((\{.*\})\)$', script).group(1))
        self.assertEqual(details['phones'], {'wireless.example': PHONE})
        self.assertEqual(details['name'], self.state['profile']['name'])
        self.assertEqual((details['first'], details['last']), ('Avery "Ace" O\'Exampleton', '100%'))
        self.assertNotIn('submit()', script)
        self.assertNotIn('click()', script)

    def test_a_carrier_that_is_not_yours_loses_what_has_not_gone_out(self):
        self.carriers()
        telecom.choose(self.state, 'tel-example-mobile')
        ref = tracker.telecom_letter(self.state, 'tel-example-mobile')['ref']
        telecom.choose(self.state, 'tel-example-mobile', drop=True)
        self.assertNotIn(ref, self.state['requests'])
        self.assertEqual(self.state['telecom'], {})

    def test_cli_and_mcp(self):
        self.carriers()
        storage.save(self.state)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(['telecom']), 0)
        self.assertIn('Example Mobile (also Sample Talk)', out.getvalue())
        self.assertIn('Not on the list yet: Example Refused (its pages refused automated readers).', out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(['telecom', 'sample talk', '--phone', PHONE]), 0)
        self.assertIn('Example Mobile is yours.', out.getvalue())
        self.assertIn('is written to privacy@mobile.example', out.getvalue())
        self.assertIn('Turn off the ad program while signed in.', out.getvalue())
        out = mcp_server.call_tool('fdb_telecom', {'text': 'Example Wireless'})
        self.assertIn('forms_page', out)
        self.assertTrue([row for row in out['carriers'] if row['name'] == 'Example Wireless' and row['yours'] and row['form']])
        out = mcp_server.call_tool('fdb_telecom', {'text': 'Example Wireless', 'drop': 'yes'})
        self.assertNotIn('tel-example-wireless', storage.load()['telecom'])
