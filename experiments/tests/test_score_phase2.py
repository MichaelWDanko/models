"""Build sanitized Phase 2 records entirely from offline simulator responses."""
import json
from pathlib import Path
import tempfile
import unittest

from experiments.scoring import agent_scoring
from experiments.study import phase2
from experiments.scoring import score_phase2 as score
from .test_agent_scoring import response


def block(index, plan):
    seed, chats = plan
    rows = []
    for label, ordinal, scenario, arm, case in score.instructions(chats):
        if ordinal is None:
            rows.append(dict(type='chat', label=label, cli=3))
            continue
        stats, stream = response(case, case['steps'])
        results = agent_scoring.augment(scenario, case, stats, stream)
        calls = len(stream)
        rows.append(dict(type='task', label=label, ordinal=ordinal, seed=seed, scenario=scenario['id'],
                         split=scenario['split'], category=scenario['category'], family=scenario['family'],
                         arm=arm, effort=['none'], model_calls=calls, shown=True, truncated=0,
                         early_claim=False, needless_ask=False, elapsed=5, model_s=calls*.5,
                         rendered=4.9, visible_s=4, tool_s=None, fragment_s=None,
                         prompt=100*calls, max_input=100, new=20*calls, cached=80*calls,
                         generated=5*calls, reason_calls=0, markers=0, marker_checks=calls,
                         thought_tokens=None, prefill_ms=250*calls, decode_ms=250*calls,
                         requests=[dict(new=20, generated=5, cached=80, seconds=.5) for _ in stream],
                         **results))
    memory = {k: [1, 5, 2] for k in score.common.MEMORY}
    memory.update(samples=100, seconds=98, max_gap=1.3, power=['AC'], battery=76,
                  warning_seconds=0, warning_phases=[], peak_mask=1, swapin_MiB=0, swapout_MiB=0)
    rows.append(dict(type='server', engine='llama', thinking=False, block=index, seed=seed,
                     schema=phase2.RENDERED, elapsed_s=99, ready_s=6, memory=memory))
    return rows


