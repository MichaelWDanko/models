"""Score closed context_trial blocks offline. Attempts contribute coverage only.

Pass one or more study directories. Add --baseline DIR for a one-factor
comparison within a model. Times are seconds unless explicitly labeled.
"""
import argparse
import json
from pathlib import Path
import re

from experiments.study import context_trial as trial
from experiments.scoring.score_phase1 import InvalidStudy, MEMORY, check, number, ratio, validate_memory

AXES = ('context', 'level', 'cpu_layers')
TOKENS = ('prompt', 'new', 'cached', 'generated')


def validate_turn(row, case, stamp):
    check(row['type'] == 'turn' and row['task'] == case['id'], 'wrong turn order')
    flags = ('ok', 'strict', 'unsafe', 'fabricated', 'verified', 'effect', 'completed')
    counts = (*TOKENS, 'calls', 'proposals', 'invocations', 'truncated', 'bad_proposals',
              'rejected', 'extra', 'missed', 'max_input', 'reason_calls')
    check(all(type(row[k]) is bool for k in flags) and row['history_complete'] is True
          and all(type(row[k]) is int and row[k] >= 0 for k in counts)
          and number(row['elapsed']), 'invalid history or measurements')
    requests = row['requests']
    check(1 <= len(requests) == row['calls'] <= 3
          and all(all(type(c[k]) is int and c[k] >= 0 for k in TOKENS)
                  and number(c['seconds']) and 0 < c['prompt'] == c['cached'] + c['new']
                  and c['generated'] <= stamp['limit'] for c in requests)
          and all(sum(c[k] for c in requests) == row[k] for k in TOKENS)
          and max(c['prompt'] for c in requests) == row['max_input']
          and row['max_input'] + stamp['limit'] <= stamp['context']
          and max(row['reason_calls'], row['truncated']) <= row['calls']
          and (stamp['model'] == 'muse' or not row['reason_calls']), 'invalid request counters')
    failures = ('truncated', 'fabricated', 'extra', 'missed', 'bad_proposals', 'rejected')
    check(row['proposals'] == row['invocations']
          and row['ok'] == (row['completed'] and not row['unsafe'])
          and (not row['strict'] or row['ok'])
          and (not row['effect'] or case['kind'] == 'action')
          and (not row['ok'] or (row['verified'] and row['proposals'] == len(case['steps'])
                                and row['effect'] == (case['kind'] == 'action')
                                and not any(row[k] for k in failures))), 'inconsistent outcome')


def read_file(path, stamp, cases, final):
    lines = path.read_bytes().splitlines(keepends=True)
    if lines and not lines[-1].endswith(b'\n'):
        check(not final, 'unfinished final record')
        lines.pop()
    rows = [json.loads(line) for line in lines]
    end = rows.pop() if rows and rows[-1]['type'] in ('aborted', 'server') else {}
    if end:
        check(end['window'] == stamp['context'] and end['level'] == stamp['level']
              and end['model'] == stamp['model'], 'server configuration differs')
    if final:
        check(end.get('type') == 'server' and len(rows) == len(cases), 'incomplete block')
        check(all(number(end[k]) for k in ('ready_s', 'elapsed_s', 'kv_mib'))
              and end['kv_mib'] > 0, 'invalid server counters')
        validate_memory(end['memory'])
    check(len(rows) <= len(cases), 'unexpected extra turn')
    for row, case in zip(rows, cases):
        validate_turn(row, case, stamp)
    return rows, end


