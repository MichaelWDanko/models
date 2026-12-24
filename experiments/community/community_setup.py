"""Opt-in source builds for the contributor command. Never fetch model weights here.

Requires Apple developer tools, Git and CMake on an Apple silicon Mac, plus uv
for Hermes. Allow 10 GiB for setup on top of the benchmark's 60 GiB reserve.
Both installs live under a private, versioned cache outside the checkout.
"""
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from experiments.community.community_results import CANDIDATES, HERMES_REVISION


LLAMA_REVISION = '7b923e60af99239b876f33c192b736623ab573cf'
ROOT = Path.home() / 'Library' / 'Caches' / 'local-agent-study'
LLAMA = ROOT / ('llama-' + LLAMA_REVISION[:9])
SERVER = LLAMA / 'build/bin/llama-server'
HERMES = ROOT / ('hermes-' + HERMES_REVISION[:11])


def private_root():
    if ROOT.is_symlink():
        raise ValueError('The study cache must not be a symlink.')
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = ROOT.stat()
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('Use a private, user-owned ~/Library/Caches/local-agent-study directory.')


def _run(cwd, *command):
    # Do not inherit a personal virtual environment, custom Git remotes, tokens
    # or package indexes. A short clone still needs a 9-digit build revision.
    env = dict(PATH=os.environ['PATH'], HOME=str(ROOT), GIT_CONFIG_NOSYSTEM='1',
               GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0',
               GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='core.abbrev', GIT_CONFIG_VALUE_0='9',
               UV_CACHE_DIR=str(ROOT / 'uv-cache'), UV_MANAGED_PYTHON='1',
               UV_PYTHON_INSTALL_DIR=str(HERMES / '.python'))
    subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, check=True)


def _complete(folder, revision, tools):
    if not folder.exists() and not folder.is_symlink():
        return False
    git = folder / '.git'
    marker, head = git / 'study-ready', git / 'HEAD'
    if (not any(p.is_symlink() for p in (folder, git, marker, head))
            and marker.is_file() and marker.read_text() == revision
            and head.is_file() and head.read_text().strip() == revision
            and all(file.is_file() and os.access(file, os.X_OK) for file in tools)):
        return True
    raise ValueError(f'Existing {folder.name} is incomplete or unrecognized. '
                     'Inspect it and move it aside before retrying. Nothing was replaced.')


def _install(folder, repo, revision, tools):
    print(f'Preparing {repo} at {revision} in {folder.name}.', flush=True)
    folder.mkdir(mode=0o700)
    try:
        _run(folder, 'git', 'init', '--quiet')
        _run(folder, 'git', 'fetch', '--depth=1', '--no-tags', f'https://github.com/{repo}.git', revision)
        _run(folder, 'git', 'checkout', '--quiet', '--detach', revision)
        if (folder / '.git/HEAD').read_text().strip() != revision:
            raise ValueError('unexpected source revision')
        if folder == LLAMA:
            _run(folder, 'cmake', '-S', '.', '-B', 'build', '-DCMAKE_BUILD_TYPE=Release',
                 '-DGGML_METAL=ON', '-DLLAMA_BUILD_SERVER=ON', '-DLLAMA_BUILD_TESTS=OFF',
                 '-DLLAMA_BUILD_EXAMPLES=OFF')
            _run(folder, 'cmake', '--build', 'build', '--target', 'llama-server', '--parallel', '4')
        else:
            _run(folder, 'uv', 'sync', '--frozen', '--extra', 'mcp', '--python', '3.14')
        if not all(file.is_file() and os.access(file, os.X_OK) for file in tools):
            raise ValueError('expected executable missing')
        with (folder / '.git/study-ready').open('x') as ready:
            ready.write(revision)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise RuntimeError(f'Setup of {repo} failed. Inspect the build output and '
                           f'~/Library/Caches/local-agent-study/{folder.name}. '
                           'Move the incomplete directory aside before retrying.') from error


def setup(key: str) -> None:
    """Build the requested dependencies only. Leave existing directories intact."""
    if key not in ('cache', *CANDIDATES):
        raise ValueError('unknown benchmark')
    if sys.platform != 'darwin' or platform.machine() != 'arm64':
        raise RuntimeError('Setup requires native arm64 Python on an Apple silicon Mac.')
    private_root()
    builds = [(LLAMA, 'ggml-org/llama.cpp', LLAMA_REVISION, [SERVER])]
    if key != 'cache':
        builds.append((HERMES, 'NousResearch/hermes-agent', HERMES_REVISION,
                       [HERMES / '.venv/bin/python', HERMES / '.venv/bin/hermes']))
    pending = [b for b in builds if not _complete(b[0], b[2], b[3])]
    if not pending:
        print('The pinned tools are already installed. No changes needed.')
        return
    required = ['git', 'clang', 'make'] + ['cmake' if b[0] == LLAMA else 'uv' for b in pending]
    missing = [name for name in required if not shutil.which(name)]
    if missing:
        raise RuntimeError('Install the missing build tools and rerun setup: ' + ', '.join(missing))
    try:
        _run(ROOT, '/usr/bin/xcode-select', '-p')
    except (OSError, subprocess.CalledProcessError):
        raise RuntimeError('Install or select the Xcode Command Line Tools before setup.') from None
    if shutil.disk_usage(ROOT).free < 70 * 2**30:
        raise RuntimeError('Setup requires 70 GiB free, including 60 GiB reserved for the benchmark.')
    for build in pending:
        _install(*build)
