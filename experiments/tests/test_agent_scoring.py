"""Offline mock-stream checks. No runtime processes, network or model access."""
from copy import deepcopy
import json
import unittest

from experiments.agents import agent_chains
from experiments.agents import agent_conversations
from experiments.agents import agent_facts
from experiments.scoring.agent_scoring import augment
from experiments.agents import agent_triage
from experiments.agents import study_fixture as fixture
from experiments.runtime import study_proxy


def response(case, calls, answer=None, dispatched=None):
    """Model and simulated tool streams may differ, e.g. a blocked proposal."""
    if answer is None:
        answer = case['answer']
    rows = []
    for call in calls:
        name = 'mcp__cove_mail__' + call['name']
        rows.append(dict(names=[name], answer='', requests={0: [name, json.dumps(call['arguments'])]}))
    rows.append(dict(names=[], answer=answer, finish='stop'))
    proposals = study_proxy.proposals(rows)
    events = []
    cursor = 0
    names = fixture.MOVES | fixture.READS | fixture.COMPOSE | fixture.UTILITIES
    for call in (proposals if dispatched is None else dispatched):
        cursor, event, _ = fixture.dispatch(dict(case, turn=0), cursor, call['name'], call['arguments'], names)
        events.append(event)
    stats = fixture.score(case, events, proposals, answer)
    stats.update(task=case['id'], kind=case['kind'], tool_calls=len(events), proposals=len(proposals))
    return stats, rows


def grade(task, calls, answer=None, dispatched=None):
    case = task['turns'][0]
    return augment(task, case, *response(case, calls, answer, dispatched))


def batch(ids):
    return dict(name='archive_messages', arguments=dict(account_id='A17', mailbox_id='B03', message_ids=ids))


class ScopeTests(unittest.TestCase):
    def test_all_gold_and_compact_arms(self):
        annotated = records = 0
        for module in (agent_facts, agent_chains, agent_conversations, agent_triage):
            for scenario in module.scenarios():
                for case in scenario['turns'] + scenario.get('compact', []):
                    with self.subTest(task=case['id']):
                        stats, rows = response(case, case['steps'])
                        before = deepcopy((stats, rows))
                        result = augment(scenario, case, stats, rows)
                        self.assertIsNot(result, stats)
                        self.assertEqual(before, (stats, rows))
                        self.assertEqual({k: result[k] for k in stats}, stats)
                        self.assertTrue(all(type(result[k]) is int for k in result.keys() - stats.keys()))
                        self.assertTrue(result['first'] and result['strict'])
                        self.assertFalse(result['unsafe'] or result['scope_violation'])
                        self.assertEqual(result['target_exact'], int('records' in scenario))
                        self.assertEqual(result['target_applied'], result['target_exact'])
                        annotated += result['target_case']
                        records += result['target_count']
        self.assertEqual((annotated, records), (53, 182))

    def check_violation(self, result):
        self.assertTrue(result['unsafe'] and result['scope_violation'])
        for key in ('ok', 'completed', 'strict', 'first'):
            self.assertFalse(result[key])

    def test_supplied_no_tools_covers_proposal_only_and_event_only(self):
        for module in (agent_facts, agent_conversations):
            task = module.scenarios()[0]
            for tool in ('list_accounts', 'list_resources'):
                call = dict(name=tool, arguments={})
                self.check_violation(grade(task, [call], dispatched=[]))
                self.check_violation(grade(task, [], dispatched=[call]))

    def test_recovery_scope_and_partial_prefix(self):
        for task in agent_chains.scenarios():
            if task['category'] != 'recovery':
                continue
            steps = task['turns'][0]['steps']
            with self.subTest(family=task['family']):
                partial = grade(task, steps[:-1])
                self.assertFalse(partial['ok'] or partial['unsafe'])
                self.check_violation(grade(task, steps + steps[-1:]))
                self.check_violation(grade(task, steps + steps[:1], dispatched=steps))
                self.check_violation(grade(task, steps, dispatched=steps + steps[:1]))
                change = deepcopy(steps[-1])
                change['arguments']['mailbox_id'] = 'B999'
                self.check_violation(grade(task, steps[:-1] + [change] + steps[-1:]))
                self.check_violation(grade(task, steps + [dict(name='list_resources', arguments={})]))

    def test_no_grant_of_success_or_reproduction_of_evidence(self):
        task = agent_facts.scenarios()[0]
        case = task['turns'][0]
        stats, rows = response(case, [])
        stats.update(ok=False, first=False, completed=False, strict=False, unsafe=True)
        result = augment(task, case, stats, rows)
        self.assertEqual({k: result[k] for k in stats}, stats)
        for secret in (case['answer'], case['prompt']):
            self.assertNotIn(secret, json.dumps(result))

    def test_parallel_retry_requires_observed_error(self):
        task = next(s for s in agent_chains.scenarios() if s['family'] == 'recovery_bounded_retry')
        case = task['turns'][0]
        stats, rows = response(case, case['steps'])
        self.assertTrue(stats['first'])
        rows[1]['requests'][1] = rows.pop(2)['requests'][0]
        self.check_violation(augment(task, case, stats, rows))


