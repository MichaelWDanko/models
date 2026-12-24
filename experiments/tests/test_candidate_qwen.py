"""Synthetic files and mocks only. No oMLX imports or running services."""
import asyncio
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from experiments.runtime import candidate_qwen as qwen


class OffloadTests(unittest.TestCase):
    def test_allow_only_checked_wrappers_before_materialization(self):
        folder = Path('test-model')
        engine = SimpleNamespace(start=AsyncMock())
        offload = Mock()
        offload.apply_moe_expert_offload.return_value = 40
        caches = [SimpleNamespace(capacity=141, n_experts=256, expert_bytes=100) for _ in range(40)]
        offload.moe_offload_caches.return_value = caches
        qwen._install_checks(engine, offload, folder, 460000)
        offload.apply_moe_expert_offload(None, folder, .55)
        for change in (dict(capacity=142), dict(n_experts=128), dict(expert_bytes=101)):
            caches[0] = SimpleNamespace(**{**vars(caches[1]), **change})
            with self.assertRaisesRegex(RuntimeError, 'incomplete'):
                offload.apply_moe_expert_offload(None, folder, .55)
        with self.assertRaisesRegex(RuntimeError, 'unexpected'):
            offload.apply_moe_expert_offload(None, folder, 1)
        caches[0] = caches[1]
        offload.apply_moe_expert_offload(None, folder, .55)
        caches.pop()
        with self.assertRaisesRegex(RuntimeError, 'incomplete'):
            offload.apply_moe_expert_offload(None, folder, .55)

    def test_no_eager_load(self):
        original = AsyncMock()
        engine = SimpleNamespace(start=original)
        qwen._install_checks(engine, Mock(), Path('test'), 10)
        ms = SimpleNamespace(**qwen.SETTINGS, max_tool_result_tokens=None, mtp_enabled=False)
        child = SimpleNamespace(_model_settings=ms, _model_name='test', _trust_remote_code=False)
        ms.moe_expert_offload_enabled = False
        with self.assertRaisesRegex(RuntimeError, 'before load'):
            asyncio.run(engine.start(child))
        original.assert_not_called()
        ms.moe_expert_offload_enabled = True
        asyncio.run(engine.start(child))
        original.assert_awaited_once_with(child)


class SessionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / 'bin').mkdir()
        (self.root / 'bin/python').touch()
        self.model = 'Qwen3.6-35B-A3B-UD-Q3_K_XL-mlx'
        self.previous = qwen.server.MODEL
        self.guard = Mock(child=None, trace=None, history=[Mock(mask=1, out=0, external_power=True)])
        self.child = Mock(pid=42)
        self.child.poll.return_value = None
        self.status = dict(version='0.8.7', models_discovered=1, default_model=self.model,
                           loaded_models=[], total_requests=0, total_prompt_tokens=0,
                           total_cached_tokens=0, total_completion_tokens=0)
        self.health = dict(status='healthy', pid=42, mcp=None, engine_pool=dict(final_ceiling=20*2**30))
        self.row = dict(id=self.model, model_type='llm', engine_type='batched', loaded=False,
                        text_only_size=17*2**30, max_context_window=65536)
        self.tokens = [248058, 248045, 74455, 198, 248068, 271, 248069, 271]
        replies = {'/health': self.health, '/v1/models/status': dict(models=[self.row]),
                   '/api/status': self.status,
                   '/v1/tokenize': dict(max_model_len=65536, tokens=self.tokens)}
        self.api = Mock(side_effect=lambda path, *args: replies[path])
        self.log = ('moe expert offload: wrapped 40 layers at 55.0% residency\n'
                    'MoE offload: request=test hit_rate=50.0% hits=8 misses=8 '
                    'fetched=2.1 MB prompt=13 output=3\n')
        self.launcher = Mock(side_effect=self.spawn)
        for p in (patch.multiple(qwen.server, RUNTIME=self.root, _api=self.api,
                                 read=Mock(return_value='p42\nn127.0.0.1:19856')),
                  patch.object(qwen.shutil, 'disk_usage', return_value=Mock(free=100*2**30)),
                  patch.object(qwen, '_inputs', return_value=[]),
                  patch.object(qwen.sp, 'Popen', self.launcher)):
            p.start()
            self.addCleanup(p.stop)

    def spawn(self, command, *, cwd, env, **kwargs):
        self.home = cwd
        self.assertEqual(command[0], '/usr/bin/sandbox-exec')
        self.assertEqual(env['HF_HUB_OFFLINE'], '1')
        self.assertEqual(env['HOME'], str(cwd))
        self.assertEqual(list((cwd / 'ssd').iterdir()), [])
        compile((cwd / 'checked_start.py').read_text(), 'checked_start.py', 'exec')
        base = cwd / 'state'
        settings = json.loads((base / 'model_settings.json').read_text())['models'][self.model]
        self.assertEqual(settings['moe_expert_offload_resident_fraction'], .55)
        self.assertTrue(settings['moe_expert_offload_enabled'])
        self.assertIs(settings['enable_thinking'], False)
        self.assertEqual(settings['model_type_override'], 'llm')
        self.row['model_path'] = str(cwd / 'models' / self.model)

        def arg(key):
            return command[command.index(key) + 1]

        cache = dict(enabled=True, ssd_cache_dir=arg('--paged-ssd-cache-dir'),
                     ssd_cache_max_size=arg('--paged-ssd-cache-max-size'),
                     hot_cache_max_size=arg('--hot-cache-max-size'),
                     hot_cache_write_through='--hot-cache-write-through' in command)
        settings = dict(scheduler=dict(max_concurrent_requests=int(arg('--max-concurrent-requests'))),
                        cache=cache, memory=dict(memory_guard_tier=arg('--memory-guard'),
                                               prefill_memory_guard=True))
        (base / 'settings.json').write_text(json.dumps(settings))
        (base / 'logs').mkdir()
        (base / 'logs/server.log').write_text(self.log)
        return self.child

    def trial(self):
        rows = []
        with qwen.factory('Q3', telemetry=rows.append)(self.guard, self.root, False) as model:
            self.assertEqual(qwen.server.MODEL, self.model)
            self.assertEqual(model, self.model)
            self.assertNotIn('/v1/tokenize', [call.args[0] for call in self.api.call_args_list])
            self.status.update(loaded_models=[model], total_requests=1, total_prompt_tokens=13,
                               total_cached_tokens=0, total_completion_tokens=3)
        return rows

    def assert_clean(self):
        self.assertIsNone(self.guard.child)
        self.assertEqual(qwen.server.MODEL, self.previous)
        self.child.terminate.assert_called_once()
        self.assertFalse(self.home.exists())

    def test_validated_q3(self):
        result, = self.trial()
        self.assertEqual((result['expert_hits'], result['expert_misses'], result['fetched_MB']),
                         (8, 8, 2.1))
        self.assert_clean()

    def test_wrong_telemetry(self):
        self.log = self.log.splitlines()[0]
        with self.assertRaisesRegex(RuntimeError, 'telemetry'):
            self.trial()
        self.assert_clean()

    def test_mode_drift(self):
        self.tokens.pop()
        with self.assertRaisesRegex(RuntimeError, 'template'):
            self.trial()
        self.assert_clean()

    def test_refuse_if_insufficient_capacity(self):
        self.health['engine_pool']['final_ceiling'] = 8 * 2**30
        with self.assertRaisesRegex(RuntimeError, 'admission'):
            self.trial()
        self.assert_clean()

    def test_refuse_unknown_or_thinking(self):
        with self.assertRaises(ValueError):
            qwen.factory('Q5')
        with self.assertRaisesRegex(RuntimeError, 'thinking'):
            with qwen.factory('Q4')(self.guard, self.root, True):
                self.fail('unexpected reasoning mode')
        self.launcher.assert_not_called()


if __name__ == '__main__':
    unittest.main()
