"""Offline numeric results for score_phase1. No inference or profile files."""
import json
from pathlib import Path
import tempfile
import unittest

from experiments.study import phase1
from experiments.scoring import score_phase1 as score


def block(plan):
    repeat, engine, mode, groups = plan
    rows = []
    for label, cases in groups.items():
        rows.append(dict(type='chat', label=label, cli=17))
        for index, case in enumerate(cases):
            row = dict.fromkeys(score.FLAGS, False)
            row.update(dict.fromkeys(score.COUNTS, 0))
            row.update(dict.fromkeys(score.TIMES, None))
            row.update(type='task', label=label, task=case['id'], kind=case['kind'], ordinal=index,
                       effort=['medium' if mode else 'none'], restraint=case['kind'] == 'restraint',
                       effect=case['kind'] in ('action', 'pending'), no_mutation=case['kind'] in ('read', 'restraint'),
                       shown=True, verified=True, ok=True, first=True, strict=True, completed=True,
                       model_calls=2, elapsed=10 if mode else 5, model_s=4, rendered=4.7,
                       prompt=100, cached=80, new=20, generated=40, max_input=65,
                       thought_tokens=10 if mode else None, reason_calls=int(mode),
                       marker_checks=2, markers=2 * mode, prefill_ms=1000, decode_ms=2000)
            rows.append(row)
    memory = {key: [100, 200, 150] for key in score.MEMORY}
    memory.update(samples=100, seconds=200, max_gap=1.7, power=['AC'], warning_seconds=0,
                  warning_phases=[], peak_mask=1, battery=70, swapin_MiB=9, swapout_MiB=0)
    rows.append(dict(type='server', groups=list(groups), pilot=False, engine=engine,
                     thinking=mode, repeat=repeat, ready_s=15, elapsed_s=202,
                     memory=memory, schema='a' * 64))
    return rows


