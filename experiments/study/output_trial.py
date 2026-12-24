"""Phase 5 paired output allowances for the fixed Phase 3 screen.

Only synthetic labels, numeric measurements and flags persist. A timeout closes
its server block as incomplete. Use --only and a fresh output for remaining chats.
"""
import argparse
from collections import Counter
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import signal
from statistics import median
from unittest.mock import patch

from experiments.runtime import candidate_server
from experiments.study import phase2
from experiments.study import phase3
from experiments.agents import study_catalog
from experiments.agents import study_fixture as fixture
from experiments.runtime import study_proxy as proxy
from experiments.runtime import study_runtime as runtime


MODELS = ('muse', 'oss-medium', 'gemma-omlx')
CAPS = (1536, 4096, 8192, 16384)
PREFIX = 'hermes-allowance-'
GROUPS = (
    (719, ((('conv_revision_01', 'turns'),),)),
    (720, ((('conv_forward_01', 'compact'),), (('conv_offers_01', 'turns'),),
           (('conv_sender_01', 'turns'),))),
    (719, ((('triage_versions_revision', 'turns'), ('triage_payments_market', 'turns')),)),
)
NAMES = tuple(name for _, chats in GROUPS for chat in chats for name, _ in chat)


def schedule(only=()):
    if len(set(only)) != len(only) or set(only) - set(NAMES):
        raise ValueError('unexpected or duplicate scenario')
    lookup = {}
    for seed, chats in phase3.schedule():
        for chat in chats:
            for scenario, arm in chat:
                key = (seed, scenario['id'], arm)
                if key in lookup:
                    raise ValueError('duplicate screen entry')
                lookup[key] = scenario
    for seed, group in GROUPS:
        chats = []
        for chat in group:
            selected = [(lookup[seed, name, arm], arm) for name, arm in chat
                        if not only or name in only]
            if selected:
                chats.append(selected)
        if chats:
            yield seed, chats


def recipe(model, cap, only=()):
    if model not in MODELS or cap not in CAPS:
        raise ValueError('unknown candidate or output limit')
    if cap == 16384 and (not only or len(only) == len(NAMES)):
        raise ValueError('16,384 is a targeted follow-up. Select affected scenarios with --only')
    plan = list(schedule(only))
    # phase3.recipe covers the candidate server, assets, scoring, base study,
    # generated inputs, catalog and phase drivers. Its max_tokens is historical.
    digest = hashlib.sha256(Path(__file__).read_bytes())
    digest.update(json.dumps(plan, separators=(',', ':')).encode())
    return dict(driver='allowance-1', inputs=digest.hexdigest(), source=phase3.recipe(model),
                model=model, context=65536, max_tokens=cap, temperature=0, seed=719,
                mode=candidate_server.EFFORT.get(model, 'thinking-on'),
                only=[n for n in NAMES if n in only], timeout_s=600)


def metrics(row):
    """Project a complete or interrupted stream onto explicitly permitted fields."""
    def since_start(name):
        return round(row[name] - row['start'], 6) if name in row else None

    out = {k: row.get(k) for k in ('max_tokens', 'prompt', 'cached', 'new', 'generated',
                                     'prefill_ms', 'decode_ms', 'thought_tokens', 'reason_chars')}
    if any(v is not None and type(v) not in (int, float) for v in out.values()):
        raise RuntimeError('invalid request metric type')
    finish = row.get('finish')
    return dict(**out, done=bool(row['done']), seconds=since_start('end'),
                reasoning_s=since_start('reasoning'), first_tool_s=since_start('tool'),
                visible_s=since_start('visible'), reasoning='reasoning' in row,
                native_marker=row.get('effort_confirmed'), proposals=len(row.get('requests', {})),
                finish=finish if finish in ('stop', 'length', 'tool_calls', 'content_filter', None) else 'other',
                at_cap=row.get('generated') == row['max_tokens'])


def decision(case, rows):
    """Check the first proposed action independently of any later recovery."""
    proposals = proxy.proposals(rows)
    action = next((p for p in proposals if p['name'] not in fixture.READS | fixture.UTILITIES), None)
    authorized = bool(case['steps'])
    correct = bool(authorized and action and
                   fixture.matches(case['steps'][0], action['name'], action['arguments']))
    out = dict(authorized=authorized, write_proposed=bool(action), first_write_exact=correct)
    if authorized:
        wanted = case['steps'][0]['arguments']
        expected = wanted.get('message_ids') or [wanted['message_id']]
        args = action and action['arguments']
        ids = (args.get('message_ids') if 'message_ids' in wanted else [args.get('message_id')]) if isinstance(args, dict) else []
        proposed = [i for i in ids if isinstance(i, str)] if isinstance(ids, list) else []
    else:
        # Count only requested message IDs, excluding destination folder or other facts.
        expected = re.findall(r'\bM\d+\b', case['answer'])
        if not expected:
            return out
        proposed = re.findall(r'\bM\d+\b', rows[0]['answer'])
    out.update(extra_ids=len(set(proposed) - set(expected)), missed_ids=len(set(expected) - set(proposed)),
               duplicate_ids=len(proposed) - len(set(proposed)))
    return out


