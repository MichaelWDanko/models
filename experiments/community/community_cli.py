"""Run the documented study drivers and prepare opt-in aggregate contributions."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
import unittest
from unittest.mock import patch

from experiments.runtime import candidate_server
from experiments.community import community_cache as cache
from experiments.community import community_hermes as hermes
from experiments.community import community_host as host
from experiments.community import community_results as results
from experiments.community import community_runtime as runtime
from experiments.community import community_setup as setup
from experiments.study import phase1
from experiments.study import phase2
from experiments.study import phase3
from experiments.scoring import score_phase3
from experiments.agents import study_catalog


OPTIONS = ('cache', *results.CANDIDATES)
ISSUES = 'https://github.com/MichaelWDanko/models/issues/new?template=benchmark-result.yml'
GUIDE = 'Docs/Run-Benchmarks.md'
TMP = Path('/private/tmp')
INTRO = """Local agents on Apple silicon
Read the findings at https://local-agent-study.michaelwdanko.chatgpt.site
See Docs/Run-Benchmarks.md for setup, requirements and the matching scorecards.

Choose a workload
  cache       Gemma 4 26B, 14 direct requests. No Hermes or mail setup.
  muse        Phase 3, Muse Glimmer 1.5 low. Requires Hermes and the study catalog.
  oss-low     The same Phase 3 screen with GPT-OSS 20B at low effort.
  oss-medium  GPT-OSS 20B at fixed medium effort with a separate retry adapter.

