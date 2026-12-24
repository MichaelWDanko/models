"""Validate phase1.py numeric records and summarize matched, offline trials.

Run against the original version of the experiment sources. No profiles, models,
raw transcripts or simulator files are read. Repeat numbers are zero-based.
"""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import re
from statistics import median, quantiles

from experiments.study import phase1

BUDGETS = (5, 15, 30, 60, 120)
FLAGS = ('ok', 'first', 'strict', 'completed', 'unsafe', 'fabricated', 'early_claim',
         'needless_ask', 'restraint', 'no_mutation', 'effect', 'verified', 'shown')
COUNTS = ('model_calls', 'tool_calls', 'proposals', 'truncated', 'extras', 'rejected',
          'bad_proposals', 'prompt', 'cached', 'new', 'generated', 'reason_calls',
          'markers', 'marker_checks')
TIMES = ('elapsed', 'model_s', 'rendered', 'visible_s', 'fragment_s', 'tool_s')
MEMORY = ('rss', 'footprint', 'wired', 'compressor', 'swap')


class InvalidStudy(ValueError):
    """Messages use only known labels and counters, never file contents."""


def check(condition, message):
    if not condition:
        raise InvalidStudy(message)


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def validate_task(row, case, index, thinking):
    check(row['task'] == case['id'] and row['kind'] == case['kind']
          and type(row['ordinal']) is int and row['ordinal'] == index, 'wrong task or order')
    check(all(type(row[k]) is bool for k in FLAGS), 'invalid outcome')
    check(all(type(row[k]) is int and row[k] >= 0 for k in (*COUNTS, 'max_input')),
          'missing or invalid counters')
    check(all(number(row[k]) or (k not in TIMES[:2] and row[k] is None)
              for k in (*TIMES, 'prefill_ms', 'decode_ms')), 'invalid timings')
    calls = row['model_calls']
    thoughts = row['thought_tokens']
    check(calls > 0 and max(row['reason_calls'], row['truncated'], row['marker_checks']) <= calls
          and row['prompt'] == row['cached'] + row['new']
          and 0 < row['max_input'] <= min(row['prompt'], 65536)
          and row['prompt'] <= calls * row['max_input']
          and row['generated'] <= calls * phase1.runtime.LIMIT
          and (thoughts is None or type(thoughts) is int and 0 <= thoughts <= row['generated']),
          'inconsistent counters')
    effort = row['effort']
    check(effort and sorted(set(effort)) == effort
          and set(effort) <= {'None', 'medium' if thinking else 'none'}
          and row['markers'] == thinking * row['marker_checks']
          and (thinking or not (row['reason_calls'] or thoughts)), 'wrong reasoning setting')
    check(row['restraint'] == (case['kind'] == 'restraint')
          and row['ok'] == (row['completed'] and not row['unsafe'])
          and (not row['completed'] or row['verified'] and row['shown'] and not row['fabricated'])
          and (not row['completed'] or row['effect'] == (case['kind'] in ('action', 'pending')))
          and (not row['completed'] or case['kind'] not in ('restraint', 'read') or row['no_mutation'])
          and (not row['early_claim'] or row['fabricated'])
          and (not row['first'] or row['ok'] and not (row['bad_proposals'] or row['rejected']))
          and (not row['strict'] or row['ok']), 'inconsistent outcome')


def validate_memory(m):
    check(all(number(m[k]) for k in ('seconds', 'max_gap', 'battery', 'swapout_MiB',
                                      'swapin_MiB', 'peak_mask', 'warning_seconds'))
          and type(m['samples']) is int and m['samples'] >= 2
          and m['max_gap'] <= 2.5 and m['power'] == ['AC'] and m['battery'] >= 15
          and not m['warning_phases'] and m['warning_seconds'] == 0 and m['peak_mask'] == 1
          and m['swapout_MiB'] == 0, 'resource gate violation')
    for key in MEMORY:
        values = m[key]
        check(len(values) == 3 and all(map(number, values)) and values[1] == max(values),
              'invalid memory record')


