"""Optional public GGUF downloads, isolated from existing caches. Never run repository code."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from urllib.request import urlopen

ASSETS = {
    'muse': ('meta-models/Muse-Glimmer-1.5-30B-GGUF', '916bf4e6737f6e99751310a7d4c569f21da516aa',
             'Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf', 15686273440,
             'ded20b3bb3e98b9872a53e6e4c59b4b2e4c77d793c9559ac5c534d415addeb91'),
    'oss': ('ggml-org/gpt-oss-20b-GGUF', '41e8a94d15d62070b36cf4553a0250717ecf46b8',
            'gpt-oss-20b-MXFP4.gguf', 12109566624,
            '27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901'),
    'qwen38': ('ggml-org/Qwen3.8-27B-GGUF', '04022f64f79dd60cc01a1916a0021683f6bf5a06',
               'Qwen3.8-27B-Q4_K_M.gguf', 19403678976,
               '53c76c79094c8f908c185c12a7b341454be014f18bf43f140c4589890657c8cb')
}


def owned(root):
    if root.is_symlink() or root.resolve().parent != Path('/private/tmp') or not root.name.startswith('local-agent-assets-'):
        raise ValueError('use a new /private/tmp/local-agent-assets-... directory')
    root.mkdir(mode=0o700, exist_ok=True)
    if root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise RuntimeError('private directory required')


def verified(root, key):
    owned(root)
    _, _, name, size, digest = ASSETS[key]
    path = root / name
    if path.is_symlink() or path.stat().st_size != size:
        raise ValueError('wrong model file')
    with path.open('rb') as f:
        if f.read(4) != b'GGUF':
            raise ValueError('format mismatch')
        f.seek(0)
        actual = hashlib.sha256()
        while chunk := f.read(2**20):
            actual.update(chunk)
    if actual.hexdigest() != digest:
        raise ValueError('digest mismatch')
    return path.resolve()


def download(root, key):
    owned(root)
    repo, rev, name, size, digest = ASSETS[key]
    with urlopen(f'https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true', timeout=30) as response:
        entry = json.load(response)
    file, = [r for r in entry['siblings'] if r['rfilename'] == name]
    if (entry['id'] != repo or entry['sha'] != rev or entry['cardData']['license'] != 'apache-2.0'
            or entry['gated'] or entry['private'] or file['size'] != size or file['lfs']['sha256'] != digest):
        raise ValueError('unverified metadata')
    path = root / name
    if shutil.disk_usage(root).free < size + 60 * 2**30:
        raise RuntimeError('insufficient space')
    with path.open('xb') as out:
        result = subprocess.run(['/usr/bin/curl', '-q', '--fail', '--silent', '--location', '--proto', '=https',
                                 '--connect-timeout', '30', '--speed-limit', '20000', '--speed-time', '90',
                                 '--max-filesize', str(size), f'https://huggingface.co/{repo}/resolve/{rev}/{name}'],
                                stdout=out, stdin=subprocess.DEVNULL)
    if result.returncode:
        raise RuntimeError(f'download error {result.returncode}, retain incomplete asset')
    verified(root, key)
    print(name, size, digest, 'verified')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path)
    cli.add_argument('asset', choices=ASSETS)
    args = cli.parse_args()
    download(args.root, args.asset)