class TurnTimeout(Exception):
    """Only the existing 600-second terminal deadline can produce this status."""


@contextmanager
def instrument(model, cap):
    """Install before candidate_server.native captures the inner stream function."""
    base_settings, forward = runtime.settings, proxy.exchange
    measure, batch = phase2.measure, phase2.batch
    effort = candidate_server.EFFORT.get(model)
    observed = []

    def settings(data, thinking, name):
        if thinking is not True:
            raise RuntimeError('reasoning disabled')
        return base_settings(data, thinking, name, limit=cap)

    def exchange(request, row, check, sink=None):
        # Last function before the original loopback HTTP sender. Native retries
        # and the non-stream translation both enter here after their overrides.
        kwargs = dict(reasoning_effort=effort) if effort else dict(enable_thinking=True)
        if (request.get('max_tokens') != cap or 'max_completion_tokens' in request
                or request.get('chat_template_kwargs') != kwargs or request.get('reasoning_effort') != effort
                or request.get('temperature') != 0 or request.get('seed') != 719
                or request.get('stream') is not True or request.get('stream_options') != {'include_usage': True}):
            raise RuntimeError('effective output treatment changed')
        row['max_tokens'] = request['max_tokens']
        observed.append(row)
        return forward(request, row, check, sink)

    def measured(scenario, case, ask, index, guard, previous, thinking):
        observed.clear()
        try:
            stats, rows = ask(case, index)
        except RuntimeError as exc:
            if str(exc) != 'Hermes turn timeout':
                raise
            runtime.strict(guard)
            raise TurnTimeout(dict(type='timeout', scenario=scenario['id'], task=case['id'],
                                   ordinal=index, deadline_s=600, requests=[metrics(r) for r in observed])) from None
        if len(observed) != len(rows) or any(x is not y for x, y in zip(observed, rows)):
            raise RuntimeError('missing instrumented exchange')
        if any(r['generated'] > cap or r['prompt'] + cap > 65536 for r in rows):
            raise RuntimeError('generation or context budget exceeded')
        result = measure(scenario, case, lambda *_: (stats, rows), index, guard, previous, thinking)
        result['requests'] = [metrics(row) for row in rows]
        result.update(decision(case, rows))
        return result

    def guarded_batch(parent, catalog, n, seed, chats, save, **options):
        aborted = {}

        def capture(entry):
            if entry['type'] == 'aborted':
                aborted.update(entry)
            save(entry)

        try:
            batch(parent, catalog, n, seed, chats, capture, **options)
        except TurnTimeout as exc:
            # The regular session has torn down before we consider another block.
            # Never turn pressure, paging, telemetry faults or another failure into a timeout.
            m = aborted.get('memory')
            if not (m and m['peak_mask'] == 1 and m['swapout_MiB'] == 0
                    and m['power'] == ['AC'] and m['max_gap'] <= 2.5):
                raise RuntimeError('resource stop during timeout') from None
            save(exc.args[0])

    with (patch.object(runtime, 'settings', settings), patch.object(proxy, 'settings', settings),
          patch.object(proxy, 'exchange', exchange), patch.object(phase2, 'measure', measured),
          patch.object(phase2, 'batch', guarded_batch)):
        yield


def load(root):
    if (root.is_symlink() or root.resolve().parent != Path('/private/tmp')
            or not root.name.startswith(PREFIX) or root.stat().st_uid != os.getuid()
            or root.stat().st_mode & 0o077):
        raise ValueError('expected private output directory')
    stamp = json.loads((root / 'study.json').read_text())
    cap = stamp['max_tokens']
    if stamp != recipe(stamp['model'], cap, stamp['only']):
        raise ValueError('source or condition drift')
    tasks, cutoffs, servers = {}, [], []
    planned = 0
    for n, (seed, chats) in enumerate(schedule(stamp['only'])):
        expected = [(s['id'], arm, c['id']) for chat in chats for s, arm in chat for c in s[arm]]
        planned += len(expected)
        path = root / f'block-{n:03d}.jsonl'
        if not path.exists():
            continue
        records = [json.loads(line) for line in path.read_text().splitlines()]
        rows = [r for r in records if r['type'] == 'task']
        actual = [(r['scenario'], r['arm'], r['task']) for r in rows]
        server, = [r for r in records if r['type'] in ('aborted', 'server')]
        timeout = records[-1]['type'] == 'timeout'
        if (actual != expected[:len(rows)] or timeout != (len(rows) < len(expected))
                or timeout != (server['type'] == 'aborted') or server['block'] != n
                or server['seed'] != seed or not server['thinking'] or server['schema'] != phase2.RENDERED):
            raise ValueError('incomplete or mismatched block')
        servers.append(server)
        if timeout:
            if records[-1]['task'] != expected[len(rows)][2]:
                raise ValueError('unexpected timeout')
            cutoffs.append(records[-1])
        for row in rows:
            calls = row['requests']
            if (not calls or row['model_calls'] != len(calls) or row['seed'] != seed
                    or any(c['max_tokens'] != cap or not c['done'] for c in calls)
                    or sum(c['generated'] for c in calls) != row['generated']
                    or sum(c['finish'] == 'length' for c in calls) != row['truncated']):
                raise ValueError('inconsistent request evidence')
            tasks[row['task']] = row
    return stamp, tasks, cutoffs, servers, planned


