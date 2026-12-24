"""Offline fixed-outcome time sensitivity for the Phase 3 and 4 records."""
import argparse
from pathlib import Path
import json
import math

from experiments.study import phase4
from experiments.scoring.score_phase1 import BUDGETS, distribution
from experiments.scoring import score_phase3

# See Docs/Results/06-Hardware.md for rate sources and mismatch limits.
RATES = {'muse': (465, 28), 'gemma-llama': (2343, 98)}


def scenarios(model):
    yield 'observed', None, 0
    if model == 'gemma-omlx':
        yield '36-4K', (3678, 103.5), 0
        yield '64-4K', (3036, 97.2), 0
        return
    base = RATES[model]
    yield 'scaled36', tuple(r * 460 / 614 for r in base), 0
    yield '40core', base, 0
    yield 'half-rate', tuple(r / 2 for r in base), 0
    yield 'no-reuse', base, 1


def duration(trial, rates=None, lost=0):
    """Keep all non-model time and only replace the individual model calls."""
    if not 0 <= lost <= 1 or (rates is not None and (len(rates) != 2 or
            not all(math.isfinite(r) and r > 0 for r in rates))):
        raise ValueError('invalid speed or cache loss')
    seconds = 0
    for row in trial:
        other = row['elapsed'] - row['model_s']
        if other < 0:
            raise ValueError('model time exceeds total')
        if rates is None:
            seconds += row['elapsed']
            continue
        calls = row.get('requests')
        if calls is None:
            if row.get('calls') != 1:
                raise ValueError('missing per-call evidence')
            calls = [row]
        seconds += other
        for call in calls:
            seconds += (call['new'] + lost * call['cached']) / rates[0] + call['generated'] / rates[1]
    return seconds


def report(model, label, trials, outcome='ok'):
    for name, rates, lost in scenarios(model):
        success = [all(row[outcome] for row in trial) for trial in trials]
        times = [round(duration(t, rates, lost), 3) for t in trials]
        stat = distribution(times)
        yield dict(group=label, model=model, scenario=name, n=len(trials), correct=sum(success),
                   median=stat['median'], p95=stat['p95'], seconds=round(sum(times), 2),
                   within=[sum(good and t <= b for good, t in zip(success, times)) for b in BUDGETS])


def run(args):
    for path, expected in ((args.muse, 'muse'), (args.gemma, 'gemma-llama'), (args.omlx, 'gemma-omlx')):
        key, trials, info = score_phase3.load_trials(path, pin={'muse': args.pin})
        if key != expected or info['missing_blocks']:
            raise ValueError('need the matching completed Phase 3 study')
        primary = [t for t in trials if t[0]['arm'] == 'turns']
        yield from report(key, 'primary', primary)
        eligible = [t for t in primary if t[-1]['kind'] in ('read', 'action') and not t[-1]['clarify']]
        yield from report(key, 'eligible', eligible)
    for key, path, mode in (('muse', args.review_muse, 'shortlist'),
                            ('gemma-llama', args.review_gemma, 'each')):
        if json.loads((path / 'study.json').read_text())['model'] != key.split('-')[0]:
            raise ValueError('wrong review model')
        rows, _ = phase4.load(path)
        trials = [[r] for r in rows if r['mode'] == mode]
        yield from report(key, mode, trials, 'ready')
        for state, cold in [('fresh', True), ('warm', False)]:
            yield from report(key, state, [t for t in trials if (t[0]['cached'] == 0) == cold], 'ready')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for arm in ('muse', 'gemma', 'omlx', 'review-muse', 'review-gemma'):
        cli.add_argument('--' + arm, required=True, type=Path)
    cli.add_argument('--pin', help='only for the historical Muse adapter, see Phase 3')
    for result in run(cli.parse_args()):
        print(json.dumps(result))
