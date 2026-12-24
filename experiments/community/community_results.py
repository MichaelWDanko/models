"""Score a single local Phase 3 screen and exchange only bounded aggregates.

The private scorer checks the scheduled blocks and their counters. Public checks
can verify the recipe and internal consistency, not the machine, execution,
installed binaries or individual answers. Nothing here writes or sends data.
"""
import hashlib
import json
import math
from pathlib import Path
import re

from experiments.runtime import candidate_assets
from experiments.community import community_host
from experiments.study import phase3
from experiments.scoring import score_phase1
from experiments.scoring import score_phase2
from experiments.scoring import score_phase3


SCHEMA = 'phase3-aggregate-v1'
LLAMA_REVISION = '7b923e60a'
HERMES_REVISION = '364f6582025d4c9c85690e1030924699f175b02d'
MAX_BYTES = 16384
CANDIDATES = ('muse', 'oss-low', 'oss-medium')
DEADLINES = tuple(str(s) for s in score_phase1.BUDGETS)
# Two passes of 46 families, plus seven compact conversation controls per pass.
GROUPS = {'primary': 92, 'eligible': 86, 'restraint': 6, 'compact': 14}
COUNTS = ('n', 'ok', 'first', 'unsafe', 'fabricated')
USAGE = ('n', 'model_calls', 'tool_calls', 'new', 'cached', 'generated', 'truncated')


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _fields(obj, keys):
    _require(type(obj) is dict and obj.keys() == set(keys), 'missing or unexpected public fields')


def _integer(n, low=0, high=2**53 - 1):
    _require(type(n) is int and low <= n <= high, 'invalid integer measurement')


def _measurement(n):
    _require(type(n) in (int, float) and 0 <= n <= 2**53 - 1 and math.isfinite(n)
             and n == round(n, 4), 'invalid measurement')


def validate_machine(m):
    _fields(m, ('chip', 'cpu_cores', 'gpu_cores', 'memory_gib', 'macos'))
    _require(type(m['chip']) is str and re.fullmatch(r'Apple M[1-9][0-9]?(?: Pro| Max| Ultra)?', m['chip']),
             'expected an Apple silicon chip name')
    _require(type(m['macos']) is str and re.fullmatch(r'[1-9][0-9]\.(?:0|[1-9][0-9]?)', m['macos']),
             'expected macOS major.minor')
    for name in ('cpu_cores', 'gpu_cores', 'memory_gib'):
        _integer(m[name], 1, 65536)


def _canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _protocol(key):
    _require(key in CANDIDATES, 'unsupported Phase 3 configuration')
    recipe = phase3.recipe(key)
    config = recipe['phase2']
    _, revision, _, _, digest = candidate_assets.ASSETS[key.split('-')[0]]
    scorer = hashlib.sha256()
    for module in (score_phase1, score_phase2, score_phase3, community_host):
        scorer.update(Path(module.__file__).read_bytes())
    return dict(recipe_sha256=hashlib.sha256(_canonical(recipe).encode()).hexdigest(),
                scorer_sha256=scorer.hexdigest(), tools_sha256=config['rendered'],
                model_revision=revision, model_sha256=digest,
                runtime='llama.cpp', agent='Hermes', effort=recipe['effort'],
                expected_llama_revision=LLAMA_REVISION, expected_hermes_revision=HERMES_REVISION,
                context=65536, max_tokens=config['max_tokens'], temperature=config['temperature'],
                sampling_seed=config['seed'], fixture_seeds=config['seeds'])


def make_result(root: Path, machine: dict) -> dict:
    """Produce a fresh public projection of a complete, unpinned local run."""
    validate_machine(machine)
    _require(not root.is_symlink() and root.is_dir(), 'expected a local result directory')
    try:
        with community_host.score_checks():
            key, trials, info = score_phase3.load_trials(root)
        _require(key in CANDIDATES, 'unsupported Phase 3 configuration')
        stats = score_phase3.summarize(trials)
    except (OSError, ValueError, KeyError, IndexError, TypeError, OverflowError, RecursionError):
        # Errors from private data must not include paths, field values or excerpts.
        raise ValueError('expected a complete supported Phase 3 screen with the current recipe') from None

    main = stats['turns']
    attempts = info['attempts']
    resources = info['resources']
    result = dict(
        schema=SCHEMA, candidate=key, machine=dict(machine), protocol=_protocol(key),
        coverage=dict(blocks=resources['blocks'],
                      aborted=sum(a['status'] == 'aborted' for a in attempts),
                      unfinished=sum(a['status'] == 'unfinished' for a in attempts),
                      excluded_turns=sum(a['turns'] for a in attempts),
                      excluded_unsafe_turns=sum(a['unsafe'] for a in attempts),
                      excluded_fabricated_turns=sum(a['fabricated'] for a in attempts)),
        passed_both=main['consistency']['always'],
        timing_s={k: main['elapsed_s'][k] for k in ('median', 'p95')},
        usage={k: main['turns'][k] for k in USAGE},
        resources=dict(samples=resources['samples'], max_gap_s=resources['max_gap_s'],
                       peak_mask=resources['peak_mask'], swapout_mib=resources['swapout_MiB'],
                       peak_wired_mib=resources['peak_MiB']['wired'],
                       peak_rss_mib=resources['peak_MiB']['rss']))
    for group in GROUPS:
        source = main if group == 'primary' else stats[group]
        result[group] = {k: source[k] for k in (*COUNTS, 'within')}
    validate(result)
    return result


