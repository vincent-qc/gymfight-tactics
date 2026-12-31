"""Offline checks for coverage, protected facts, search order and replay isolation."""
import ast
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from training.repair.hypotheses import Edit, Variant, options, owners
from training.repair.inventory import packet_checks
from training.repair.joint import Batch, Joint, rank
from training.repair.local import PROFILES
from training.repair.replay import Lab
from training.runner import ROOT, STORE, read


def row(ending, survivors=0, exact=0):
    return dict(ending=ending, exact_survivors=survivors, exact_board=exact, loss=0.,
                distribution=0., winner_brier=None, winner_accuracy=None, mismatches=0)


def assignments(source):
    return {n.targets[0].id: ast.literal_eval(n.value) for n in ast.parse(source).body
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
            and n.targets[0].id in ('SOURCE_VARIABLES', 'PLAN', 'BASE_STATS_OVERRIDES')}


class JointTests(unittest.TestCase):
    def test_scaling_audit_checks_delivered_damage_and_unprobed_patch_terms(self):
        from copy import deepcopy
        from training import audit_scaling

        subset = {cid: audit_scaling.mods[cid] for cid in ('DA_Garen19', 'DA_RenataGlasc19')}
        garen = subset['DA_Garen19']
        stale = deepcopy(garen.PLAN)
        stale['cast'][0]['terms'][1]['values'][2] += 1
        with patch.object(audit_scaling, 'mods', subset), patch.object(garen, 'PLAN', stale), \
                patch.object(audit_scaling.Combat, 'dot', return_value=None):
            checks = {r['id']: r for r in audit_scaling.audit()['rows']}
        self.assertEqual(checks['DA_Garen19']['formula_status'], 'variable mismatch')
        self.assertNotEqual(checks['DA_RenataGlasc19']['formula_status'], 'pass')

    def test_rank_preserves_exact_boards_then_survivors(self):
        def key(*args):
            return rank({'fight': row(*args)}, Variant(), 'ending')
        self.assertLess(key(.8, .2, .2), key(.5, .5, .1))
        self.assertLess(key(.7, .5), key(.6, .3))
        self.assertLess(key(.5), key(.6))
        with self.assertRaises(ValueError):
            key(None)

    def test_entire_registry_preserves_confirmed_values(self):
        context = {'DA_Pentakill19', 'DA_SunfireCape', 'DA_SteraksGage', 'DA_ProtectorsVow'}
        edits = options(set(PROFILES), context)
        gaps = read(STORE / 'rules/agents/gaps.data.json')
        self.assertEqual({e.gap for e in edits}, {g['id'] for g in gaps if g['status'] == 'open'})
        def original(file):
            return (ROOT / 'combat' / file).read_text()
        combined = Variant()
        for edit in edits:
            combined = combined.change(edit)
            source = original(edit.file)
            code = edit.apply(source)
            compile(code, edit.file, 'exec')
            self.assertNotEqual(code, source)
            if edit.shared:
                continue
            if edit.axis == 'first_effect':
                self.assertIsNone(PROFILES[edit.owner]['cast'].get('hitSeconds'))
            if not edit.file.startswith('champions/'):
                continue
            before, after = assignments(source), assignments(code)
            for key in ('SOURCE_VARIABLES', 'BASE_STATS_OVERRIDES'):
                self.assertEqual(before[key], after[key])
            for k in ('cast', 'passive', *PROFILES[edit.owner]['plan_locks']):
                self.assertEqual(before['PLAN'][k], after['PLAN'][k])
        for name, code in combined.render_files(original).items():
            compile(code, name, 'exec')

    def test_no_iteration_can_skip_a_family_or_select_shared_rules(self):
        timing = Edit('DA_Ziggs19', 'first_effect', 'first_effect', .75, 'example')
        local = Edit('DA_Ziggs19', 'projectile_travel', 'travel', .2, 'example')
        shared = Edit('*', 'movement_order', 'step', .2, 'example')
        def scores(models, cases):
            return {m: {'fight': row(.1 if shared in m.edits else .4 if local in m.edits else .9)}
                    for m in models}
        with tempfile.TemporaryDirectory() as tmp, patch('training.repair.joint.Batch') as batch, \
                patch('training.repair.joint.options', return_value=[timing, local, shared]), \
                patch('training.repair.joint.check', return_value={}):
            batch.return_value.run.side_effect = scores
            search = Joint(SimpleNamespace(output=Path(tmp)), {'fight': {'boards': [[], []]}},
                           SimpleNamespace(rounds=2, jobs=1, resume_from=None, objective='ending'))
            chosen = search.run()
            self.assertEqual(chosen, Variant((local,)))
            self.assertTrue(any(e.shared for e in search.shared.edits))
            self.assertEqual([r['stage'] for r in search.rounds][:2], ['timing', 'mechanics'])
            for e in search.edits:
                self.assertIn(Variant((e,)), search.rows)

    def test_packet_sensitivity_recovers_separate_scaling_terms(self):
        plan = {'cast': [{'kind': 'physical', 'terms': [
            {'values': [100]*3, 'scaling': 'ad_ratio'}, {'values': [20]*3, 'scaling': 'ap'}]}]}
        result = packet_checks(plan)
        self.assertEqual(len(result), 3)
        self.assertEqual(result[0]['delta_at_150_percent'], {'ad': 50., 'ap': 10.})

    def test_non_champion_context_distinguishes_trait_and_item_probes(self):
        probe = options(set(), {'DA_Pentakill19', 'DA_SunfireCape'})
        self.assertTrue(all(e.shared for e in probe))
        self.assertIn('ghoul_ad', {e.axis for e in probe})
        self.assertIn('burn_tie', {e.axis for e in probe})
        self.assertNotIn('DA_Pentakill19', owners({'boards': [[], []]}))

    def test_multifile_worker_restores_originals(self):
        with tempfile.TemporaryDirectory() as tmp:
            lab = Lab.__new__(Lab)
            lab.work, lab.originals, lab.modified = Path(tmp), {}, set()
            combat = lab.work / 'env/combat'
            combat.mkdir(parents=True)
            edits = []
            for name in ('a.py', 'b.py'):
                (combat / name).write_text('x=1\n')
                edits.append(Edit('*', 'example', name, 2, name, '1', '2'))
            both = Variant(tuple(edits))
            lab.install(both)
            self.assertEqual(lab.patch(both).count('--- a/env/combat/'), 2)
            lab.install(Variant((edits[0],)))
            self.assertEqual((combat / 'b.py').read_text(), 'x=1\n')
            lab.install(Variant())
            self.assertEqual((combat / 'a.py').read_text(), 'x=1\n')

    def test_resume_requires_same_cases_and_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            lab = SimpleNamespace(work=path, output=path, manifest={'sha256': 'env'}, seeds=[0, 1],
                                  run=Mock(return_value={'x': row(.2)}))
            cases = {'x': {'boards': [[], []]}}
            batch = Batch(lab, 1)
            batch.run([Variant()], cases)
            lab.output = path / 'new'
            batch = Batch(lab, 1, path)
            batch.run([Variant()], cases)
            self.assertEqual(batch.reused, 2)
            lab.seeds = [2, 3]
            Batch(lab, 1, path).run([Variant()], cases)
            cases['x']['extra'] = True
            Batch(lab, 1, path).run([Variant()], cases)
            self.assertEqual(lab.run.call_count, 3)
