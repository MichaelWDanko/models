"""Exercise the contributor commands without a model, a network or a personal profile."""
from contextlib import nullcontext, redirect_stdout, redirect_stderr
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from experiments.community import community_cli as cli
from experiments.community import community_runtime as runtime
from .test_community_results import MACHINE
from .test_score_phase3 import candidate_block


class ContributorPath(unittest.TestCase):
    def invoke(self, *args, status=0):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            self.assertEqual(cli.main(args), status, output.getvalue())
        return output.getvalue()

    def test_first_block_resume_and_review(self):
        # Use the original schedule, block writer, resume checks and scorers.
        run_id = cli.secrets.token_hex(6)
        path = cli.TMP / ('hermes-screen-community-' + run_id)
        self.assertFalse(path.exists())
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        deps = {'Server': (None, True), 'Weights': Path('fake'), 'Tool catalog': []}
        blocks = []

        def batch(root, catalog, n, seed, chats, save, **options):
            blocks.append(n)
            for row in candidate_block(n, (seed, chats), 'muse'):
                save(row)

        def probe(*args):
            cli.phase1.emit(lookup=True, effort_signal=True)

        with patch.object(cli.secrets, 'token_hex', return_value=run_id), \
                patch.object(cli, 'environment', return_value=(MACHINE, deps)), \
                patch.multiple(cli.host, host_checks=nullcontext, preflight=lambda: None), \
                patch.object(cli.hermes, 'use', return_value=nullcontext()), \
                patch.object(cli.phase3, 'smoke', probe), patch.object(cli.phase2, 'batch', batch):
            first = self.invoke('run', 'muse', '--first-block')
            self.assertIn('--resume ' + run_id, first)
            self.assertFalse((path / 'public.json').exists())
            self.assertEqual(blocks, [0])
            with patch.object(cli, 'environment', return_value=(dict(MACHINE, memory_gib=64), deps)):
                self.assertIn('changed', self.invoke('run', 'muse', '--resume', run_id, status=1))
            self.assertIn('differ', self.invoke('run', 'oss-low', '--resume', run_id, status=1))
            completed = self.invoke('run', 'muse', '--resume', run_id)
            self.assertIn('92/92 correct', completed)
            self.assertEqual(blocks, list(range(18)))
            self.assertIn('Already finished', self.invoke('run', 'muse', '--resume', run_id, status=1))
        report = path / 'public.json'
        validated = self.invoke('preview', str(report))
        self.assertIn(report.read_text(), validated)
        self.assertIn(cli.ISSUES, validated)
        self.assertNotIn(run_id, validated)
        unexpected = dict(json.loads(report.read_text()), private='DO_NOT_SHARE')
        report.write_text(json.dumps(unexpected))
        rejected = self.invoke('preview', str(report), status=1)
        self.assertNotIn('DO_NOT_SHARE', rejected)
        self.assertNotIn(cli.ISSUES, rejected)

    def test_no_inference_or_personal_catalog_in_check(self):
        with patch.object(cli.host, 'machine', return_value=MACHINE), \
                patch.object(cli.host, 'preflight'), patch.object(cli.hermes, 'check'), \
                patch.object(runtime, 'server'), patch.object(runtime, 'verify_weights'), \
                patch.object(cli.study_catalog, 'load', side_effect=AssertionError), \
                patch.object(cli.cache, 'run', side_effect=AssertionError):
            self.assertIn('Preflight passed', self.invoke('check', 'cache'))
            self.assertIn('--catalog', self.invoke('check', 'muse', status=1))
            with patch.object(cli.host, 'machine', return_value=dict(MACHINE, memory_gib=8)):
                self.assertIn('unified memory', self.invoke('run', 'cache', status=1))
        with patch.object(cli, 'environment', side_effect=KeyboardInterrupt):
            self.assertIn('Interrupted', self.invoke('run', 'cache', status=130))

    def test_fresh_fetch_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            body = b'GGUFsample'
            sha = hashlib.sha256(body).hexdigest()
            asset = ('org/model', 'abc', 'fake.gguf', len(body), sha)
            entry = dict(id=asset[0], sha=asset[1], private=False, gated=False,
                         cardData=dict(license='apache-2.0'),
                         siblings=[dict(rfilename=asset[2], size=len(body), lfs=dict(sha256=sha))])

            def download(command, stdout, **kw):
                self.assertTrue(command[-1].endswith('/org/model/resolve/abc/fake.gguf'))
                stdout.write(body)

            with patch.object(runtime, 'asset', return_value=asset), \
                    patch.object(runtime, 'CACHE', folder / 'weights'), \
                    patch.object(runtime.community_setup, 'ROOT', folder), \
                    patch.object(runtime.shutil, 'disk_usage', return_value=type('Disk', (), {'free': 2**38})), \
                    patch.object(runtime.subprocess, 'run', side_effect=download) as get, \
                    patch.object(runtime, 'urlopen', side_effect=lambda *a, **kw: io.StringIO(json.dumps(entry))):
                self.invoke('fetch', 'muse')
                self.invoke('fetch', 'muse')
                path = runtime.weights('muse')
                path.write_bytes(b'GGUFalter!')
                self.assertIn('checksum', self.invoke('fetch', 'muse', status=1))
                self.assertEqual(path.read_bytes(), b'GGUFalter!')
                get.assert_called_once()
                entry['sha'] = 'different'
                with self.assertRaises(ValueError):
                    runtime.verify_publisher('muse')

    def test_direct_binary_uses_exact_arguments(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a server's binary"
            path.write_text('#!/bin/sh\nif test "$1" = --version; then echo "version: 1.2 (commit 7b923e60a)"; else printf "%s\\n" "$@"; fi\n')
            path.chmod(0o700)
            original = runtime.cp.WRAPPER
            with runtime.launcher(*runtime.server(path)):
                env = dict(LLAMA_HOST='127.0.0.1', LLAMA_PORT='19856', LLAMA_CTX_SIZE='65536')
                args = subprocess.check_output([runtime.cp.WRAPPER, '-m', 'some file'], env=env,
                                               text=True).splitlines()
                self.assertEqual(args[:6], ['--host', '127.0.0.1', '--port', '19856', '--ctx-size', '65536'])
                self.assertEqual(args[-2:], ['-m', 'some file'])
            self.assertEqual(original, runtime.cp.WRAPPER)
            path.write_text('#!/bin/sh\necho "version: wrong"\n')
            with self.assertRaises(ValueError):
                runtime.server(path)
