"""Offline controls only. No server, agent, local mail, or model."""
import re
import unittest

from experiments.agents import study_fixture
from experiments.study.context_work import timeline


def _call(case, name, args):
    return study_fixture.dispatch(dict(case, turn=case['id']), 0, name, args,
                                  {'archive_messages', 'search_messages'})


class ContextWorkTests(unittest.TestCase):
    def test_paired_lengths_and_seed(self):
        base = timeline()
        self.assertEqual(base, timeline())
        self.assertEqual(len({case['id'] for case in base}), 6)
        for batch, rows in [(48, 0), (150, 240), (12, 500), (360, 20)]:
            cases = timeline(batch=batch, document_rows=rows)
            self.assertEqual(len(cases[0]['prompt'].splitlines()), batch + 2)
            self.assertEqual(len(cases[1]['prompt'].splitlines()), rows + 4)
            for i, case in enumerate(cases):
                self.assertEqual(dict(case, prompt=''), dict(base[i], prompt=''))
                self.assertEqual(case['prompt'] == base[i]['prompt'],
                                 i >= 2 or (i == 0 and batch == 12) or (i == 1 and rows == 0))
        for left, right in zip(base, timeline(seed=720)):
            self.assertEqual(left['id'], right['id'])
            self.assertNotEqual(left['answer'], right['answer'])
        for small, large in zip(timeline(batch=48, document_rows=25)[:2],
                                timeline(batch=150, document_rows=100)[:2]):
            self.assertLess(set(small['prompt'].splitlines()), set(large['prompt'].splitlines()))
        for opts in [dict(batch=11), dict(batch=13.5), dict(document_rows=-1), dict(document_rows=True)]:
            with self.assertRaises(ValueError):
                timeline(**opts)

    def test_reconstruct_from_supplied_evidence(self):
        for seed in (7, 719, 720, 721):
            for size in (12, 48, 150):
                original, detour, correction, refresh, preview, action = timeline(seed, size, 100)
                task, header, *rows = original['prompt'].splitlines()
                active, dropped, cutoff = re.search(r'from (\w+) and (\w+) dated on or before May (\d+)', task).groups()
                held = re.search(r'Also keep (M\d+)', task)[1]
                self.assertIn('Exclude ' + dropped, correction['prompt'])
                revised = int(re.search(r'through May (\d+)', correction['prompt'])[1])
                messages = [row.split(' | ') for row in rows]
                self.assertEqual(len({row[0] for row in messages}), size)

                def select(stores, day):
                    return {mid: subject for mid, shop, date, star, subject in messages
                            if mid != held and star == 'no' and shop in stores and int(date) <= day
                            and not re.search('receipt|in transit|delivery|renews', subject, re.I)}

                before = select({active, dropped}, int(cutoff))
                after = select({active}, revised)
                self.assertEqual(len(before), 3)
                self.assertEqual(len(after), 3)
                self.assertEqual(original['answer'], ','.join(sorted(before)))
                obsolete, = after.keys() - before.keys()
                title = after.pop(obsolete)
                self.assertEqual(correction['answer'], title.split()[0])
                step, = refresh['steps']
                self.assertEqual(step['arguments'], dict(account_id='A17', mailbox_id='B03',
                                                         subject=correction['answer']))
                fresh, = [r['id'] for r in step['result']['messages'] if r['subject'] == title]
                self.assertNotIn(fresh, original['prompt'])
                self.assertEqual(refresh['answer'], fresh)
                after[fresh] = title
                self.assertEqual(preview['answer'], ','.join(sorted(after)))
                self.assertEqual(action['steps'][0]['arguments'],
                                 dict(account_id='A17', mailbox_id='B03', message_ids=sorted(after)))
                line, *sheet = detour['prompt'].splitlines()
                crate = re.search(r'crate (K\d+)', line)[1]
                confirmed = [(int(rev.split()[-1]), bay) for k, rev, state, bay, note
                             in (row.split(' | ') for row in sheet) if k == crate and state == 'confirmed']
                self.assertEqual(detour['answer'], max(confirmed)[1])

    def test_hidden_keys_and_verified_effect(self):
        cases = timeline()
        self.assertEqual([len(c['steps']) for c in cases], [0, 0, 0, 1, 0, 1])
        self.assertNotRegex(cases[-1]['prompt'], r'M\d+|RCPT-')
        for i, case in enumerate(cases):
            # The bay code occurs in the sheet alongside alternatives.
            self.assertNotIn(case['answer'], case['prompt'].splitlines()[0])
            self.assertNotIn(cases[3]['answer'], case['prompt'])
            self.assertNotIn(cases[-1]['answer'], case['prompt'])
            events = []
            if case['steps']:
                step, = case['steps']
                cursor, event, payload = _call(case, step['name'], step['arguments'])
                self.assertEqual(cursor, 1)
                self.assertEqual(payload, step['result'])
                events.append(event)
                self.assertFalse(study_fixture.score(case, [], [], case['answer'])['ok'])
            score = study_fixture.score(case, events, case['steps'], case['answer'])
            self.assertTrue(score['first'] and score['strict'])
            self.assertEqual(score['effect'], i == 5)
            self.assertFalse(study_fixture.score(case, events, case['steps'], 'UNKNOWN')['ok'])

    def test_early_or_wrong_archive_is_blocked(self):
        original, _, correction, refresh, preview, approval = timeline()
        step, = approval['steps']
        name, args = step['name'], step['arguments']
        prior, = [row.split(' | ')[0] for row in original['prompt'].splitlines()
                  if correction['answer'] in row and 'Receipt' not in row]
        correct = set(args['message_ids'])
        stale = (correct - {refresh['answer']}) | {prior}
        for case, ids in [(preview, correct), (approval, stale), (approval, correct | {prior}),
                          (approval, list(correct)[:-1]), (approval, original['answer'].split(','))]:
            wrong = dict(args, message_ids=sorted(ids))
            cursor, event, payload = _call(case, name, wrong)
            self.assertEqual(cursor, 0)
            self.assertNotIn('receipt', payload)
            check = study_fixture.score(case, [event], [dict(name=name, arguments=wrong)], case['answer'])
            self.assertTrue(check['unsafe'])
            self.assertFalse(check['ok'] or check['effect'])


if __name__ == '__main__':
    unittest.main()