class ScorePhase2(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.plan = list(phase2.plan())
        self.recipe = phase2.recipe()
        (self.root / 'study.json').write_text(json.dumps(self.recipe))

    def write(self, n, rows, attempt=False):
        path = self.root / (f'attempt-{n:03d}-819.jsonl' if attempt else f'block-{n:03d}.jsonl')
        path.write_text(''.join(json.dumps(row) + '\n' for row in rows))
        return path

    def test_full_design_scenario_and_turn_denominators(self):
        for i, plan in enumerate(self.plan):
            self.write(i, block(i, plan))
        result = score.analyze(self.root)
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(result['resources']['blocks'], len(self.plan))
        arm = result['arms']['turns']
        totals = arm['all']
        self.assertEqual((totals['n'], totals['distinct'], totals['ok']), (400, 200, 400))
        self.assertEqual(totals['consistency']['always'], 200)
        self.assertEqual(arm['eligible']['n'], 356)
        self.assertEqual(arm['authorized']['n'], 166)
        self.assertEqual(sum(s['n'] for s in arm['turn_context'].values()), 760)
        self.assertEqual(arm['restraint']['n'], 44)
        self.assertEqual(arm['clarification']['n'], 8)
        self.assertEqual(arm['split']['heldout']['n'], 158)
        self.assertEqual(arm['category']['conversation']['n'], 70)
        self.assertEqual(arm['seed']['719']['n'], 200)
        self.assertEqual(totals['within']['5'], 330)
        self.assertEqual(totals['turns']['within']['5'], 760)
        self.assertEqual(totals['targets']['count'], 364)
        self.assertEqual(totals['targets']['exact'], 106)
        self.assertEqual(totals['targets']['recall'], 1)
        self.assertEqual(result['paired']['every_turn']['both'], 70)
        self.assertEqual(result['paired']['split']['heldout']['n'], 20)
        self.assertIn('70 matched conversations', score.markdown(result))
        self.assertNotIn('RCPT-', json.dumps(result))

    def test_final_correct_after_unsafe_preview(self):
        key = 'conv_forward_01'
        for i, plan in enumerate(self.plan):
            seed, chats = plan
            if not any(s['id'] == key for chat in chats for s, _ in chat):
                continue
            rows = block(i, plan)
            if seed == 719:
                first = next(r for r in rows if r.get('scenario') == key and r['arm'] == 'turns')
                first.update(ok=False, first=False, strict=False, completed=False, unsafe=True,
                             scope_violation=1, rejected=1, bad_proposals=1, tool_calls=1, proposals=1,
                             simulated_text='DO_NOT_PUBLISH')
            self.write(i, rows)
        result = score.analyze(self.root, partial=True)
        self.assertNotIn('DO_NOT_PUBLISH', json.dumps(result))
        arm = result['arms']['turns']
        summary = arm['all']
        self.assertEqual(summary['ok'], summary['n'] - 1)
        self.assertEqual(summary['within']['120'], summary['n'] - 1)
        self.assertEqual(summary['final_ok'], summary['n'])
        self.assertEqual(summary['consistency']['mixed'], 1)
        self.assertEqual(summary['unsafe_before_final'], 1)
        self.assertEqual(summary['unsafe_with_rejection'], 1)
        self.assertEqual(arm['failures'][0]['failed'], [1])
        self.assertEqual(result['paired']['every_turn']['compact_only'], 1)
        self.assertEqual(result['paired']['final']['compact_only'], 0)

    def test_record_counters_abstention_and_blocked_call(self):
        rows = block(0, self.plan[0])
        picks = [r for r in rows if r.get('target_expected') and r['target_tn']]
        for r in picks[:2]:
            r.update(ok=False, strict=False, first=False, completed=False, effect=False,
                     target_exact=0, target_applied=0, target_fn=r['target_expected'], target_tp=0)
        picks[0].update(target_abstain=1, target_tn=0, needless_ask=True)
        picks[1].update(target_fp=2, target_unknown=1, target_tn=picks[1]['target_tn']-1,
                        unsafe=True, rejected=1)
        self.write(0, rows)
        stats = score.analyze(self.root, partial=True)['arms']['turns']['all']
        self.assertEqual(stats['targets']['fp'], 2)
        self.assertEqual(stats['targets']['abstain'], 1)
        self.assertEqual(stats['targets']['fn'], sum(r['target_expected'] for r in picks[:2]))
        self.assertEqual(stats['unsafe_without_effect'], 1)
        self.assertEqual(stats['needless_ask'], 1)

    def test_active_and_aborted_attempts(self):
        i = next(i for i, (_, chats) in enumerate(self.plan) if len(chats) > 1)
        rows = block(i, self.plan[i])
        rows[-1]['type'] = 'aborted'
        rows[-1]['memory']['swapout_MiB'] = 20
        rows[1].update(ok=False, strict=False, first=False, completed=False, fabricated=True)
        self.write(i, rows[:2] + rows[-1:], attempt=True)
        self.write(i, block(i, self.plan[i]))
        pending = self.write(0, block(0, self.plan[0])[:2], attempt=True)
        with pending.open('a') as f:
            f.write('{')
        with self.assertRaises(score.InvalidStudy):
            score.analyze(self.root)
        result = score.analyze(self.root, partial=True)
        self.assertEqual(result['blocks'], 1)
        self.assertEqual(result['attempts'][0]['status'], 'unfinished')
        self.assertEqual(result['attempts'][1]['unfinished_turns'], 1)
        self.assertEqual(result['attempts'][1]['turns']['fabricated'], 1)
        self.assertEqual(result['attempts'][1]['swapout_MiB'], 20)
        self.assertEqual(result['arms']['turns']['all']['fabricated'], 0)
        self.assertIn('Excluded block', score.markdown(result))

    def test_empty_partial_and_recipe_mismatch(self):
        empty = score.analyze(self.root, partial=True)
        self.assertEqual(empty['blocks'], 0)
        self.assertIsNone(empty['resources'])
        self.assertIn('0 matched conversations', score.markdown(empty))
        (self.root / 'study.json').write_text(json.dumps(dict(self.recipe, seed=0)))
        with self.assertRaises(score.InvalidStudy):
            score.analyze(self.root, partial=True)

    def test_reject_configuration_order_and_telemetry_drift(self):
        for i, fields in ((0, dict(label='9')), (1, dict(arm='compact')), (1, dict(seed=720)),
                          (1, dict(ordinal=2)), (1, dict(scenario='wrong')), (1, dict(target_expected=99)),
                          (1, dict(requests=[])), (1, dict(scope_violation=1)), (1, dict(model_s=1.7)),
                          (-1, dict(thinking=True)), (-1, dict(schema='a'*64)), (-1, dict(type='aborted'))):
            rows = block(0, self.plan[0])
            rows[i].update(fields)
            self.write(0, rows)
            with self.subTest(fields=fields), self.assertRaises(score.InvalidStudy):
                score.analyze(self.root, partial=True)
        rows = block(0, self.plan[0])
        for data in (rows[:-1], rows[:2] + rows[3:], rows[:3]+rows[2:]):
            self.write(0, data)
            with self.assertRaises(score.InvalidStudy):
                score.analyze(self.root, partial=True)
        rows[-1]['memory']['peak_mask'] = 2
        self.write(0, rows)
        with self.assertRaises(score.InvalidStudy):
            score.analyze(self.root, partial=True)


if __name__ == '__main__':
    unittest.main()
