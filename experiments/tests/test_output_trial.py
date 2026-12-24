"""Offline wire, schedule, timeout and score checks. No processes or HTTP."""
from contextlib import contextmanager
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from experiments.runtime import candidate_server
from experiments.study import output_trial as trial
from experiments.study import phase1
from experiments.study import phase2
from experiments.agents import study_fixture as fixture
from experiments.agents import study_hermes as hermes
from experiments.runtime import study_proxy as proxy
from experiments.runtime import study_runtime as runtime


class Treatment(unittest.TestCase):
    def test_schedule(self):
        schedule = list(trial.schedule())
        self.assertEqual([(s, len(chats)) for s, chats in schedule], [(719, 1), (720, 3), (719, 1)])
        cases = [(s['id'], a, len(s[a])) for _, chats in schedule for c in chats for s, a in c]
        self.assertEqual([s for s, _, _ in cases], list(trial.NAMES))
        self.assertEqual([n for _, _, n in cases], [6, 1, 6, 6, 1, 1])
        self.assertEqual(cases[1][1], 'compact')
        self.assertEqual(len(schedule[-1][1][0]), 2)
        with self.assertRaises(ValueError):
            trial.recipe('muse', 16384)
        subset = trial.recipe('muse', 16384, ['conv_revision_01'])
        self.assertEqual(subset['mode'], 'low')
        self.assertNotEqual(subset, trial.recipe('muse', 8192, ['conv_revision_01']))

    def test_effective_controls_all_routes(self):
        for model in trial.MODELS:
            for cap in trial.CAPS:
                for stream in ((True, False) if model == 'oss-medium' else (True,)):
                    with self.subTest(model=model, cap=cap, stream=stream):
                        sent = []

                        def forward(request, row, check, sink=None):
                            sent.append(dict(request))
                            row.update(done=True, call_id='synthetic', finish='stop', generated=1, prompt=6)

                        with (patch.object(proxy, 'exchange', forward),
                              trial.instrument(model, cap), candidate_server.native(model)):
                            request = proxy.settings(dict(model='test', stream=stream, max_tokens=17),
                                                     True, 'test')
                            sink = Mock(wfile=io.BytesIO())
                            row = proxy.row_start()
                            proxy.exchange(request, row, lambda: None, sink)
                            self.assertEqual([r['max_tokens'] for r in sent], [cap])
                            self.assertEqual(row['max_tokens'], cap)
                            self.assertEqual(sent[0].get('reasoning_effort'), candidate_server.EFFORT.get(model))
                            self.assertNotIn('_single_reply', sent[0])
                            for field, value in [('max_tokens', cap+1), ('seed', 55),
                                                 ('chat_template_kwargs', {})]:
                                with self.assertRaisesRegex(RuntimeError, 'treatment'):
                                    proxy.exchange(dict(request, **{field: value}), {}, lambda: None, sink)
        self.assertEqual(proxy.settings(dict(model='x', stream=True), True, 'x')['max_tokens'], 1536)

    def test_action_and_first_attempt(self):
        _, chats = list(trial.schedule())[-1]
        s, arm = chats[0][0]
        case = s[arm][0]
        step, = case['steps']
        valid = [step['name'], json.dumps(step['arguments'])]
        wrong = [step['name'], json.dumps(dict(step['arguments'], message_ids=['M999999']))]
        result = trial.decision(case, [dict(requests={0: wrong}), dict(requests={0: valid})])
        self.assertFalse(result['first_write_exact'])
        self.assertEqual(result['extra_ids'], 1)
        self.assertTrue(result['missed_ids'])
        self.assertTrue(trial.decision(case, [dict(requests={0: valid})])['first_write_exact'])


