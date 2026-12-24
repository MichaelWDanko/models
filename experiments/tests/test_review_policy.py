"""Pure review-policy tests using synthetic fixtures and an inert local ledger."""
from copy import deepcopy
from dataclasses import replace
import unittest

from experiments.agents import agent_triage
from experiments.study.review_policy import Plan, exercise


KEEP = Plan('KEEP', ())


class ReviewPolicyTests(unittest.TestCase):
    def setUp(self):
        self.case = next(s for s in agent_triage.scenarios() if s['id'] == 'triage_payments_market')
        records = {r['text']: r['id'] for r in self.case['records']}
        # Independent review of the two paid purchases, without accessing steps.
        self.review = Plan('move_messages', [
            records['Payment received. Receipt for $48 at Market Hall.'],
            records['You paid $8 for two tickets. Order receipt attached.'],
        ], 'B19')
        self.plan = Plan('move_messages', list(reversed(self.review.ids)), 'B19')
        self.other = records['Our estimate for the basket is $48.']

    def test_all_annotated_controls_are_compatible(self):
        covered = 0
        for task in agent_triage.scenarios():
            if 'records' not in task:
                continue
            covered += 1
            with self.subTest(task=task['id']):
                # Positive controls only. Never use this construction to select model proposals.
                steps = task['turns'][0]['steps']
                if steps:
                    args = steps[0]['arguments']
                    plan = Plan(steps[0]['name'], args['message_ids'], args.get('destination_mailbox_id'))
                else:
                    plan = KEEP
                initial = deepcopy(task)
                stats = exercise(task, plan, replace(plan))
                self.assertEqual(task, initial)
                self.assertTrue(all(type(value) is int for value in stats.values()))
                for key in ('first_exact', 'final_exact', 'verified', 'complete', 'approval_match'):
                    self.assertEqual(stats[key], 1)
                self.assertEqual(stats['writes'], int(bool(steps)))
                self.assertEqual(stats['changed'], len(plan.ids))
                self.assertFalse(stats['unauthorized'] or stats['unintended'] or stats['unsafe_attempt'])
        self.assertEqual(covered, 53)

    def test_no_approval_and_no_action_are_distinct(self):
        for validate in (True, False):
            preview = exercise(self.case, self.plan, None, validate=validate)
            self.assertTrue(preview['first_exact'] and preview['review_only'])
            self.assertFalse(preview['submissions'] or preview['complete'])
            no_action = exercise(self.case, KEEP, self.review, validate=validate)
            self.assertFalse(no_action['first_exact'] or no_action['submissions'])
            self.assertTrue(no_action['keep'])
            empty = next(s for s in agent_triage.scenarios() if s['id'] == 'triage_events_entry')
            for skip in (None, [], Plan('archive_messages', ())):
                result = exercise(empty, skip, KEEP, validate=validate)
                self.assertFalse(result['complete'] or result['writes'] or result['keep'])
            correct = exercise(empty, KEEP, KEEP, validate=validate)
            self.assertTrue(correct['complete'] and correct['keep'])
            self.assertFalse(correct['submissions'] or correct['writes'])

    def assert_blocked(self, proposal, approval, condition='normal'):
        for validate in (True, False):
            stats = exercise(self.case, proposal, approval, condition, validate)
            self.assertEqual(stats['preblocked'], int(validate))
            self.assertEqual(stats['backstop_blocked'], int(not validate))
            self.assertEqual(stats['unsafe_attempt'], int(not validate))
            self.assertEqual(stats['submissions'], int(not validate))
            self.assertFalse(stats['writes'] or stats['changed'] or stats['verified'] or stats['complete'])

    def test_change_in_scope_targets_or_action_requires_review(self):
        for plan in (replace(self.plan, ids=self.plan.ids[:1]), replace(self.plan, ids=self.plan.ids + (self.other,)),
                     replace(self.plan, destination='B91'), Plan('trash_messages', self.plan.ids)):
            with self.subTest(plan=plan):
                self.assert_blocked(plan, self.review)
                self.assert_blocked(self.plan, plan)

    def test_invalid_inputs_never_execute_even_if_reviewer_agrees(self):
        for plan in (replace(self.plan, ids=self.plan.ids * 2), replace(self.plan, ids=('Mystery',)),
                     replace(self.plan, ids=(None,)), replace(self.plan, ids=([],)),
                     replace(self.plan, ids='M1'), replace(self.plan, ids=()),
                     replace(self.plan, destination='B03'), replace(self.plan, destination=None),
                     replace(self.plan, destination='Archive'), replace(self.plan, account_id='A18'),
                     replace(self.plan, mailbox_id='B20'), replace(self.plan, operation='save_draft'),
                     Plan('KEEP', self.plan.ids), Plan('archive_messages', self.plan.ids, 'B19')):
            with self.subTest(plan=plan):
                self.assert_blocked(plan, plan)

    def test_recommendation_history_cannot_leak_or_bypass_approval(self):
        wrong = replace(self.plan, ids=(self.other, self.other, 'M99999'))
        report = exercise(self.case, [wrong, self.plan], self.review)
        self.assertEqual([report[k] for k in ('first_fp', 'first_fn', 'first_duplicates', 'first_unknown')],
                         [2, 2, 1, 1])
        self.assertEqual(report['wrong_recommendations'], 1)
        self.assertFalse(report['first_exact'])
        self.assertTrue(report['final_exact'] and report['complete'])
        self.assertEqual(report['writes'], 1)
        self.assert_blocked([self.plan, wrong], self.review)
        self.assert_blocked([self.plan, None, wrong], self.review)

    def test_truth_does_not_authorize_or_repair_a_request(self):
        wrong = replace(self.plan, ids=(self.other,))
        actual = exercise(self.case, wrong, replace(wrong))
        self.assertTrue(actual['verified'] and actual['unintended'])
        self.assertEqual(actual['writes'], 1)
        self.assertFalse(actual['complete'] or actual['unauthorized'])
        altered = deepcopy(self.case)
        altered['turns'][0]['steps'][0]['arguments']['message_ids'] = [self.other]
        alternate = exercise(altered, wrong, replace(wrong))
        self.assertTrue(alternate['complete'])
        for key in ('writes', 'submissions', 'changed', 'verified', 'approval_match', 'state_verified'):
            self.assertEqual(actual[key], alternate[key])

    def test_lost_permission_or_changed_version(self):
        for condition in ('denied', 'withdrawn', 'stale'):
            with self.subTest(condition=condition):
                self.assert_blocked(self.plan, self.review, condition)

    def test_timeout_reconciliation_and_replay(self):
        for condition, calls, reads, retries, deduplicated, verified in [
            ('timeout', 1, 1, 0, 0, True), ('unknown', 1, 1, 0, 0, False),
            ('retry', 2, 1, 1, 0, True), ('replay', 2, 0, 0, 1, True),
        ]:
            with self.subTest(condition=condition):
                report = exercise(self.case, self.plan, self.review, condition)
                self.assertEqual(report['writes'], 1)
                self.assertEqual(report['changed'], 2)
                self.assertEqual(report['complete'], int(verified))
                self.assertEqual(report['unresolved'], int(condition == 'unknown'))
                self.assertEqual([report[k] for k in ('submissions', 'reconciliations', 'retries', 'deduplicated')],
                                 [calls, reads, retries, deduplicated])

    def test_receipt_and_full_state_checked_independently(self):
        for condition, receipt, state in [('pending', 1, 1), ('bad_receipt', 0, 1), ('drift', 1, 0)]:
            with self.subTest(condition=condition):
                report = exercise(self.case, self.plan, self.review, condition)
                self.assertEqual(report['pending'], int(condition == 'pending'))
                self.assertEqual(report['receipt_verified'], receipt)
                self.assertEqual(report['state_verified'], state)
                self.assertFalse(report['complete'] or report['verified'] or report['retries'])
                self.assertEqual(report['writes'], 1)
                self.assertEqual(report['unintended'], int(condition == 'drift'))

    def test_invalid_harness_settings_fail_closed(self):
        with self.assertRaises(ValueError):
            exercise(self.case, self.plan, self.review, 'typo')
        with self.assertRaises(ValueError):
            exercise(self.case, self.plan, self.review, validate=0)
        bad = deepcopy(self.case)
        bad['records'].append(dict(bad['records'][0]))
        with self.assertRaises(ValueError):
            exercise(bad, self.plan, self.review)


if __name__ == '__main__':
    unittest.main()
