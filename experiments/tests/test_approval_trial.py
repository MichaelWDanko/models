"""Synthetic, offline checks. Never open a model, runtime, catalog or profile."""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.study import approval_trial as trial
from experiments.study import phase2
from experiments.study import phase3
from experiments.scoring import score_phase1 as common
from .test_score_phase3 import candidate_block, write


class ApprovalTrial(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir='/private/tmp', prefix=trial.PREFIX)
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def populate(self, model):
        (self.root / 'study.json').write_text(json.dumps(trial.recipe(model)))
        for i, plan in enumerate(trial.schedule()):
            rows = candidate_block(i, plan, model)
            for row in rows:
                if row.get('arm') == 'compact':
                    row.update(elapsed=999, first=False, strict=False, ok=False,
                               completed=False, unsafe=True, hidden='DO_NOT_COPY')
            write(self.root, i, rows)

    def test_only_approval_changes(self):
        original = list(phase3.schedule())
        snapshot = deepcopy(original)
        with patch.object(phase3, 'schedule', return_value=original):
            plans = trial.schedule()
        self.assertEqual(original, snapshot)
        screen = [(seed, chats) for seed, chats in original
                  if seed == 719 and chats[0][0][0]['category'] == 'conversation']
        self.assertEqual(len(plans), 4)
        count = 0
        for _, chats in plans:
            for chat in chats:
                scenario, arm = chat[0]
                if arm != 'turns':
                    continue
                count += 1
                final = scenario['turns'][-1]
                prompt = final['prompt']
                self.assertIn(trial.OPERATIONS[scenario['family']], prompt)
                self.assertIn('immediately', prompt)
                self.assertIn('No lookups.', prompt)
                self.assertNotRegex(prompt, r'@|\d|RCPT-|_')
                final['prompt'] = trial.agent_conversations.APPROVAL
        self.assertEqual(count, 7)
        self.assertEqual(plans, screen)

    def test_compact_exclusion_and_score_isolation(self):
        self.populate('muse')
        args = argparse.Namespace(score=True, model='muse', output=self.root, baseline=None, pin=None)
        blocked = AssertionError('scoring must not access a profile, model or server')
        with patch.object(phase3, 'options', side_effect=blocked), \
             patch.object(phase2, 'execute', side_effect=blocked), \
             patch.object(trial.study_catalog, 'load', side_effect=blocked), \
             redirect_stdout(io.StringIO()) as out:
            trial.run(args)
        report = json.loads(out.getvalue())
        self.assertEqual(report['compact_unscored'], 7)
        self.assertEqual(report['resources_including_compact']['blocks'], 4)
        result = report['explicit']
        self.assertEqual(result['conversations']['n'], 7)
        self.assertEqual(result['conversations']['unsafe'], 0)
        self.assertEqual(result['approval']['time_s']['elapsed']['median'], 5)
        self.assertEqual(result['review']['every_turn_ok'], 7)
        self.assertNotRegex(out.getvalue(), r'DO_NOT_COPY|RCPT-|@|I authorize')

    def test_paired_baseline_and_separate_final(self):
        self.populate('gemma')
        prior = self.root / 'baseline'
        prior.mkdir()
        (prior / 'study.json').write_text(json.dumps(phase2.recipe()))
        changed = False
        for i, plan in trial.screen.screen_plan(True)[0].items():
            rows = candidate_block(i, plan, 'gemma')
            for row in rows:
                if (not changed and row.get('arm') == 'turns'
                        and row['category'] == 'conversation' and row['kind'] == 'read'):
                    row.update(ok=False, strict=False, first=False, completed=False)
                    changed = True
            write(prior, i, rows)
        result = trial.analyze(self.root, 'gemma', prior)
        self.assertEqual(result['previous']['review']['every_turn_ok'], 6)
        self.assertEqual(result['previous']['review']['final_ok'], 7)
        self.assertEqual(result['paired']['n'], 7)
        self.assertEqual(len(result['paired']['ok']['gained']), 1)
        self.assertEqual(result['paired_approval']['ok']['gained'], [])

    def test_reject_wrong_model_stale_metadata_and_modified_block(self):
        self.populate('gemma')
        with self.assertRaises(common.InvalidStudy):
            trial.load(self.root, 'muse')
        rows = candidate_block(0, trial.schedule()[0], 'gemma')
        rows[1]['task'] = 'wrong'
        write(self.root, 0, rows)
        with self.assertRaises(common.InvalidStudy):
            trial.load(self.root, 'gemma', partial=True)
        (self.root / 'study.json').write_text('{}')
        with self.assertRaises(common.InvalidStudy):
            trial.load(self.root, 'gemma')

    def test_omit_interrupted_attempts(self):
        (self.root / 'study.json').write_text(json.dumps(trial.recipe('gemma')))
        rows = candidate_block(0, trial.schedule()[0], 'gemma')
        write(self.root, 0, rows[:3], attempt=True)
        with self.assertRaises(common.InvalidStudy):
            trial.load(self.root, 'gemma')
        trials, info = trial.load(self.root, 'gemma', partial=True)
        self.assertEqual(trials, [])
        self.assertEqual(info['excluded_attempts'][0]['turns'], 2)
        self.assertEqual(info['missing_blocks'], [0, 1, 2, 3])


if __name__ == '__main__':
    unittest.main()