class Workflow(unittest.TestCase):
    def setUp(self):
        self.pressure = False
        self.timeout = self.failure = None
        self.bad = False
        for obj, field, replacement in [
            (runtime, 'session', self.session), (runtime, 'strict', Mock()),
            (hermes, 'conversation', self.conversation), (proxy, 'exchange', self.forward),
            (phase1, 'verify', Mock()), (phase1, 'emit', Mock())]:
            p = patch.object(obj, field, replacement)
            p.start()
            self.addCleanup(p.stop)

    @contextmanager
    def session(self, engine, thinking, report, factory):
        report.update(elapsed_s=100, memory=dict(peak_mask=2 if self.pressure else 1,
                      swapout_MiB=0, power=['AC'], max_gap=.6, footprint=[0, 200, 0]))
        with candidate_server.native('muse'):
            yield object(), 'fake'

    def forward(self, request, row, check, sink=None):
        row.update(end=row['start']+2, prompt=100, cached=25, new=75, generated=10,
                   done=True, finish='stop', thought_tokens=3, reason_chars=9,
                   reasoning=row['start']+.1, effort_confirmed=True)

    @contextmanager
    def conversation(self, guard, parent, model, thinking, catalog):
        def ask(case, index):
            request = proxy.settings(dict(model=model, stream=True), thinking, model)
            row = proxy.row_start()
            row.update(tool_hash=phase2.RENDERED, count=41, effort='medium')
            proxy.exchange(request, row, lambda: None)
            row['answer'] = 'DO_NOT_PERSIST' if self.bad else case['answer']
            if case['id'] == self.timeout:
                row['done'] = False
                raise RuntimeError('Hermes turn timeout')
            if self.failure:
                raise RuntimeError(self.failure)
            stats = dict(task=case['id'], model_calls=1, ordinal=index, kind=case['kind'],
                         elapsed=2.5, truncated=0, tool_calls=0, proposals=0,
                         **fixture.score(case, [], [], row['answer']))
            return stats, [row]
        yield ask, 0.1

    def trial(self, cap=1536, only=(), root=None, through=None):
        stamp = trial.recipe('muse', cap, only)
        if root is None:
            tmp = tempfile.TemporaryDirectory(prefix=trial.PREFIX, dir='/private/tmp')
            self.addCleanup(tmp.cleanup)
            root = Path(tmp.name)
            (root/'study.json').write_text(json.dumps(stamp))
        root = phase2.prepare(root, stamp, True, trial.PREFIX)
        with trial.instrument('muse', cap):
            phase2.execute(root, [], trial.schedule(only), through, thinking=True)
        return root

    def test_clean_resume_and_comparison(self):
        self.bad = True
        root = self.trial(through=0)
        self.assertEqual(trial.score(root)['turns'], 6)
        first = (root/'block-000.jsonl').read_text()
        self.assertNotIn('DO_NOT_PERSIST', first)
        self.trial(root=root)
        self.assertEqual((root/'block-000.jsonl').read_text(), first)
        self.assertEqual(trial.score(root)['turns'], 21)
        with self.assertRaisesRegex(RuntimeError, 'inputs differ'):
            self.trial(4096, root=root)
        self.bad = False
        better = trial.score(self.trial(4096), root)
        self.assertEqual(better['paired']['n'], 21)
        self.assertTrue(better['paired']['recovered'])
        self.assertEqual(better['known_reason_tokens'], 63)
        targeted = trial.score(self.trial(16384, ['conv_revision_01']), root)
        self.assertFalse(targeted['paired']['same_schedule'])
        self.assertEqual(targeted['paired']['n'], 6)

    def test_timeout_retains_partial_stops_and_continues_fresh_server(self):
        self.timeout = 'conv_revision_01_t2'
        root = self.trial()
        summary = trial.score(root)
        self.assertEqual(summary['timeouts'], [self.timeout])
        self.assertEqual(summary['turns'], 16)
        self.assertEqual(summary['unstarted'], 4)
        self.assertFalse(trial.load(root)[2][0]['requests'][0]['done'])
        self.assertEqual(trial.score(self.trial(root=root)), summary)

    def test_pressure_and_other_errors_always_propagate(self):
        self.pressure = True
        self.timeout = 'conv_revision_01_t2'
        with self.assertRaisesRegex(RuntimeError, 'resource stop'):
            self.trial()
        self.timeout = None
        self.failure = 'invalid counters'
        with self.assertRaisesRegex(RuntimeError, 'invalid counters'):
            self.trial()


if __name__ == '__main__':
    unittest.main()
