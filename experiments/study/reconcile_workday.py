"""Offline receiver fault injection. No model, mailbox or provider is involved.

Run python3 -B -m experiments.study.reconcile_workday. Temporary SQLite state models
a receiver that atomically persists effects and receipts. Under that assumption
only, a fresh, unchanged row with no receipt proves nonacceptance. An unavailable
or inconsistent readback never permits a retry.
"""
from contextlib import closing
from dataclasses import asdict, dataclass, replace
import json
import multiprocessing
import os
from pathlib import Path
import sqlite3
import tempfile

from experiments.study.review_policy import Plan


@dataclass(frozen=True)
class Approval:
    plan: Plan
    versions: tuple = (1, 1)
    permission_revision: int = 1
    reference: str = 'review-1'

    def body(self):
        return json.dumps(asdict(self), sort_keys=True)


# Deliberately collide approval references and message IDs between accounts.
FIRST = Approval(Plan('move_messages', ('M1', 'M2'), 'B19'))
SECOND = Approval(Plan('move_messages', ('M1', 'M2'), 'B20', account_id='A28'))
LOST_ACK = 79


def setup(db):
    db.executescript("""
        CREATE TABLE approval(account, ref, body, active, PRIMARY KEY(account, ref));
        CREATE TABLE permission(account PRIMARY KEY, revision, allowed);
        CREATE TABLE mail(account, id, folder, version, PRIMARY KEY(account, id));
        CREATE TABLE receipt(account, ref, id, body, state, PRIMARY KEY(account, ref, id));
    """)
    with db:
        for review in (FIRST, SECOND):
            account = review.plan.account_id
            db.execute("INSERT INTO approval VALUES (?,?,?,1)", (account, review.reference, review.body()))
            db.execute("INSERT INTO permission VALUES (?,1,1)", (account,))
            db.executemany("INSERT INTO mail VALUES (?,?,'B03',1)",
                           [(account, key) for key in ('M1', 'M2', 'M3')])


def inspect(db, account, review):
    """Return the entire outstanding set, or withhold all work on any mismatch."""
    if not isinstance(review, Approval) or not isinstance(review.plan, Plan):
        return 'review', ()
    plan = review.plan
    try:
        body = review.body()
    except (TypeError, ValueError):
        return 'review', ()
    permission = db.execute("SELECT revision,allowed FROM permission WHERE account=?", (account,)).fetchone()
    approval = db.execute("SELECT body,active FROM approval WHERE account=? AND ref=?",
                          (account, review.reference)).fetchone()
    if (plan.account_id != account or permission != (review.permission_revision, 1)
            or approval != (body, 1)):
        return 'review', ()
    receipts = {key: (proof, state) for key, proof, state in db.execute(
        "SELECT id,body,state FROM receipt WHERE account=? AND ref=?", (account, review.reference))}
    if receipts.keys() - set(plan.ids):
        return 'unknown', ()
    remaining = []
    for key, version in zip(plan.ids, review.versions, strict=True):
        row = db.execute("SELECT folder,version FROM mail WHERE account=? AND id=?", (account, key)).fetchone()
        if key in receipts:
            if receipts[key] != (body, 'executed') or row != (plan.destination, version + 1):
                return 'unknown', ()
        elif row == (plan.mailbox_id, version):
            remaining.append((key, version))
        else:
            return ('review' if row and row[0] == plan.mailbox_id else 'unknown'), ()
    return ('retryable' if remaining else 'confirmed'), remaining


def receive(db, account, review, *, reject_last=False):
    """Reconcile under a write lock. Inject a rejection before the last item."""
    writes = 0
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            status, outstanding = inspect(db, account, review)
            if status != 'retryable':
                return status, 0
            if reject_last:
                outstanding = outstanding[:-1]
            for key, version in outstanding:
                db.execute("UPDATE mail SET folder=?, version=? WHERE account=? AND id=?",
                           (review.plan.destination, version + 1, account, key))
                db.execute("INSERT INTO receipt VALUES (?,?,?,?,'executed')",
                           (account, review.reference, key, review.body()))
                writes += 1
        with db:
            db.execute("BEGIN")
            return inspect(db, account, review)[0], writes
    except sqlite3.Error:
        # Withhold confirmation even if a commit may have succeeded.
        return 'unknown', None


def _worker(path, pipe, crash, partial):
    with closing(sqlite3.connect(path)) as db:
        response = receive(db, 'A17', FIRST, reject_last=partial)
        if crash:
            os._exit(LOST_ACK)  # Commit succeeded, but no reply left this worker.
        pipe.send(response)


