import unittest
from experiments.study.idle_returns import delivered, schedule


class SessionHistory(unittest.TestCase):
    def test_repeated_approval(self):
        history = ['first', 'approve', 'second', 'approve']
        self.assertEqual(delivered('first approve second', history), 3)
        self.assertEqual(delivered('first approve second approve', history), 4)
        self.assertEqual(delivered('approve first second', history), 1)

    def test_boundaries(self):
        self.assertEqual([sum(len(s[arm]) for _, s, arm in group) for group in schedule()], [12, 6])


if __name__ == '__main__':
    unittest.main()
