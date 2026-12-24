"""Conservative macOS trial guard. All paging and pressure figures are host-wide."""
import ctypes
import re
import statistics
import subprocess as sp
import threading
import time
from dataclasses import asdict, dataclass

clock = time.monotonic


def read(*command):
    return sp.check_output(command, text=True, timeout=1.5).strip()


@dataclass
class Sample:
    t: float
    phase: str
    mask: int
    out: float
    incoming: float
    swap: float
    wired: float
    compressor: float
    rss: float
    battery: int
    footprint: float = 0.
    external_power: bool = False


def footprint(pid):
    """Darwin rusage_info_v0 (sys/resource.h). Physical memory billed to the server, in MiB."""
    # 16 bytes of UUID followed by ten 64-bit fields. ri_phys_footprint is the eighth.
    values = (ctypes.c_uint64 * 12)()
    if ctypes.CDLL(None, use_errno=True).proc_pid_rusage(pid, 0, ctypes.byref(values)):
        raise OSError(ctypes.get_errno(), 'proc_pid_rusage')
    return values[9] / 2**20


def sample(phase, pid=None):
    vm = read('/usr/bin/vm_stat')
    mib = int(re.search(r'page size of (\d+)', vm)[1]) / 2**20

    def pages(key):
        return int(re.search('^' + key + r':\s*(\d+)', vm, re.M)[1]) * mib

    swap = read('/usr/sbin/sysctl', '-n', 'vm.swapusage')
    value, unit = re.search(r'used =\s*([.\d]+)([KMGT])', swap).groups()
    used = float(value) * (1024 ** ('KMGT'.index(unit) - 1))
    power = read('/usr/bin/pmset', '-g', 'batt')
    battery = int(re.search(r'(\d+)%', power)[1])
    rss = int(read('/bin/ps', '-p', str(pid), '-o', 'rss=')) / 1024 if pid else 0
    mask = int(read('/usr/sbin/sysctl', '-n', 'kern.memorystatus_vm_pressure_level'))
    return Sample(clock(), phase, mask, pages('Swapouts'), pages('Swapins'), used,
                  pages('Pages wired down'), pages('Pages occupied by compressor'), rss, battery,
                  footprint(pid) if pid else 0., 'AC Power' in power)


def risk(history):
    now = history[-1]
    if now.mask not in (1, 2):
        return 'critical or unknown pressure'
    if now.battery < 15:
        return 'low battery'
    if len(history) > 1 and now.t - history[-2].t > 2.5:
        return 'telemetry gap'
    if now.out - history[0].out >= 128:
        return '128 MiB cumulative swap-outs'
    recent = next((s for s in reversed(history) if s.t <= now.t - 10), history[0])
    burst = now.out - recent.out
    if burst >= 64 or (now.mask == 2 and burst >= 8):
        return 'swap-out burst'
    if now.mask == 2:
        start = now.t
        for s in reversed(history):
            if s.mask != 2:
                break
            start = s.t
        if now.t - start >= 5:
            return 'sustained warning'
        duration = sum(b.t - a.t for a, b in zip(history, history[1:])
                       if a.mask == 2 and b.t >= now.t - 60)
        if duration >= 10:
            return 'repeated warnings'


def summary(history):
    """Estimate warning duration from observed intervals. No extrapolation after the last sample."""
    if not history:
        return {}
    first, last = history[0], history[-1]
    gaps = [b.t - a.t for a, b in zip(history, history[1:])]
    return dict(samples=len(history), seconds=round(last.t - first.t, 3),
                max_gap=round(max(gaps, default=0), 3),
                p95_gap=round(statistics.quantiles(gaps,n=20,method='inclusive')[-1],3) if len(gaps)>1 else None,
                power=sorted({'AC' if s.external_power else 'battery' for s in history}),
                warning_seconds=round(sum(g for a, g in zip(history, gaps) if a.mask == 2), 3),
                warning_phases=sorted({s.phase for s in history if s.mask == 2}),
                peak_mask=max(s.mask for s in history), battery=last.battery,
                swapout_MiB=last.out - first.out, swapin_MiB=last.incoming - first.incoming,
                **{key: [round(v, 2) for v in (getattr(first, key),
                   max(getattr(s, key) for s in history), getattr(last, key))]
                   for key in ('rss', 'wired', 'compressor', 'swap', 'footprint')})


class Guard:
    def __init__(self):
        self.phase = 'baseline'
        self.history = []
        self.child = None
        self.stop = threading.Event()
        self.failure = None
        self.thread = threading.Thread(target=self.monitor, daemon=True)

    def monitor(self):
        try:
            while not self.stop.is_set():
                start = clock()
                try:
                    point = sample(self.phase, self.child.pid if self.child else None)
                except Exception as exc:
                    raise RuntimeError('telemetry failed: ' + type(exc).__name__) from exc
                self.history.append(point)
                reason = risk(self.history)
                if reason:
                    raise RuntimeError(reason)
                self.stop.wait(max(0, .5 - (clock() - start)))
        except Exception as exc:
            self.failure = str(exc)
            if self.child and self.child.poll() is None:
                self.child.terminate()
                try:
                    self.child.wait(timeout=3)
                except sp.TimeoutExpired:
                    self.child.kill()

    def check(self):
        if self.failure or not self.thread.is_alive():
            raise RuntimeError(self.failure or 'monitor stopped')
        if self.history and clock() - self.history[-1].t > 2.5:
            raise RuntimeError('stale telemetry')
        if self.child and self.child.poll() is not None:
            raise RuntimeError('trial server exited')

    def quiet(self, seconds=5):
        # Require a continuous window of normal readings without new swap-outs.
        deadline = clock() + 35
        while clock() < deadline:
            self.check()
            if self.history:
                latest = self.history[-1]
                for s in reversed(self.history):
                    if s.mask != 1 or s.out != latest.out:
                        break
                    if latest.t - s.t >= seconds:
                        return
            time.sleep(.1)
        raise RuntimeError('no stable interval')

    def settle(self, phase):
        self.phase = phase
        until = clock() + 5
        while clock() < until:
            self.check()
            time.sleep(.2)
        self.quiet()


def self_test():
    def points(count, mask=2):
        return [Sample(i / 2, 'test', mask, 0, 0, 0, 0, 0, 0, 100) for i in range(count)]
    assert not risk(points(10))
    assert risk(points(11)) == 'sustained warning'
    assert not risk(points(4) + [points(5, 1)[-1]])
    for mask in (0, 3, 4):
        assert risk(points(1, mask))
    for mask, limit in [(1, 64), (2, 8)]:
        samples = points(2, mask)
        samples[-1].out = limit
        assert risk(samples) == 'swap-out burst'
    samples = points(44)
    for s in samples[::2]:
        s.mask = 1
    assert risk(samples) == 'repeated warnings'
    samples = points(2, 1)
    samples[-1].t = 3
    assert risk(samples) == 'telemetry gap'
    samples[-1].t, samples[-1].out = 1, 128
    assert risk(samples) == '128 MiB cumulative swap-outs'


if __name__ == '__main__':
    self_test()
    print(asdict(sample('preflight')))
