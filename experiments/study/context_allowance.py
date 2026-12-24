"""Targeted replays of two long-context failures at larger per-request caps."""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from experiments.study import context_trial as trial
from experiments.scoring import score_context

CASES = {'muse': 'mail', 'gemma': 'extended'}
CAPS = (4096, 8192)


@contextmanager
def condition(cap):
    """Adapt the frozen direct client in this process only, including its reserve."""
    if cap not in CAPS:
        raise ValueError('expected a follow-up cap')
    settings = trial.runtime.settings
    exchange = trial.exchange
    original = trial.config

    def config(args):
        if args.level != CASES[args.model] or args.window != 262144 or args.cpu_layers not in (
                None, 12 if args.model == 'gemma' else None):
            raise ValueError('wrong comparison')
        return dict(original(args), driver='context-allowance-1',
                    adapter=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())

    def send(data, thinking, model):
        return settings(data, thinking, model, limit=cap)

    def checked(body, guard, marker):
        if body.get('max_tokens') != cap:
            raise ValueError('unexpected generation cap')
        return exchange(body, guard, marker)

    with (patch.object(trial.runtime, 'LIMIT', cap), patch.object(trial, 'config', config),
          patch.object(trial.runtime, 'settings', send), patch.object(trial.proxy, 'settings', send),
          patch.object(trial, 'exchange', checked)):
        yield


def run(args):
    args.cpu_layers = None
    args.window = 262144
    args.level = CASES[args.model]
    with condition(args.cap):
        if not args.score:
            trial.run(args)
        result = score_context.load(args.output)
        if result['model'] != args.model:
            raise ValueError('unexpected model')
        return dict(result, cap=args.cap)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--model', choices=CASES, required=True)
    cli.add_argument('--cap', type=int, choices=CAPS, required=True)
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--assets', type=Path, default=Path('/private/tmp/local-agent-assets-dec22'))
    cli.add_argument('--catalog', type=Path)
    cli.add_argument('--resume', action='store_true')
    cli.add_argument('--score', action='store_true')
    print(json.dumps(run(cli.parse_args()), separators=(',', ':')), flush=True)