Start with ./benchmark self-test or ./benchmark check cache.
Only setup and fetch download dependencies. Nothing uploads your results."""


def parse(argv):
    parser = argparse.ArgumentParser(description=INTRO, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command')
    commands.add_parser('self-test', help='check study inputs and run synthetic offline tests')
    for name, description in (
            ('check', 'check readiness without starting a server'),
            ('setup', 'build the pinned runtime and, for agent screens, install isolated Hermes'),
            ('fetch', 'download and verify just the chosen model'),
            ('run', 'check, run locally and write an aggregate report')):
        cmd = commands.add_parser(name, help=description, description=description)
        cmd.add_argument('workload', choices=OPTIONS)
        if name in ('check', 'run'):
            cmd.add_argument('--weights', type=Path, help='exact study GGUF, verified before execution')
            cmd.add_argument('--server', type=Path, help='trusted llama-server executable at the study revision')
            cmd.add_argument('--hermes', type=Path, help='isolated Hermes source with a .venv')
            cmd.add_argument('--catalog', type=Path, help='approved ordered JSON tool definitions')
        if name == 'run':
            cmd.add_argument('--resume', metavar='ID', help='continue a Phase 3 run on the same Mac')
            cmd.add_argument('--first-block', action='store_true', help='pause after one Phase 3 block')
    cmd = commands.add_parser('preview', help='validate a public JSON file and print the exact issue content')
    cmd.add_argument('file', type=Path)
    args = parser.parse_args(argv)
    if args.command in ('check', 'run') and args.workload == 'cache' and (
            args.catalog or args.hermes or getattr(args, 'resume', None) or getattr(args, 'first_block', False)):
        parser.error('catalog, Hermes and resume options apply only to Phase 3')
    if args.command == 'run' and args.resume and (args.first_block or not re.fullmatch('[a-f0-9]{12}', args.resume)):
        parser.error('use --resume with the 12-character ID from a previous run, without --first-block')
    return args


def catalog(path):
    if not path:
        raise ValueError('Supply --catalog PATH with the approved 37-tool JSON. See ' + GUIDE)
    return study_catalog.load(path)


def environment(args):
    """Return checked dependencies. Show all missing items before a costly download."""
    key = args.workload
    machine = host.machine()
    results.validate_machine(machine)
    print(f"{machine['chip']}, {machine['cpu_cores']} CPU and {machine['gpu_cores']} GPU cores, "
          f"{machine['memory_gib']} GiB, macOS {machine['macos']}")
    weight_size = runtime.asset(key)[3]
    print(f"{key} needs {weight_size/1e9:.2f} GB of weights and 60 GiB free disk headroom.")
    if weight_size >= machine['memory_gib'] * 2**30:
        raise ValueError('The model alone would fill unified memory. Use a Mac with more memory.')
    checks = {'Host': host.preflight, 'Server': lambda: runtime.server(args.server)}
    if key != 'cache':
        if args.hermes is None and setup.HERMES.is_dir():
            args.hermes = setup.HERMES
        checks['Hermes'] = lambda: hermes.check(args.hermes)
        checks['Tool catalog'] = lambda: catalog(args.catalog)
    path = runtime.weights(key, args.weights)
    checks['Weights'] = lambda: runtime.verify_weights(key, path)
    found = {}
    for label, check in checks.items():
        try:
            found[label] = check()
            print(f'  OK  {label}', flush=True)
        except (ValueError, RuntimeError) as exc:
            help_text = ''
            if label in ('Hermes', 'Server'):
                help_text = f' Try ./benchmark setup {key} or --{label.lower()} PATH.'
            print(f'  --  {label}: {exc}{help_text}')
        except (OSError, KeyError, subprocess.SubprocessError):
            print(f'  --  {label}: unavailable or unreadable')
    if len(found) != len(checks):
        sys.stdout.flush()
        raise ValueError('Resolve the items above before starting. See ' + GUIDE)
    return machine, found


def preview(file):
    if file.is_symlink() or not file.is_file() or file.stat().st_size > results.MAX_BYTES:
        raise ValueError('Expected a small public JSON file.')
    try:
        result = results.parse(file.read_text(encoding='utf-8'))
        module = cache if result.get('schema') == cache.SCHEMA else results
        description = module.summary(result)
    except (TypeError, ValueError, KeyError, OverflowError, RecursionError):
        raise ValueError('Unrecognized, inconsistent or incompatible report. Do not share it.') from None
    print(description)
    print('\nReview this JSON before manually pasting it into the benchmark issue form.')
    print(json.dumps(result, indent=2, allow_nan=False))
    print(f'\n{ISSUES}\nNothing was uploaded.')


def save(root, result):
    module = cache if result.get('schema') == cache.SCHEMA else results
    description = module.summary(result)
    path = root / 'public.json'
    data = json.dumps(result, indent=2, allow_nan=False) + '\n'
    if len(data.encode()) > results.MAX_BYTES:
        raise ValueError('Unexpected report size.')
    with path.open('x', encoding='utf-8') as out:
        out.write(data)
    print(description)
    print(f'Local aggregate only. Review with ./benchmark preview {path}')
    print('Temporary storage can be cleared by macOS. Save only public.json if you want to keep the summary.')


@contextmanager
def workspace(args, machine):
    """Bind resume to the same host description and recipe. Never rewrite earlier blocks."""
    run_id = args.resume or secrets.token_hex(6)
    root = TMP / ('hermes-screen-community-' + run_id)
    key = args.workload
    # The original recipe covers the study drivers. Also pin the contributor
    # launcher, sandbox and adapters for a resumed run.
    sources = [runtime.ROOT / 'benchmark', *sorted(Path(__file__).parent.glob('community_*.py'))]
    digest = hashlib.sha256(b''.join(source.read_bytes() for source in sources)).hexdigest()
    stamp = dict(machine=machine, workload=key, contributor_sha256=digest)
    if args.resume:
        if (root.is_symlink() or not root.is_dir() or root.stat().st_uid != os.getuid()
                or root.stat().st_mode & 0o077 or any(f.is_symlink() for f in root.iterdir())):
            raise ValueError('Resume needs the original private run directory.')
        if (root / 'public.json').exists():
            raise ValueError('Already finished. Use ./benchmark preview with public.json.')
    elif key == 'cache':
        root.mkdir(mode=0o700)
    if key != 'cache':
        phase2.prepare(root, phase3.recipe(key), bool(args.resume), 'hermes-screen-community-')
    meta = root / 'community.json'
    if not args.resume:
        with meta.open('x') as out:
            json.dump(stamp, out)
    with meta.open('r') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if json.load(lock) != stamp:
            raise ValueError('Hardware, OS, workload or benchmark code changed. Start a new run.')
        if key != 'cache':
            print(f'Run {run_id}. To continue on this Mac, repeat the run command with '
                  f'--resume {run_id} instead of --first-block.', flush=True)
            if args.resume:
                with host.score_checks():
                    score_phase3.load_trials(root, partial=True)
        yield root


def screen(args, root, machine, deps):
    key = args.workload
    options = dict(engine='llama', thinking=True, factory=candidate_server.factory(key, deps['Weights']))
    smoke = {}
    with patch.object(phase1, 'emit', smoke.update):
        phase3.smoke(key, options)
    if not smoke.get('lookup') or not smoke.get('effort_signal'):
        raise RuntimeError('The tool or native reasoning check failed.')
    print('Tool probe passed. Starting 18 blocks of synthetic conversations.', flush=True)

    def progress(**event):
        if 'start' in event:
            print(f"Block {event['start']+1}/18", flush=True)

    with hermes.use(args.hermes), patch.object(phase1, 'emit', progress):
        phase2.execute(root, deps['Tool catalog'], phase3.schedule(),
                       through=0 if args.first_block else None, **options)
    if args.first_block:
        with host.score_checks():
            score_phase3.load_trials(root, partial=True)
        print('One block validated. Incomplete runs have no public score.')
        return
    save(root, results.make_result(root, machine))


def execute(args):
    if not args.command:
        print(INTRO)
    elif args.command == 'preview':
        preview(args.file)
    else:
        runtime.verify_inputs()
        if args.command == 'self-test':
            suite = unittest.defaultTestLoader.discover(
                str(runtime.ROOT / 'experiments' / 'tests'), pattern='test*.py',
                top_level_dir=str(runtime.ROOT))
            if not suite.countTestCases() or not unittest.TextTestRunner().run(suite).wasSuccessful():
                return 1
        elif args.command == 'setup':
            setup.setup(args.workload)
        elif args.command == 'fetch':
            runtime.fetch(args.workload)
        else:
            machine, deps = environment(args)
            if args.command == 'check':
                print('Preflight passed. No model loaded. Use run with the same arguments to start.')
                return 0
            with workspace(args, machine) as root, runtime.launcher(*deps['Server']), host.host_checks():
                host.preflight()
                if args.workload == 'cache':
                    save(root, cache.run(deps['Weights'], machine))
                else:
                    screen(args, root, machine, deps)
    return 0


def main(argv=None):
    args = parse(argv)
    def interrupt(*_):
        raise KeyboardInterrupt
    previous = signal.signal(signal.SIGTERM, interrupt)
    try:
        return execute(args)
    except KeyboardInterrupt:
        print('Interrupted. Do not submit an incomplete run.', file=sys.stderr)
        return 130
    except (ValueError, RuntimeError) as exc:
        print(f'Stopped. {exc}', file=sys.stderr)
    except (OSError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        print(f'Stopped. {type(exc).__name__}. Check prerequisites and local access in {GUIDE}.', file=sys.stderr)
    finally:
        signal.signal(signal.SIGTERM, previous)
    return 1
