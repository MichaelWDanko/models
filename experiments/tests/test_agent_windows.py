"""Offline tests only. Simulate both sides of the synthetic Hermes relay."""
import argparse
from contextlib import contextmanager
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from experiments.study import agent_windows as trial
from experiments.runtime import candidate_server
from experiments.agents import cove
from experiments.study import phase1
from experiments.study import phase2
from experiments.agents import study_fixture
from experiments.agents import study_hermes
from experiments.runtime import study_proxy as proxy
from experiments.runtime import study_runtime as runtime


class Settings(unittest.TestCase):
    def test_schedule_and_windows(self):
        with self.assertRaises(ValueError):
            trial.recipe(32768)
        stamps = [trial.recipe(n) for n in trial.WINDOWS]
        self.assertEqual([s.pop('context') for s in stamps], list(trial.WINDOWS))
        self.assertEqual(stamps[0], stamps[1])
        self.assertEqual(stamps[0], stamps[2])
        self.assertEqual(stamps[0]['only'], ['conv_revision_01'])
        self.assertEqual(stamps[0]['mode'], 'low')

    def test_profile_and_discovery(self):
        with (tempfile.TemporaryDirectory() as home, patch.object(cove, 'installed', return_value=Path(home)),
              trial.profile(131072)):
            params = study_hermes.prepare(Path(home), 'fake', True, [])
            self.assertEqual(params['env']['HERMES_OFFLINE'], '1')
            handler = Mock(path='/v1/models', wfile=io.BytesIO())
            handler.server.model = 'fake'
            proxy.Relay.do_GET(handler)
            result, = json.loads(handler.wfile.getvalue())['data']
            self.assertEqual(result['context_length'], 131072)
            handler.path = '/other'
            proxy.Relay.do_GET(handler)
            handler.send_error.assert_called_once_with(404)


class Workflow(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory(dir='/private/tmp', prefix=trial.PREFIX)
        self.addCleanup(self.home.cleanup)
        self.path = Path(self.home.name)
        self.args = argparse.Namespace(window=262144, output=self.path, assets=None,
                                      catalog=None, score=False, resume=True)
        (self.path / 'study.json').write_text(json.dumps(trial.recipe(self.args.window)))
        self.omit = False
        self.missing_marker = False
        for obj, attr, replacement in (
                (trial.candidate_assets, 'verified', Mock(return_value=Path('fake.gguf'))),
                (trial.study_catalog, 'load', Mock(return_value=[])),
                (runtime, 'session', self.session), (runtime, 'strict', Mock()),
                (phase1, 'verify', Mock()), (phase1, 'emit', Mock()),
                (candidate_server, 'factory', self.factory), (proxy, 'exchange', self.exchange),
                (study_hermes, 'conversation', self.conversation)):
            item = patch.object(obj, attr, replacement)
            item.start()
            self.addCleanup(item.stop)

    @contextmanager
    def session(self, engine, thinking, report, factory):
        report.update(elapsed_s=1, memory=dict(swapout_MiB=0))
        with tempfile.TemporaryDirectory() as path, factory(None, Path(path), thinking) as model:
            yield None, model

    def factory(self, key, filename, context):
        @contextmanager
        def launch(guard, root, thinking):
            cmd, env = candidate_server.inputs(key, filename, thinking, root, context)
            self.assertIn('--no-context-shift', cmd)
            self.assertEqual(env['LLAMA_CTX_SIZE'], str(self.args.window))
            (root / 'server.log').write_text('MTL0 KV buffer size = 1814.62 MiB')
            with candidate_server.native(key):
                yield filename.stem
        return launch

    def exchange(self, request, row, check, sink=None):
        self.assertEqual(request['reasoning_effort'], 'low')
        self.assertEqual(request['max_tokens'], 1536)
        if not self.missing_marker:
            retained = self.prompts[-1:] if self.omit else self.prompts
            text = 'Reasoning strength: 8. EXCLUDE_THIS ' + ' '.join(retained)
            proxy.observe(row, {'__verbose': {'prompt': text}})
        row.update(end=row['start']+1, prompt=200, cached=20, new=180, generated=3,
                   done=True, finish='stop')

    @contextmanager
    def conversation(self, guard, parent, model, thinking, catalog):
        self.prompts = []

        def ask(case, index):
            self.prompts.append(case['prompt'])
            request = proxy.settings(dict(model=model, stream=True), thinking, model)
            row = proxy.row_start()
            row.update(tool_hash=phase2.RENDERED, count=41, effort='medium')
            proxy.exchange(request, row, lambda: None)
            row['answer'] = case['answer']
            stats = dict(task=case['id'], model_calls=1, ordinal=index, kind=case['kind'],
                         elapsed=1.2, truncated=0, tool_calls=0, proposals=0,
                         **study_fixture.score(case, [], [], row['answer']))
            return stats, [row]
        yield ask, 0.1

    def test_complete_and_resume(self):
        report = trial.run(self.args)
        self.assertEqual((report['turns'], report['history_complete']), (6, 6))
        self.assertEqual(report['kv_mib'], 1814.62)
        self.assertNotIn('EXCLUDE_THIS', (self.path / 'block-000.jsonl').read_text())
        self.assertEqual(report, trial.run(self.args))
        self.args.window = 65536
        with self.assertRaisesRegex(RuntimeError, 'inputs differ'):
            trial.run(self.args)

    def test_missing_history_counted(self):
        self.omit = True
        self.assertEqual(trial.run(self.args)['history_complete'], 1)

    def test_unverified_attempt_excluded(self):
        self.missing_marker = True
        with self.assertRaisesRegex(RuntimeError, 'unverified'):
            trial.run(self.args)
        self.assertFalse((self.path / 'block-000.jsonl').exists())
        self.missing_marker = False
        self.assertEqual(trial.run(self.args)['attempts'], 1)


if __name__ == '__main__':
    unittest.main()
