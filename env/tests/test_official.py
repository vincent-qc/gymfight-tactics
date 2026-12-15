from training.runner import freeze
"""Source-backed regression probes, not a real-client conformance benchmark."""
from pathlib import Path
import json
import shutil
import tempfile
import unittest

from env.combat import items, traits
from env.combat.engine import Combat, distance
from training.constraints import validate_policy
from env.lib.audit import audit
from env.tests.test_combat import spec

from env.lib.paths import ROOT


class OfficialTests(unittest.TestCase):
    def test_pinned_official_identity_and_number_audit(self):
        report = audit()
        self.assertEqual(report['errors'], [])
        self.assertEqual([r['matched_entities'] for r in report['identity_checks']], [94, 171, 50, 345])
        self.assertEqual(report['reviewed_numeric_fields'], 67)
        self.assertEqual(report['ddragon_cdn_version'], '16.23.1')
        policy = json.loads((ROOT.parent / 'data/rules/parameter_policy.data.json').read_text())
        self.assertEqual(policy['disputed_base_fields'], [])
        self.assertEqual(len(policy['missing_base_fields']), 4)

    def candidate(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        destination = Path(temporary.name) / 'env'
        freeze(ROOT, destination.parent)
        return destination

    def test_official_effect_and_normalized_stat_cannot_be_fitted(self):
        candidate = self.candidate()
        path = candidate.parent / 'data/rules/items.data.json'
        data = json.loads(path.read_text())
        data['DA_Crownguard']['effects']['HealingShieldingMultiplier'] = .9
        path.write_text(json.dumps(data))
        path = candidate.parent / 'data/rules/item_stats_live_crosscheck.data.json'
        data = json.loads(path.read_text())
        data['entities']['DA_Crownguard']['stats']['health'] = 999
        path.write_text(json.dumps(data))
        violations = validate_policy(ROOT, candidate)
        self.assertEqual(sum('reviewed official fact changed' in v for v in violations), 2)
        self.assertEqual(len(audit(candidate)['errors']), 2)

    def test_official_rule_and_source_snapshot_are_protected(self):
        candidate = self.candidate()
        path = candidate.parent / 'data/rules/official_rules.data.json'
        data = json.loads(path.read_text())
        data['runtime']['retarget_before_chase'] = False
        path.write_text(json.dumps(data))
        path = candidate.parent / 'data/rules/sources/riot/patch_19_1.html'
        path.write_text(path.read_text() + '\nchanged')
        violations = validate_policy(ROOT, candidate)
        self.assertTrue(any('Reviewed official rules' in v for v in violations))
        self.assertTrue(any('Pinned official source changed' in v for v in violations))
        self.assertTrue(any('hash mismatch' in v for v in audit(candidate)['errors']))

    def targets(self):
        sim = Combat([[spec('DA_Jax19')], [spec('DA_Sett19', pos=[0, 0]), spec('DA_Sett19', pos=[0, 1])]], traits=False)
        actor, old, nearby = sim.units
        actor.pos, old.pos, nearby.pos = (3, 3), (0, 0), (3, 4)
        actor.target = old.uid
        actor.stats['crit'] = 0
        for other in (old, nearby):
            other.next_action = 100
        return sim, actor, old, nearby

    def test_attack_in_range_enemy_before_chasing_retreating_target(self):
        sim, actor, old, nearby = self.targets()
        start = actor.pos
        sim.step()
        attacks = [e for e in sim.events if e['kind'] == 'attack_start' and e['source'] == actor.uid]
        self.assertEqual(attacks[0]['target'], nearby.uid)
        self.assertEqual(actor.pos, start)
        self.assertTrue(any(e['kind'] == 'retarget' and e['previous_target'] == old.uid for e in sim.events))

    def test_no_in_range_target_preserves_one_hex_chase(self):
        sim, actor, old, nearby = self.targets()
        nearby.pos = (0, 6)
        start = actor.pos
        sim.step()
        self.assertEqual(actor.target, old.uid)
        self.assertEqual(distance(start, actor.pos), 1)

    def test_current_in_range_target_is_retained(self):
        sim, actor, old, nearby = self.targets()
        actor.stats['range'] = 4
        old.pos = (1, 3)
        sim.step()
        attacks = [e for e in sim.events if e['kind'] == 'attack_start' and e['source'] == actor.uid]
        self.assertEqual(attacks[0]['target'], old.uid)

    def test_attack_untargetable_neighbor_is_not_retargeted(self):
        sim, actor, old, nearby = self.targets()
        nearby.status['attack_untargetable'] = 100
        sim.step()
        self.assertEqual(actor.target, old.uid)
        self.assertFalse(any(e['kind'] == 'attack_start' and e['source'] == actor.uid for e in sim.events))

    def test_briar_and_locke_do_not_select_attack_untargetable_spell_target(self):
        for champion in ('DA_Briar19', 'DA_Locke19'):
            with self.subTest(champion=champion):
                sim = Combat([[spec(champion)], [spec('DA_Sett19', pos=[0, 0]), spec('DA_Sett19', pos=[0, 1])]], traits=False)
                actor, protected, allowed = sim.units
                actor.pos, protected.pos, allowed.pos = (3, 3), (1, 3), (3, 4)
                protected.status['attack_untargetable'] = 100
                actor.stats['crit'] = 0
                before_protected, before_allowed = protected.hp, allowed.hp
                sim.invoke(actor, 'on_cast', protected)
                self.assertEqual(protected.hp, before_protected)
                self.assertLess(allowed.hp, before_allowed)

    def test_crownguard_applies_received_heal_and_shield_bonus(self):
        for identity, multiplier in (('DA_Crownguard', 1.2), ('DA_CrownguardRadiant', 1.5)):
            with self.subTest(item=identity):
                sim = Combat([[spec(items=[identity])], [spec()]], traits=False)
                actor = sim.units[0]
                actor.hp = 100
                self.assertAlmostEqual(sim.heal(actor, 100), 100 * multiplier)
                actor.shields.clear()
                sim.shield(actor, 100, 4)
                self.assertAlmostEqual(actor.shields[-1][1], 100 * multiplier)

    def test_prodigy_emblem_grows_health_on_cast_without_traits(self):
        sim = Combat([[spec('DA_Jax19', items=['DA_Prodigy19_Emblem'])], [spec()]], traits=False)
        actor = sim.units[0]
        actor.stats['max_mana'] = 120
        before = actor.stat('max_hp')
        items.on_cast(sim, actor)
        self.assertAlmostEqual(actor.stat('max_hp'), before * 1.08)
        self.assertAlmostEqual(actor.hp, before * 1.08)

    def test_synthwave_once_uses_applied_heals_and_granted_shields(self):
        sim = Combat([[spec('DA_Garen19')], [spec()]], traits=True)
        actor, enemy = sim.units
        actor.hp -= 300
        self.assertEqual(sim.heal(actor, 1000), 300)
        sim.shield(actor, 100)
        actor.shields.clear()
        actor.hp = actor.stat('max_hp') * .34
        traits.on_damaged(sim, actor, enemy, 1)
        self.assertAlmostEqual(actor.shields[-1][1], 160)
        self.assertAlmostEqual(actor.shields[-1][0] - sim.t, 4)
        traits.on_damaged(sim, actor, enemy, 1)
        self.assertEqual(len(actor.shields), 1)


if __name__ == '__main__':
    unittest.main()
