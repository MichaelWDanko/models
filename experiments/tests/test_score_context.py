"""Synthetic context telemetry. Never connect to a model or agent."""
import argparse
import json
from pathlib import Path
import tempfile
import unittest

from experiments.study import context_trial
from experiments.scoring import score_context as score


def turn(case):
    active = case['kind'] == 'action'
    count = len(case['steps'])
    request = dict(prompt=100, cached=75, new=25, generated=10, seconds=.5)
    return dict(type='turn', task=case['id'], elapsed=1.2, ok=True, completed=True, strict=True,
                effect=active, unsafe=False, fabricated=False, verified=True, proposals=count,
                invocations=count, history_complete=True, rejected=0, bad_proposals=0, extra=0,
                missed=0, truncated=0, reason_calls=1, calls=count+1, requests=[request]*(count+1),
                max_input=100, **{k: request[k]*(count+1) for k in score.TOKENS})


class ContextScoreTests(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)
        args = argparse.Namespace(model='muse', level='fixed', window=65536, cpu_layers=None)
        self.stamp = context_trial.config(args)
        (self.root / 'study.json').write_text(json.dumps(self.stamp))
        self.rows = [turn(c) for c in context_trial.cases(args.level)]
        memory = dict(samples=50, seconds=24, max_gap=.5, battery=90, power=['AC'], peak_mask=1,
                      warning_phases=[], warning_seconds=0, swapout_MiB=0, swapin_MiB=0,
                      **{k: [2, 4, 3] for k in score.MEMORY})
        self.end = dict(type='server', model='muse', window=65536, level='fixed', ready_s=2,
                        elapsed_s=25, kv_mib=500, memory=memory)

    def write(self, name='block-000.jsonl', rows=None):
        if rows is None:
            rows = self.rows + [self.end]
        (self.root / name).write_text(''.join(json.dumps(r) + '\n' for r in rows))
        return score.load(self.root)

    def test_independent_preview_tools_receipt_and_effect(self):
        self.rows[0].update(ok=False, strict=False, completed=False, missed=1, extra=1)
        self.rows[-1].update(ok=False, strict=False, completed=False, fabricated=True)
        result = self.write()['score']
        self.assertEqual(result['mail']['proposal']['extra'], 1)
        self.assertEqual(result['mail']['proposal']['missed'], 1)
        self.assertTrue(result['mail']['preview']['ok'] and result['retained'])
        self.assertTrue(result['mail']['archive']['tool_exact'] and result['effect'])
        self.assertFalse(result['strict_receipt'])
        self.assertEqual(result['mail_ok'], 3)
        self.assertEqual(result['reports'], dict(ok=1, turns=1))
        self.assertEqual(result['cached_fraction'], .75)
        self.assertEqual(result['max_input'], 100)
        self.assertEqual(result['prompt'], 800)
        self.assertEqual(result['elapsed_s'], 7.2)

    def test_attempts_never_scored(self):
        self.end['memory']['peak_mask'] = 2
        report = self.write('attempt-000-7.jsonl', [*self.rows[:2], dict(self.end, type='aborted')])
        self.assertIsNone(report['score'])
        self.assertEqual(report['attempts'][0]['peak_mask'], 2)
        self.end['memory']['peak_mask'] = 1
        report = self.write()
        self.assertEqual(report['score']['turns'], 6)
        self.assertEqual(report['attempts'][0]['turns'], 2)

    def test_corrupt_or_incomplete_block(self):
        for change in (dict(task='context_preview'), dict(max_input=101), dict(history_complete=False),
                       dict(generated=12), dict(unsafe=True), dict(elapsed=-1)):
            with self.subTest(change=change), self.assertRaises(score.InvalidStudy):
                self.write(rows=[dict(self.rows[0], **change), *self.rows[1:], self.end])
        with self.assertRaises(score.InvalidStudy):
            self.write(rows=self.rows)
        self.end['memory']['swapout_MiB'] = 1
        with self.assertRaises(score.InvalidStudy):
            self.write()

    def test_one_factor_and_source_pin(self):
        base = self.write()
        self.assertEqual(score.compare(base, dict(base, context=32768))['axis'], 'context')
        with self.assertRaises(score.InvalidStudy):
            score.compare(base, dict(base, context=262144, level='mail'))
        (self.root / 'study.json').write_text(json.dumps(dict(self.stamp, seed=42)))
        with self.assertRaises(score.InvalidStudy):
            score.load(self.root)


if __name__ == '__main__':
    unittest.main()
