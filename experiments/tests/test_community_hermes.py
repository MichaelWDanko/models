"""Exercise the actual profile writer, with an inert fake checkout and no child process."""
import json
import signal
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.community import community_hermes as installation
from experiments.agents import cove
from experiments.agents import study_hermes


def executable(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('inert test placeholder')
    path.chmod(0o700)
    return path


class Installer(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.personal = self.root / 'fake-user'
        self.source = self.personal / 'local checkout'
        self.home = self.root / 'synthetic'
        self.home.mkdir(mode=0o700)
        self.venv = self.source / '.venv'
        self.hermes = executable(self.venv / 'bin/hermes')
        self.python = executable(self.venv / 'bin/python')
        sandbox = executable(self.root / 'sandbox-exec')
        self.revision = installation.HERMES_REVISION
        self.tracked_changes = ''

        def git(root, *args):
            if args == ('rev-parse', '--show-toplevel', 'HEAD'):
                return f'{root}\n{self.revision}\n'
            if args[0] == 'diff':
                return self.tracked_changes
            self.assertEqual(args, ('ls-tree', '--name-only', 'HEAD'))
            return '.env.example\nrun_agent.py\nREADME.md\ntools\n'

        for change in (patch.object(installation, 'SANDBOX', sandbox),
                       patch.object(installation, '_git', git),
                       patch.object(Path, 'home', return_value=self.personal),
                       patch.object(cove, 'installed', side_effect=AssertionError('managed profile accessed'))):
            change.start()
            self.addCleanup(change.stop)

    def test_modified_hermes_source(self):
        self.tracked_changes = 'run_agent.py\n'
        with self.assertRaisesRegex(RuntimeError, 'modified tracked files'):
            installation.check(self.source)

    def test_termination_race_only_accepts_a_dead_group(self):
        original = study_hermes.os
        with installation.use(self.source), patch.object(installation.time, 'sleep'), \
                patch.object(installation.os, 'killpg', side_effect=PermissionError), \
                patch.object(installation.subprocess, 'check_output') as ps:
            ps.side_effect = ['3 R\n7 ?Es', '3 R\n7 Z']
            study_hermes.os.killpg(7, signal.SIGTERM)
            ps.side_effect = None
            ps.return_value = '3 S\n7 Z\n7 R'
            with self.assertRaises(PermissionError):
                study_hermes.os.killpg(7, signal.SIGTERM)
        self.assertIs(study_hermes.os, original)

    def test_explicit_source_and_isolation(self):
        old = cove.configure, cove.installed
        installation.check(self.source)
        with self.assertRaisesRegex(RuntimeError, 'test stop'):
            with installation.use(self.source):
                params = study_hermes.prepare(self.home, 'test-model', True, [])
                self.assertEqual(params['args'][:5], ['/usr/bin/sandbox-exec', '-f',
                                 str(self.home / 'test.sb'), str(self.python), str(self.hermes)])
                self.assertEqual(params['env']['HOME'], str(self.home))
                self.assertEqual(params['env']['HERMES_HOME'], str(self.home / '.hermes'))
                policy = (self.home / 'test.sb').read_text()
                for required in ('(deny network*)', '(deny file-write*)', '(deny appleevent-send)',
                                 f'(subpath "{self.venv}")', f'(literal "{self.source}/run_agent.py")',
                                 f'(subpath "{self.source}/tools")', f'(subpath "{self.source}/gateway")',
                                 f'(deny file-read-data (subpath "{self.personal}")',
                                 f'(deny file-read-data (subpath "{self.source}"))'):
                    self.assertIn(required, policy)
                grants = policy.split('(allow file-read-data ', 1)[1].split('(deny appleevent-send)', 1)[0]
                for private in (f'{self.personal}/.hermes', f'(subpath "{self.source}")',
                                f'{self.source}/.env', f'{self.source}/logs', f'{self.source}/.git'):
                    self.assertNotIn(private, grants)
                profile = self.home / '.hermes' / 'profiles' / cove.NAME / 'config.yaml'
                data = json.loads(profile.read_text())
                self.assertEqual(data['agent']['max_turns'], 12)
                self.assertEqual(data['mcp_servers']['cove-mail']['args'][-1], str(self.home / 'synthetic_mail.py'))
                raise RuntimeError('test stop')
        self.assertEqual((cove.configure, cove.installed), old)

    def test_managed_install_uses_original_policy(self):
        checkout = self.personal / '.hermes/hermes-agent'
        checkout.mkdir(parents=True)
        with patch.object(cove, 'installed', return_value=self.venv) as lookup:
            with installation.use(None):
                study_hermes.prepare(self.home, 'test-model', False, [])
            lookup.assert_called_once()
        policy = (self.home / 'test.sb').read_text()
        self.assertIn(f'(subpath "{checkout}")', policy)
        self.assertIn(f'(deny file-read-data (subpath "{checkout}/.env"))', policy)
        with self.assertRaises(RuntimeError):
            installation.check(checkout)

    def test_disallow_missing_executables_or_wrong_revision(self):
        self.revision = '0' * 40
        with self.assertRaisesRegex(RuntimeError, 'pinned Hermes'):
            installation.check(self.source)
        self.revision = installation.HERMES_REVISION
        for binary in (self.python, self.hermes, installation.SANDBOX):
            binary.chmod(0o600)
            with self.assertRaises(RuntimeError):
                installation.check(self.source)
            binary.chmod(0o700)

    def test_uv_interpreter_has_narrow_read_access(self):
        uv = self.personal / '.local/share/uv/python'
        python = uv / 'cpython-3.14.9-macos-aarch64-none'
        target = executable(python / 'bin/python3.14')
        self.python.unlink()
        self.python.symlink_to(target)
        with installation.use(self.source):
            study_hermes.prepare(self.home, 'test-model', False, [])
        policy = (self.home / 'test.sb').read_text()
        self.assertIn(f'(subpath "{python}")', policy)
        self.assertNotIn(f'(subpath "{uv}")', policy)
        self.python.unlink()
        self.python.symlink_to(executable(self.personal / 'other/bin/python'))
        with self.assertRaises(RuntimeError):
            installation.check(self.source)

    def test_setup_command_python_directory(self):
        python = self.source / '.python/cpython-3.14.9-macos-aarch64-none'
        self.python.unlink()
        self.python.symlink_to(executable(python / 'bin/python3.14'))
        with installation.use(self.source):
            study_hermes.prepare(self.home, 'test-model', False, [])
        policy = (self.home / 'test.sb').read_text()
        self.assertIn(f'(subpath "{python}")', policy)
        self.assertNotIn(f'(subpath "{python.parent}")', policy)

    def test_bad_policy_and_links_stop_before_launch(self):
        (self.source / 'tools').symlink_to(self.personal, target_is_directory=True)
        with self.assertRaises(RuntimeError):
            installation.check(self.source)
        (self.source / 'tools').unlink()
        invalid = self.source / 'name"bad'
        invalid.mkdir()
        with self.assertRaisesRegex(RuntimeError, 'unsupported characters'):
            installation.check(invalid)
        original = cove.configure

        def changed(*args):
            params = original(*args)
            with (self.home / 'test.sb').open('a') as out:
                out.write('(allow file-read-data (subpath "/example"))\n')
            return params

        with patch.object(cove, 'configure', changed), installation.use(self.source):
            with self.assertRaisesRegex(RuntimeError, 'policy'):
                study_hermes.prepare(self.home, 'test-model', False, [])


if __name__ == '__main__':
    unittest.main()