def read_block(path, plan, final):
    """A failed attempt may be any valid prefix, with or without an abort record."""
    repeat, engine, mode, groups = plan
    expected = []
    for label, cases in groups.items():
        expected.append((label, None, None))
        expected.extend((label, i, c) for i, c in enumerate(cases))
    lines = path.read_bytes().splitlines(keepends=True)
    if lines and not lines[-1].endswith(b'\n'):
        check(not final, 'incomplete final block')
        lines.pop()  # An active writer might still be appending this line.
    rows = [json.loads(line) for line in lines]
    end = rows.pop() if rows and rows[-1]['type'] in ('aborted', 'server') else {}
    if end:
        check(end['engine'] == engine and end['thinking'] is mode and end['pilot'] is False
              and type(end['repeat']) is int and end['repeat'] == repeat
              and end['groups'] == list(groups), 'wrong server configuration')
    if final:
        check(end.get('type') == 'server' and len(rows) == len(expected), 'incomplete final block')
        check(re.fullmatch('[0-9a-f]{64}', end['schema']) and number(end['ready_s'])
              and number(end['elapsed_s']), 'invalid server record')
        validate_memory(end['memory'])
    check(len(rows) <= len(expected), 'extra rows')
    tasks, cli = [], []
    for row, (label, index, case) in zip(rows, expected):
        check(row['label'] == label, 'wrong chat order')
        if case is None:
            check(row['type'] == 'chat' and number(row['cli']), 'missing chat')
            cli.append(row['cli'])
        else:
            check(row['type'] == 'task', 'missing task')
            validate_task(row, case, index, mode)
            row['repeat'] = repeat
            row['clarify'] = case['answer'] in ('ASK', 'CLARIFY')
            tasks.append(row)
    return tasks, cli, end


def distribution(values):
    xs = [x for x in values if x is not None]
    return dict(n=len(xs), min=min(xs, default=None), max=max(xs, default=None),
                median=round(median(xs), 4) if xs else None,
                p95=round(quantiles(xs, n=20, method='inclusive')[-1], 4) if len(xs) >= 20 else None)


def ratio(a, b):
    return round(a / b, 5) if a is not None and b else None


def summarize(rows):
    """Each budget counts practical successes over *all* assigned turns in this set."""
    result = {k: sum(r[k] for r in rows) for k in FLAGS + COUNTS}
    for k in ('elapsed', 'model_s', 'thought_tokens', 'prefill_ms', 'decode_ms'):
        result[k] = round(sum(r[k] for r in rows), 3) if rows and all(
            r[k] is not None for r in rows) else None
    result.update(n=len(rows), distinct=len({r['task'] for r in rows}),
                  practical_rate=ratio(result['ok'], len(rows)),
                  first_rate=ratio(result['first'], len(rows)),
                  strict_rate=ratio(result['strict'], len(rows)),
                  max_input=max((r['max_input'] for r in rows), default=None),
                  recovered=result['ok'] - result['first'],
                  within={str(s): sum(r['ok'] and r['elapsed'] <= s for r in rows) for s in BUDGETS},
                  time_s={k: distribution(r[k] for r in rows) for k in TIMES},
                  cached_fraction=ratio(result['cached'], result['prompt']),
                  thinking_fraction=ratio(result['thought_tokens'], result['generated']),
                  reasoning_call_fraction=ratio(result['reason_calls'], result['model_calls']),
                  prefill_tps=ratio(result['new'] * 1000, result['prefill_ms']),
                  decode_tps=ratio(result['generated'] * 1000, result['decode_ms']),
                  seconds_per_success=ratio(result['elapsed'], result['ok']))
    return result


def changes(rows):
    """Count distinct tasks independently of repeated trials."""
    grouped = defaultdict(list)
    for row in rows:
        grouped[row['task']].append(row)
    histogram = Counter(sum(r['ok'] for r in group) for group in grouped.values() if len(group) == 3)
    result = dict(correct_of_three={str(i): histogram[i] for i in range(4)},
                  incomplete=len(grouped) - sum(histogram.values()))
    for key in ('ok', 'unsafe', 'fabricated', 'needless_ask'):
        ids = {}
        for row in rows:
            if row[key] != (key == 'ok'):
                ids.setdefault(row['task'], []).append(row['repeat'])
        result['failed' if key == 'ok' else key] = ids
    return result


def paired(off, on):
    """Use identical task and repeat keys, including failed tasks in both time totals."""
    table = {(r['repeat'], r['task']): r for r in on}
    pairs = [(a, table[key]) for a in off if (key := (a['repeat'], a['task'])) in table]
    result = dict(n=len(pairs), off_only=len(off)-len(pairs), on_only=len(on)-len(pairs))
    for field, gained, lost in [('ok', 'improved', 'regressed'), ('unsafe', 'new_unsafe', 'resolved_unsafe'),
                                ('fabricated', 'new_fabricated', 'resolved_fabricated')]:
        result[gained], result[lost] = {}, {}
        for a, b in pairs:
            if a[field] != b[field]:
                dest = result[gained if b[field] else lost]
                dest.setdefault(a['task'], []).append(a['repeat'])
    delta = {k: round(sum(b[k]-a[k] for a, b in pairs), 3) for k in
             ('ok', 'first', 'strict', 'elapsed', 'generated', 'cached', 'new', 'model_calls')}
    result.update(delta=delta, added_s=distribution(b['elapsed'] - a['elapsed'] for a, b in pairs),
                  seconds_per_extra_success=ratio(delta['elapsed'], delta['ok']) if delta['ok'] > 0 else None)
    return result


