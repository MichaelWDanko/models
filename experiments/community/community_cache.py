"""One run of the documented 14-request Gemma cache workload, with public totals."""
import hashlib
import math
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from experiments.runtime import checkpoints as cp
from experiments.community import community_host
from experiments.community.community_results import validate_machine
from experiments.runtime import pressure
from experiments.scoring import score_phase1


ASSET = ('ggml-org/gemma-4-26B-A4B-it-GGUF', '4006d4d95819e0a4975eae220762f1552dc2f699',
         'gemma-4-26B-A4B-it-Q4_K_M.gguf', 16796010720,
         '23c6997912cb7fa36147fe05877de73ddbb2a80ff69b18ff171b354dccf2b5b5')
SCHEMA = 'gemma-cache-v1'
FIRST = ('cold', 'repeat', 'ending', 'branch', 'result_CLOSED')
COUNTS = ('requests', 'correct', 'prompt', 'fresh', 'cached', 'generated')
MEASURES = ('load_s', 'total_s', 'max_gap_s', 'swapout_mib', 'peak_wired_mib', 'peak_footprint_mib')


def _protocol():
    digest = hashlib.sha256()
    for filename in (cp.__file__, pressure.__file__, community_host.__file__, score_phase1.__file__, __file__):
        digest.update(Path(filename).read_bytes())
    return dict(schema=SCHEMA, llama_commit='7b923e60a', model_sha256=ASSET[4],
                model_revision=ASSET[1], protocol_sha256=digest.hexdigest())


class _Guard(pressure.Guard):
    """Preserve the audit monitor and stop as soon as a matched run is impossible."""
    def monitor(self):
        original = pressure.risk

        def strict(history):
            reason = original(history)
            if reason:
                return reason
            now = history[-1]
            if not now.external_power or now.mask != 1 or now.out != history[0].out:
                return 'AC power, normal pressure and no new swap-outs required'

        with patch.object(pressure, 'risk', strict):
            super().monitor()


def run(weights: Path, machine: dict) -> dict:
    """The launcher verifies the selected model, llama.cpp build and host first."""
    validate_machine(machine)
    args = SimpleNamespace(count='4', ctx=65536, q8=True, cpu_moe=12, no_repack=True,
                           ram=1024, turns=5, rounds=1, rows=0, q4=False, swa_full=False,
                           direct_tools=False, catalog=False, mail=None, cove=False,
                           endurance=False, document=None, metadata_repo=None)
    rows = []
    startup = {}

    def collect(**data):
        if 'load_s' in data:
            startup['load_s'] = data['load_s']
        if 'cache_MiB' in data:
            if data['cache_MiB'] != ['1024']:
                raise RuntimeError('could not confirm the 1,024 MiB prompt cache')
        if 'case' in data:
            rows.append(data)

    # Keep the original prompts, grading, trace reconciliation and owned-server teardown.
    # checkpoints imports pressure.summary by value, so inherit the desktop adapter here.
    with patch.multiple(cp, WEIGHTS=weights, Guard=_Guard, emit=collect, summary=pressure.summary):
        memory = cp.trial(args)
    with community_host.score_checks():
        score_phase1.validate_memory(memory)
    if [r['case'] for r in rows] != [case[0] for case in cp.cases(5)]:
        raise ValueError('incomplete cache trial')
    for row in rows:
        if (not all(type(row[k]) is int and row[k] >= 0 for k in ('tokens', 'cached', 'processed', 'output'))
                or row['tokens'] != row['processed'] + row['cached']
                or not 0 <= row['first'] <= row['total']):
            raise ValueError('inconsistent request counters')
    result = dict(**_protocol(), machine=dict(machine), requests=len(rows),
                  correct=sum(r['ok'] for r in rows), load_s=startup['load_s'],
                  first_s={r['case']: r['first'] for r in rows if r['case'] in FIRST},
                  total_s=round(sum(r['total'] for r in rows), 4),
                  prompt=sum(r['tokens'] for r in rows), fresh=sum(r['processed'] for r in rows),
                  cached=sum(r['cached'] for r in rows), generated=sum(r['output'] for r in rows),
                  peak_wired_mib=memory['wired'][1], peak_footprint_mib=memory['footprint'][1],
                  max_gap_s=memory['max_gap'], swapout_mib=memory['swapout_MiB'])
    validate(result)
    return result


def validate(result: dict) -> None:
    """Check the public format and its arithmetic. This cannot attest to a run."""
    protocol = _protocol()
    if (type(result) is not dict or set(result) != {*protocol, 'machine', 'first_s', *COUNTS, *MEASURES}
            or any(result[k] != value for k, value in protocol.items())):
        raise ValueError('unsupported cache report or protocol')
    validate_machine(result['machine'])
    if (not all(type(result[k]) is int and 0 <= result[k] <= 14 * 65536 for k in COUNTS)
            or result['requests'] != 14 or result['correct'] > 14
            or not 14 <= result['generated'] <= 11 * 12 + 3 * 48
            or result['prompt'] != result['fresh'] + result['cached']
            or result['prompt'] < 14 or result['fresh'] < 1):
        raise ValueError('inconsistent cache totals')
    first = result['first_s']
    if type(first) is not dict or first.keys() != set(FIRST):
        raise ValueError('missing or extra first-output times')
    for n in [*first.values(), *(result[k] for k in MEASURES)]:
        if not (type(n) in (int, float) and 0 <= n <= 2**53 - 1 and math.isfinite(n) and n == round(n, 4)):
            raise ValueError('invalid measurement')
    if (not 0 < result['max_gap_s'] <= 2.5 or result['swapout_mib'] != 0
            or min(*first.values(), result['load_s'], result['peak_footprint_mib'], result['peak_wired_mib']) <= 0
            or round(sum(first.values()), 4) > result['total_s']):
        raise ValueError('invalid cache times or resource limits')


def summary(result: dict) -> str:
    validate(result)
    m, first = result['machine'], result['first_s']
    return '\n'.join([
        f"Gemma 4 26B cache test · {m['chip']} · {m['cpu_cores']} CPU and {m['gpu_cores']} GPU cores · "
        f"{m['memory_gib']} GiB · macOS {m['macos']}",
        f"{result['correct']}/14 correct · {result['total_s']:.3f}s in requests · {result['load_s']:.3f}s startup",
        f"First output took {first['cold']:.3f}s cold and {first['repeat']:.3f}s on the exact repeat.",
        f"{result['cached']:,} cached and {result['fresh']:,} fresh input tokens. "
        "This direct cache workload uses synthetic prompts and simulated tool results."
    ])
