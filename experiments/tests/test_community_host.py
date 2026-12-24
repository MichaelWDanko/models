"""Offline host fixtures. No model, user profile or real hardware queries."""
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from experiments.community import community_host as host
from experiments.runtime import pressure
from experiments.scoring import score_phase1 as score
from experiments.runtime import study_runtime


AC = "Now drawing from 'AC Power'"
LAPTOP = AC + '\n -InternalBattery-0 (id=1234)\t68%; charging; present: true'


class HostTests(unittest.TestCase):
    def setUp(self):
        self.hardware = dict(machine_name='MacBook Pro', chip_type='Apple M1 Pro',
                             number_processors='proc 10:8:2:0', physical_memory='32 GB',
                             serial_number='MUST_NOT_LEAK')
        self.graphics = dict(sppci_model='Apple M1 Pro', sppci_cores='14')
        self.output = {'sw_vers': '26.6.1', 'pmset': LAPTOP, 'lsof': 'p1\ncother\nn*:22',
                       'vm_stat': 'page size of 16384 bytes\nSwapouts: 1.\nSwapins: 2.\n'
                                  'Pages wired down: 128.\nPages occupied by compressor: 64.',
                       'vm.swapusage': 'used = 12.5M', 'kern.memorystatus_vm_pressure_level': '1'}
        for replacement in (
            patch.object(host.sys, 'platform', 'darwin'),
            patch.object(host.subprocess, 'check_output', self.profile),
            patch.object(pressure, 'read', self.read),
            patch.object(host.shutil, 'disk_usage', return_value=SimpleNamespace(free=60 * 2**30)),
        ):
            replacement.start()
            self.addCleanup(replacement.stop)

    def profile(self, command, **kwargs):
        self.assertEqual(command[:4], ['/usr/sbin/system_profiler', '-json', '-detailLevel', 'mini'])
        return json.dumps(dict(SPHardwareDataType=[self.hardware], SPDisplaysDataType=[self.graphics]))

    def read(self, command, *args):
        return self.output[args[-1] if command.endswith('/sysctl') else command.split('/')[-1]]

    def test_public_fields_only(self):
        self.assertEqual(host.machine(), dict(chip='Apple M1 Pro', cpu_cores=10, gpu_cores=14,
                                              memory_gib=32, macos='26.6'))
        for key in ('chip_type', 'physical_memory', 'number_processors'):
            with self.subTest(key=key), patch.dict(self.hardware, {key: 'MUST_NOT_LEAK'}):
                with self.assertRaises(RuntimeError) as fail:
                    host.machine()
                self.assertNotIn('MUST_NOT_LEAK', str(fail.exception))
        self.graphics.clear()
        with self.assertRaises(RuntimeError):
            host.machine()
        with patch.object(host.sys, 'platform', 'linux'):
            with self.assertRaisesRegex(RuntimeError, 'Apple silicon Mac'):
                host.preflight()

    def test_no_gemma_or_model_checks_and_scoped_restoration(self):
        before = study_runtime.preflight, pressure.sample, pressure.risk, pressure.summary
        with host.host_checks():
            study_runtime.preflight()
            self.assertIs(pressure.sample, before[1])
        self.assertEqual(before, (study_runtime.preflight, pressure.sample, pressure.risk, pressure.summary))

    def test_host_gates(self):
        for command, value in [('lsof', 'n*:19856'), ('lsof', 'comlx'), ('lsof', 'cllama-server'),
                               ('pmset', AC), ('pmset', LAPTOP.replace('68%', '14%')),
                               ('pmset', LAPTOP.replace('AC Power', 'Battery Power')),
                               ('vm.swapusage', ''), ('kern.memorystatus_vm_pressure_level', '2')]:
            with self.subTest(command=command, value=value), patch.dict(self.output, {command: value}):
                with self.assertRaises(RuntimeError):
                    host.preflight()
        with patch.object(host.shutil, 'disk_usage', return_value=SimpleNamespace(free=60 * 2**30 - 1)):
            with self.assertRaisesRegex(RuntimeError, 'disk'):
                host.preflight()

    def test_desktop_monitor_and_offline_scoring(self):
        self.output['pmset'] = AC
        before = study_runtime.preflight, pressure.sample, pressure.risk, pressure.summary
        for name in ('Mac mini', 'Mac Studio', 'iMac', 'Mac Pro'):
            self.hardware['machine_name'] = name
            with self.subTest(name=name):
                host.preflight()
                with host.host_checks():
                    study_runtime.preflight()
                    sample = pressure.sample('start')
                    self.assertIsNone(sample.battery)
                    self.assertEqual((sample.wired, sample.compressor, sample.swap), (2, 1, 12.5))
                    second = pressure.sample('end')
                    self.assertIsNone(pressure.risk([sample, second]))
                    record = pressure.summary([sample, second])
                    self.assertIsNone(record['battery'])
                    self.assertTrue(record['ac_only_desktop'])
                    for change in [dict(mask=2), dict(out=1), dict(t=sample.t + 2.51),
                                   dict(external_power=False)]:
                        with patch.dict(vars(second), change):
                            self.assertTrue(pressure.risk([sample, second]))
                self.assertEqual(before, (study_runtime.preflight, pressure.sample, pressure.risk, pressure.summary))
        original = score.validate_memory
        with patch.object(host.sys, 'platform', 'linux'), host.score_checks():
            score.validate_memory(record)
            for bad in (dict(battery=99), dict(ac_only_desktop=False), dict(max_gap=2.51),
                        dict(power=['battery']), dict(peak_mask=2), dict(swapout_MiB=1),
                        dict(warning_seconds=.5), dict(samples=1), dict(rss=[10, 1, 10])):
                with self.subTest(bad=bad), self.assertRaises(score.InvalidStudy):
                    score.validate_memory(dict(record, **bad))
            del record['ac_only_desktop']
            with self.assertRaises(score.InvalidStudy):
                score.validate_memory(record)
            score.validate_memory(dict(record, battery=45))
        self.assertIs(score.validate_memory, original)

    def test_missing_telemetry_is_not_a_desktop(self):
        self.output['pmset'] = AC
        self.hardware['machine_name'] = 'unknown'
        with self.assertRaisesRegex(RuntimeError, 'battery'):
            host.preflight()
        self.hardware['machine_name'] = 'Mac Studio'
        for power in (LAPTOP, '', "Now drawing from 'UPS Power'"):
            with self.subTest(power=power), host.host_checks():
                self.output['pmset'] = power
                with self.assertRaises(RuntimeError):
                    pressure.sample('tasks')


if __name__ == '__main__':
    unittest.main()