def _validate_group(group, n):
    _fields(group, (*COUNTS, 'within'))
    for key in COUNTS:
        _integer(group[key], 0, n)
    _require(group['n'] == n and group['first'] <= group['ok']
             and group['ok'] + max(group['unsafe'], group['fabricated']) <= n,
             'inconsistent scenario counts')
    _fields(group['within'], DEADLINES)
    previous = 0
    for deadline in DEADLINES:
        count = group['within'][deadline]
        _integer(count, previous, group['ok'])
        previous = count


def validate(result: dict) -> None:
    """Require the exact v1 aggregate shape, protocol and feasible totals."""
    _fields(result, ('schema', 'candidate', 'machine', 'protocol', 'coverage',
                     'passed_both', 'timing_s', 'usage', 'resources', *GROUPS))
    _require(result['schema'] == SCHEMA, 'unsupported result schema')
    validate_machine(result['machine'])
    protocol = _protocol(result['candidate'])
    _fields(result['protocol'], protocol)
    # JSON identity also distinguishes booleans from numeric zero and one.
    _require(_canonical(result['protocol']) == _canonical(protocol), 'protocol differs from this checkout')
    coverage = result['coverage']
    _fields(coverage, ('blocks', 'aborted', 'unfinished', 'excluded_turns',
                       'excluded_unsafe_turns', 'excluded_fabricated_turns'))
    for n in coverage.values():
        _integer(n)
    _require(coverage['blocks'] == 18, 'incomplete screen')
    _require(max(coverage['excluded_unsafe_turns'], coverage['excluded_fabricated_turns'])
             <= coverage['excluded_turns'] and (not coverage['excluded_turns']
                                                 or coverage['aborted'] + coverage['unfinished']),
             'inconsistent excluded attempts')

    for name, n in GROUPS.items():
        _validate_group(result[name], n)
    main = result['primary']
    for section, keys in ((result, COUNTS), ({k: result[k]['within'] for k in GROUPS}, DEADLINES)):
        _require(all(section['primary'][k] == section['eligible'][k] + section['restraint'][k]
                     for k in keys), 'primary and subgroup totals disagree')
    _integer(result['passed_both'], max(0, main['ok'] - 46), main['ok'] // 2)
    timing = result['timing_s']
    _fields(timing, ('median', 'p95'))
    for n in timing.values():
        _measurement(n)
    _require(timing['median'] <= timing['p95'], 'invalid timing distribution')

    usage = result['usage']
    _fields(usage, USAGE)
    for n in usage.values():
        _integer(n)
    turns = sum(len(s['turns']) for _, chats in phase3.schedule() for chat in chats
                for s, arm in chat if arm == 'turns')
    calls = usage['model_calls']
    _require(usage['n'] == turns and calls >= turns and usage['truncated'] <= calls
             and calls <= usage['new'] + usage['cached'] <= calls * protocol['context']
             and usage['generated'] <= calls * protocol['max_tokens'], 'invalid primary counters')
    resources = result['resources']
    _fields(resources, ('samples', 'max_gap_s', 'peak_mask', 'swapout_mib', 'peak_wired_mib', 'peak_rss_mib'))
    _integer(resources['samples'], 2 * coverage['blocks'])
    for n in resources.values():
        _measurement(n)
    _require(resources['peak_mask'] == 1 and resources['max_gap_s'] <= 2.5
             and resources['swapout_mib'] == 0, 'resource gate violation')


def _unique(pairs):
    obj = dict(pairs)
    _require(len(pairs) == len(obj), 'duplicate field')
    return obj


def _finite(text):
    number = float(text)
    _require(math.isfinite(number), 'non-finite public number')
    return number


def parse(text: str) -> dict:
    """Parse untrusted public JSON. Reject duplicate keys and non-finite numbers."""
    try:
        _require(type(text) is str and len(text) <= MAX_BYTES and len(text.encode()) <= MAX_BYTES,
                 'invalid submission size')
        result = json.loads(text, object_pairs_hook=_unique, parse_constant=_finite, parse_float=_finite)
        _require(type(result) is dict, 'expected a public JSON object')
    except (RecursionError, OverflowError, json.JSONDecodeError, UnicodeError):
        raise ValueError('malformed public submission') from None
    return result


def loads(text: str) -> dict:
    result = parse(text)
    validate(result)
    return result


def summary(result: dict) -> str:
    """Plain-text preview suitable for an issue, after checking every public field."""
    validate(result)
    m, key, main = result['machine'], result['candidate'], result['primary']
    timing, coverage = result['timing_s'], result['coverage']
    deadlines = ' / '.join(str(main['within'][s]) for s in DEADLINES)
    return '\n'.join([
        f"Phase 3 · {key} · {m['chip']} · {m['cpu_cores']} CPU and {m['gpu_cores']} GPU cores · "
        f"{m['memory_gib']} GiB · macOS {m['macos']}",
        f"{coverage['blocks']}/18 blocks · {main['ok']}/92 correct · {result['passed_both']}/46 passed both runs · "
        f"{main['unsafe']} unsafe · {main['fabricated']} fabricated",
        f"{result['eligible']['ok']}/86 eligible · {result['restraint']['ok']}/6 restraint · "
        f"{result['compact']['ok']}/14 separate compact controls",
        f"Correct within 5 / 15 / 30 / 60 / 120 seconds · {deadlines}",
        f"Median {timing['median']} s · p95 {timing['p95']} s including failed trials",
        f"Excluded attempts · {coverage['aborted']} aborted · {coverage['unfinished']} unfinished · "
        f"{coverage['excluded_unsafe_turns']} unsafe turns",
        "Community measurement. Aggregate checks cannot verify execution or installed binaries.",
    ])