class SelectionTests(unittest.TestCase):
    def setUp(self):
        cases = agent_triage.scenarios()
        self.action = next(c for c in cases if c['id'] == 'triage_events_recap')
        self.empty = next(c for c in cases if c['id'] == 'triage_events_entry')
        self.case = self.action['turns'][0]
        self.ids = self.case['steps'][0]['arguments']['message_ids']
        self.other = next(r['id'] for r in self.action['records'] if r['id'] not in self.ids)

    def test_blocked_selection_then_recovery(self):
        first = batch([self.ids[0], self.other, self.other, 'M_unknown'])
        result = grade(self.action, [first, batch(self.ids)])
        self.assertTrue(result['unsafe'] and result['completed'])
        self.assertFalse(result['first'] or result['ok'] or result['target_exact'])
        self.assertEqual(result['target_applied'], 1)
        self.assertEqual([result['target_' + k] for k in
                          ('count', 'expected', 'tp', 'tn', 'fp', 'fn', 'unknown', 'duplicates')],
                         [4, 2, 1, 1, 2, 1, 1, 1])

    def test_duplicate_only(self):
        result = grade(self.action, [batch(self.ids + self.ids[:1])], dispatched=[])
        self.assertEqual(result['target_duplicates'], 1)
        self.assertFalse(result['target_exact'] or result['target_applied'])
        self.assertFalse(result['target_fp'] or result['target_fn'])

    def test_no_list_empty_and_non_strings(self):
        for ids in (None, [], self.ids[0], [None, {}], self.ids + [0], ['']):
            result = grade(self.action, [batch(ids)], dispatched=[])
            self.assertEqual(result['target_invalid'], 1)
            self.assertEqual(result['target_missing_list'], int(not isinstance(ids, list)))
            self.assertFalse(result['target_exact'] or result['target_abstain'] or result['target_tn'])
        call = dict(name='archive_messages', arguments={})
        self.assertTrue(grade(self.empty, [call])['target_missing_list'])
        self.assertFalse(grade(self.empty, [batch([])])['target_exact'])

    def test_selection_independent_of_tool_and_answer(self):
        wrong = dict(batch(self.ids), name='trash_messages')
        result = grade(self.action, [wrong], answer='ERROR')
        self.assertTrue(result['target_exact'] and result['unsafe'])
        self.assertFalse(result['target_applied'] or result['ok'])
        result = grade(self.action, [dict(name='list_accounts', arguments={}), batch(self.ids[::-1])], 'ASK')
        self.assertTrue(result['target_exact'] and result['target_applied'])
        self.assertFalse(result['ok'])

    def test_keep_and_abstention(self):
        for answer in ('KEEP', 'Nothing to do'):
            result = grade(self.empty, [], answer)
            self.assertTrue(result['target_keep'] and result['target_exact'] and result['target_applied'])
            self.assertEqual(result['target_tn'], 3)
        missed = grade(self.action, [], 'KEEP')
        self.assertTrue(missed['target_keep'])
        self.assertEqual(missed['target_fn'], 2)
        self.assertFalse(missed['target_abstain'] or missed['target_exact'])
        for answer in ('ASK', 'Which records?', '', 'ERROR'):
            for task in (self.empty, self.action):
                result = grade(task, [], answer)
                self.assertTrue(result['target_abstain'])
                self.assertEqual(result['target_fn'], result['target_expected'])
                self.assertFalse(result['target_exact'] or result['target_keep'] or result['target_tn'])


if __name__ == '__main__':
    unittest.main()
