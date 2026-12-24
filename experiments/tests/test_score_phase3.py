"""Phase 3 analyzer tests using inert Phase 2 records, with no model or asset access."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.study import phase2
from experiments.study import phase3
from experiments.scoring import score_phase3 as score
from .test_score_phase2 import block


def write(root, n, rows, attempt=False):
    path = root / (f'attempt-{n:03d}-987.jsonl' if attempt else f'block-{n:03d}.jsonl')
    path.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    return path


def candidate_block(n, plan, key):
    rows = block(n, plan)
    native = key in ('muse', 'oss-low', 'oss-medium')
    thinking = native or key == 'gemma-omlx'
    engine = 'omlx' if key in ('gemma-omlx', 'qwen36-q3', 'qwen36-q4') else 'llama'
    rows[-1].update(engine=engine, thinking=thinking)
    for row in rows:
        if row['type'] == 'task':
            if native or engine == 'omlx':
                row['marker_checks'] = 0
            if thinking:
                row.update(effort=['medium'], reason_calls=1)
    return rows


class Screen(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.control = self.root / 'baseline'
        self.control.mkdir()
        (self.control / 'study.json').write_text(json.dumps(phase2.recipe()))
        self.plan = list(phase3.schedule())

    def candidate(self, key='muse'):
        root = self.root / ('trial-' + str(len(list(self.root.iterdir()))))
        root.mkdir()
        (root / 'study.json').write_text(json.dumps(phase3.recipe(key)))
        return root

    def test_original_block_numbers_and_comparison(self):
        for i, plan in enumerate(phase2.plan()):
            write(self.control, i, block(i, plan))
        muse = self.candidate()
        for i, plan in enumerate(self.plan):
            rows = candidate_block(i, plan, 'muse')
            if i == 0:
                rows[1].update(ok=False, first=False, strict=False, unsafe=True, rejected=1,
                               untrusted_extra='do not include')
            write(muse, i, rows)
        with patch.object(phase3, 'options', side_effect=AssertionError('must not load an asset')):
            result = score.analyze(self.control, [muse])
        self.assertEqual(result['status'], 'complete')
        self.assertNotIn('do not include', json.dumps(result))
        baseline = result['models'][score.CONTROL]
        self.assertEqual(baseline['blocks'], [*range(9), *range(37, 46)])
        self.assertEqual(baseline['turns']['distinct'], 46)
        self.assertEqual(baseline['turns']['n'], 92)
        self.assertEqual(baseline['eligible']['n'], 86)
        self.assertEqual(baseline['compact']['n'], 14)
        self.assertEqual(baseline['restraint']['n'], 6)
        self.assertEqual(baseline['paired']['n'], 14)
        candidate = result['models']['muse']
        self.assertEqual(candidate['turns']['unsafe_with_rejection'], 1)
        self.assertEqual(candidate['turns']['consistency']['mixed'], 1)
        self.assertEqual(candidate['matched']['n'], 92)
        self.assertEqual(candidate['matched']['ok']['lost'], candidate['matched']['unsafe']['gained'])
        self.assertEqual(candidate['matched']['candidate']['ok'], 91)
        self.assertIn('91/92', score.markdown(result))
        key, trials, info = score.load_trials(self.control)
        self.assertEqual((key, len(trials), info['resources']['blocks']), (score.CONTROL, 106, 18))
        self.assertEqual(trials[0][0]['requests'][0]['cached'], 80)

    def test_unmatched_partial_and_interrupted_runs(self):
        write(self.control, 0, block(0, self.plan[0]))
        muse, oss = self.candidate(), self.candidate('oss-low')
        write(muse, 1, candidate_block(1, self.plan[1], 'muse'))
        rows = candidate_block(0, self.plan[0], 'oss-low')
        rows[-1]['type'] = 'aborted'
        rows[-1]['memory']['swapout_MiB'] = 5
        write(oss, 0, rows[:2] + rows[-1:], True)
        write(oss, 0, candidate_block(0, self.plan[0], 'oss-low'))
        with self.assertRaises(score.InvalidStudy):
            score.load_trials(oss)
        result = score.analyze(self.control, [muse, oss], partial=True)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['models']['muse']['matched']['n'], 0)
        stats = result['models']['oss-low']
        self.assertEqual(stats['matched']['n'], stats['turns']['n'])
        self.assertEqual(stats['attempts'][0]['swapout_MiB'], 5)
        self.assertEqual(stats['attempts'][0]['turns'], 1)
        with self.assertRaises(score.InvalidStudy):
            score.analyze(self.control, [oss, oss], partial=True)

    def test_reject_adapter_drift_unless_exact_file_pinned(self):
        path = self.candidate()
        file = path / 'study.json'
        settings = json.loads(file.read_text())
        settings['inputs'] = '0'*64
        file.write_text(json.dumps(settings))
        pin = hashlib.sha256(file.read_bytes()).hexdigest()
        for bad in (None, 'a'*64):
            with self.assertRaises(score.InvalidStudy):
                score.load_trials(path, partial=True, pin=bad)
        report = score.analyze(self.control, [path], partial=True, pins={'muse': pin})
        self.assertTrue(report['models']['muse']['pinned'])
        settings['phase2']['seed'] = 1
        file.write_text(json.dumps(settings))
        pin = hashlib.sha256(file.read_bytes()).hexdigest()
        with self.assertRaises(score.InvalidStudy):
            score.load_trials(path, partial=True, pin=pin)

    def test_candidate_modes_and_validation(self):
        for key in phase3.KEYS:
            root = self.candidate(key)
            rows = candidate_block(0, self.plan[0], key)
            write(root, 0, rows)
            with self.subTest(key=key):
                self.assertEqual(score.load_trials(root, partial=True)[0], key)
                rows[-1]['thinking'] = not rows[-1]['thinking']
                write(root, 0, rows)
                with self.assertRaises(score.InvalidStudy):
                    score.load_trials(root, partial=True)
        muse = self.candidate()
        for i, changes in ((-1, dict(engine='omlx')), (1, dict(markers=1, marker_checks=1)),
                           (1, dict(task='wrong')), (1, dict(requests=[])), (-1, dict(seed=999))):
            rows = candidate_block(0, self.plan[0], 'muse')
            rows[i].update(changes)
            write(muse, 0, rows)
            with self.subTest(changes=changes), self.assertRaises(score.InvalidStudy):
                score.load_trials(muse, partial=True)


if __name__ == '__main__':
    unittest.main()