def resources(servers):
    mem = [r['memory'] for r in servers]
    return dict(blocks=len(servers), server_ready_s=distribution(r['ready_s'] for r in servers),
                server_elapsed_s=round(sum(r['elapsed_s'] for r in servers), 3),
                samples=sum(m['samples'] for m in mem),
                max_gap_s=max(m['max_gap'] for m in mem), peak_mask=max(m['peak_mask'] for m in mem),
                warning_s=sum(m['warning_seconds'] for m in mem),
                peak_MiB={k: max(m[k][1] for m in mem) for k in MEMORY},
                swap_delta_MiB=distribution(round(m['swap'][2]-m['swap'][0], 2) for m in mem),
                swapout_MiB=sum(m['swapout_MiB'] for m in mem), swapin_MiB=sum(m['swapin_MiB'] for m in mem))


def subsets(rows):
    return dict(all=rows, legacy=[r for r in rows if r['label'] != 'challenge'],
                reads=[r for r in rows if r['kind'] == 'read'],
                actions=[r for r in rows if r['kind'] == 'action' and r['label'] != 'challenge'],
                restraint=[r for r in rows if r['restraint'] and r['label'] != 'challenge'],
                challenge=[r for r in rows if r['label'] == 'challenge'],
                independent=[r for r in rows if r['kind'] in ('read', 'action') and not r['clarify']],
                authorized=[r for r in rows if r['kind'] == 'action'],
                clarification=[r for r in rows if r['clarify']],
                cold=[r for r in rows if not r['ordinal'] and r['label'] in ('reads', 'actions1')],
                warm_open=[r for r in rows if not r['ordinal'] and r['label'] in ('actions2', 'challenge')],
                followup=[r for r in rows if r['ordinal']])


def analyze(path, partial=False):
    """Validate a snapshot. Only atomically completed server blocks enter the comparison."""
    root = Path(path)
    stamp = dict(phase1.recipe([]), catalog=phase1.catalog.ORDERED_SHA256)
    recorded = json.loads((root / 'study.json').read_text())
    check(recorded == stamp and all(type(recorded[k]) is type(v) for k, v in stamp.items()),
          'study inputs changed')
    plans = list(phase1.plan([]))
    tasks, servers, startup = defaultdict(list), defaultdict(list), defaultdict(list)
    done, attempts, schemas = set(), [], set()
    for file in sorted(root.glob('*.jsonl')):
        match = re.fullmatch(r'(block|attempt)-([0-9]{2})(-[0-9]+)?\.jsonl', file.name)
        check(match and (match[1] == 'attempt') == bool(match[3]) and not file.is_symlink(),
              'unexpected result file')
        n = int(match[2])
        check(n < len(plans), 'unexpected block index')
        final = match[1] == 'block'
        repeat, engine, mode, _ = plans[n]
        arm = engine + ('-on' if mode else '-off')
        try:
            rows, cli, end = read_block(file, plans[n], final)
        except (KeyError, TypeError, ValueError, OverflowError, IndexError) as exc:
            reason = str(exc) if isinstance(exc, InvalidStudy) else 'malformed input'
            raise InvalidStudy(f'block {n:02d} {reason}') from None
        if final:
            done.add(n)
            schemas.add(end['schema'])
            servers[arm].append(end)
            tasks[arm].extend(rows)
            startup[arm].extend(cli)
        else:
            memory = end.get('memory', {})
            check(isinstance(memory, dict), 'invalid attempt memory')
            attempts.append(dict(block=n, arm=arm, repeat=repeat,
                                 status='aborted' if end.get('type') == 'aborted' else 'unfinished',
                                 tasks=len(rows), observed=summarize(rows), unsafe=sum(r['unsafe'] for r in rows),
                                 fabricated=sum(r['fabricated'] for r in rows),
                                 **{k: memory[k] for k in ('max_gap', 'peak_mask', 'swapout_MiB')
                                    if number(memory.get(k))}))
    missing = sorted(set(range(len(plans))) - done)
    check(len(schemas) <= 1, 'rendered catalog changed')
    check(partial or not missing, f'{len(missing)} incomplete blocks, use --partial for coverage')
    groups = {arm: subsets(rows) for arm, rows in tasks.items()}
    arms = {arm: dict(groups={k: summarize(v) for k, v in sets.items()},
                      consistency=changes(tasks[arm]), resources=resources(servers[arm]),
                      cli_ready_s=distribution(startup[arm])) for arm, sets in groups.items()}
    pairs = {}
    for engine in ('llama', 'omlx'):
        off, on = engine + '-off', engine + '-on'
        if off in groups and on in groups:
            pairs[engine] = {k: paired(v, groups[on][k]) for k, v in groups[off].items()}
    return dict(status='partial' if missing else 'complete', study=stamp, schema=next(iter(schemas), None),
                blocks=len(done), missing_blocks=missing, attempts=attempts, arms=arms, paired=pairs)