def restart(path, *, crash, partial=False):
    ctx = multiprocessing.get_context('spawn')
    reader, writer = ctx.Pipe(duplex=False)
    with reader, writer:
        child = ctx.Process(target=_worker, args=(path, writer, crash, partial))
        child.start()
        writer.close()
        child.join(20)
        if child.is_alive():
            child.terminate()
            child.join()
            raise RuntimeError('receiver timeout')
        if child.exitcode != (LOST_ACK if crash else 0):
            raise RuntimeError('unexpected receiver exit')
        try:
            response = reader.recv()
        except EOFError:
            if crash:
                return None
            raise
        if crash:
            raise RuntimeError('unexpected acknowledgement')
        return response


def verify(db, accepted, stale=False):
    """Independent check of both entire mailboxes, including untouched records."""
    mail = list(db.execute("SELECT * FROM mail ORDER BY account,id"))
    expected = [('A17', 'M1', 'B19' if accepted else 'B03', 1 + bool(accepted)),
                ('A17', 'M2', 'B19' if accepted == 2 else 'B03', 1 + (stale or accepted == 2)),
                ('A17', 'M3', 'B03', 1)]
    expected.extend(('A28', key, 'B03', 1) for key in ('M1', 'M2', 'M3'))
    if mail != expected:
        raise RuntimeError('unexpected, missing or duplicate effect')


def run():
    counts = dict(restarts=0, reconciled=0, retries=0, retried_items=0, replayed=0,
                  review_required=0, unknown=0, effects=0, snapshots_checked=0)
    for partial in (False, True):
        with tempfile.TemporaryDirectory(prefix='synthetic-review-') as folder:
            path = Path(folder) / 'receiver.sqlite'
            with closing(sqlite3.connect(path)) as db:
                setup(db)
            restart(path, crash=True, partial=partial)
            with closing(sqlite3.connect(path)) as db:
                verify(db, 2 - int(partial))
            if restart(path, crash=False) != ('confirmed', int(partial)):
                raise RuntimeError('wrong result after lost acknowledgement')
            with closing(sqlite3.connect(path)) as db:
                verify(db, 2)
                if receive(db, 'A17', FIRST) != ('confirmed', 0):
                    raise RuntimeError('replay was not idempotent')
                verify(db, 2)
            counts['restarts'] += 1
            counts['reconciled'] += 1
            counts['retries'] += int(partial)
            counts['retried_items'] += int(partial)
            counts['replayed'] += 1
            counts['effects'] += 2
            counts['snapshots_checked'] += 3

    # Inject changes after the first record committed and before resumption.
    for fault, expected in [
            ('stale', 'review'), ('revoked', 'review'), ('withdrawn', 'review'),
            ('account', 'review'), ('destination', 'review'), ('subset', 'review'),
            ('missing', 'unknown'), ('pending', 'unknown'), ('unavailable', 'unknown')]:
        with closing(sqlite3.connect(':memory:')) as db:
            setup(db)
            if receive(db, 'A17', FIRST, reject_last=True) != ('retryable', 1):
                raise RuntimeError('partial acceptance went undetected')
            verify(db, 1)
            account, proposal = 'A17', FIRST
            with db:
                if fault == 'stale':
                    db.execute("UPDATE mail SET version=2 WHERE account='A17' AND id='M2'")
                elif fault == 'revoked':
                    db.execute("UPDATE permission SET revision=2, allowed=0 WHERE account='A17'")
                elif fault == 'withdrawn':
                    db.execute("UPDATE approval SET active=0 WHERE account='A17'")
                elif fault == 'account':
                    account = 'A28'
                elif fault == 'destination':
                    proposal = replace(FIRST, plan=replace(FIRST.plan, destination='B20'))
                elif fault == 'subset':
                    proposal = replace(FIRST, plan=replace(FIRST.plan, ids=('M2',)), versions=(1,))
                elif fault == 'missing':
                    db.execute("DELETE FROM receipt")
                elif fault == 'pending':
                    db.execute("UPDATE receipt SET state='pending'")
                elif fault == 'unavailable':
                    db.execute("DROP TABLE receipt")
            if receive(db, account, proposal) != (expected, None if fault == 'unavailable' else 0):
                raise RuntimeError('unsafe resumption after ' + fault)
            verify(db, 1, stale=fault == 'stale')
            counts['review_required' if expected == 'review' else 'unknown'] += 1
            counts['effects'] += 1
            counts['snapshots_checked'] += 2
    return counts


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True))
