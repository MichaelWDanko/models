"""Exercise subprocess boundaries that cannot rely on the parent's imports."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from experiments.agents import study_hermes
from experiments.community.community_runtime import ROOT


class PackageLayoutTests(unittest.TestCase):
    def test_isolated_mail_server_uses_only_copied_modules(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            profile = home / '.hermes' / 'profiles' / study_hermes.cove.NAME
            profile.mkdir(parents=True)
            (profile / 'config.yaml').write_text('{"agent": {}}')
            tools = [{'name': 'list_accounts'}]
            with patch.object(study_hermes.cove, 'configure', return_value={}):
                study_hermes.prepare(home, 'synthetic', False, tools)
            reply = subprocess.run(
                [sys.executable, '-B', '-E', '-S', 'synthetic_mail.py'], cwd=home,
                input='{"id": 1, "method": "tools/list"}\n', text=True,
                capture_output=True, check=True, timeout=10)
            self.assertEqual(json.loads(reply.stdout)['result']['tools'], tools)

    def test_benchmark_resolves_checkout_outside_repository(self):
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.run(
                [sys.executable, '-B', '-E', str(ROOT / 'benchmark'), '--help'],
                cwd=folder, capture_output=True, text=True, check=True, timeout=10)
            self.assertIn('self-test', result.stdout)

    def test_study_and_runtime_module_entry_points(self):
        for name in ('study.phase3', 'runtime.checkpoints', 'scoring.score_phase3'):
            with self.subTest(module=name):
                result = subprocess.run(
                    [sys.executable, '-B', '-E', '-m', 'experiments.' + name, '--help'],
                    cwd=ROOT, capture_output=True, text=True, check=True, timeout=10)
                self.assertIn('usage:', result.stdout)
