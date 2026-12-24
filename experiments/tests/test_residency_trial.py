"""Offline checks with a fake oMLX engine. Never open model files here."""
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock

from experiments.study import residency_trial as trial


class ResidencyTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        self.folder = self.home / 'models' / trial.server.MODEL
        self.engine = SimpleNamespace(start=AsyncMock())
        self.offload = Mock()
        self.offload.apply_moe_expert_offload.return_value = 30
        self.caches = [SimpleNamespace(capacity=70, n_experts=128,
                                       expert_bytes=trial.SAVINGS // (30 * 58)) for _ in range(30)]
        self.offload.moe_offload_caches.return_value = self.caches
        self.settings = SimpleNamespace(enable_thinking=True, max_context_window=65536,
                                        max_tool_result_tokens=None, moe_expert_offload_enabled=True,
                                        moe_expert_offload_resident_fraction=.55, mtp_enabled=False)
        self.model = SimpleNamespace(_model_settings=self.settings, _model_name=str(self.folder),
                                     _trust_remote_code=False, _model=None)
        (self.home / 'state/logs').mkdir(parents=True)
        self.log = self.home / 'state/logs/server.log'

    def test_partial_checks_before_and_after_load(self):
        launch = self.engine.start
        trial._install_checks(self.engine, self.offload, self.folder, True, trial.SAVINGS)
        self.settings.moe_expert_offload_enabled = False
        with self.assertRaisesRegex(RuntimeError, 'before load'):
            asyncio.run(self.engine.start(self.model))
        launch.assert_not_awaited()
        self.settings.moe_expert_offload_enabled = True
        self.assertEqual(self.offload.apply_moe_expert_offload(None, self.folder, .55), 30)
        self.caches[0].capacity = 69
        with self.assertRaisesRegex(RuntimeError, 'slot count'):
            self.offload.apply_moe_expert_offload(None, self.folder, .55)
        self.caches.pop(0)
        with self.assertRaisesRegex(RuntimeError, 'layers'):
            asyncio.run(self.engine.start(self.model))
        self.caches.append(self.caches[0])
        asyncio.run(self.engine.start(self.model))
        self.assertEqual((self.home / 'wrapped').read_text(), '30')

    def test_full_rejects_offload(self):
        trial._install_checks(self.engine, self.offload, self.folder, False, trial.SAVINGS)
        self.settings.moe_expert_offload_enabled = False
        with self.assertRaisesRegex(RuntimeError, 'policy'):
            self.offload.apply_moe_expert_offload(None, self.folder, .55)
        self.offload.moe_offload_caches.return_value = []
        asyncio.run(self.engine.start(self.model))
        self.log.write_text('No offload\n')
        self.assertEqual(trial.telemetry(self.home, False, 3)['wrapped'], 0)

    def test_private_config(self):
        config = self.home / 'state/model_settings.json'
        config.write_text(json.dumps({'models': {trial.server.MODEL: {'enable_thinking': True}}}))
        command, env = trial._setup(self.home,
            ['sandbox-exec', '-I', '-B', '-m', 'omlx.cli', 'serve'], {'HF_HUB_OFFLINE': '1'}, True)
        self.assertEqual(env['HF_HUB_OFFLINE'], '1')
        self.assertEqual(command[:3], ['sandbox-exec', '-I', '-B'])
        compile(Path(command[3]).read_text(), 'startup', 'exec')
        settings = json.loads(config.read_text())['models'][trial.server.MODEL]
        self.assertTrue(settings['moe_expert_offload_enabled'])
        self.assertTrue(settings['enable_thinking'])
        self.assertEqual(settings['moe_expert_offload_resident_fraction'], .55)

    def test_telemetry_complete_or_rejected(self):
        (self.home / 'wrapped').write_text('30')
        (self.home / 'released').write_text('48\n24\n')
        self.log.write_text('moe expert offload: wrapped 30 layers at 55.0% residency\n'
                            'MoE offload: request=fake hit_rate=50.0% hits=1 misses=1 '
                            'fetched=3.2 MB prompt=123 output=5\n')
        for partial, requests in [(True, 2), (False, 1), (True, 0)]:
            with self.assertRaisesRegex(RuntimeError, 'telemetry'):
                trial.telemetry(self.home, partial, requests)
        stats = trial.telemetry(self.home, True, 1)
        self.assertEqual(stats, dict(wrapped=30, slots=70, releases=2, released_bytes=72,
                                     hits=1, misses=1, fetched_MB=3.2))

    def test_same_schedule(self):
        full, partial = trial.recipe('full'), trial.recipe('55')
        self.assertEqual([k for k in full if full[k] != partial[k]], ['policy'])
        self.assertEqual(full['max_tokens'], 1536)
        self.assertEqual(full['context'], 65536)
        (seed, chats), = trial.allowance.schedule(full['only'])
        (scenario, arm), = chats[0]
        self.assertEqual((seed, len(chats), scenario['id'], len(scenario[arm])),
                         (719, 1, 'conv_revision_01', 6))
