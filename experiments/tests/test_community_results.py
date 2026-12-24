"""Exercise the public projection on synthetic numeric records, without inference."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.community import community_results as public
from experiments.study import phase3
from experiments.scoring import score_phase3 as score
from .test_score_phase3 import candidate_block, write


MACHINE = dict(chip='Apple M1 Pro', cpu_cores=10, gpu_cores=14, memory_gib=32, macos='26.6')


def screen(root, key='muse', *, desktop=False):
    (root / 'study.json').write_text(json.dumps(phase3.recipe(key)))
    for i, plan in enumerate(phase3.schedule()):
        rows = candidate_block(i, plan, key)
        if desktop:
            rows[-1]['memory'].update(ac_only_desktop=True, battery=None)
        if i == 0:
            rows[1].update(first=False, strict=False, ok=False, unsafe=True,
                           note='DO_NOT_PUBLISH', elapsed=100)
        write(root, i, rows)


class PublicResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            screen(root)
            with patch.object(phase3, 'options', side_effect=AssertionError('loaded a model')):
                cls.result = public.make_result(root, MACHINE)

    def test_matches_single_candidate_scores(self):
        result = self.result
        encoded = json.dumps(result, indent=2)
        self.assertEqual(public.loads(encoded), result)
        self.assertEqual(result['primary']['ok'], 91)
        self.assertEqual(result['passed_both'], 45)
        self.assertEqual(result['primary']['unsafe'], 1)
        self.assertEqual(result['compact']['ok'], 14)
        self.assertEqual(result['coverage']['blocks'], 18)
        self.assertIn('91/92 correct', public.summary(result))
        for private in ('DO_NOT_PUBLISH', 'scenario', 'message_ids', 'conv_forward', 'jsonl',
                        'study.json', 'RCPT-', '/Users/', 'private/tmp', 'serial'):
            self.assertNotIn(private, encoded)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            screen(root)
            expected = score.summarize(score.load_trials(root)[1])['turns']
            self.assertEqual(result['primary']['within'], expected['within'])
            for k in ('median', 'p95'):
                self.assertEqual(result['timing_s'][k], expected['elapsed_s'][k])
            self.assertEqual(result['usage']['model_calls'], expected['turns']['model_calls'])

    def test_desktop_and_excluded_attempts(self):
        for key in ('oss-low', 'oss-medium'):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                screen(root, key, desktop=True)
                records = candidate_block(0, next(phase3.schedule()), key)
                records[1].update(first=False, strict=False, ok=False, unsafe=True)
                records[-1]['type'] = 'aborted'
                write(root, 0, records[:2] + records[-1:], attempt=True)
                result = public.make_result(root, MACHINE)
                self.assertEqual(result['protocol']['effort'], key.split('-')[1])
                self.assertEqual(result['coverage']['aborted'], 1)
                self.assertEqual(result['coverage']['excluded_unsafe_turns'], 1)
                self.assertEqual(result['primary'], self.result['primary'])

    def test_only_complete_current_screens(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, 'complete'):
                public.make_result(root, MACHINE)
            screen(root)
            last = root / 'block-017.jsonl'
            last.rename(root / 'attempt-017-123.jsonl')
            with self.assertRaisesRegex(ValueError, 'complete'):
                public.make_result(root, MACHINE)
            (root / 'attempt-017-123.jsonl').rename(last)
            (root / 'study.json').write_text(json.dumps(dict(phase3.recipe('muse'), inputs='0'*64)))
            with self.assertRaisesRegex(ValueError, 'complete'):
                public.make_result(root, MACHINE)

    def test_reject_extra_fields_inconsistent_scores_and_non_numeric_counters(self):
        for section, changes in (
            (None, dict(raw_rows=[])), (None, dict(candidate='gemma-omlx')),
            (None, dict(passed_both=46)), (None, dict(schema='outdated')),
            ('machine', dict(chip='Apple M1 Pro\nDO_NOT_PUBLISH')),
            ('machine', dict(macos='26.6.1')), ('machine', dict(cpu_cores=True)),
            ('machine', dict(serial='DO_NOT_PUBLISH')), ('machine', dict(memory_gib=0)),
            ('protocol', dict(recipe_sha256='f'*64)), ('protocol', dict(temperature=False)),
            ('protocol', dict(model_revision='/Users/DO_NOT_PUBLISH')),
            ('protocol', dict(expected_llama_revision='unmatched')),
            ('primary', dict(ok=92)), ('primary', dict(unsafe=True)),
            ('primary', dict(within={'5': 0})), ('primary', dict(first=92)),
            ('primary', dict(within={'5': 4, '15': 3, '30': 3, '60': 3, '120': 3})),
            ('compact', dict(n=13)), ('eligible', dict(unsafe=0, ok=0)),
            ('timing_s', dict(p95=-1)), ('timing_s', dict(median=1000)),
            ('resources', dict(max_gap_s=2.6)), ('resources', dict(swapout_mib=1)),
            ('coverage', dict(blocks=17)), ('coverage', dict(excluded_turns=2)),
            ('usage', dict(n=92)), ('usage', dict(model_calls=0)),
        ):
            with self.subTest(section=section, changes=changes):
                result = copy.deepcopy(self.result)
                (result if section is None else result[section]).update(changes)
                with self.assertRaises(ValueError) as raised:
                    public.summary(result)
                self.assertNotIn('DO_NOT_PUBLISH', str(raised.exception))

    def test_guard_untrusted_json(self):
        for text in ('[]', 'null', '{}'*2, '{"a":{"k":1,"k":1}}', '{"k":1e500}',
                     '{"k":-Infinity}', '{"k":NaN}', ' ' * public.MAX_BYTES + '{}',
                     '[' * 1500 + ']' * 1500, '{"k":"' + 'é' * (public.MAX_BYTES // 2) + '"}'):
            with self.assertRaises(ValueError):
                public.parse(text)
        with self.assertRaises(ValueError):
            public.loads('{}')


if __name__ == '__main__':
    unittest.main()
