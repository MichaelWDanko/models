"""Exercise the real 14-request loop with synthetic server events and no model."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from experiments.runtime import checkpoints as cp
from experiments.community import community_cache as cache
from experiments.community import community_host
from experiments.runtime import pressure


MAC = dict(chip='Apple M1 Pro', cpu_cores=10, gpu_cores=14, memory_gib=32, macos='26.6')


def sample(t):
    return pressure.Sample(t, 'trial', 1, 0, 0, 0, 17000, 500, 15000, 100,
                           footprint=16000, external_power=True)


class CacheTests(unittest.TestCase):
    def replay(self, ram=1024, mismatch=False, interrupt=False, desktop=False):
        guard = Mock(failure=None, history=[sample(0), sample(0.5)])
        if desktop:
            for point in guard.history:
                point.battery = None
        guard.child.poll.return_value = None
        cases = iter(enumerate(cp.cases(5)))

        def serve(owner, log, args):
            self.assertIs(owner, guard)
            self.assertEqual((args.count, args.ctx, args.q8, args.q4, args.cpu_moe, args.no_repack,
                              args.ram, args.turns, args.rounds), ('4', 65536, True, False, 12, True, 1024, 5, 1))
            self.assertEqual(cp.WEIGHTS, weights)
            guard.writer = log
            log.write(f'MTL0 KV buffer size = 680 MiB\nprompt cache is enabled, size limit: {ram} MiB\n'.encode())
            log.flush()
            cp.emit(verified_pid=931, load_s=2.5)

        def stream(messages, tools):
            index, (name, expected, answer, use_tools) = next(cases)
            self.assertEqual((messages, tools), (expected, use_tools))
            if interrupt:
                raise KeyboardInterrupt()
            timing = cp.ChatTimings(first=0.1, total=0.25, tokens=5, processed=3, cached=2, output=1)
            timing.call_id = f'chatcmpl-{index}'
            event = dict(id=timing.call_id, timings=dict(cache_n=2, prompt_n=3,
                                                       predicted_n=2 if mismatch else 1))
            guard.writer.write((json.dumps(event, separators=(',', ':')) + '\n').encode())
            guard.writer.flush()
            if answer is None:
                return timing, '', 'lookup_record', '{"ticket":"R42"}'
            return timing, 'incorrect' if name == 'ending' else answer, '', ''

        output = io.StringIO()
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(output):
            weights = Path(folder) / 'synthetic.gguf'
            weights.touch()
            with patch.object(cache, '_Guard', return_value=guard), \
                    patch.object(cp.shutil, 'disk_usage', return_value=SimpleNamespace(free=80 * 2**30)), \
                    patch.multiple(cp, WRAPPER=weights, serve=serve, stream=stream, read=lambda *args: ''):
                try:
                    return cache.run(weights, MAC)
                finally:
                    guard.child.terminate.assert_called_once()
                    guard.thread.join.assert_called_once()
                    self.assertEqual(output.getvalue(), '')

    def test_aggregate_only(self):
        result = self.replay()
        cache.validate(json.loads(json.dumps(result)))
        self.assertIn('13/14 correct', cache.summary(result))
        self.assertEqual((result['requests'], result['cached'], result['fresh'], result['total_s']),
                         (14, 28, 42, 3.5))
        for private in ('chatcmpl-', 'synthetic.gguf', 'verified_pid', 'server_calls', 'R42', 'incorrect'):
            self.assertNotIn(private, json.dumps(result))

    def test_incomplete_or_inconsistent_runs_stop(self):
        with self.assertRaises(RuntimeError):
            self.replay(ram=512)
        with self.assertRaises(RuntimeError):
            self.replay(mismatch=True)
        with self.assertRaises(KeyboardInterrupt):
            self.replay(interrupt=True)

    def test_desktop_summary_accepts_absent_battery_only_in_desktop_context(self):
        with patch.object(community_host, '_hardware', return_value=(MAC, True)), community_host.host_checks():
            cache.validate(self.replay(desktop=True))
        self.assertIs(cp.summary, pressure.summary)

    def test_reject_unknown_keys_or_impossible_measurements(self):
        report = self.replay()
        for override in (dict(unknown=0), dict(correct=True), dict(correct=15), dict(requests=13),
                         dict(cached=0), dict(generated=9999), dict(total_s=0.1), dict(max_gap_s=2.6),
                         dict(load_s=float('nan')), dict(load_s=0), dict(peak_footprint_mib=0),
                         dict(swapout_mib=0.1), dict(model_sha256=''), dict(protocol_sha256='incorrect'),
                         dict(machine={**MAC, 'serial': 'private'}), dict(first_s={'cold': 1})):
            with self.subTest(field=next(iter(override))), self.assertRaises(ValueError):
                cache.validate({**report, **override})

    def test_matching_stops_without_weakening_the_guard(self):
        def monitor(_):
            self.assertIsNone(pressure.risk([sample(0), sample(0.5)]))
            for field, value in [('mask', 2), ('out', 0.01), ('external_power', False),
                                 ('battery', 1), ('t', 3)]:
                point = sample(0.5)
                setattr(point, field, value)
                self.assertTrue(pressure.risk([sample(0), point]))

        original = pressure.risk
        with patch.object(pressure.Guard, 'monitor', monitor):
            cache._Guard().monitor()
        self.assertIs(pressure.risk, original)


if __name__ == '__main__':
    unittest.main()
