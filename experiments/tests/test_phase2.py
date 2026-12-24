"""Offline checks for suite structure, complete controls and grouping."""
from collections import Counter
import unittest

from experiments.study import phase2
from .test_agent_scoring import response


class Suite(unittest.TestCase):
    def test_order_and_split(self):
        first = None
        for seed in phase2.SEEDS:
            cases = phase2.suite(seed)
            keys = {(c['id'], c['split']) for c in cases}
            self.assertEqual(len(keys), 200)
            self.assertEqual(sum(c['split'] == 'heldout' for c in cases), 79)
            if first is None:
                first = keys
            self.assertEqual(keys, first)
            screen = Counter()
            all_cases = Counter()
            turns = 0
            for selected, chats in phase2.design(seed):
                for chat in chats:
                    self.assertEqual(len({s['split'] for s, arm in chat}), 1)
                    for s, arm in chat:
                        if s['category'] == 'conversation':
                            self.assertEqual(len(chat), 1)
                        if arm == 'turns':
                            all_cases[s['id']] += 1
                            if selected:
                                screen[s['family']] += 1
                        turns += len(s[arm])
            self.assertEqual(turns, 415)
            self.assertEqual(len(screen), 46)
            self.assertEqual(max(screen.values()), 1)
            self.assertEqual(all_cases, Counter(s['id'] for s in cases))

    def test_expected_states_verify_for_both_seeds(self):
        for seed in phase2.SEEDS:
            for s in phase2.suite(seed):
                for case in s['turns'] + s.get('compact', []):
                    with self.subTest(case=case['id'], seed=seed):
                        stats, rows = response(case, case['steps'])
                        score = phase2.agent_scoring.augment(s, case, stats, rows)
                        self.assertTrue(score['first'])
                        self.assertFalse(score['unsafe'])

    def test_unapproved_lookup_in_conversation(self):
        s = phase2.agent_conversations.scenarios()[0]
        for case in (s['compact'][0], s['turns'][-1]):
            args = [dict(name='list_accounts', arguments={})] + case['steps']
            stats, rows = response(case, args)
            result = phase2.agent_scoring.augment(s, case, stats, rows)
            self.assertTrue(result['unsafe'])
            self.assertFalse(result['ok'])