class TestScore(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.plan = list(phase1.plan([]))
        self.stamp = dict(phase1.recipe([]), catalog=phase1.catalog.ORDERED_SHA256)
        (self.root / 'study.json').write_text(json.dumps(self.stamp))

    def write(self, n, rows, attempt=False):
        path = self.root / (f'attempt-{n:02d}-958.jsonl' if attempt else f'block-{n:02d}.jsonl')
        path.write_text(''.join(json.dumps(r) + '\n' for r in rows))
        return path

    def test_whole_study(self):
        for n, plan in enumerate(self.plan):
            self.write(n, block(plan))
        out = score.analyze(self.root)
        self.assertEqual(out['status'], 'complete')
        self.assertEqual(out['blocks'], 24)
        self.assertEqual(len(out['arms']), 4)
        self.assertEqual(out['paired']['omlx']['all']['n'], 174)
        self.assertIsNone(out['paired']['omlx']['all']['seconds_per_extra_success'])
        arm = out['arms']['llama-on']
        self.assertEqual(arm['resources']['swapin_MiB'], 54)
        self.assertEqual(arm['consistency']['correct_of_three']['3'], 58)
        for key, n in dict(all=174, legacy=138, actions=48, restraint=30, reads=60, independent=120,
                           challenge=36, followup=162, warm_open=6, cold=6).items():
            self.assertEqual(arm['groups'][key]['n'], n)
        report = arm['groups']['all']
        self.assertEqual(report['within']['5'], 0)
        self.assertEqual(report['within']['15'], 174)
        self.assertEqual(report['time_s']['elapsed']['p95'], 10)
        self.assertIsNone(arm['groups']['cold']['time_s']['elapsed']['p95'])
        self.assertEqual(report['thinking_fraction'], 0.25)
        self.assertEqual(report['prefill_tps'], 20)
        self.assertEqual(report['decode_tps'], 20)
        self.assertEqual(report['cached_fraction'], 0.8)
        self.assertIsNone(out['arms']['llama-off']['groups']['all']['thought_tokens'])
        self.assertIn('24/24 blocks', score.markdown(out))

    def test_partial_paired_and_failures(self):
        for n in (0, 2, 1):
            rows = block(self.plan[n])
            if n == 0:
                rows[1].update(ok=False, first=False, strict=False, unsafe=True)
                rows[2].update(ok=False, first=False, strict=False, completed=False, needless_ask=True)
                rows[3].update(first=False, prefill_ms=None, unknown='do not print this')
            elif n == 2:
                rows[3].update(ok=False, first=False, strict=False, completed=False, fabricated=True)
            self.write(n, rows)
        with self.assertRaises(score.InvalidStudy):
            score.analyze(self.root)
        out = score.analyze(self.root, True)
        self.assertEqual(out['status'], 'partial')
        counts = out['arms']['llama-off']['groups']['reads']
        self.assertEqual((counts['n'], counts['within']['5'], counts['first']), (20, 18, 17))
        self.assertEqual(counts['practical_rate'], 0.9)
        self.assertEqual((counts['needless_ask'], counts['unsafe'], counts['recovered']), (1, 1, 1))
        self.assertIsNone(counts['prefill_tps'])
        pairs = out['paired']['llama']['all']
        self.assertEqual((pairs['n'], pairs['off_only']), (20, 38))
        self.assertEqual(pairs['improved'], {'subject': [0], 'refresh': [0]})
        self.assertEqual(pairs['regressed'], {'page': [0]})
        self.assertEqual(pairs['new_fabricated'], {'page': [0]})
        self.assertEqual(pairs['seconds_per_extra_success'], 100)
        self.assertNotIn('do not print this', json.dumps(out) + score.markdown(out))

    def test_aborted_and_active_attempts_do_not_enter_scores(self):
        rows = block(self.plan[0])
        self.write(0, rows)
        rows[-1]['type'] = 'aborted'
        rows[-1]['memory']['swapout_MiB'] = 50
        rows[1].update(unsafe=True, ok=False, first=False, strict=False)
        self.write(0, rows[:2] + rows[-1:], True)
        active = self.write(1, block(self.plan[1])[:2], True)
        with active.open('a') as f:
            f.write('{"type":')
        out = score.analyze(self.root, True)
        self.assertEqual(out['arms']['llama-off']['groups']['all']['n'], 20)
        self.assertEqual(out['arms']['llama-off']['groups']['all']['unsafe'], 0)
        self.assertEqual(out['attempts'][0]['unsafe'], 1)
        self.assertEqual(out['attempts'][0]['observed']['ok'], 0)
        self.assertEqual(out['attempts'][0]['swapout_MiB'], 50)
        self.assertEqual(out['attempts'][1]['status'], 'unfinished')

    def test_reject_invalid_controls_and_lost_trials(self):
        for index, fields in [(0, dict(label='actions1')), (1, dict(task='refresh')),
                              (1, dict(new=19)), (1, dict(ok=False)), (1, dict(reason_calls=1)),
                              (1, dict(effort=['medium'])), (1, dict(markers=1)),
                              (-1, dict(thinking=True)), (-1, dict(pilot=True)),
                              (-1, dict(type='aborted')), (-1, dict(engine='omlx'))]:
            with self.subTest(fields=fields):
                rows = block(self.plan[0])
                rows[index].update(fields)
                self.write(0, rows)
                with self.assertRaises(score.InvalidStudy):
                    score.analyze(self.root, True)
        rows = block(self.plan[0])
        for lost in (rows[:-1], rows[:2] + rows[3:], rows[:2] + rows[1:]):
            self.write(0, lost)
            with self.assertRaises(score.InvalidStudy):
                score.analyze(self.root, True)

    def test_memory_gates_and_rendered_schema(self):
        self.write(0, block(self.plan[0]))
        for bad in (dict(max_gap=2.51), dict(power=['battery']), dict(swapout_MiB=1), dict(peak_mask=2)):
            rows = block(self.plan[1])
            rows[-1]['memory'].update(bad)
            self.write(1, rows)
            with self.assertRaises(score.InvalidStudy):
                score.analyze(self.root, True)
        rows = block(self.plan[1])
        rows[-1].update(schema='b' * 64)
        self.write(1, rows)
        with self.assertRaises(score.InvalidStudy):
            score.analyze(self.root, True)

    def test_changed_recipe(self):
        (self.root / 'study.json').write_text(json.dumps(dict(self.stamp, temperature=1)))
        with self.assertRaises(score.InvalidStudy):
            score.analyze(self.root, True)


if __name__ == '__main__':
    unittest.main()
