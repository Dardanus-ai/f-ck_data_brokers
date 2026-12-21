"""Positive regional coverage at selection, review, form and delivery time."""

import os
from pathlib import Path
from unittest import mock

from fuck_data_brokers import (commands, errors, formcheck, laws, mcp_server, optouts, pages,
                               person, prompts, records, regions, registry, replies, roster, storage, tracker)

from .support import FdbCase


class RegionalCoverageTests(FdbCase):
    def setUp(self):
        super().setUp()
        blocked = mock.patch('socket.socket', side_effect=AssertionError('Network access'))
        blocked.start()
        self.addCleanup(blocked.stop)

    def select(self, place, country=''):
        person.set_profile(self.state, '李小明', 'reply@example.com', 'Private Town', 'Private County',
                           country, place, 'known@example.com', reply_only=True)
        tracker.redraft(self.state)

    def test_only_the_reviewed_work_contacts_even_with_the_worldwide_list_cached(self):
        for place, term in [('china', '第四十七条'), ('hong_kong', '直接促銷'),
                            ('macao', '第8/2005號法律'), ('taiwan', '行銷')]:
            with self.subTest(place=place):
                self.state = storage.load()
                self.person('other')
                self.state['brokers']['custom'] = {'name': 'My Company', 'email': 'privacy@example.com', 'only': [place]}
                roster.business(self.state, True)
                self.select(place)
                with mock.patch.object(registry, 'gather', side_effect=AssertionError('Global import')):
                    report = roster.load_brokers(self.state)
                    self.assertEqual((report['in_registry'], report['with_email']), (2, 1))
                self.assertFalse(roster.business(self.state)['written_to'])
                self.assertEqual(tracker.status(self.state)['brokers_known'], 2)
                companies = roster.find_brokers(self.state)['brokers']
                self.assertEqual([c['name'] for c in companies], ['AroundDeal', 'Lusha Systems, Inc'])
                for row in companies:
                    self.assertTrue(all(row[k].startswith('https://') for k in ('evidence', 'rights_url')))
                self.assertFalse(tracker.prepare(self.state))
                self.assertFalse(tracker.prepare_forms(self.state))
                self.assertFalse(tracker.prepare(self.state, match='Lusha'))
                roster.business(self.state, True)
                self.assertFalse(tracker.prepare(self.state, match='My Company', keys={'custom'}))
                with self.assertRaises(errors.Oops):
                    roster.add_broker(self.state, 'Other', 'privacy@example.com')
                letter, = tracker.prepare(self.state, 9999)
                form, = tracker.prepare_forms(self.state, 9999)
                self.assertEqual((letter['broker'], form['broker']), ('ca-1052', 'more-arounddeal'))
                for request in (letter, form):
                    self.assertEqual(request['law'], laws.PLACES[place][1])
                    self.assertIn(term, request['body'])
                    self.assertIn('known@example.com', request['body'])
                    self.assertNotIn('Private Town', request['body'])
                    self.assertNotIn('Private County', request['body'])
                    self.assertNotIn('[', request['body'])
                    self.assertIn('customer searches', request['body'])
                self.assertIn('only for privacy requests', letter['body'])
                self.assertEqual(formcheck.request_form(self.state, form), 'https://www.arounddeal.com/remove-profile')
                page = Path(pages.write_forms_page(self.state)).read_text(encoding='utf-8')
                self.assertNotIn('Private Town', page)
                self.assertNotIn('javascript:', page)
                self.assertIn('李小明', page)

    def test_scheduled_runs_do_not_enrol_anyone_and_skip_still_wins(self):
        self.select('cn')
        initial = tracker.routine(self.state, limit=1000, send=True)
        self.assertEqual((initial['waiting_to_send'], initial['forms_waiting'], initial['sent']), (0, 0, []))
        roster.business(self.state, True)
        self.state['skip'] = ['ca-1052']
        result = tracker.routine(self.state, limit=1000)
        self.assertEqual((result['waiting_to_send'], result['forms_waiting']), (0, 1))
        roster.business(self.state, False)
        self.assertEqual(records.forms_waiting(self.state), [])

    def test_real_send_path_with_a_fake_mail_server_and_explicit_selection(self):
        self.select('中国大陆')
        self.assertFalse(tracker.prepare(self.state, keys={'ca-1052'}))
        letter, = tracker.prepare(self.state, match='Lusha Systems, Inc')
        form, = tracker.prepare_forms(self.state, match='AroundDeal')
        seen, server, no_wait = self.mail_server()
        with server, no_wait, mock.patch.dict(os.environ, {'FDB_SMTP_HOST': 'smtp.example.com'}):
            self.assertEqual(tracker.send_all(self.state, password='app-password-for-test'), [letter['ref']])
        message, = seen['messages']
        self.assertEqual(message['To'], regions.reviewed()['ca-1052']['email'])
        self.assertIn('职业档案', str(message['Subject']))
        self.assertIn('第四十七条', message.get_content())
        self.assertEqual(records.forms_waiting(self.state), [form])
        letter['due_at'] = 1
        reminder, = tracker.chase(self.state)['reminders']
        self.assertIn('请告知是否收到', reminder['body'])
        self.assertNotIn('[日期', reminder['body'])

    def test_stale_drafts_forms_and_replies_cannot_reach_an_uncovered_recipient(self):
        self.person()
        self.state['brokers']['form'] = {'name': 'A Form', 'email': '', 'website': 'https://form.example.com'}
        sent, draft = tracker.prepare(self.state, 2)
        sheet, = tracker.prepare_forms(self.state, 1)
        tracker.mark_sent(self.state, [sent['ref']])
        sent['due_at'] = 1
        self.assertTrue(tracker.chase(self.state)['reminders'])
        self.assertEqual(len(records.unsent(self.state)), 2)
        send_page, forms_page = Path(pages.write_send_page(self.state)), Path(pages.write_forms_page(self.state))
        # A legacy profile written before the regional feature, without a setup/redraft migration.
        self.state['profile'].update(place='other', country='Macau')
        self.assertFalse(tracker.send_queue(self.state, 100))
        self.assertFalse(records.forms_waiting(self.state))
        self.assertFalse(tracker.record_sent(self.state, ['all']))
        with self.assertRaisesRegex(errors.Oops, 'setup'):
            tracker.prepare(self.state)
        for op, args in ((tracker.mark_sent, ([draft['ref']],)), (tracker.form_problem, (sheet['ref'], 'broken')),
                         (tracker.form_demands_id, (sheet['ref'],)), (formcheck.form_check, (sheet['ref'],))):
            with self.assertRaises(errors.Oops):
                op(self.state, *args)
        self.select('macao', '澳門')
        storage.save(self.state)
        self.assertIn(sent['ref'], self.state['requests'])
        self.assertNotIn(draft['ref'], self.state['requests'])
        self.assertNotIn(sheet['ref'], self.state['requests'])
        self.assertNotIn(draft['ref'], send_page.read_text(encoding='utf-8'))
        self.assertNotIn(sheet['ref'], forms_page.read_text(encoding='utf-8'))
        self.assertFalse(tracker.chase(self.state)['reminders'])
        result = replies.read_reply(self.state, sent['ref'], 'To proceed, please send a copy of your passport.')
        self.assertFalse(result.get('answer'))
        self.assertFalse(records.unsent(self.state))

    def test_a_changed_destination_missing_evidence_or_regional_move_blocks_delivery(self):
        self.select('hk')
        roster.business(self.state, True)
        letter, = tracker.prepare(self.state)
        form, = tracker.prepare_forms(self.state)
        broker = self.state['brokers'][letter['broker']]
        with mock.patch.dict(broker, {'email': 'new@example.com'}):
            self.assertFalse(records.unsent(self.state))
        with mock.patch.dict(broker, {'evidence': ''}):
            self.assertFalse(tracker.send_queue(self.state, 100))
        with mock.patch.object(regions, 'reviewed', return_value={}):
            self.assertFalse(roster.find_brokers(self.state)['matching'])
            self.assertFalse(records.forms_waiting(self.state))
            self.assertFalse(records.unsent(self.state))
        self.state['profile']['place'] = 'taiwan'
        self.assertFalse(records.unsent(self.state))
        self.assertFalse(formcheck.request_form(self.state, form))
        self.select('uk')
        self.assertFalse(records.unsent(self.state))
        self.assertFalse(records.forms_waiting(self.state))
        self.assertFalse(roster.find_brokers(self.state, 'AroundDeal')['matching'])

    def test_a_reply_cannot_change_the_reviewed_mailbox_or_form(self):
        letter = self.sent_request('china')
        broker = self.state['brokers'][letter['broker']]
        original = broker['email']
        result = replies.read_reply(self.state, letter['ref'], 'Please send your request to dsar@' + original.split('@')[1] + ' instead. Thank you.')
        self.assertEqual(result['kind'], 'moved')
        self.assertEqual(broker['email'], original)
        self.assertFalse(records.unsent(self.state))
        letter['form_url'] = 'https://unreviewed.example.com/'
        self.assertEqual(formcheck.request_form(self.state, letter), broker['rights_url'])
        with self.assertRaises(errors.Oops):
            formcheck.form_check(self.state, letter['ref'], letter['form_url'])

    def test_setup_accepts_aliases_and_rejects_conflicting_country(self):
        for raw, place in [('Mainland China', 'china'), ('中國大陸', 'china'), ('澳门', 'macao'),
                           ('Macau', 'macao'), ('香港', 'hong_kong'), ('臺灣', 'taiwan')]:
            with mock.patch.object(prompts, 'ask', return_value=raw), mock.patch('builtins.print'):
                self.assertEqual(commands.pick_place('other'), place)
            self.select(raw)
            self.assertEqual(self.state['profile']['place'], place)
        with self.assertRaisesRegex(errors.Oops, 'setup'):
            self.select('other', 'China')
        self.assertEqual(self.state['profile']['place'], 'taiwan')

    def test_blank_templates_are_separate_from_mcp_setup_and_the_active_region(self):
        with mock.patch.object(storage, 'one_at_a_time', side_effect=AssertionError('state access')):
            text = mcp_server.call_tool('fdb_optout', {'region': 'mo', 'lang': 'pt', 'kind': 'profile'})
            self.assertEqual(text['body'], optouts.template('mo', 'pt', 'profile')[1])
            with self.assertRaises(errors.Oops):
                mcp_server.call_tool('fdb_optout', {'region': 'tw', 'lang': 'pt'})
        result = mcp_server.call_tool('fdb_setup', {'name': '李小明', 'email': 'tester@example.com', 'place': 'tw'})
        self.assertIn('AroundDeal', result['tell_the_person'])
        self.assertEqual(storage.load()['profile']['place'], 'taiwan')
        self.assertFalse(mcp_server.call_tool('fdb_forms', {})['forms'])
        sheet, = mcp_server.call_tool('fdb_forms', {'match': 'AroundDeal'})['forms']
        self.assertEqual(sheet['form_page'], 'https://www.arounddeal.com/remove-profile')
        self.assertIn('行銷', sheet['enter']['request_text'])
