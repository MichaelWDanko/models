"""Ensure the direct follow-up sets the intended cap on both native paths."""
import unittest
from types import SimpleNamespace

from experiments.study import context_allowance as study
from experiments.study import context_trial as trial


class ControlledAllowance(unittest.TestCase):
    def test_native_cap_and_reserve(self):
        for model, level in study.CASES.items():
            for limit in study.CAPS:
                with study.condition(limit), trial.candidate_server.native(model):
                    args = SimpleNamespace(model=model, level=level, cpu_layers=None, window=262144)
                    stamp = trial.config(args)
                    self.assertEqual(stamp['limit'], limit)
                    body = trial.proxy.settings(dict(model=model, stream=True, messages=[]),
                                                model == 'muse', model)
                    self.assertEqual(body['max_tokens'], limit)
                    with self.assertRaises(ValueError):
                        trial.exchange(dict(body, max_tokens=10), None, '')
                    args.level = 'fixed'
                    with self.assertRaises(ValueError):
                        trial.config(args)
        self.assertEqual(trial.runtime.LIMIT, 1536)


if __name__ == '__main__':
    unittest.main()
