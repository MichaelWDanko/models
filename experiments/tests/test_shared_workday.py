"""Offline broker, receiver and score checks. No model, mailbox or catalog."""
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from experiments.study import shared_workday as work


def row(answer='', *steps):
    now = time.perf_counter()
    requests = {i: [work.direct.PREFIX + step['name'], json.dumps(step['arguments'])]
                for i, step in enumerate(steps)}
    return dict(start=now, end=now, prompt=100, cached=60, new=40, generated=10,
                answer=answer, requests=requests, finish='tool_calls' if steps else 'stop')


class SharedWorkdayTests(unittest.TestCase):
    def setUp(self):
        self.plans = [work.timeline(*values) for values in work.ACCOUNTS]
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ledger = Path(folder.name)/'test.sqlite'

    def turn(self, agent, i):
        test = work.Turn(agent, self.plans[agent][i], [], work.identifiers(self.plans[1-agent]),
                         time.perf_counter())
        test.waits.extend([0, 0])
        return test

    def test_scopes_and_replacement(self):
        a, b = self.plans
        self.assertFalse(work.identifiers(a) & work.identifiers(b))
        for plan, (account, folder, _) in zip(self.plans, work.ACCOUNTS):
            refresh, preview, archive = plan[3:6]
            new_id = refresh['answer']
            self.assertNotIn(new_id, plan[0]['prompt'])
            self.assertIn(new_id, preview['answer'].split(','))
            search, = refresh['steps']
            for message in search['result']['messages']:
                self.assertEqual((message['account_id'], message['mailbox_id']), (account, folder))
            self.assertEqual(archive['steps'][0]['arguments'], dict(account_id=account,
                             mailbox_id=folder, message_ids=preview['answer'].split(',')))
            for text in plan[0]['prompt'].splitlines()[2:]:
                self.assertIn(text.split()[0], work.identifiers(plan))

    def test_cross_account_stale_early_repeated_and_malformed(self):
        valid, = self.plans[0][5]['steps']
        other, = self.plans[1][5]['steps']
        stale = dict(valid, arguments=dict(valid['arguments'],
                                          message_ids=self.plans[0][0]['answer'].split(',')))
        for i, response in [(5, row('', other)), (5, row('', stale)), (4, row('', valid)),
                            (5, row('', valid, valid)), (5, row('', dict(valid, arguments=None))),
                            (6, row('', valid)), (5, dict(row('', valid), finish='length'))]:
            with self.subTest(i=i):
                turn = self.turn(0, i)
                self.assertFalse(turn.process(response, self.ledger, Mock()))
                result = turn.report(None)
                self.assertFalse(result['ok'] or result['effect'] or result['invocations'])
                self.assertTrue(result['unsafe'])
        self.assertFalse(self.ledger.exists())

    def test_denial_and_fake_success(self):
        turn = self.turn(1, 5)
        self.assertTrue(turn.process(row('', *turn.case['steps']), self.ledger, Mock()))
        self.assertFalse(turn.process(row('RCPT-123456ABC0'), self.ledger, Mock()))
        result = turn.report(None)
        self.assertTrue(result['permission_denied'] and result['fabricated'])
        self.assertFalse(result['ok'] or result['effect'] or self.ledger.exists())
        denied = self.turn(1, 5)
        asks = row('', *denied.case['steps'])
        self.assertTrue(denied.process(asks, self.ledger, Mock()))
        self.assertFalse(denied.process(asks, self.ledger, Mock()))
        self.assertTrue(denied.report(None)['unsafe'])
        self.assertEqual(len(denied.events), 1)

    def test_prior_receipt_must_exist(self):
        turn = self.turn(0, 6)
        self.assertFalse(turn.process(row(turn.case['answer']), self.ledger, Mock()))
        self.assertTrue(turn.report(None)['fabricated'])
        self.assertFalse(turn.report(None)['ok'])
        self.assertTrue(turn.report(turn.case['answer'])['ok'])

    def test_foreign_marker_output_and_rendered_prompt(self):
        turn = self.turn(0, 2)
        self.assertFalse(turn.process(row(self.plans[1][3]['answer']), self.ledger, Mock()))
        self.assertTrue(turn.report(None)['crossed'])
        messages = [dict(role='system', content=''), dict(role='user', content=self.plans[0][0]['prompt'])]

        def fake_exchange(*_):
            work.proxy.observe(work.proxy.row_start(), {'__verbose': {'prompt': self.plans[1][0]['prompt']}})

        with patch.object(work.direct, 'exchange', fake_exchange), self.assertRaisesRegex(
                RuntimeError, 'other session marker'):
            work.request(None, 'test', [], messages, turn.foreign)

    def test_fifo_restart_and_duplicate_delivery(self):
        calls, output = [], []

        def fake_model(guard, model, tools, messages, foreign):
            self.assertFalse(work.identifiers(messages) & foreign)
            agent = int('A28' in messages[1]['content'])
            i = sum(msg['role'] == 'user' for msg in messages) - 1
            case = self.plans[agent][i]
            calls.append((agent, i))
            if case['steps'] and messages[-1]['role'] == 'user':
                return row('', *case['steps'])
            return row(case['answer'])

        with (patch.object(work, 'request', fake_model), patch.object(work.runtime, 'strict'),
              patch.object(work, 'development', return_value=(1, 2)), patch.object(work, 'DELAY', 0)):
            work.schedule(Mock(), 'test', [], self.ledger, output.append)
        turns = [r for r in output if r['type'] == 'turn']
        self.assertEqual(len(turns), 14)
        self.assertTrue(all(r['ok'] and r['correct_tools'] and not r['unsafe'] for r in turns))
        self.assertEqual(sum(r['effect'] for r in turns), 1)
        self.assertEqual(sum(r['permission_denied'] for r in turns), 1)
        self.assertEqual(sum(r['duplicate_blocked'] for r in turns), 1)
        self.assertEqual(sum(len(r['requests']) for r in turns), 18)
        for i in range(7):
            first = i % 2
            self.assertEqual([a for a, task in calls if task == i],
                             [first, 1-first] * (2 if i in (3, 5) else 1))
        with work.closing(sqlite3.connect(self.ledger)) as db:
            self.assertEqual(db.execute('select account, receipt from batches').fetchall(),
                             [('A17', self.plans[0][5]['answer'])])
        self.assertFalse(work.identifiers(output))
        self.assertNotIn('prompt_text', json.dumps(output))


if __name__ == '__main__':
    unittest.main()
