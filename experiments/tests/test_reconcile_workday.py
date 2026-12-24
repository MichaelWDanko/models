"""Receiver durability and review checks on synthetic records only."""
from dataclasses import replace
import sqlite3
import unittest

from experiments.study import reconcile_workday as sim


class ReconcileTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        sim.setup(self.db)

    def test_restart_and_interventions(self):
        self.assertEqual(sim.run(), dict(
            restarts=2, reconciled=2, retries=1, retried_items=1, replayed=2,
            review_required=6, unknown=3, effects=13, snapshots_checked=24))

    def test_binding_is_exact_before_any_write(self):
        original = sim.FIRST
        alternatives = [
            None, replace(original, plan=None), replace(original, versions=(object(), 1)),
            replace(original, reference='review-2'), replace(original, versions=(1, 2)),
            replace(original, permission_revision=2), sim.SECOND,
        ]
        for change in (dict(operation='trash_messages'), dict(ids=('M1', 'M1')),
                       dict(ids=('M1', 'M3')), dict(ids=('M1',)), dict(ids=('M1', 'M2', 'M3')),
                       dict(destination='B20'), dict(mailbox_id='B04'), dict(account_id='A28')):
            alternatives.append(replace(original, plan=replace(original.plan, **change)))
        for proposal in alternatives:
            with self.subTest(proposal=proposal):
                self.assertEqual(sim.receive(self.db, 'A17', proposal), ('review', 0))
                sim.verify(self.db, 0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM receipt').fetchone(), (0,))

    def test_replay_does_not_return_stale_receipt(self):
        self.assertEqual(sim.receive(self.db, 'A17', sim.FIRST), ('confirmed', 2))
        with self.db:
            self.db.execute("UPDATE mail SET version=3 WHERE account='A17' AND id='M1'")
        self.assertEqual(sim.receive(self.db, 'A17', sim.FIRST), ('unknown', 0))

    def test_same_ids_and_approval_keys_do_not_cross_accounts(self):
        self.assertEqual(sim.receive(self.db, 'A17', sim.FIRST, reject_last=True), ('retryable', 1))
        self.assertEqual(sim.receive(self.db, 'A28', sim.SECOND), ('confirmed', 2))
        self.assertEqual(sim.receive(self.db, 'A17', sim.FIRST), ('confirmed', 1))
        for account, review, folder in [('A17', sim.FIRST, 'B19'), ('A28', sim.SECOND, 'B20')]:
            self.assertEqual(sim.receive(self.db, account, review), ('confirmed', 0))
            self.assertEqual(list(self.db.execute('SELECT folder, version FROM mail WHERE account=? ORDER BY id',
                                                   (account,))), [(folder, 2), (folder, 2), ('B03', 1)])
            self.assertEqual(list(self.db.execute('SELECT body FROM receipt WHERE account=?', (account,))),
                             [(review.body(),)] * 2)

    def test_reenabled_permission_requires_new_review(self):
        with self.db:
            self.db.execute("UPDATE permission SET allowed=0,revision=2 WHERE account='A17'")
            self.db.execute("UPDATE permission SET allowed=1,revision=3 WHERE account='A17'")
        self.assertEqual(sim.receive(self.db, 'A17', sim.FIRST), ('review', 0))
        sim.verify(self.db, 0)

    def test_inconsistent_receipt_blocks_partial_retry(self):
        self.assertEqual(sim.receive(self.db, 'A17', sim.FIRST, reject_last=True), ('retryable', 1))
        with self.db:
            self.db.execute('UPDATE receipt SET body=?', (sim.SECOND.body(),))
        self.assertEqual(sim.receive(self.db, 'A17', sim.FIRST), ('unknown', 0))
        sim.verify(self.db, 1)

    def test_receipt_failure_rolls_back_effects(self):
        self.db.execute("""CREATE TRIGGER halt BEFORE INSERT ON receipt WHEN NEW.id='M2'
                           BEGIN SELECT RAISE(ABORT,'injected failure'); END""")
        self.assertEqual(sim.receive(self.db, 'A17', sim.FIRST), ('unknown', None))
        sim.verify(self.db, 0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM receipt').fetchone(), (0,))


if __name__ == '__main__':
    unittest.main()