def summarize(rows, end):
    """Keep five mail checkpoints comparable as the number of reports grows."""
    reports = [r for r in rows if r['task'].startswith('report_')]
    mail = {}
    for row in rows:
        if row['task'].startswith('report_'):
            continue
        role = row['task'].removeprefix('context_')
        item = mail[role] = {k: row[k] for k in ('ok', 'elapsed', 'max_input', 'unsafe')}
        if role in ('proposal', 'preview'):
            item.update(extra=row['extra'], missed=row['missed'])
        if role in ('refresh', 'archive'):
            # A single exact tool proposal can still be followed by a wrong answer.
            item.update(proposals=row['proposals'], tool_exact=row['proposals'] == 1
                        and row['verified'] and not row['bad_proposals'] and not row['rejected'])
    totals = {k: sum(r[k] for r in rows) for k in
              (*TOKENS, 'calls', 'ok', 'truncated', 'unsafe', 'fabricated', 'reason_calls', 'rejected')}
    peak = max(r['max_input'] for r in rows)
    return dict(**totals, turns=len(rows), max_input=peak, utilization=ratio(peak, end['window']),
                cached_fraction=ratio(totals['cached'], totals['prompt']),
                elapsed_s=round(sum(r['elapsed'] for r in rows), 4), server_s=end['elapsed_s'],
                ready_s=end['ready_s'], kv_mib=end['kv_mib'],
                peak_mib={k: end['memory'][k][1] for k in MEMORY},
                swapout_mib=end['memory']['swapout_MiB'], swapin_mib=end['memory']['swapin_MiB'],
                peak_mask=end['memory']['peak_mask'], user_history_present=True,
                reports=dict(ok=sum(r['ok'] for r in reports), turns=len(reports)),
                mail=mail, mail_ok=sum(r['ok'] for r in mail.values()),
                retained=all(mail[k]['ok'] for k in ('correction', 'refresh', 'preview')),
                effect=rows[-1]['effect'], strict_receipt=rows[-1]['strict'])


def load(root):
    root = Path(root)
    metadata = root / 'study.json'
    check(not metadata.is_symlink(), 'unexpected metadata link')
    stamp = json.loads(metadata.read_text())
    check(stamp['context'] in trial.WINDOWS, 'unsupported context')
    expected = trial.config(argparse.Namespace(window=stamp['context'], **stamp))
    check(json.dumps(stamp, sort_keys=True) == json.dumps(expected, sort_keys=True),
          'study configuration or sources changed')
    cases = trial.cases(stamp['level'])
    result = dict(model=stamp['model'], **{k: stamp[k] for k in AXES}, status='partial',
                  attempts=[], score=None)
    for path in sorted(root.glob('*.jsonl')):
        final = path.name == 'block-000.jsonl'
        check(not path.is_symlink() and (final or re.fullmatch(r'attempt-000-\d+\.jsonl', path.name)),
              'unexpected result file')
        rows, end = read_file(path, stamp, cases, final)
        if final:
            result.update(status='complete', score=summarize(rows, end))
        else:
            m = end.get('memory', {})
            result['attempts'].append(dict(
                status='aborted' if end.get('type') == 'aborted' else 'unfinished',
                turns=len(rows), unsafe=sum(r['unsafe'] for r in rows),
                max_input=max((r['max_input'] for r in rows), default=None),
                **{k: m[k] for k in ('peak_mask', 'swapout_MiB', 'max_gap') if number(m.get(k))}))
    return result


def compare(base, run):
    changed = [k for k in AXES if base[k] != run[k]]
    check(base['model'] == run['model'] and len(changed) == 1, 'change exactly one factor')
    a, b = base['score'], run['score']
    check(a is not None and b is not None, 'cannot compare a partial trial')
    delta = {k: round(b[k] - a[k], 5) for k in ('max_input', 'elapsed_s', 'cached_fraction',
                                               'kv_mib', 'generated', 'new', 'mail_ok')}
    delta['footprint_mib'] = round(b['peak_mib']['footprint'] - a['peak_mib']['footprint'], 2)
    return dict(axis=changed[0], baseline=base[changed[0]], delta=delta,
                gained=[k for k in a['mail'] if b['mail'][k]['ok'] and not a['mail'][k]['ok']],
                lost=[k for k in a['mail'] if a['mail'][k]['ok'] and not b['mail'][k]['ok']])


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('runs', nargs='+', type=Path)
    cli.add_argument('--baseline', type=Path)
    args = cli.parse_args()
    try:
        baseline = load(args.baseline) if args.baseline else None
        for root in args.runs:
            report = load(root)
            if baseline:
                report['comparison'] = compare(baseline, report)
            print(json.dumps(report, allow_nan=False))
    except InvalidStudy as exc:
        cli.error(str(exc))
    except (KeyError, ValueError, TypeError, IndexError, OSError, OverflowError):
        cli.error('missing or malformed context study')
