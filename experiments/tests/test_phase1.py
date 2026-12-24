"""Offline controls for paired order, safe resume and streaming counters."""
import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.study import phase1
from experiments.runtime import study_proxy
from experiments.runtime import study_runtime


class PairedStudy(unittest.TestCase):
    def test_equal_arms_and_reversed_order(self):
        plan = list(phase1.plan([]))
        self.assertEqual(len(plan), 24)
        for repeat in range(3):
            blocks = plan[repeat * 8:(repeat + 1) * 8]
            settings = [('llama', False), ('llama', True), ('omlx', False), ('omlx', True)]
            if repeat == 1:
                settings.reverse()
            for i, (runtime, mode) in enumerate(settings):
                read, decisions = blocks[i * 2:i * 2 + 2]
                self.assertEqual(read[:3], (repeat, runtime, mode))
                self.assertEqual(read[:3], decisions[:3])
                self.assertEqual(list(read[3]), ['reads'])
                self.assertEqual(list(decisions[3]), ['actions1', 'actions2', 'challenge'])
                self.assertEqual(read[3], blocks[0][3])
                self.assertEqual(decisions[3], blocks[1][3])

    def test_request_drops_uncontrolled_sampling_and_transport_options(self):
        body = dict(model='fixture', stream=True, tools=[], messages=[],
                    temperature=1, max_tokens=40, seed=2, arbitrary=123)
        for mode in (True, False):
            request = study_runtime.settings(body, mode, 'fixture')
            self.assertEqual(request['chat_template_kwargs'], dict(enable_thinking=mode))
            self.assertEqual((request['temperature'], request['max_tokens'], request['seed']),
                             (0, 1536, 719))
            self.assertNotIn('arbitrary', request)
        for override in (dict(stream=False), dict(model='other')):
            with self.assertRaises(ValueError):
                study_runtime.settings({**body, **override}, False, 'fixture')

    def test_fragments_and_reasoning(self):
        row = study_proxy.row_start()
        for fragment in [
            {'reasoning_content': 'unrecorded'},
            {'tool_calls': [{'function': {'name': 'mcp__cove_mail__list_accounts', 'arguments': '{'}}]},
            {'tool_calls': [{'function': {'arguments': '}'}}]}
        ]:
            study_proxy.observe(row, dict(id='test', choices=[dict(delta=fragment)]))
        study_proxy.observe(row, dict(id='test', usage=dict(prompt_tokens=20, completion_tokens=8,
                            prompt_tokens_details=dict(cached_tokens=18),
                            completion_tokens_details=dict(reasoning_tokens=3))))
        self.assertNotIn('unrecorded', str(row))
        self.assertEqual(study_proxy.proposals([row]), [dict(name='list_accounts', arguments={})])
        self.assertEqual((row['prompt'], row['generated'], row['thought_tokens']), (20, 8, 3))
        with self.assertRaises(RuntimeError):
            study_proxy.observe(row, dict(id='switched'))
        row['requests'][0][1] = 'invalid'
        self.assertIsNone(study_proxy.proposals([row])[0]['arguments'])

    def test_totals_do_not_double_count_reasoning_or_guess_missing_values(self):
        row = dict(prompt=300, cached=280, new=20, generated=50,
                   thought_tokens=40, reasoning=1., think_marker=True)
        result = phase1.metrics([row, dict(prompt=500, cached=390, new=110, generated=90)])
        self.assertEqual(result['generated'], 140)
        self.assertEqual(result['new'], 130)
        self.assertEqual(result['max_input'], 500)
        self.assertEqual(result['reason_calls'], 1)
        self.assertIsNone(result['thought_tokens'])

    def test_reconcile_requires_counter_and_response_completion(self):
        guard = argparse.Namespace(trace=True)
        row = dict(done=True, call_id='a', cached=5, new=6, generated=7)
        with patch.object(phase1.checkpoints, 'evidence') as evidence:
            evidence.return_value = {'server_calls': [[5, 6, 0, 7]]}
            phase1.verify(guard, [row], {})
            for override in (dict(cached=0), dict(new=7), dict(generated=6), dict(done=False)):
                with self.assertRaises(RuntimeError):
                    phase1.verify(guard, [{**row, **override}], {})

    @patch.object(phase1, "emit")
    def test_only_closed_blocks_skipped_on_resume(self, emit):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch).resolve() / 'gemma-study-test'
            args = argparse.Namespace(output=root, resume=False, through=0)
            # Keep the test inside a fresh temporary directory on any platform.
            with patch.object(phase1, 'Path', side_effect=lambda p: root.parent
                              if p == '/private/tmp' else Path(p)), patch.object(phase1, 'batch') as batch:
                batch.side_effect = RuntimeError('interrupted')
                with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                    phase1.run_study(args, [])
                self.assertEqual(len(list(root.glob('attempt-*.jsonl'))), 1)
                self.assertFalse((root / 'block-00.jsonl').exists())
                args.resume = True
                batch.side_effect = None
                phase1.run_study(args, [])
                phase1.run_study(args, [])
                self.assertEqual(batch.call_count, 2)
                metadata = root / 'study.json'
                metadata.write_text(json.dumps({'fixture': 'changed'}))
                with self.assertRaisesRegex(RuntimeError, 'inputs changed'):
                    phase1.run_study(args, [])
