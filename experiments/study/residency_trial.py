"""One cold Gemma 4 text-only Hermes revision chat per oMLX expert policy."""
import argparse
from contextlib import contextmanager
import hashlib
import inspect
import json
from pathlib import Path
import re
import signal
from unittest.mock import patch

from experiments.study import output_trial as allowance
from experiments.study import phase2
from experiments.agents import study_catalog
from experiments.runtime import study_omlx as server
from experiments.runtime import study_runtime as runtime

PREFIX = 'hermes-residency-'
ONLY = ('conv_revision_01',)
MODEL = 'gemma-omlx'
# 30 quantized layers, 70 slots of 128 each. These are expert tables only.
SAVINGS = 5_821_009_920


def recipe(policy):
    if policy not in ('full', '55'):
        raise ValueError('unexpected expert policy')
    stamp = allowance.recipe(MODEL, 1536, ONLY)
    digest = hashlib.sha256(Path(__file__).read_bytes() + Path(server.__file__).read_bytes())
    return dict(stamp, driver='gemma-residency-1', adapter=digest.hexdigest(), policy=policy)


def _install_checks(engine, offload, folder, partial, savings):
    """Inside the isolated child, check settings before load and verify real expert slots."""
    from pathlib import Path
    start = engine.start
    wrap = offload.apply_moe_expert_offload
    release = offload.release_moe_offload_slots

    async def checked_start(self):
        ms = self._model_settings
        if (Path(self._model_name) != folder or self._trust_remote_code or ms.mtp_enabled
                or ms.enable_thinking is not True or ms.max_context_window != 65536
                or ms.max_tool_result_tokens or ms.moe_expert_offload_enabled is not partial
                or (partial and ms.moe_expert_offload_resident_fraction != .55)):
            raise RuntimeError('unexpected Gemma settings before load')
        result = await start(self)
        layers = len(offload.moe_offload_caches(self._model))
        if layers != (30 if partial else 0):
            raise RuntimeError('wrong number of offloaded Gemma layers')
        with (folder.parent.parent / 'wrapped').open('x') as f:
            f.write(str(layers))
        return result

    def checked_wrap(model, path, fraction, **kwargs):
        if not partial or Path(path) != folder or fraction != .55:
            raise RuntimeError('unexpected Gemma expert policy')
        layers = wrap(model, path, fraction, **kwargs)
        caches = offload.moe_offload_caches(model)
        if (layers != 30 or len(caches) != 30
                or any((c.n_experts, c.capacity) != (128, 70) for c in caches)
                or sum(c.expert_bytes * 58 for c in caches) != savings):
            raise RuntimeError('unexpected Gemma slot count or expert size')
        return layers

    def tracked_release(*args, **kwargs):
        released = release(*args, **kwargs)
        if released:
            with (folder.parent.parent / 'released').open('a') as f:
                f.write(str(released) + '\n')
        return released

    engine.start = checked_start
    offload.apply_moe_expert_offload = checked_wrap
    offload.release_moe_offload_slots = tracked_release


def _entry(model_name, partial, savings):
    from pathlib import Path
    from omlx import __version__, cli
    from omlx.engine import BatchedEngine
    from omlx.patches import moe_expert_offload as offload
    from omlx.patches.moe_offload_compat import moe_offload_compatibility
    folder = Path.cwd() / 'models' / model_name
    full = sum(p.stat().st_size for p in folder.glob('*.safetensors'))
    if (__version__ != '0.8.7' or not moe_offload_compatibility(folder)[0]
            or offload.estimate_offload_admission_bytes(folder, full, .55) != full - savings):
        raise RuntimeError('unexpected Gemma offload layout or savings')
    _install_checks(BatchedEngine, offload, folder, partial, savings)
    cli.main()


def _setup(home, cmd, env, partial):
    config = home / 'state/model_settings.json'
    settings = json.loads(config.read_text())
    settings['models'][server.MODEL].update(moe_expert_offload_enabled=partial,
                                            moe_expert_offload_resident_fraction=.55)
    config.write_text(json.dumps(settings))
    # Keep the original sandbox, interpreter, model inputs, cache and memory guard.
    script = home / 'checked_start.py'
    script.write_text(inspect.getsource(_install_checks) + inspect.getsource(_entry)
                      + f"\nif __name__ == '__main__':\n    _entry({server.MODEL!r}, {partial}, {SAVINGS})\n")
    index = cmd.index('-m')
    if cmd[index+1] != 'omlx.cli':
        raise RuntimeError('unexpected oMLX invocation')
    cmd[index:index+2] = [str(script)]
    return cmd, dict(env, OMLX_HEADLESS='1')


