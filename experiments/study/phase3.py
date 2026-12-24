"""A paired screen using one scenario per family, plus all corresponding compact controls."""
import argparse
import hashlib
import json
from pathlib import Path
import signal

from experiments.runtime import candidate_assets as assets
from experiments.runtime import candidate_server
from experiments.runtime import checkpoints
from experiments.study import phase1
from experiments.study import phase2
from experiments.agents import study_catalog
from experiments.runtime import study_proxy
from experiments.runtime import study_runtime

KEYS = ('gemma-omlx', 'muse', 'oss-low', 'oss-medium', 'qwen38', 'qwen36-q3', 'qwen36-q4')


def schedule():
    for seed in phase2.SEEDS:
        for selected, chats in phase2.design(seed):
            if selected:
                yield seed, chats


def options(key, root):
    if key == 'gemma-omlx':
        return dict(engine='omlx', thinking=True)
    if key in ('qwen36-q3', 'qwen36-q4'):
        from experiments.runtime import candidate_qwen
        return dict(engine='omlx', thinking=False, factory=candidate_qwen.factory(key[-2:].upper(), telemetry=lambda d: phase1.emit(experts=d)))
    file = assets.verified(root, key.split('-')[0])
    return dict(engine='llama', thinking=key in candidate_server.EFFORT,
                factory=candidate_server.factory(key, file))


def recipe(key):
    sources = [Path(__file__), Path(assets.__file__), Path(candidate_server.__file__)]
    if key.startswith('qwen36'):
        sources.append(Path(assets.__file__).with_name('candidate_qwen.py'))
    return dict(driver='phase3-1', candidate=key, phase2=phase2.recipe(),
                inputs=hashlib.sha256(b''.join(p.read_bytes() for p in sources)).hexdigest(),
                effort=candidate_server.EFFORT.get(key))


def smoke(key, kwargs):
    report = dict(candidate=key)
    try:
        with study_runtime.session(kwargs['engine'], kwargs['thinking'], report, kwargs.get('factory')) as (guard, model):
            messages = [dict(role='user', content='Use lookup_record for the ticket numbered R followed '
                             'by the sum of 17 and 25. Return no prose.')]
            row = study_proxy.direct(model, kwargs['thinking'], messages, checkpoints.TOOLS,
                                     lambda: study_runtime.strict(guard))
            phase1.verify(guard, [row], {})
            ok = study_proxy.proposals([row]) == [dict(name='lookup_record', arguments=dict(ticket='R42'))]
            report.update(lookup=ok, stream='reasoning' in row, effort_signal=row.get('effort_confirmed'),
                          request_s=round(row['end'] - row['start'], 3), **phase1.metrics([row]))
            if not ok or (not kwargs['thinking'] and report['stream']):
                raise RuntimeError('failed tool or reasoning probe')
    finally:
        phase1.emit(**report)


def run(args):
    signal.signal(signal.SIGTERM, lambda *_: exit(143))
    setup = options(args.candidate, args.assets)
    if args.smoke:
        return smoke(args.candidate, setup)
    catalog = study_catalog.load(args.catalog)
    target = phase2.prepare(args.output, recipe(args.candidate), args.resume, 'hermes-screen-')
    phase2.execute(target, catalog, schedule(), args.through, **setup)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('candidate', choices=KEYS)
    cli.add_argument('--assets', type=Path, default=Path('/private/tmp/local-agent-assets-dec22'))
    cli.add_argument('--catalog', type=Path)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument('--smoke', action='store_true')
    mode.add_argument('--output', type=Path)
    cli.add_argument('--through', type=int)
    cli.add_argument('--resume', action='store_true')
    run(cli.parse_args())
