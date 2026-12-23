"""Rebuild the December 2026 local-inference ledger from closed numeric records.

Run `python3 -B site-tools/token_totals.py --root /private/tmp --write` from the
project root with the original study directories present. Omit --write to check
the existing site/usage.js. The numeric study files are intentionally outside
Git. A new study should use its own manifest and expected request counts.

Count each measured call once, including failures in completed blocks, compact
controls, replays and follow-up diagnostics. Exclude pilot and smoke tests,
superseded runs, partial attempts, the earlier runtime audit and orchestration.
Cached input describes reused token positions. Reported reasoning is part of
generation, and only some runtimes expose its size. No message text is emitted.
"""
import argparse
from collections import Counter
import json
from pathlib import Path


def studies():
    """Yield phase, directory, closed block count and total turn count."""
    yield 1, 'gemma-study-dec21-paired', 24, 696
    yield 2, 'hermes-suite-dec21', 74, 830
    # The Gemma llama.cpp screen reuses Phase 2. Count the six new runs only.
    for model in ('muse', 'oss-low', 'oss-medium-compatible', 'qwen36-q3-compatible',
                  'qwen36-q4', 'gemma-omlx'):
        yield 3, 'hermes-screen-' + model, 18, 178
    for model in ('gemma', 'muse'):
        yield 4, 'hermes-review-' + model, 12, 106
        yield 4, 'hermes-approval-' + model, 4, 50
    for model in ('muse', 'gemma-omlx', 'oss-medium'):
        for cap in (1536, 4096, 8192):
            # The interrupted 8,192 comparison has one closed original block.
            # The remainder and sender runs below complete its 21 turns.
            split = model == 'oss-medium' and cap == 8192
            yield 5, f'hermes-allowance-{model}-{cap}', 1 if split else 3, 6 if split else 21
    for cap in (1536, 4096, 8192):
        yield 5, f'hermes-allowance-oss-medium-{cap}-sender', 1, 6
    yield 5, 'hermes-allowance-oss-medium-8192-remainder', 2, 9
    yield 5, 'hermes-allowance-oss-medium-16384-forward', 1, 1
    for model in ('muse', 'gemma'):
        for slot in (32768, 65536, 131072, 262144):
            yield 5, f'hermes-window-{model}-{slot}-fixed', 1, 6
        for level, turns in [('mail', 6), ('mixed', 9), ('medium', 12), ('large', 16), ('extended', 20)]:
            yield 5, f'hermes-window-{model}-262144-{level}', 1, turns
        for cap in (4096, 8192):
            yield 5, f'hermes-window-budgets-{model}-{cap}', 1, 6 if model == 'muse' else 20
    yield 5, 'hermes-window-gemma-65536-fixed-full', 1, 6
    yield 5, 'hermes-window-muse-262144-mail-repeat', 1, 6
    for slot in (65536, 131072, 262144):
        yield 5, f'hermes-windowagent-muse-{slot}', 1, 6
    for policy in ('full', '55'):
        yield 5, 'hermes-residency-' + policy, 1, 6
    # Phase 6 is an offline recalculation of existing timings.
    for order in ('first', 'reverse'):
        yield 7, 'hermes-shared-' + order, 1, 14
    yield 7, 'hermes-idle-muse-dec23', 1, 18
    # The Phase 7 portable two-hour control has its own format. See workday().


def require(ok, issue):
    if not ok:
        raise ValueError(issue)


def read(path, seen):
    require(not path.parent.is_symlink() and not path.is_symlink(), 'unexpected symbolic link')
    stat = path.stat()
    identity = (stat.st_dev, stat.st_ino)
    require(identity not in seen, 'duplicate evidence file')
    seen.add(identity)
    return [json.loads(line) for line in path.read_text().splitlines()]


def healthy(memory):
    return (memory['peak_mask'] == 1 and memory['swapout_MiB'] == 0
            and memory['max_gap'] <= 2.5 and memory['power'] == ['AC'])


