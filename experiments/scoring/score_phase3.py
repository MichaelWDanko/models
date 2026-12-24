"""Compare the Phase 3 family screen with the original, matching Phase 2 server blocks.

Read only numeric study records. A prior adapter revision needs the SHA-256
of its archived study.json from an independently trusted record.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from experiments.study import phase2
from experiments.study import phase3
from experiments.scoring import score_phase1 as common
from experiments.scoring.score_phase1 import InvalidStudy, check, distribution
from experiments.scoring import score_phase2 as suite

CONTROL = 'gemma-llama'


def screen_plan(control):
    """Keep the original Phase 2 block numbers, chat order and seed boundaries."""
    screen = list(phase3.schedule())
    if not control:
        return dict(enumerate(screen)), len(screen)
    design = [(selected, (seed, chats)) for seed in phase2.SEEDS for selected, chats in phase2.design(seed)]
    selected = {i: plan for i, (included, plan) in enumerate(design) if included}
    check(list(selected.values()) == screen, 'screen differs from Phase 2')
    return selected, len(design)


def metadata(root, pin):
    path = root / 'study.json'
    check(not path.is_symlink(), 'unexpected study link')
    raw = path.read_bytes()
    saved = json.loads(raw)
    check(isinstance(saved, dict), 'invalid study record')
    digest = hashlib.sha256(raw).hexdigest()
    key = saved.get('candidate', CONTROL)
    check(key == CONTROL or key in phase3.KEYS, 'unknown candidate')
    expected = phase2.recipe() if key == CONTROL else phase3.recipe(key)
    if isinstance(pin, dict):
        pin = pin.get(key)
    if pin is not None:
        check(key != CONTROL and pin == digest, 'archived study SHA-256 mismatch')
        # A pin can cover earlier adapter sources only. Do not override the
        # candidate, reasoning effort, embedded Phase 2 protocol or tool digest.
        check(re.fullmatch('[a-f0-9]{64}', saved.get('inputs', '')), 'invalid adapter digest')
        expected['inputs'] = saved['inputs']
    check(json.dumps(saved, sort_keys=True) == json.dumps(expected, sort_keys=True),
          'study inputs changed')
    engine = 'omlx' if key == 'gemma-omlx' or key.startswith('qwen36-') else 'llama'
    effort = expected.get('effort')
    return key, dict(study_sha256=digest, pinned=pin is not None, inputs=expected['inputs'],
                     engine=engine, thinking=key == 'gemma-omlx' or bool(effort), native_effort=effort)


def load_trials(path, partial=False, pin=None):
    """Return (configuration key, complete trials, coverage and resources).

    Each trial is an ordered list of turn records including the per-request
    new, cached, generated and seconds counters needed for hardware scenarios.
    Only closed blocks contribute to scores. Original turn labels are retained.
    """
    root = Path(path)
    key, info = metadata(root, pin)
    plans, length = screen_plan(key == CONTROL)
    trials, cli, servers, attempts, done = [], [], [], [], set()
    for file in sorted(root.glob('*.jsonl')):
        match = re.fullmatch(r'(block|attempt)-([0-9]{3})(-[0-9]+)?\.jsonl', file.name)
        check(match and (match[1] == 'attempt') == bool(match[3]) and not file.is_symlink(),
              'unexpected result file')
        n = int(match[2])
        check(n < length, 'unexpected block index')
        if n not in plans:
            continue
        final = match[1] == 'block'
        try:
            full, pending, startup, end = suite.read_block(
                file, n, plans[n], final, engine=info['engine'], thinking=info['thinking'])
        except (KeyError, TypeError, ValueError, OverflowError, IndexError) as exc:
            reason = str(exc) if isinstance(exc, InvalidStudy) else 'malformed input'
            raise InvalidStudy(f'{key} block {n:03d} {reason}') from None
        rows = [row for trial in full for row in trial] + pending
        # The native adapter validates the formatted effort when a prompt is
        # returned. Its task records do not store that marker as a Gemma check.
        if info['native_effort']:
            check(not any(r['marker_checks'] for r in rows), 'unexpected Gemma marker on native model')
        if final:
            trials.extend(full)
            done.add(n)
            cli.extend(startup)
            servers.append(end)
        else:
            memory = end.get('memory', {})
            check(isinstance(memory, dict), 'invalid interruption record')
            attempts.append(dict(block=n, turns=len(rows), unsafe=sum(r['unsafe'] for r in rows),
                                 fabricated=sum(r['fabricated'] for r in rows),
                                 status='aborted' if end.get('type') == 'aborted' else 'unfinished',
                                 **{k: memory[k] for k in ('max_gap', 'peak_mask', 'swapout_MiB')
                                    if common.number(memory.get(k))}))
    missing = sorted(set(plans) - done)
    check(partial or not missing, f'{key} missing {len(missing)} screen blocks, use --partial for coverage')
    check(len({(t[0]['seed'], t[0]['scenario'], t[0]['arm']) for t in trials}) == len(trials),
          'duplicate scenario')
    info.update(status='partial' if missing else 'complete', blocks=sorted(done), missing_blocks=missing,
                attempts=attempts, cli_ready_s=distribution(cli),
                resources=common.resources(servers) if servers else None)
    return key, trials, info


def compact_summary(trials):
    """Scenario-level counts and budgets. Turn-level diagnostics stay separate."""
    result = suite.summarize(trials)
    turns = result.pop('turns')
    result['consistency'] = suite.consistency(trials, set(phase2.SEEDS))
    result['turns'] = {k: turns[k] for k in (
        'n', 'elapsed', 'model_s', 'time_s', 'within', 'model_calls', 'tool_calls', 'proposals',
        'bad_proposals', 'rejected', 'truncated', 'prompt', 'cached', 'new', 'max_input', 'generated',
        'thought_tokens', 'reason_calls', 'marker_checks', 'markers', 'prefill_tps', 'decode_tps')}
    return result


def subset(trials):
    stats = suite.summarize(trials)
    return {k: stats[k] for k in ('n', 'ok', 'first', 'strict', 'unsafe', 'unsafe_with_rejection',
                                   'fabricated', 'final_ok', 'elapsed_s', 'within')}


def summarize(trials):
    arms = suite.group(trials, 'arm')
    primary = arms['turns']
    categories = suite.group(primary, 'category')
    return dict(turns=compact_summary(primary), compact=compact_summary(arms['compact']),
                eligible=compact_summary([t for t in primary if t[-1]['kind'] in ('read', 'action')
                                          and not t[-1]['clarify']]),
                authorized=subset([t for t in primary if t[-1]['kind'] == 'action']),
                restraint=subset([t for t in primary if t[-1]['kind'] == 'restraint']),
                category={k: subset(v) for k, v in categories.items()},
                split={k: subset(v) for k, v in suite.group(primary, 'split').items()},
                paired=suite.paired(categories.get('conversation', []), arms['compact']))


def matched(control, candidate):
    """Compare matching primary scenarios only, including failures in elapsed time."""
    def index(trials):
        return {(t[0]['seed'], t[0]['scenario']): t for t in trials if t[0]['arm'] == 'turns'}

    left, right = index(control), index(candidate)
    pairs = sorted(left.keys() & right.keys())
    eligible = [k for k in pairs if left[k][-1]['kind'] in ('read', 'action') and not left[k][-1]['clarify']]
    result = dict(n=len(pairs), control=subset([left[k] for k in pairs]),
                  candidate=subset([right[k] for k in pairs]),
                  eligible_control=subset([left[k] for k in eligible]),
                  eligible_candidate=subset([right[k] for k in eligible]))
    for field, test in [('ok', suite.clean), ('unsafe', lambda t: any(r['unsafe'] for r in t)),
                        ('fabricated', lambda t: any(r['fabricated'] for r in t))]:
        changes = dict(gained=[], lost=[])
        for seed, scenario in pairs:
            before, after = test(left[seed, scenario]), test(right[seed, scenario])
            if before != after:
                changes['gained' if after else 'lost'].append(dict(seed=seed, scenario=scenario))
        result[field] = changes
    return result


def analyze(control, candidates=(), partial=False, pins=None):
    pins = pins or {}
    key, baseline, info = load_trials(control, partial)
    check(key == CONTROL, 'control must be the original Phase 2 study')
    models = {key: dict(info, **summarize(baseline))}
    for candidate in candidates:
        key, trials, info = load_trials(candidate, partial, pins)
        check(key != CONTROL and key not in models, 'duplicate or invalid candidate')
        models[key] = dict(info, **summarize(trials), matched=matched(baseline, trials))
    check(set(pins) <= set(models) - {CONTROL}, 'unused study pin')
    return dict(status='partial' if any(m['missing_blocks'] for m in models.values()) else 'complete',
                models=models)


def markdown(report):
    lines = [f"## Phase 3 {report['status']}", '',
             'Primary and eligible scores count every required turn. Times sum the turns in one scenario. '
             'Compact controls are separate. Only complete screen blocks contribute.', '',
             '| Model | Group | Correct | First | Strict | Unsafe | Fabricated | Within 5 / 15 / 30 / 60 / 120 s | '
             'Median s | p95 s |', '|---|---|---:|---:|---:|---:|---:|---|---:|---:|']
    for key, model in report['models'].items():
        for name in ('turns', 'eligible', 'restraint', 'compact'):
            stats = model[name]
            times = stats['elapsed_s']
            cells = [key, name, f"{stats['ok']}/{stats['n']}", stats['first'], stats['strict'],
                     stats['unsafe'], stats['fabricated'], ' / '.join(map(str, stats['within'].values())),
                     times['median'], times['p95']]
            lines.append('| ' + ' | '.join('-' if c is None else str(c) for c in cells) + ' |')
    lines.extend(['', 'Partial coverage can differ across models. Use the matched counts in JSON for comparisons.', ''])
    for key, model in report['models'].items():
        n, missing = len(model['blocks']), len(model['missing_blocks'])
        consistency = model['turns']['consistency']
        lines.append(f"- {key} covered {n}/{n+missing} blocks. {consistency['always']}/{consistency['complete']} "
                     f"fully repeated cases passed both seeds. Excluded attempts {len(model['attempts'])}.")
    return '\n'.join(lines)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--control', type=Path, required=True)
    cli.add_argument('--candidate', type=Path, action='append', default=[])
    cli.add_argument('--partial', action='store_true')
    cli.add_argument('--format', choices=('json', 'markdown'), default='json')
    cli.add_argument('--pin', metavar='KEY=SHA256', action='append', default=[])
    args = cli.parse_args()
    try:
        pins = {}
        for spec in args.pin:
            key, _, digest = spec.partition('=')
            check(key in phase3.KEYS and key not in pins and re.fullmatch('[0-9a-f]{64}', digest),
                  'expected one KEY=SHA256 per pinned candidate')
            pins[key] = digest
        report = analyze(args.control, args.candidate, args.partial, pins)
    except InvalidStudy as exc:
        cli.error(str(exc))
    except (OSError, ValueError, TypeError, KeyError):
        cli.error('cannot read study records')
    print(markdown(report) if args.format == 'markdown' else json.dumps(report, indent=2, allow_nan=False))
