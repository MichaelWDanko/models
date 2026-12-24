"""Offline lifecycle tests. Use synthetic files, a fake child and mock HTTP replies."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from experiments.runtime import study_omlx as server


class ServerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.runs = self.root / 'runs'
        self.runs.mkdir()
        (self.root / 'bin').mkdir()
        (self.root / 'bin/python').touch()
        for name in ('config.json', 'generation_config.json', 'chat_template.jinja',
                     'model.safetensors.index.json', 'tokenizer.json', 'tokenizer_config.json',
                     'processor_config.json', 'model-00001-of-00003.safetensors'):
            (self.root / name).touch()
        self.guard = Mock(child=None, failure=None)
        self.child = Mock(pid=42)
        self.child.poll.return_value = None
        self.health = dict(status='healthy', pid=42, mcp=None, engine_pool=dict(final_ceiling=1))
        self.status = dict(version='0.8.7', models_discovered=1, default_model=server.MODEL,
                           loaded_models=[], total_requests=0, total_prompt_tokens=0,
                           total_cached_tokens=0, total_completion_tokens=0)
        self.model = dict(id=server.MODEL, model_type='llm', engine_type='batched',
                          max_context_window=65536)
        self.tokenized = dict(max_model_len=65536, token_strs=['<|tool>', '<channel|>'])
        responses = {'/health': self.health, '/v1/models/status': dict(models=[self.model]),
                     '/api/status': self.status, '/v1/tokenize': self.tokenized}
        self.api = Mock(side_effect=lambda path, *args: responses[path])
        for p in [patch.multiple(server, RUNTIME=self.root, WEIGHTS=self.root, SHARD_BYTES=(0,),
                                 TEMPLATE_SHA256=hashlib.sha256(b'').hexdigest(),
                                 read=Mock(return_value='p42\nn127.0.0.1:19856'), _api=self.api),
                  patch.object(server.shutil, 'disk_usage', return_value=Mock(free=100*2**30)),
                  patch.object(server.sp, 'Popen', side_effect=self.spawn)]:
            p.start()
            self.addCleanup(p.stop)

    def spawn(self, command, *, cwd, env, **kwargs):
        self.assertEqual(env['HOME'], str(cwd))
        self.assertEqual(env['HF_HUB_OFFLINE'], '1')
        self.assertEqual(command[0], '/usr/bin/sandbox-exec')
        self.assertEqual(list((cwd / 'ssd').iterdir()), [])
        self.model['model_path'] = str(cwd / 'models' / server.MODEL)
        cache = dict(enabled=True, ssd_cache_dir=str(cwd / 'ssd'), ssd_cache_max_size='9GB',
                     hot_cache_max_size='512MB', hot_cache_write_through=True)
        settings = dict(scheduler=dict(max_concurrent_requests=1), cache=cache,
                        memory=dict(memory_guard_tier='balanced', prefill_memory_guard=True))
        (cwd / 'state/settings.json').write_text(json.dumps(settings))
        return self.child

    def assert_clean(self):
        self.assertIsNone(self.guard.child)
        self.child.terminate.assert_called_once()
        self.child.wait.assert_called()
        self.assertEqual(list(self.runs.iterdir()), [])

    def test_fresh_then_loaded(self):
        with server.serve(self.guard, self.runs, False) as model:
            self.assertEqual(model, server.MODEL)
            self.assertNotIn('/v1/tokenize', [c.args[0] for c in self.api.call_args_list])
            self.status.update(loaded_models=[model], total_requests=2, total_prompt_tokens=320,
                               total_cached_tokens=64, total_completion_tokens=7)
            self.assertEqual(server.counters(), dict(requests=2, prompt=320, cached=64, generated=7))
        self.assertEqual(self.api.call_args.args[0], '/v1/tokenize')
        self.assert_clean()

    def test_wrong_mode_or_missing_tools(self):
        with self.assertRaisesRegex(RuntimeError, 'template'):
            server.verify_template(True)
        self.tokenized['token_strs'] = ['<|think|>', '<|tool>']
        server.verify_template(True)
        with self.assertRaisesRegex(RuntimeError, 'template'):
            server.verify_template(False)
        self.tokenized['token_strs'] = ['<channel|>']
        with self.assertRaisesRegex(RuntimeError, 'template'):
            server.verify_template(False)

    def test_refuse_wrong_context(self):
        self.model['max_context_window'] = 32768
        with self.assertRaisesRegex(RuntimeError, 'context'):
            with server.serve(self.guard, self.runs, True):
                self.fail('accepted mismatched model settings')
        self.assert_clean()

    def test_refuse_nonempty_counters(self):
        self.status['total_cached_tokens'] = 1
        with self.assertRaisesRegex(RuntimeError, 'counters'):
            with server.serve(self.guard, self.runs, True):
                self.fail('accepted stale counters')
        self.assert_clean()

    def test_reap_stuck_child_on_failure(self):
        self.child.wait.side_effect = [subprocess.TimeoutExpired('stub', 10), 0]
        with self.assertRaisesRegex(RuntimeError, 'interrupted'):
            with server.serve(self.guard, self.runs, True):
                raise RuntimeError('interrupted')
        self.child.kill.assert_called_once()
        self.assert_clean()


if __name__ == '__main__':
    unittest.main()