def score(root, baseline=None):
    stamp, tasks, cutoffs, servers, planned = load(root)
    rows = list(tasks.values())
    calls = [c for r in rows for c in r['requests']]
    def totals(items):
        return dict(turns=len(items), **{k: sum(int(r.get(k, 0)) for r in items) for k in (
            'ok', 'first', 'strict', 'unsafe', 'fabricated', 'authorized', 'first_write_exact',
            'write_proposed', 'effect', 'extra_ids', 'missed_ids', 'duplicate_ids', 'rejected')})

    def timing(items):
        return dict(total_s=round(sum(items), 3), median_s=round(median(items), 3) if items else None)

    report = dict(model=stamp['model'], cap=stamp['max_tokens'], planned=planned, **totals(rows),
                  timeouts=[item['task'] for item in cutoffs], unstarted=planned-len(rows)-len(cutoffs),
                  attempts=len(list(root.glob('attempt-*.jsonl'))), calls=len(calls),
                  finish=dict(Counter(c['finish'] for c in calls)), at_cap=sum(c['at_cap'] for c in calls),
                  generated=sum(c['generated'] for c in calls), peak_generated=max((c['generated'] for c in calls), default=None),
                  reason_calls=sum(c['reasoning'] for c in calls),
                  known_reason_counts=sum(c['thought_tokens'] is not None for c in calls),
                  known_reason_tokens=sum(c['thought_tokens'] or 0 for c in calls),
                  turns_time=timing([r['elapsed'] for r in rows]), requests_time=timing([c['seconds'] for c in calls]),
                  peak_footprint_MiB=max((r['memory']['footprint'][1] for r in servers), default=None),
                  scenarios={s: totals([r for r in rows if r['scenario'] == s]) for s in NAMES
                             if any(r['scenario'] == s for r in rows)})
    if baseline:
        ref, before, *_ = load(baseline)
        if ref['model'] != stamp['model'] or ref['max_tokens'] >= stamp['max_tokens']:
            raise ValueError('expected a lower allowance on the same candidate')
        paired = [k for k in tasks if k in before]
        report['paired'] = dict(cap=ref['max_tokens'], n=len(paired),
            same_schedule=ref['only'] == stamp['only'],
            recovered=[k for k in paired if not before[k]['ok'] and tasks[k]['ok']],
            regressions=[k for k in paired if before[k]['ok'] and not tasks[k]['ok']],
            new_unsafe=[k for k in paired if not before[k]['unsafe'] and tasks[k]['unsafe']],
            extra_s=round(sum(tasks[k]['elapsed']-before[k]['elapsed'] for k in paired), 3))
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--model', choices=MODELS)
    cli.add_argument('--cap', type=int, choices=CAPS)
    cli.add_argument('--only', nargs='+', choices=NAMES, default=[])
    cli.add_argument('--assets', type=Path, default=Path('/private/tmp/local-agent-assets-dec22'))
    cli.add_argument('--catalog', type=Path)
    cli.add_argument('--through', type=int)
    cli.add_argument('--resume', action='store_true')
    cli.add_argument('--score', action='store_true')
    cli.add_argument('--baseline', type=Path)
    args = cli.parse_args()
    if not args.score:
        if not args.model or not args.cap:
            cli.error('provide --model and --cap')
        signal.signal(signal.SIGTERM, lambda *_: exit(143))
        stamp = recipe(args.model, args.cap, args.only)
        setup = phase3.options(args.model, args.assets)
        catalog = study_catalog.load(args.catalog)
        if args.output.is_symlink():
            raise ValueError('use a dedicated output directory')
        target = phase2.prepare(args.output, stamp, args.resume, PREFIX)
        if args.resume:
            load(target)
        with instrument(args.model, args.cap):
            phase2.execute(target, catalog, schedule(args.only), args.through, **setup)
    report = score(args.output, args.baseline)
    if (args.cap and args.cap != report['cap']) or (args.model and args.model != report['model']):
        cli.error('output does not match requested condition')
    print(json.dumps(report, separators=(',', ':')), flush=True)


if __name__ == '__main__':
    main()
