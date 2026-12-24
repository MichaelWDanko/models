"""Wall-clock, three-hour idle-return replay on one Muse server and two Hermes chats."""
import argparse
from contextlib import contextmanager
from unittest.mock import patch
import hashlib
import json
from pathlib import Path
import signal
import time

from experiments.study import agent_windows
from experiments.study import output_trial as allowance
from experiments.study import phase1
from experiments.study import phase2
from experiments.study import phase3
from experiments.agents import study_catalog
from experiments.agents import study_hermes
from experiments.runtime import study_runtime as runtime

ONLY = ('conv_revision_01', 'conv_offers_01', 'conv_sender_01')
STEP = 600


def schedule():
    selected = [(seed, scenario, arm) for seed, chats in allowance.schedule(ONLY)
                for chat in chats for scenario, arm in chat]
    if tuple(s['id'] for _, s, _ in selected) != ONLY or any(
            arm != 'turns' or len(s[arm]) != 6 for _, s, arm in selected):
        raise ValueError('unexpected idle-return schedule')
    return selected[:2], selected[2:]


def wait(guard, deadline):
    guard.phase = 'idle'
    while True:
        runtime.strict(guard)
        remaining = deadline-time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(.2, remaining))


def delivered(prompt, instructions):
    """Two separate approvals may have identical wording."""
    offset = 0
    for i, instruction in enumerate(instructions):
        pos = prompt.find(instruction, offset)
        if pos < 0:
            return i
        offset = pos + len(instruction)
    return len(instructions)


@contextmanager
def history():
    with agent_windows.history():
        earlier = agent_windows.proxy.observe
        requests = []

        def observe(row, event):
            earlier(row, event)
            prompt = (event.get('__verbose') or {}).get('prompt')
            if isinstance(prompt, str):
                seen = delivered(prompt, requests)
                row.update(user_turns_seen=seen, history_complete=seen == len(requests))

        with patch.object(agent_windows.proxy, 'observe', observe):
            yield requests


def sessions(guard, parent, model, tools, write):
    previous = {}
    i = 0
    origin = time.monotonic()
    pid = guard.child.pid
    for chat, group in enumerate(schedule()):
        with study_hermes.conversation(guard, parent, model, True, tools) as (ask, ready):
            write(dict(type='chat', chat=chat, ready_s=ready))
            index = 0
            # Use the original measured function to check all preceding prompts
            # before moving to a fresh chat. No hidden text leaves the process.
            with history() as requests:
                for seed, scenario, arm in group:
                    for case in scenario[arm]:
                        wait(guard, origin + i*STEP)
                        if guard.child.pid != pid or guard.child.poll() is not None:
                            raise RuntimeError('server identity changed')
                        started = round(time.monotonic()-origin, 3)
                        requests.append(case['prompt'])
                        row = phase2.measure(scenario, case, ask, index, guard, previous, True)
                        if any(c['user_turns_seen'] > index+1 for c in row['requests']):
                            raise RuntimeError('invalid delivered history')
                        write(dict(type='turn', chat=chat, start_s=started, seed=seed, **row))
                        index += 1
                        i += 1
    wait(guard, origin+i*STEP)
    if i != 18 or guard.child.pid != pid or guard.child.poll() is not None:
        raise RuntimeError('incomplete schedule')
    return round(time.monotonic()-origin, 3)


def run(args):
    stamp = dict(driver='idle-1', source=allowance.recipe('muse', 1536, ONLY),
                 step=STEP, adapter=hashlib.sha256(Path(__file__).read_bytes() +
                 Path(agent_windows.__file__).read_bytes()).hexdigest())
    if args.output.is_symlink():
        raise ValueError('use a new private directory')
    setup = phase3.options('muse', args.assets)
    catalog = study_catalog.load(args.catalog)
    parent = phase2.prepare(args.output, stamp, args.resume, 'hermes-idle-')
    done = parent / 'block-000.jsonl'
    if done.exists():
        raise RuntimeError('already complete')
    attempt = parent / f'attempt-000-{time.time_ns()}.jsonl'
    report = dict(model='muse')
    with attempt.open('x') as file:
        def write(row):
            file.write(json.dumps(row, separators=(',', ':')) + '\n')
            file.flush()
            if row['type'] == 'turn':
                phase1.emit(**{k: row[k] for k in ('task', 'start_s', 'ok', 'elapsed')})
        try:
            with allowance.instrument('muse', 1536), runtime.session(
                    setup['engine'], True, report, setup['factory']) as (guard, model):
                report['schedule_s'] = sessions(guard, parent, model, catalog, write)
        except BaseException:
            write(dict(type='aborted', **report))
            raise
        write(dict(type='server', **report))
    attempt.rename(done)
    phase1.emit(done=True, seconds=report['schedule_s'])


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--assets', type=Path, default=Path('/private/tmp/local-agent-assets-dec22'))
    cli.add_argument('--catalog', type=Path)
    cli.add_argument('--resume', action='store_true')
    signal.signal(signal.SIGTERM, lambda *_: exit(143))
    run(cli.parse_args())
