"""Mock the build boundary completely. No network, real installs or profiles."""
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from experiments.community import community_setup as setup


class SetupTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name) / 'cache'
        llama = root / setup.LLAMA.name
        for replacement in (
            patch.multiple(setup, ROOT=root, LLAMA=llama, SERVER=llama / 'build/bin/llama-server',
                           HERMES=root / setup.HERMES.name),
            patch.object(setup.platform, 'machine', return_value='arm64'),
            patch.object(setup.sys, 'platform', 'darwin'),
            patch.object(setup.shutil, 'which', side_effect=lambda name: '/bin/' + name),
            patch.object(setup.shutil, 'disk_usage', return_value=SimpleNamespace(free=70 * 2**30)),
            patch.object(subprocess, 'run', side_effect=self.build),
            patch('builtins.print'),
        ):
            replacement.start()
            self.addCleanup(replacement.stop)
        self.commands = []

    def build(self, command, cwd, env, stdin, check):
        self.assertTrue(check)
        self.assertEqual(stdin, subprocess.DEVNULL)
        self.assertEqual(env['HOME'], str(setup.ROOT))
        self.assertFalse({'VIRTUAL_ENV', 'GIT_DIR', 'UV_INDEX_URL', 'GITHUB_TOKEN'} & env.keys())
        self.commands.append(command)
        if command[:2] == ('git', 'init'):
            (cwd / '.git').mkdir()
        elif command[:2] == ('git', 'checkout'):
            (cwd / '.git/HEAD').write_text(command[-1] + '\n')
        elif command[:2] == ('cmake', '--build'):
            self.executable(setup.SERVER)
        elif command[:2] == ('uv', 'sync'):
            self.assertEqual(env['UV_PYTHON_INSTALL_DIR'], str(setup.HERMES / '.python'))
            for name in ('python', 'hermes'):
                self.executable(cwd / '.venv/bin' / name)

    @staticmethod
    def executable(file):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.touch(mode=0o700)

    def test_cache_then_agent_only_builds_missing_tools(self):
        with patch.dict(os.environ, dict(UV_INDEX_URL='private', VIRTUAL_ENV='private',
                                         GIT_DIR='private', GITHUB_TOKEN='private')):
            setup.setup('cache')
        self.assertFalse(setup.HERMES.exists())
        self.assertEqual(setup.ROOT.stat().st_mode & 0o077, 0)
        self.assertIn(('git', 'fetch', '--depth=1', '--no-tags',
                       'https://github.com/ggml-org/llama.cpp.git', setup.LLAMA_REVISION), self.commands)
        self.assertTrue(any('-DGGML_METAL=ON' in c for c in self.commands))
        self.assertTrue(any('llama-server' in c for c in self.commands))
        self.commands.clear()
        setup.setup('muse')
        self.assertFalse(any(c[0] == 'cmake' for c in self.commands))
        self.assertIn(('git', 'fetch', '--depth=1', '--no-tags',
                       'https://github.com/NousResearch/hermes-agent.git', setup.HERMES_REVISION), self.commands)
        self.assertIn(('uv', 'sync', '--frozen', '--extra', 'mcp', '--python', '3.14'), self.commands)
        self.commands.clear()
        for key in ('cache', 'oss-low', 'oss-medium'):
            setup.setup(key)
        self.assertFalse(self.commands)

    def test_rejects_unsupported_and_missing_prerequisites_before_fetch(self):
        with self.assertRaises(ValueError):
            setup.setup('unexpected')
        with patch.object(setup.platform, 'machine', return_value='x86_64'):
            with self.assertRaisesRegex(RuntimeError, 'arm64'):
                setup.setup('cache')
        with patch.object(setup.shutil, 'which', side_effect=lambda key: key != 'uv'):
            with self.assertRaisesRegex(RuntimeError, 'uv'):
                setup.setup('muse')
        with patch.object(setup.shutil, 'disk_usage', return_value=SimpleNamespace(free=70 * 2**30 - 1)):
            with self.assertRaisesRegex(RuntimeError, '70 GiB'):
                setup.setup('cache')
        self.assertFalse(setup.LLAMA.exists())
        self.assertFalse(any(c[0] == 'git' for c in self.commands))

    def test_preserves_existing_directories_and_rejects_links(self):
        setup.private_root()
        setup.HERMES.mkdir()
        marker = setup.HERMES / 'keep'
        marker.write_text('untouched')
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            setup.setup('muse')
        self.assertEqual(marker.read_text(), 'untouched')
        setup.LLAMA.symlink_to(setup.HERMES)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            setup.setup('cache')
        self.assertFalse(self.commands)

    def test_failed_build_is_never_reused_or_overwritten(self):
        with patch.object(subprocess, 'run', side_effect=[
                None, subprocess.CalledProcessError(1, 'git')]):
            with self.assertRaisesRegex(RuntimeError, 'Move the incomplete'):
                setup.setup('cache')
        self.assertTrue(setup.LLAMA.exists())
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            setup.setup('cache')
        self.assertFalse(self.commands)

    def test_changed_checkout_is_preserved_and_rejected(self):
        setup.setup('cache')
        head = setup.LLAMA / '.git/HEAD'
        head.write_text('ref: refs/heads/main\n')
        self.commands.clear()
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            setup.setup('cache')
        self.assertEqual(head.read_text(), 'ref: refs/heads/main\n')
        self.assertFalse(self.commands)


if __name__ == '__main__':
    unittest.main()
