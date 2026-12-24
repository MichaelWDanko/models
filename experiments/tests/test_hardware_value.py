import unittest
from experiments.study.hardware_value import duration, report


class Times(unittest.TestCase):
    def test_sum_requests_and_keep_overhead(self):
        case = dict(elapsed=13, model_s=10, ok=True,
                    requests=[dict(new=60, cached=50, generated=10), dict(new=40, cached=50, generated=5)])
        self.assertEqual(duration([case, case]), 26)
        self.assertEqual(duration([case, case], (100, 5)), 14)
        self.assertEqual(duration([case, case], (100, 5), 1), 16)
        with self.assertRaises(ValueError):
            duration([case], (0, 20))

    def test_outcomes_cannot_improve(self):
        row = dict(elapsed=20, model_s=19, new=100, cached=200, generated=10, calls=1, ready=True)
        results = list(report('muse', 'shortlist', [[row], [dict(row, ready=False)]], 'ready'))
        self.assertEqual(results[0]['within'], [0, 0, 1, 1, 1])
        self.assertTrue(all(r['correct'] == 1 and max(r['within']) == 1 for r in results))


if __name__ == '__main__':
    unittest.main()
