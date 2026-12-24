"""Run isolated synthetic agent workflows and paired conversation controls."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import random
import signal
import time

from experiments.agents import agent_chains
from experiments.agents import agent_conversations
from experiments.agents import agent_facts
from experiments.scoring import agent_scoring
from experiments.agents import agent_triage
from experiments.study import phase1
from experiments.agents import study_catalog
from experiments.agents import study_hermes
from experiments.runtime import study_runtime

SEEDS = (719, 720)
COUNTS = dict(classification=40, conversation=35, chain=35, safety=30,
              recovery=25, facts=20, transfer=15)
RENDERED = '663c6bdd83278375c272289ad141053209ccb99b40647dd97bb1c3d1f9e06bf7'
SOURCES = (agent_chains, agent_conversations, agent_facts, agent_scoring, agent_triage)


def suite(seed):
    cases = (agent_triage.scenarios(seed) + agent_chains.scenarios(seed)
             + agent_conversations.scenarios(seed) + agent_facts.scenarios(seed))
    if (Counter(s['category'] for s in cases) != COUNTS or
            len({s['id'] for s in cases}) != len(cases)):
        raise ValueError('invalid suite membership')
    split = {}
    for s in cases:
        if split.setdefault(s['family'], s['split']) != s['split']:
            raise ValueError('family leaked across split')
        if s['category'] == 'conversation':
            if not 5 <= len(s['turns']) <= 10 or len(s['compact']) != 1:
                raise ValueError('wrong conversation length')
            if s['turns'][-1]['steps'][0]['arguments'] != s['compact'][0]['steps'][0]['arguments']:
                raise ValueError('mismatched controls')
        for turn in s['turns'] + s.get('compact', []):
            if any(ord(c) < 32 for c in turn['prompt']) or not turn['answer']:
                raise ValueError('invalid CLI prompt or answer')
    return cases


def batches(items, size):
    for start in range(0, len(items), size):
        yield items[start:start + size]


def design(seed):
    """A stratified screen chosen before testing. Each family contributes once."""
    seen = set()
    partitions = {True: [], False: []}
    for case in suite(seed):
        partitions[case['family'] not in seen].append(case)
        seen.add(case['family'])
    rng = random.Random(seed)
    for screen, cases in partitions.items():
        for split in ('development', 'heldout'):
            subset = [s for s in cases if s['split'] == split]
            singles = [s for s in subset if 'compact' not in s]
            rng.shuffle(singles)
            for group in batches(singles, 10):
                yield screen, [[(s, 'turns') for s in group]]
            pairs = [s for s in subset if 'compact' in s]
            rng.shuffle(pairs)
            for group in batches(pairs, 2):
                chats = []
                for s in group:
                    for arm in (('turns', 'compact') if seed == SEEDS[0] else ('compact', 'turns')):
                        chats.append([(s, arm)])
                yield screen, chats


def plan():
    for seed in SEEDS:
        for _, chats in design(seed):
            yield seed, chats


def recipe():
    fingerprint = hashlib.sha256(Path(__file__).read_bytes())
    for module in SOURCES:
        fingerprint.update(Path(module.__file__).read_bytes())
    fingerprint.update(json.dumps(list(plan()), separators=(',', ':')).encode())
    return dict(driver='phase2-1', inputs=fingerprint.hexdigest(), seeds=list(SEEDS),
                base=phase1.recipe([])['inputs'], catalog=study_catalog.ORDERED_SHA256,
                rendered=RENDERED, engine='llama', thinking=False,
                temperature=0, seed=719, max_tokens=study_runtime.LIMIT)


def measure(scenario, case, ask, index, guard, previous, thinking):
    stats, rows = ask(case, index)
    phase1.verify(guard, rows, previous)
    counts = phase1.metrics(rows)
    if not thinking and (counts['reason_calls'] or counts['thought_tokens']):
        raise RuntimeError('unexpected reasoning channel')
    if counts['markers'] != int(thinking) * counts['marker_checks']:
        raise RuntimeError('unexpected template marker')
    if any(r['count'] != 41 or r['tool_hash'] != RENDERED for r in rows):
        raise RuntimeError('unexpected tool schema')
    requests = [dict(new=r['new'], cached=r['cached'], generated=r['generated'],
                     seconds=round(r['end']-r['start'], 6)) for r in rows]
    return dict(**agent_scoring.augment(scenario, case, stats, rows), **counts,
                effort=sorted({str(r['effort']) for r in rows}), requests=requests)


def batch(parent, catalog, n, seed, chats, save, *, engine='llama', thinking=False, factory=None):
    info = dict(engine=engine, thinking=thinking, seed=seed, block=n, schema=RENDERED)
    previous = {}
    try:
        with study_runtime.session(engine, thinking, info, factory) as (guard, model):
            for i, chat in enumerate(chats):
                with study_hermes.conversation(guard, parent, model, thinking, catalog) as (ask, ready):
                    save(dict(type='chat', label=str(i), cli=ready))
                    index = 0
                    for scenario, arm in chat:
                        for case in scenario[arm]:
                            result = measure(scenario, case, ask, index, guard, previous, thinking)
                            save(dict(type='task', label=str(i), scenario=scenario['id'], arm=arm,
                                      seed=seed, category=scenario['category'], split=scenario['split'],
                                      family=scenario['family'], **result))
                            index += 1
                study_runtime.strict(guard)
    except BaseException:
        save(dict(type='aborted', **info))
        raise
    save(dict(type='server', **info))
    phase1.emit(block=n, done=True, seconds=info['elapsed_s'], swapout=info['memory']['swapout_MiB'])


def prepare(target, stamp, resume, prefix):
    target = target.resolve()
    if target.parent != Path('/private/tmp') or not target.name.startswith(prefix):
        raise ValueError('use a dedicated /private/tmp/' + prefix + '... directory')
    target.mkdir(mode=0o700, exist_ok=resume)
    if target.stat().st_uid != os.getuid() or target.stat().st_mode & 0o077:
        raise RuntimeError('output directory must be private')
    metadata = target / 'study.json'
    if resume:
        if json.loads(metadata.read_text()) != stamp:
            raise RuntimeError('inputs differ from initial run')
    else:
        with metadata.open('x') as f:
            json.dump(stamp, f)
    return target


def execute(target, catalog, schedule, through=None, **options):
    for n, (seed, chats) in enumerate(schedule):
        if through is not None and n > through:
            break
        final = target / f'block-{n:03d}.jsonl'
        if final.exists():
            continue
        attempt = target / f'attempt-{n:03d}-{time.time_ns()}.jsonl'
        phase1.emit(start=n, seed=seed, chats=len(chats))
        with attempt.open('x') as f:
            def save(row):
                f.write(json.dumps(row, separators=(',', ':')) + '\n')
                f.flush()
            batch(target, catalog, n, seed, chats, save, **options)
        attempt.rename(final)


def run(args):
    signal.signal(signal.SIGTERM, lambda *_: exit(143))
    catalog = study_catalog.load(args.catalog)
    root = prepare(args.output, recipe(), args.resume, 'hermes-suite-')
    execute(root, catalog, plan(), args.through)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--catalog', type=Path)
    cli.add_argument('--through', type=int)
    cli.add_argument('--resume', action='store_true')
    run(cli.parse_args())
