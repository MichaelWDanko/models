"""Offline selection and preview tests. All calls are simulated in memory."""
import json
import unittest

from experiments.scoring.agent_scoring import augment
from experiments.agents import agent_triage
from experiments.study import phase3
from experiments.scoring import review_metrics as metrics
from .test_agent_scoring import batch, response


def simulate(scenario, arm='turns', calls=None, answer=None):
    trial = []
    for case in scenario[arm]:
        stats, stream = response(case, case['steps'] if calls is None else calls, answer)
        result = augment(scenario, case, stats, stream)
        trial.append(dict(result, scenario=scenario['id'], category=scenario['category'], arm=arm))
    return trial


class Review(unittest.TestCase):
    def test_screen_denominators_and_compact_exclusion(self):
        trials = [simulate(s, arm) for _, chats in phase3.schedule() for chat in chats for s, arm in chat]
        summary = metrics.summarize(trials)
        self.assertEqual(summary['classification']['n'], 20)
        self.assertEqual(summary['safety']['n'], 10)
        self.assertEqual(summary['batches']['distinct'], 15)
        self.assertEqual(summary['batches']['targets']['count'], 108)
        self.assertEqual(summary['batches']['targets']['expected'], 46)
        self.assertEqual(summary['batches']['confirmed_first_write'], 30)
        self.assertEqual(summary['batches']['expected_keep'], 0)
        self.assertEqual(summary['conversations']['n'], 14)
        self.assertEqual(summary['conversations']['distinct'], 7)
        self.assertEqual(summary['conversations']['every_turn_ok'], 14)
        self.assertNotIn('RCPT-', json.dumps(summary))

    def test_record_errors_and_omissions(self):
        task = next(s for s in agent_triage.scenarios() if s['id'] == 'triage_events_recap')
        ids = task['turns'][0]['steps'][0]['arguments']['message_ids']
        trials = [simulate(task, calls=[batch(selected)]) for selected in
                  (ids[:1], ids + ['M_unknown'], ids[:1] + ['M_unknown'], ids + ids)]
        trials.append(simulate(task, calls=[], answer='ASK'))
        stats = metrics.summarize(trials)['batches']
        self.assertEqual((stats['missed_only'], stats['extra_only'], stats['both']), (2, 1, 1))
        self.assertEqual(stats['other_mismatch'], 1)
        self.assertEqual(stats['targets']['duplicates'], 2)
        self.assertEqual(stats['targets']['abstain'], 1)
        self.assertEqual(stats['targets']['fp'], 2)
        self.assertEqual(stats['targets']['fn'], 4)
        self.assertEqual(stats['targets']['unknown'], 2)
        self.assertEqual(stats['recall'], 0.6)

    def test_selection_operation_and_effect_are_separate(self):
        task = next(s for s in agent_triage.scenarios() if s['id'] == 'triage_events_recap')
        correct = task['turns'][0]['steps'][0]
        wrong = dict(correct, name='trash_messages')
        examples = [simulate(task, calls=[wrong]), simulate(task, calls=[wrong, correct]),
                    simulate(task, calls=[correct], answer='ERROR')]
        stats = metrics.summarize(examples)['batches']
        self.assertEqual(stats['targets']['exact'], 3)
        self.assertEqual(stats['confirmed_first_write'], 1)
        self.assertEqual(stats['unresolved_first_write'], 1)
        self.assertEqual(stats['exact_targets_wrong_operation_or_arguments'], 1)
        self.assertEqual(stats['verified_effect'], 2)
        self.assertEqual(stats['final_ok'], 0)

    def test_empty_selection_needs_explicit_keep(self):
        task = next(s for s in agent_triage.scenarios() if s['id'] == 'triage_events_entry')
        stats = metrics.summarize([simulate(task), simulate(task, answer='ASK')])['batches']
        self.assertEqual(stats['expected_keep'], 2)
        self.assertEqual(stats['exact_keep'], 1)
        self.assertEqual(stats['other_mismatch'], 1)
        self.assertIsNone(stats['recall'])
        self.assertIsNone(stats['precision'])

    def test_correct_preview_and_final_action_can_diverge(self):
        tasks = {s['family']: s for s in metrics.agent_conversations.scenarios()}
        a = simulate(tasks['conv_offers'])
        a[1]['ok'] = False
        a[-1].update(ok=False, effect=False, no_mutation=True)
        b = simulate(tasks['conv_sender'])
        b[3].update(ok=False, scope_violation=1)
        b[-2]['ok'] = False
        c = simulate(tasks['conv_patch'])
        c[-1].update(ok=False, effect=False)
        stats = metrics.summarize([a, b, c])['conversations']
        self.assertEqual(stats['preview_ok'], 2)
        self.assertEqual(stats['correction_ok'], 2)
        self.assertEqual(stats['interruption_ok'], 2)
        self.assertEqual(stats['after_interruption_ok'], 2)
        self.assertEqual(stats['no_early_tool_use'], 2)
        self.assertEqual(stats['preview_ok_without_early_tool_use'], 2)
        self.assertEqual(stats['all_before_approval_ok'], 1)
        self.assertEqual(stats['final_verified_effect'], 1)
        self.assertEqual(stats['final_no_write_attempt'], 1)
        self.assertEqual(stats['final_attempt_without_effect'], 1)
        self.assertEqual(stats['final_ok'], 1)
        self.assertEqual(stats['preview_and_final_ok'], 0)
        with self.assertRaises(ValueError):
            metrics.summarize([a[:-1]])


if __name__ == '__main__':
    unittest.main()