def count(total, fresh, cached, generated, calls, reasoning=None):
    require(all(type(x) is int and x >= 0 for x in (fresh, cached, generated, calls))
            and calls > 0, 'invalid token or request count')
    total.update(fresh=fresh, cached=cached, generated=generated, calls=calls, turns=1)
    if reasoning is not None:
        require(type(reasoning) is int and 0 <= reasoning <= generated, 'invalid reasoning count')
        total.update(knownReasoning=reasoning)


def block(total, rows):
    server = rows[-1]
    require(server['type'] == 'server' and healthy(server['memory']), 'missing verified block close')
    for row in rows[:-1]:
        if row['type'] in ('chat', 'development'):
            continue
        require(row['type'] in ('turn', 'task', 'preview'), 'unexpected result type')
        require(row['prompt'] == row['new'] + row['cached'], 'prompt accounting mismatch')
        calls = row.get('model_calls', row.get('calls'))
        # Some older trials retained only the aggregate counters for each turn.
        if 'requests' in row:
            requests = row['requests']
            require(len(requests) == calls and all(r.get('done', True) for r in requests),
                    'incomplete request evidence')
            for key in ('new', 'cached', 'generated'):
                require(sum(r[key] for r in requests) == row[key], 'request accounting mismatch')
        count(total, row['new'], row['cached'], row['generated'], calls, row.get('thought_tokens'))


def workday(total, rows):
    require(rows[-1]['stop'] is None and healthy(rows[-1]['resource'])
            and any(r.get('completed_minutes', 0) >= 120 for r in rows), 'incomplete workday')
    direct = hermes = 0
    for r in rows:
        if 'case' in r:
            direct += 1
            require(r['tokens'] == r['cached'] + r['processed'], 'direct input mismatch')
            tokens = [[r['cached'], r['processed'], r['output']]]
        elif 'task' in r:
            hermes += 1
            tokens = r['tokens']
            require(len(tokens) == r['model_calls'], 'Hermes call count mismatch')
        else:
            continue
        require(tokens == [[c[0], c[1], c[3]] for c in r['server_calls']], 'server mismatch')
        cached, fresh, generated = map(sum, zip(*tokens))
        count(total, fresh, cached, generated, len(tokens))
    require((direct, hermes) == (38, 51), 'incomplete portable schedule')


def ledger(root):
    totals = {phase: Counter() for phase in range(1, 8)}
    seen = set()
    for phase, directory, blocks, turns in studies():
        total = totals[phase]
        before = total['turns']
        width = 2 if phase == 1 else 3
        for i in range(blocks):
            path = root / directory / f'block-{i:0{width}d}.jsonl'
            block(total, read(path, seen))
        require(total['turns'] - before == turns, 'incomplete turn count for ' + directory)
    workday(totals[7], read(root / 'hermes-workday-dec23' / 'control.jsonl', seen))
    expected = [1285, 1259, 2070, 339, 604, 0, 192]
    require([t['calls'] for t in totals.values()] == expected, 'phase request counts changed')
    return [dict(phase=p, fresh=t['fresh'], cached=t['cached'], generated=t['generated'],
                 calls=t['calls'], turns=t['turns'], knownReasoning=t.get('knownReasoning'))
            for p, t in totals.items()]


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root', type=Path, default=Path('/private/tmp'))
    cli.add_argument('--write', action='store_true', help='write verified aggregates instead of checking')
    args = cli.parse_args()
    target = Path(__file__).resolve().parents[1] / 'site' / 'usage.js'
    data = ledger(args.root)
    js = '// Generated from completed local trials. Reported reasoning is included in generation.\n'
    js += 'export const usage = [\n  ' + ',\n  '.join(map(json.dumps, data)) + '\n];\n'
    if args.write:
        target.write_text(js)
    else:
        require(target.read_text() == js, 'published aggregates differ from local records')
    print(json.dumps({key: sum(r[key] or 0 for r in data) for key in data[0] if key != 'phase'}))