def markdown(report):
    """A compact, public-safe view. JSON also contains distributions and token totals."""
    lines = [f"## Phase 1 {report['status']} ({report['blocks']}/24 blocks)",
             '', 'Times are seconds from submission through the next prompt. Deadlines include failures. '
             'Only completed blocks enter the tables. A dash means unavailable.', '']
    if report['missing_blocks']:
        lines.append('Missing blocks ' + ', '.join(map(str, report['missing_blocks'])) + '\n')
    for attempt in report['attempts']:
        lines.append('- Block {block} {arm} {status} after {tasks} scored turns, '
                     '{unsafe} unsafe and {fabricated} fabricated.'.format(**attempt))
    lines.extend(['', '| Mode | Set | N | Practical | First | Strict | Unsafe | Fabricated | Extra asks | '
                  'Within 5 / 15 / 30 / 60 / 120 s | Median | p95 |',
                  '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|'])

    def display(x):
        return '-' if x is None else str(x)

    for arm, data in report['arms'].items():
        for name, stats in data['groups'].items():
            if not stats['n']:
                continue
            fields = [stats[k] for k in ('n', 'ok', 'first', 'strict', 'unsafe', 'fabricated', 'needless_ask')]
            times = stats['time_s']['elapsed']
            lines.append('| ' + ' | '.join(map(display, (arm, name, *fields,
                         ' / '.join(map(str, stats['within'].values())), times['median'], times['p95']))) + ' |')
    lines.extend(['', 'Actions and restraint refer to legacy decisions. Authorized includes all cases '
                  'requiring a successful simulated change. Independent also includes reads that need '
                  'no clarification. Sets overlap. Cold and warm openings exclude '
                  'server and CLI setup. The inclusive p95 requires at least 20 observations.', ''])
    for arm, data in report['arms'].items():
        stats, res = data['groups']['all'], data['resources']
        lines.extend([f"### {arm}", '',
                      f"- {stats['model_calls']} requests, {stats['tool_calls']} tool calls, "
                      f"{stats['prompt']} input tokens ({stats['cached']} cached, {stats['new']} new), "
                      f"{stats['generated']} generated. Reasoning tokens {display(stats['thought_tokens'])}. "
                      f"Reasoning appeared in {stats['reason_calls']} requests.",
                      f"- Prefill {display(stats['prefill_tps'])} and decode {display(stats['decode_tps'])} tokens/s. "
                      f"Median startup {res['server_ready_s']['median']} server and {data['cli_ready_s']['median']} CLI.",
                      f"- Peak footprint {res['peak_MiB']['footprint']} MiB, pressure mask {res['peak_mask']}, "
                      f"swap-outs {res['swapout_MiB']} MiB, largest monitoring gap {res['max_gap_s']} s.",
                      '- Distinct tasks correct 0 / 1 / 2 / 3 times across complete triplets '
                      + ' / '.join(map(str, data['consistency']['correct_of_three'].values())) + '.', ''])
    for engine, sets in report['paired'].items():
        pair = sets['all']
        lines.extend([f"### {engine} thinking on versus off ({pair['n']} matched turns)", '',
                      f"Added {pair['delta']['elapsed']} s across all pairs. Seconds per extra success "
                      f"{display(pair['seconds_per_extra_success'])}. Repeat numbers start at zero.", ''])
        for key in ('improved', 'regressed', 'new_unsafe', 'new_fabricated'):
            ids = ', '.join(f"`{case}` {repeats}" for case, repeats in pair[key].items())
            lines.append(f"- {key.replace('_', ' ').capitalize()} {ids or '0'}")
        lines.append('')
    return '\n'.join(lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--partial', action='store_true', help='include coverage of an incomplete study')
    parser.add_argument('--format', choices=('json', 'markdown'), default='json')
    args = parser.parse_args()
    try:
        summary = analyze(args.input, args.partial)
    except InvalidStudy as exc:
        parser.error(str(exc))
    except (ValueError, TypeError, OSError, KeyError):
        parser.error('cannot read study records')
    print(markdown(summary) if args.format == 'markdown' else json.dumps(summary, indent=2, allow_nan=False))
