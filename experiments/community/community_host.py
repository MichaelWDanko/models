"""Host checks for a single contributor GGUF run, isolated from the study drivers."""
from contextlib import contextmanager, ExitStack
import json
import re
import shutil
import subprocess
import sys
from unittest.mock import patch

from experiments.runtime import pressure


def _hardware():
    if sys.platform != 'darwin':
        raise RuntimeError('running the benchmark requires an Apple silicon Mac')
    try:
        # The mini report omits the hardware serial and UUID. Only return the five
        # allowlisted measurements, even if a future macOS adds more fields.
        raw = subprocess.check_output(
            ['/usr/sbin/system_profiler', '-json', '-detailLevel', 'mini',
             'SPHardwareDataType', 'SPDisplaysDataType'],
            stderr=subprocess.DEVNULL, timeout=15)
        profile = json.loads(raw)
        hardware, = profile['SPHardwareDataType']
        chip = hardware['chip_type']
        if not re.fullmatch(r'Apple M[1-9]\d*(?: Pro| Max| Ultra)?', chip):
            raise ValueError
        gpu, = [g for g in profile['SPDisplaysDataType'] if g.get('sppci_model') == chip]
        cpu = re.fullmatch(r'proc ([1-9]\d*)(?::\d+)*', hardware['number_processors'])
        ram = re.fullmatch(r'([1-9]\d*) GB', hardware['physical_memory'])
        cores = str(gpu['sppci_cores'])
        os_version = pressure.read('/usr/bin/sw_vers', '-productVersion')
        if not (cpu and ram and re.fullmatch(r'[1-9]\d*', cores)
                and re.fullmatch(r'\d+\.\d+(?:\.\d+)?', os_version)):
            raise ValueError
        desktop = hardware['machine_name'] in ('Mac mini', 'Mac Studio', 'iMac', 'Mac Pro')
        return dict(chip=chip, cpu_cores=int(cpu[1]), gpu_cores=int(cores),
                    memory_gib=int(ram[1]), macos='.'.join(os_version.split('.')[:2])), desktop
    except (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError, AttributeError):
        raise RuntimeError('could not verify Apple silicon hardware and macOS version') from None


def machine():
    return _hardware()[0]


def _require_ac(desktop):
    lines = pressure.read('/usr/bin/pmset', '-g', 'batt').splitlines()
    if not lines or lines[0].strip() != "Now drawing from 'AC Power'":
        raise RuntimeError('AC power required for matched trials')
    if desktop:
        if len(lines) != 1:
            raise RuntimeError('unexpected desktop power telemetry')
    else:
        levels = re.findall(r'^\s*-InternalBattery[^%\n]*?\b(\d+)%', '\n'.join(lines), re.M)
        if len(levels) != 1 or not 15 <= int(levels[0]) <= 100:
            raise RuntimeError('missing or low internal battery reading')


def _desktop_sample(phase, pid=None):
    """Read the same system counters as pressure.sample on an AC-only desktop."""
    _require_ac(True)
    read = pressure.read
    vm = read('/usr/bin/vm_stat')
    mib = int(re.search(r'page size of (\d+)', vm)[1]) / 2**20

    def pages(key):
        return int(re.search('^' + key + r':\s*(\d+)', vm, re.M)[1]) * mib

    swap = read('/usr/sbin/sysctl', '-n', 'vm.swapusage')
    value, unit = re.search(r'used =\s*([.\d]+)([KMGT])', swap).groups()
    return pressure.Sample(
        pressure.clock(), phase, int(read('/usr/sbin/sysctl', '-n', 'kern.memorystatus_vm_pressure_level')),
        pages('Swapouts'), pages('Swapins'), float(value) * 1024 ** ('KMGT'.index(unit) - 1),
        pages('Pages wired down'), pages('Pages occupied by compressor'),
        int(read('/bin/ps', '-p', str(pid), '-o', 'rss=')) / 1024 if pid else 0,
        battery=None, footprint=pressure.footprint(pid) if pid else 0, external_power=True)


def _desktop_risk(history):
    # A matched block already requires zero warnings and zero new swap-outs.
    # Stop as soon as it could no longer qualify.
    point = history[-1]
    if point.mask != 1 or point.out != history[0].out:
        return 'pressure or paging during active study'
    if not point.external_power or point.battery is not None:
        return 'desktop power source changed'
    if len(history) > 1 and point.t - history[-2].t > 2.5:
        return 'telemetry gap'


def preflight():
    """Caller verifies the requested runtime and model separately, never a second model."""
    _, desktop = _hardware()
    pressure.self_test()
    if min(shutil.disk_usage(path).free for path in (__file__, '/private/tmp')) < 60 * 2**30:
        raise RuntimeError('at least 60 GiB free disk required')
    try:
        listening = pressure.read('/usr/sbin/lsof', '-nP', '-iTCP', '-sTCP:LISTEN', '-Fpcn')
        if re.search(r'^c(llama-server|omlx)|^n.*:(808[0-9]|8090|11434|18473|1984[34]|1985[67]|19866)$',
                     listening, re.M):
            raise RuntimeError('existing listener, leave it alone')
        if desktop:
            point = _desktop_sample('preflight')
        else:
            _require_ac(False)
            point = pressure.sample('preflight')
        if point.mask != 1 or not point.external_power or (not desktop and pressure.risk([point])):
            raise RuntimeError('host not ready for matched trials')
    except (OSError, subprocess.SubprocessError, TypeError, ValueError, AttributeError):
        raise RuntimeError('cannot verify host listeners, power or memory pressure') from None


@contextmanager
def host_checks():
    """Scope the candidate preflight and desktop monitor to one contributor command."""
    from experiments.runtime import study_runtime

    _, desktop = _hardware()
    with ExitStack() as changes:
        changes.enter_context(patch.object(study_runtime, 'preflight', preflight))
        if desktop:
            summary, risk = pressure.summary, pressure.risk
            changes.enter_context(patch.object(pressure, 'sample', _desktop_sample))
            changes.enter_context(patch.object(pressure, 'risk', lambda h:
                _desktop_risk(h) if h[-1].battery is None else risk(h)))
            changes.enter_context(patch.object(pressure, 'summary', lambda h:
                dict(summary(h), ac_only_desktop=True)))
        yield


@contextmanager
def score_checks():
    """Validate desktop records offline without consulting the reviewer's hardware."""
    from experiments.scoring import score_phase1 as score

    original = score.validate_memory

    def validate(m):
        if 'ac_only_desktop' not in m:
            return original(m)
        # Mirror the frozen scorer's resource checks, with explicit absent battery.
        score.check(m['ac_only_desktop'] is True and m['battery'] is None
                    and all(score.number(m[k]) for k in ('seconds', 'max_gap', 'swapout_MiB',
                            'swapin_MiB', 'peak_mask', 'warning_seconds'))
                    and type(m['samples']) is int and m['samples'] >= 2
                    and m['max_gap'] <= 2.5 and m['power'] == ['AC']
                    and not m['warning_phases'] and m['warning_seconds'] == 0
                    and m['peak_mask'] == 1 and m['swapout_MiB'] == 0, 'resource gate violation')
        for key in score.MEMORY:
            values = m[key]
            score.check(len(values) == 3 and all(map(score.number, values))
                        and values[1] == max(values), 'invalid memory record')

    with patch.object(score, 'validate_memory', validate):
        yield
