from training.runner import freeze
"""Source evidence remains fixed while genuinely uncertain mechanics can change."""
import json
import ast
from pathlib import Path
import shutil
import tempfile
import unittest
from training.constraints import validate_policy
from env.lib.paths import ROOT


class ConstraintTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.candidate=Path(self.tmp.name)/'env'
        freeze(ROOT, self.candidate.parent)

    def mutate_json(self,name,fn):
        p=self.candidate/name;d=json.loads(p.read_text());fn(d);p.write_text(json.dumps(d))

    def replace(self,name,old,new):
        p=self.candidate/name;s=p.read_text();self.assertIn(old,s);p.write_text(s.replace(old,new,1))

    def test_unchanged_and_numeric_format_are_allowed(self):
        self.assertEqual(validate_policy(ROOT,self.candidate),[])
        self.mutate_json('../data/rules/champions.data.json',lambda d:d['DA_Jax19']['base_stats'].update(health=750.0))
        self.assertEqual(validate_policy(ROOT,self.candidate),[])

    def test_known_base_stat_and_disputed_stat_are_not_fitting_knobs(self):
        self.mutate_json('../data/rules/champions.data.json',lambda d:d['DA_Jax19']['base_stats'].update(health=999))
        self.mutate_json('../data/rules/champions.data.json',lambda d:d['DA_LeeSin19']['base_stats'].update(health=1200))
        v=validate_policy(ROOT,self.candidate)
        self.assertTrue(any('DA_Jax19/base_stats/health' in x for x in v))
        self.assertTrue(any('DA_LeeSin19/base_stats/health' in x for x in v))

    def test_overrides_cannot_fudge_known_stats(self):
        self.replace('combat/champions/da_jax19.py','BASE_STATS_OVERRIDES = {}',"BASE_STATS_OVERRIDES = {'health':999}")
        self.assertTrue(any('override of frozen' in x for x in validate_policy(ROOT,self.candidate)))

    def test_reference_resolved_health_is_no_longer_learnable(self):
        self.replace('combat/champions/da_sona19.py', "BASE_STATS_OVERRIDES = {'health': 1000}", "BASE_STATS_OVERRIDES = {'health': 1100}")
        self.assertTrue(any('fixed Set19 reference override' in v for v in validate_policy(ROOT,self.candidate)))

    def test_confirmed_packet_and_timing_locked_but_gate_editable(self):
        path=self.candidate/'combat/champions/da_jax19.py'
        tree=ast.parse(path.read_text())
        plan=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PLAN' for t in n.targets))
        self.replace('combat/champions/da_jax19.py',f"'cast_seconds': {plan['cast_seconds']}","'cast_seconds': 0.4")
        self.replace('combat/champions/da_jax19.py',"'enabled': True","'enabled': False")
        self.assertTrue(any('accepted reference timing' in v for v in validate_policy(ROOT,self.candidate)))
        self.replace('combat/champions/da_jax19.py',"'cast_seconds': 0.4",f"'cast_seconds': {plan['cast_seconds']}")
        self.assertEqual(validate_policy(ROOT,self.candidate),[])
        self.replace('combat/champions/da_jax19.py','[200.0, 300.0, 480.0]','[100.0, 300.0, 480.0]')
        self.assertTrue(any('APDamage.values' in x for x in validate_policy(ROOT,self.candidate)))

    def test_source_variable_constants_cannot_be_fitted(self):
        self.replace('combat/champions/da_sett19.py',
                     "'HealAmount': [200, 200, 210, 220, 220]",
                     "'HealAmount': [200, 999, 210, 220, 220]")
        self.assertTrue(any('source variable constants' in x
                            for x in validate_policy(ROOT,self.candidate)))

    def test_source_formulas_and_policy_are_frozen(self):
        self.mutate_json('../data/rules/champions.data.json',lambda d:d['DA_Sett19']['ability'].update(calculations={}))
        self.assertTrue(any('source ability evidence' in x for x in validate_policy(ROOT,self.candidate)))
        self.mutate_json('../data/rules/parameter_policy.data.json',lambda d:d.update(schema_version=2))
        self.assertTrue(any('policy cannot change' in x for x in validate_policy(ROOT,self.candidate)))

    def test_crit_constant_guard_does_not_freeze_entire_kernel(self):
        p=self.candidate/'combat/engine.py';p.write_text(p.read_text()+'\n# Unrelated source annotation.\n')
        self.assertEqual(validate_policy(ROOT,self.candidate),[])
        self.replace('combat/engine.py',"'crit':.25", "'crit':.3")
        self.assertTrue(any('base critical-strike' in x for x in validate_policy(ROOT,self.candidate)))

if __name__=='__main__':unittest.main()
