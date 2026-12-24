"""Select a verified Hermes checkout only for the temporary Phase 3 profile."""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import re
import signal
import subprocess
import time
from unittest.mock import patch

from experiments.agents import cove
from experiments.agents import study_hermes
from experiments.community.community_results import HERMES_REVISION


SANDBOX = Path('/usr/bin/sandbox-exec')
# Python packages from the pinned pyproject plus runtime data directories.
# Never grant an entire editable checkout (it may also contain .git or .env).
PACKAGES = (
    'agent', 'tools', 'hermes_cli', 'gateway', 'tui_gateway', 'cron', 'acp_adapter',
    'plugins', 'providers', 'hermes_platform', 'hermes_agent', 'hermes_secret_port',
    'pm', 'persistence', 'session_rules', 'utils', 'browser', 'speech', 'approval',
    'bots', 'terminal_backends', 'assets', 'locales', 'plugin-catalog', 'skills',
)


def _git(root, *args):
    # Ignore inherited worktree and credential configuration. No network operations.
    return subprocess.check_output(
        ['/usr/bin/git', '-C', str(root), *args], text=True, timeout=10,
        env=dict(PATH='/usr/bin:/bin', GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1',
                 GIT_OPTIONAL_LOCKS='0', GIT_NO_LAZY_FETCH='1', GIT_TERMINAL_PROMPT='0'),
        stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _safe(path):
    if any(c in str(path) for c in ('"', '\\')) or not str(path).isprintable():
        raise RuntimeError('unsupported characters in a Hermes sandbox path')


def _python_tree(venv):
    """A uv Python symlink can point inside the otherwise unreadable real home."""
    exe = (venv / 'bin/python').resolve(strict=True)
    if exe.is_relative_to(venv) or exe.is_relative_to('/opt/homebrew') or exe.is_relative_to('/usr'):
        return None
    base = exe.parent.parent
    if (base.parent in (Path.home() / '.local/share/uv/python', venv.parent / '.python')
            and re.fullmatch(r'cpython-3\.14\.[0-9]+-macos-aarch64-none', base.name)
            and exe.relative_to(base) == Path('bin/python3.14')):
        return base
    raise RuntimeError('use a dedicated Python 3.14 installation from uv or Homebrew')


def _installation(source):
    managed = Path.home() / '.hermes'
    _safe(managed)
    if not SANDBOX.is_file() or not os.access(SANDBOX, os.X_OK):
        raise RuntimeError('macOS sandbox-exec is required to isolate Hermes')
    try:
        root = (managed / 'hermes-agent' if source is None else source).resolve(strict=True)
        _safe(root)
        if source is not None and (root.is_relative_to(managed) or root in managed.parents):
            raise RuntimeError('use a separate Hermes checkout outside the managed installation')
        if _git(root, 'rev-parse', '--show-toplevel', 'HEAD').splitlines() != [str(root), HERMES_REVISION]:
            raise RuntimeError('expected the pinned Hermes checkout at ' + HERMES_REVISION)
        if _git(root, 'diff', '--no-ext-diff', '--no-textconv', '--name-only', 'HEAD', '--'):
            raise RuntimeError('Hermes has modified tracked files. Use a clean, dedicated checkout.')
        venv = cove.installed() if source is None else root / '.venv'
        _safe(venv)
        if source is not None and venv.resolve() != venv:
            raise RuntimeError('use a virtual environment inside the Hermes checkout')
        for path in (venv / 'bin/python', venv / 'bin/hermes'):
            if not path.is_file() or not os.access(path, os.X_OK):
                raise RuntimeError('missing Hermes executable or Python in the virtual environment')
        if source is None:
            return venv, None
        if not (venv / 'bin/hermes').resolve().is_relative_to(venv):
            raise RuntimeError('expected a local Hermes entry point')
        python = _python_tree(venv)
        # Only root Python modules tracked at the pinned commit are importable.
        top = _git(root, 'ls-tree', '--name-only', 'HEAD').splitlines()
        modules = [name for name in top if re.fullmatch(r'[a-zA-Z_][a-zA-Z_0-9]*\.py', name)]
        files = [root / name for name in (*modules, 'pyproject.toml', 'uv.lock', '.python-version')]
        dirs = [venv, *(root / package for package in PACKAGES)]
        if any(path.is_symlink() for path in (*files, *dirs)):
            raise RuntimeError('expected regular Hermes package and metadata paths')
        if python:
            dirs.append(python)
        return venv, (root, files, dirs)
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError):
        raise RuntimeError('could not verify Hermes checkout and virtual environment') from None


def check(source: Path | None) -> None:
    """Verify the checkout and launcher paths without starting Hermes."""
    _installation(source)


class _TerminalOS:
    """On Darwin, killpg may report EPERM while the last process is exiting."""

    def __getattr__(self, name):
        return getattr(os, name)

    @staticmethod
    def killpg(group, sig):
        try:
            os.killpg(group, sig)
        except PermissionError:
            if sig != signal.SIGTERM:
                raise
            # Only accept an absent or fully defunct group. The original
            # terminal context then waits on its child and reaps it.
            for _ in range(5):
                time.sleep(0.15)
                rows = subprocess.check_output(['/bin/ps', '-axo', 'pgid=,state='],
                                               text=True, timeout=2).splitlines()
                if rows and not any(pid == str(group) and 'Z' not in state
                                    for pid, state in (row.split() for row in rows)):
                    return
            raise


def _restrict(home, venv, paths):
    root, files, dirs = paths
    managed = Path.home() / '.hermes'
    policy = home / 'test.sb'
    text = policy.read_text()
    # Fail closed if the study's sandbox changes. Retain all write and network rules.
    prior = (
        f'(allow file-read-data (subpath "{home}") (subpath "{managed}/tools") '
        f'(subpath "{managed}/hermes-agent") (subpath "{venv}"))\n'
        f'(allow file-read-data (literal "/private/tmp") (literal "{Path.home()}") '
        f'(literal "{managed}") (subpath "{venv.parent}"))\n')
    if text.count(prior) != 1 or text.count('(allow file-read-data ') != 2:
        raise RuntimeError('unexpected Hermes sandbox policy')
    grants = [f'(literal "{path}")' for path in (Path('/private/tmp'), root, *files)]
    grants.extend(f'(subpath "{path}")' for path in (home, *dirs))
    replacement = (f'(deny file-read-data (subpath "{root}"))\n'
                   '(allow file-read-data ' + '\n  '.join(grants) + ')\n')
    policy.write_text(text.replace(prior, replacement))


@contextmanager
def use(source: Path | None):
    """Scope the launcher selection to the single foreground benchmark."""
    venv, paths = _installation(source)
    configure = cove.configure

    def isolated(home, *args, **kwargs):
        _safe(home)
        if paths and (home.is_relative_to(paths[0]) or paths[0].is_relative_to(home)):
            raise RuntimeError('Hermes source and temporary home must be separate')
        params = configure(home, *args, **kwargs)
        if paths:
            _restrict(home, venv, paths)
        return params

    with patch.object(cove, 'installed', return_value=venv), patch.object(cove, 'configure', isolated), \
            patch.object(study_hermes, 'os', _TerminalOS()):
        yield
