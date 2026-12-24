"""Locate and verify the original inputs without changing the daily server."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
from unittest.mock import patch
from urllib.request import urlopen

from experiments.runtime import candidate_assets
from experiments.runtime import checkpoints as cp
from experiments.community import community_cache
from experiments.community import community_results as results
from experiments.community import community_setup

ROOT = Path(__file__).resolve().parents[2]
CACHE = Path.home() / 'Library' / 'Caches' / 'local-agent-study' / 'weights'


def verify_inputs():
    for name in ('Runtime-Audit', 'Agent-Study'):
        manifest = ROOT / 'Docs' / 'Benchmarks' / (name + '.sha256')
        for line in manifest.read_text().splitlines():
            digest, relative = line.split(None, 1)
            path = ROOT / relative
            if (not path.resolve().is_relative_to(ROOT) or not path.is_file()
                    or hashlib.sha256(path.read_bytes()).hexdigest() != digest):
                raise ValueError(f'Original study input differs: {relative}. Use a clean study checkout.')


def asset(key):
    return community_cache.ASSET if key == 'cache' else candidate_assets.ASSETS[key.split('-')[0]]


def weights(key, explicit=None):
    name = asset(key)[2]
    bundled = ROOT / 'gguf' / 'gemma4' / cp.MODEL / name
    if explicit is not None:
        return explicit
    if key == 'cache' and bundled.is_file():
        return bundled
    return CACHE / name


def verify_weights(key, path):
    _, _, name, size, digest = asset(key)
    if not path.is_file():
        raise ValueError(f'Missing weights. Run ./benchmark fetch {key} or supply --weights PATH.')
    if path.is_symlink() or path.stat().st_size != size or path.name != name:
        raise ValueError('Use the original GGUF file with the exact study filename and size.')
    with path.open('rb') as stream:
        if stream.read(4) != b'GGUF':
            raise ValueError('Expected a GGUF model.')
        stream.seek(0)
        actual = hashlib.sha256()
        while chunk := stream.read(2**20):
            actual.update(chunk)
    if actual.hexdigest() != digest:
        raise ValueError('Model checksum mismatch. The existing file was left untouched.')
    return path.resolve()


def verify_publisher(key):
    repo, rev, name, size, digest = asset(key)
    api = 'https://huggingface.co/api/models/'
    with urlopen(f'{api}{repo}/revision/{rev}?blobs=true', timeout=30) as response:
        entry = json.load(response)
    file, = [r for r in entry['siblings'] if r['rfilename'] == name]
    license_id = entry['cardData'].get('license')
    # The historical ggml-org conversion names the base model without a license field.
    if key == 'cache' and not license_id and entry['cardData'].get('base_model') in (
            'google/gemma-4-26B-A4B-it', ['google/gemma-4-26B-A4B-it']):
        with urlopen(api + 'google/gemma-4-26B-A4B-it', timeout=30) as response:
            base = json.load(response)
        if base['id'] == 'google/gemma-4-26B-A4B-it':
            license_id = base['cardData'].get('license')
    if (entry['id'] != repo or entry['sha'] != rev or entry['private'] or entry['gated']
            or license_id != 'apache-2.0' or file['size'] != size or file['lfs']['sha256'] != digest):
        raise ValueError('Unverified publisher, revision, license or model metadata.')


def fetch(key):
    repo, rev, name, size, _ = asset(key)
    path = weights(key)
    if path.exists() or path.is_symlink():
        verify_weights(key, path)
        print('Existing weights verified. No download needed.')
        return
    community_setup.private_root()
    CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
    if CACHE.is_symlink() or CACHE.stat().st_uid != os.getuid() or CACHE.stat().st_mode & 0o077:
        raise ValueError('A private, user-owned weights cache is required.')
    if shutil.disk_usage(CACHE).free < size + 60 * 2**30:
        raise ValueError('Need space for the model plus 60 GiB free after downloading.')
    print(f'Checking {repo} before downloading {size / 1e9:.2f} GB.', flush=True)
    verify_publisher(key)
    # Only the verified file becomes visible at the final name. Never replace an existing file.
    with tempfile.TemporaryDirectory(dir=CACHE) as folder:
        pending = Path(folder) / name
        with pending.open('xb') as out:
            subprocess.run(['/usr/bin/curl', '-q', '--fail', '--location', '--proto', '=https',
                            '--connect-timeout', '30', '--speed-limit', '20000', '--speed-time', '90',
                            '--progress-bar', '--max-filesize', str(size),
                            f'https://huggingface.co/{repo}/resolve/{rev}/{name}'],
                           stdout=out, stdin=subprocess.DEVNULL, check=True)
        verify_weights(key, pending)
        os.link(pending, path)
    print('Verified GGUF saved in the study cache.')


def server(explicit=None):
    """The historical wrapper and a direct build need different invocation flags."""
    if explicit:
        path, wrapped = explicit.resolve(), False
    elif community_setup.SERVER.is_file():
        path, wrapped = community_setup.SERVER, False
    elif cp.WRAPPER.is_file():
        path, wrapped = cp.WRAPPER, True
    else:
        path, wrapped = Path(shutil.which('llama-server') or '/nonexistent'), False
    if not path.is_file() or not os.access(path, os.X_OK):
        raise ValueError('Missing llama-server.')
    version = subprocess.check_output([str(path), '--version'], stderr=subprocess.STDOUT,
                                      timeout=15, text=True)
    if not re.search(r'(?mi)^version: .*\b' + results.LLAMA_REVISION + r'[0-9a-f]*\b', version):
        raise ValueError('Expected llama.cpp revision 7b923e60a.')
    return path, wrapped


@contextmanager
def launcher(path, wrapped):
    if wrapped:
        yield
        return
    # The original drivers pass settings in the environment to an exec-only wrapper.
    with tempfile.TemporaryDirectory(prefix='study-runtime-', dir='/private/tmp') as tmp:
        wrapper = Path(tmp) / 'start.sh'
        wrapper.write_text(
            '#!/bin/sh\nset -eu\nexec ' + shlex.quote(str(path)) +
            ' --host "$LLAMA_HOST" --port "$LLAMA_PORT" --ctx-size "$LLAMA_CTX_SIZE"'
            ' --parallel 1 --batch-size 1024 --ubatch-size 256 --gpu-layers all'
            ' --flash-attn auto --reasoning "${LLAMA_REASONING:-off}"'
            ' --cache-prompt --cont-batching --jinja "$@"\n')
        wrapper.chmod(0o700)
        with patch.object(cp, 'WRAPPER', wrapper):
            yield