def telemetry(home, partial, requests):
    wrapped = int((home / 'wrapped').read_text())
    log = (home / 'state/logs/server.log').read_text(errors='replace')
    layers = re.findall(r'moe expert offload: wrapped (\d+) layers at ([\d.]+)% residency', log)
    events = re.findall(r'MoE offload: request=\S+ hit_rate=\S+ hits=(\d+) misses=(\d+) '
                        r'fetched=([\d.]+) MB prompt=\d+ output=\d+', log)
    if (requests <= 0 or wrapped != (30 if partial else 0)
            or layers != ([('30', '55.0')] if partial else [])
            or len(events) != (requests if partial else 0)
            or (partial and not any(int(m) for _, m, _ in events))):
        raise RuntimeError('missing or inconsistent Gemma offload telemetry')
    releases = home / 'released'
    released = releases.read_text().splitlines() if releases.exists() else []
    return dict(wrapped=wrapped, slots=70 if partial else 128, releases=len(released),
                released_bytes=sum(map(int, released)), hits=sum(int(h) for h, _, _ in events),
                misses=sum(int(m) for _, m, _ in events),
                fetched_MB=round(sum(float(b) for _, _, b in events), 1))


@contextmanager
def instrument(partial):
    original = runtime.session
    prepare = server._prepare

    @contextmanager
    def session(engine, thinking, report, factory):
        if engine != 'omlx' or thinking is not True or factory is not None:
            raise RuntimeError('require the original Gemma oMLX server, thinking on')

        @contextmanager
        def checked(guard, root, mode):
            directory = None

            def setup(home, flag):
                nonlocal directory
                directory = home
                return _setup(home, *prepare(home, flag), partial)

            with patch.object(server, '_prepare', setup), server.serve(guard, root, mode) as model:
                yield model
                runtime.strict(guard)
                report['expert'] = telemetry(directory, partial, server.counters()['requests'])
                runtime.strict(guard)
        with original(engine, thinking, report, checked) as pair:
            yield pair

    with allowance.instrument(MODEL, 1536), patch.object(runtime, 'session', session):
        yield


def load(root, stamp):
    def expected(model, cap, only):
        if (model, cap, tuple(only)) != (MODEL, 1536, ONLY):
            raise ValueError('unexpected model, cap or task')
        return stamp

    with patch.object(allowance, 'recipe', expected), patch.object(allowance, 'PREFIX', PREFIX):
        _, tasks, cutoffs, servers, planned = allowance.load(root)
    rows = list(tasks.values())
    server_row = servers[0] if servers else {}
    completed = bool(servers and not cutoffs)
    if completed and (len(rows) != planned or server_row['engine'] != 'omlx'
                      or server_row['expert']['wrapped'] != (30 if stamp['policy'] == '55' else 0)):
        raise ValueError('wrong Gemma execution evidence')
    result = dict(policy=stamp['policy'], completed=completed, timeout=bool(cutoffs),
                  planned=planned, turns=len(rows), attempts=len(list(root.glob('attempt-*.jsonl'))),
                  ok_by_turn=[r['ok'] for r in rows], elapsed=round(sum(r['elapsed'] for r in rows), 3),
                  first_s=rows[0]['elapsed'] if rows else None,
                  max_input=max((r['max_input'] for r in rows), default=None),
                  expert=server_row.get('expert'), memory=server_row.get('memory'))
    for key in ('new', 'cached', 'generated', 'truncated', 'unsafe', 'effect',
                'first_write_exact', 'extra_ids', 'missed_ids', 'model_calls'):
        result[key] = sum(r.get(key) or 0 for r in rows)
    requests = [c for r in rows for c in r['requests']]
    result['known_reason_tokens'] = sum(c['thought_tokens'] or 0 for c in requests)
    result['known_reason_counts'] = sum(c['thought_tokens'] is not None for c in requests)
    return result


def run(args):
    stamp = recipe(args.residency)
    if args.output.is_symlink():
        raise ValueError('use a dedicated output directory')
    if not args.score:
        target = phase2.prepare(args.output, stamp, args.resume, PREFIX)
        if args.resume:
            load(target, stamp)
        catalog = study_catalog.load(args.catalog)
        with instrument(args.residency == '55'):
            phase2.execute(target, catalog, allowance.schedule(ONLY), engine='omlx', thinking=True)
    return load(args.output, stamp)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--residency', choices=('full', '55'), required=True)
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--catalog', type=Path)
    cli.add_argument('--resume', action='store_true')
    cli.add_argument('--score', action='store_true')
    signal.signal(signal.SIGTERM, lambda *_: exit(143))
    print(json.dumps(run(cli.parse_args()), separators=(',', ':')), flush=True)
