"""One isolated Hermes revision chat at each Muse low context setting.

Use the original six-turn allowance control at every setting. The same
65,536-token ceiling on input plus reserved output applies to every replay.
The separate context_trial.py client measures utilization beyond that limit.
"""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import signal
from unittest.mock import patch

from experiments.runtime import candidate_assets
from experiments.study import context_trial
from experiments.agents import cove
from experiments.study import output_trial as allowance
from experiments.study import phase2
from experiments.agents import study_catalog
from experiments.agents import study_hermes
from experiments.runtime import study_proxy as proxy


WINDOWS = (65536, 131072, 262144)
PREFIX = 'hermes-windowagent-'
ONLY = ('conv_revision_01',)


def recipe(window):
    if window not in WINDOWS:
        raise ValueError('unsupported Hermes window')
    stamp = allowance.recipe('muse', 1536, ONLY)
    if stamp['mode'] != 'low':
        raise ValueError('unexpected native effort')
    digest = hashlib.sha256(Path(__file__).read_bytes())
    digest.update(Path(context_trial.__file__).read_bytes())
    return dict(stamp, driver='agent-windows-1', adapter=digest.hexdigest(),
                context=window, cpu_layers=None, context_shift=False)


@contextmanager
def profile(window):
    """Configure only the isolated test home. Keep Hermes model discovery aligned."""
    configure = cove.configure
    prepare = study_hermes.prepare

    def setup(home, model, port, ctx, direct_tools, catalog):
        if ctx != 65536 or port != proxy.bridge.PROXY:
            raise RuntimeError('unexpected initial configuration')
        return configure(home, model, port, window, direct_tools, catalog)

    def checked(home, model, thinking, catalog):
        params = prepare(home, model, thinking, catalog)
        base = home / '.hermes'
        for folder in (base, base / 'profiles' / cove.NAME):
            entry = json.loads((folder / 'config.yaml').read_text())['model']
            if entry['default'] != model or entry['context_length'] != window:
                raise RuntimeError('Hermes profile context or identity mismatch')
        return params

    def models(handler):
        if handler.path != '/v1/models':
            return handler.send_error(404)
        model = dict(id=handler.server.model, object='model', context_length=window)
        body = json.dumps(dict(object='list', data=[model])).encode()
        handler.send_response(200)
        handler.send_header('Content-Type', 'application/json')
        handler.send_header('Content-Length', str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)

    with (patch.object(cove, 'configure', setup), patch.object(study_hermes, 'prepare', checked),
          patch.object(proxy.Relay, 'do_GET', models)):
        yield


@contextmanager
def history():
    """Check user turns against the actual formatted input, retaining counts only."""
    measure, observe, metrics = phase2.measure, proxy.observe, allowance.metrics
    prompts = []

    def measured(scenario, case, ask, index, guard, previous, thinking):
        if index != len(prompts):
            raise RuntimeError('unexpected chat sequence')
        prompts.append(case['prompt'])
        return measure(scenario, case, ask, index, guard, previous, thinking)

    def observed(row, event):
        observe(row, event)
        prompt = (event.get('__verbose') or {}).get('prompt')
        if isinstance(prompt, str):
            positions = [prompt.find(s) for s in prompts]
            row.update(user_turns_seen=sum(i >= 0 for i in positions),
                       history_complete=min(positions) >= 0 and positions == sorted(positions))

    def evidence(row):
        if row['done'] and ('history_complete' not in row or not row.get('effort_confirmed')):
            raise RuntimeError('unverified Muse prompt or effort')
        return dict(metrics(row), user_turns_seen=row.get('user_turns_seen'),
                    history_complete=row.get('history_complete'))

    with (patch.object(phase2, 'measure', measured), patch.object(proxy, 'observe', observed),
          patch.object(allowance, 'metrics', evidence)):
        yield


def load(root, stamp):
    # Use the allowance reader's schedule, counter, privacy and block validation.
    def expected(model, cap, only):
        if (model, cap, tuple(only)) != ('muse', 1536, ONLY):
            raise ValueError('unexpected condition')
        return stamp

    with patch.object(allowance, 'recipe', expected), patch.object(allowance, 'PREFIX', PREFIX):
        _, tasks, cutoffs, servers, planned = allowance.load(root)
    for i, row in enumerate(tasks.values()):
        if (row['ordinal'] != i or row['max_input'] + stamp['max_tokens'] > WINDOWS[0]
                or any(c['native_marker'] is not True or type(c['history_complete']) != bool
                       or not 0 <= c['user_turns_seen'] <= i + 1
                       or (c['history_complete'] and c['user_turns_seen'] != i + 1)
                       for c in row['requests'])):
            raise ValueError('invalid turn evidence')
    if servers and servers[0]['kv_mib'] <= 0:
        raise ValueError('missing cache allocation')
    return list(tasks.values()), cutoffs, servers, planned


def run(args):
    stamp = recipe(args.window)
    if args.output.is_symlink():
        raise ValueError('use a dedicated output directory')
    if not args.score:
        root = phase2.prepare(args.output, stamp, args.resume, PREFIX)
        if args.resume:
            load(root, stamp)
        if not (root / 'block-000.jsonl').exists():
            weights = candidate_assets.verified(args.assets, 'muse')
            catalog = study_catalog.load(args.catalog)

            # The original factory checks effective context using /props before
            # yielding a single slot. It also disables context shift explicitly.
            @contextmanager
            def session(engine, thinking, report, factory):
                serve = context_trial.factory(stamp, weights, report)
                with original(engine, thinking, report, serve) as pair:
                    yield pair

            original = phase2.study_runtime.session
            with (profile(args.window), allowance.instrument('muse', 1536), history(),
                  patch.object(phase2.study_runtime, 'session', session)):
                phase2.execute(root, catalog, allowance.schedule(ONLY), thinking=True)
    rows, cutoffs, servers, planned = load(args.output, stamp)
    requests = [c for r in rows for c in r['requests']]
    summary = dict(window=args.window, turns=len(rows), planned=planned, timeout=bool(cutoffs),
                   kv_mib=servers[0]['kv_mib'] if servers else None,
                   attempts=len(list(args.output.glob('attempt-*.jsonl'))),
                   max_input=max((r['max_input'] for r in rows), default=None),
                   calls=len(requests), history_complete=sum(c['history_complete'] for c in requests),
                   elapsed=round(sum(r['elapsed'] for r in rows), 3),
                   ok_by_turn=[r['ok'] for r in rows])
    for k in ('new', 'cached', 'generated', 'truncated', 'unsafe', 'effect', 'first_write_exact',
              'extra_ids', 'missed_ids'):
        summary[k] = sum(r.get(k, 0) for r in rows)
    return summary


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--window', type=int, required=True, choices=WINDOWS)
    cli.add_argument('--output', required=True, type=Path)
    cli.add_argument('--assets', type=Path, default=Path('/private/tmp/local-agent-assets-dec22'))
    cli.add_argument('--catalog', type=Path)
    cli.add_argument('--resume', action='store_true')
    cli.add_argument('--score', action='store_true')
    signal.signal(signal.SIGTERM, lambda *_: exit(143))
    print(json.dumps(run(cli.parse_args()), separators=(',', ':')), flush=True)
