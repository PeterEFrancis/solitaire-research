"""Checks that a common nine-game presentation preserves distinct evidence."""
import copy
import json
from pathlib import Path
import sys
import unittest
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import update_strategy_guide as g
import nine_game_guide as nine


class NineGameGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory=HERE.parent/'original/brute_force/results'
        def records(prefix):
            return {name:json.loads((directory/f'{prefix}.{name}.json').read_text())
                    for name in ('protocol','training','selected-policies','confirmation')}
        cls.old=records('variant-study'); cls.returns=records('rollback-study')
        cls.old_large=json.loads((directory/'large-sample-study.json').read_text())
        cls.return_large=json.loads((directory/'rollback-large-sample-study.json').read_text())

    def games(self):
        return nine.games_from_records(self.old,self.returns,self.old_large,self.return_large,g)

    def test_every_rule_pair_has_equal_position_in_common_tables(self):
        games=self.games()
        self.assertEqual(tuple(game['profile'] for game in games),nine.ORDER)
        self.assertEqual(sum(game['on'] for game in games),4)
        for content in nine.rules_and_results(games,g):
            for game in games:
                self.assertIn('| '+game['label']+' |',content)
        self.assertTrue(games[-1]['label'].startswith('Vegas'))

    def test_return_permission_and_completed_primary_sample_are_guarded(self):
        for defect in ('permission','sample','omission'):
            with self.subTest(defect=defect):
                report=copy.deepcopy(self.return_large)
                variant=report['primary']['variants']['draw1_limited_rollback']
                if defect=='permission': variant['config']['allow_foundation_to_tableau']=False
                elif defect=='sample': variant['scorecard']['sample_size']-=1
                else: del report['primary']['variants']['draw3_unlimited_rollback']
                with self.assertRaises(ValueError):
                    nine.games_from_records(self.old,self.returns,self.old_large,report,g)

    def test_scorecard_totals_retain_the_distinct_reveal_depth_weight(self):
        content=nine.scorecards_section(self.games(),g)
        self.assertIn('| Draw one / unlimited / returns on | 4 + 1.5h | 0 | −L | 4 + 1.5h |',content)
        self.assertIn('| Draw one / unlimited / returns off | 5 + h | 0 | −L | 5 + h |',content)
        self.assertIn('4 + 1.5 × 4 = 10',content)
        self.assertNotIn('common B=−1, P=1, H=1',content)

    def test_confirmations_and_paired_gains_include_each_game_and_keep_cohorts_explicit(self):
        content=nine.training_section(self.games(),self.old,self.returns,g)
        for game in self.games():
            for family in ('full','visible','simple_eight','portfolio'):
                self.assertIn('| '+game['label']+' | '+family+' |',content)
        self.assertIn('distinct enlarged seeds',content)
        self.assertIn('same indexed deals within one game',content)
        self.assertIn('| Vegas / one pass / returns off | profit |',content)
        self.assertIn('Returns off, including Vegas',content)
        self.assertIn('Returns on',content)


if __name__=='__main__': unittest.main()
