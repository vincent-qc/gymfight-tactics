"""Defensive artifact triggers using the pinned 19.2 CommunityDragon values."""
from itertools import permutations
import unittest

from env.combat.engine import Combat
from env.tests.test_combat import spec


def formation(artifact=None, adjacent=False):
    items = [artifact] if artifact else []
    team = [spec('DA_Taric19', items=items, pos=[0, 3]),
            spec('DA_Janna19', star=2, pos=[3, 1]),
            spec('DA_Ashe19', pos=[0, 4] if adjacent else [3, 5])]
    sim = Combat([team, [spec('DA_Sett19', pos=[0, 3])]], traits=False)
    for u in sim.units:
        u.next_action = sim.max_time  # isolate hits while the combat clock runs
    return sim


def advance(sim, seconds):
    for _ in range(round(seconds / sim.dt)):
        sim.step()


class ArtifactDefenseTests(unittest.TestCase):
    def test_stasis_uses_health_before_same_hit_heals_and_max_health_grants(self):
        stasis = 'DA_Artifact_ZhonyasParadox'
        for gear, fraction in (
            (['DA_Artifact_MogulsMail', stasis], .601),
            (['DA_Artifact_ForbiddenIdol', 'DA_Bloodthirster', stasis], .64),
            (['DA_BrambleVest', 'DA_Artifact_WitsEnd', stasis], .64),
        ):
            for order in permutations(gear):
                with self.subTest(order=order):
                    sim = Combat([[spec('DA_Taric19', items=list(order))], [spec('DA_Taric19')]], traits=False)
                    holder, attacker = sim.units
                    sim.damage(attacker, holder, fraction * holder.hp, 'true', label='attack')
                    self.assertGreater(holder.hp, .4 * holder.stat('max_hp'))
                    self.assertEqual(holder.status.get('invulnerable'), 3)
                    self.assertEqual(sim.damage(attacker, holder, 100, 'true'), 0)

    def test_deferred_thresholds_share_the_same_health_before_edge_heals(self):
        gear = ['DA_Artifact_DeathsDefiance', 'DA_EdgeOfNight', 'DA_Artifact_ZhonyasParadox']
        for order in permutations(gear):
            with self.subTest(order=order):
                sim = Combat([[spec('DA_Taric19', items=list(order))], [spec()]], traits=False)
                holder, attacker = sim.units
                holder.next_action = attacker.next_action = 10
                sim.damage(attacker, holder, .8 * holder.hp, 'true')
                advance(sim, 2)
                self.assertGreater(holder.hp, .4 * holder.stat('max_hp'))
                self.assertEqual(holder.status.get('invulnerable'), 5)
                hp = holder.hp
                advance(sim, 2)
                self.assertEqual(holder.hp, hp)

    def test_moguls_mail_cannot_inflate_a_shield_triggered_by_the_same_hit(self):
        for item, ratio in (('DA_SteraksGage', .4), ('DA_Bloodthirster', .25), ('DA_ProtectorsVow', .2)):
            for gear in permutations([item, 'DA_Artifact_MogulsMail']):
                with self.subTest(gear=gear):
                    sim = Combat([[spec('DA_Taric19', items=list(gear))], [spec()]], traits=False)
                    holder, attacker = sim.units
                    start = holder.hp
                    sim.damage(attacker, holder, .65 * start, 'true')
                    self.assertGreater(holder.stat('max_hp'), start)
                    self.assertAlmostEqual(sum(s[1] for s in holder.shields), ratio * start)

    def test_zhonya_blocks_only_deferred_ticks_during_invulnerability(self):
        gear = ['DA_Artifact_DeathsDefiance', 'DA_Artifact_ZhonyasParadox']
        for order in (gear, gear[::-1]):
            with self.subTest(order=order):
                sim = Combat([[spec('DA_Jax19')], [spec('DA_Taric19', items=order)]], traits=False)
                attacker, holder = sim.units
                attacker.next_action = holder.next_action = 10
                full = holder.hp
                sim.damage(attacker, holder, full * 1.25, 'true')
                self.assertEqual(holder.status['invulnerable'], 3)
                after_hit = holder.hp
                advance(sim, 2.95)
                self.assertAlmostEqual(holder.hp, after_hit)
                self.assertAlmostEqual(attacker.damage, full - after_hit)
                advance(sim, 1.1)
                ticks = [e for e in sim.events if e.get('label') == 'deferred']
                self.assertEqual([e['t'] for e in ticks], [3, 3.25, 3.5, 3.75, 4])
                self.assertAlmostEqual(holder.hp, after_hit - 5 * full * .625 / 16)

    def test_deferred_health_loss_triggers_defenses_without_extra_hits(self):
        for item, fraction in (('DA_SteraksGage', .6), ('DA_Bloodthirster', .5),
                               ('DA_EdgeOfNight', .4), ('DA_ProtectorsVow', .4),
                               ('DA_Artifact_ZhonyasParadox', .4)):
            for suffix in (('',) if 'Artifact' in item else ('', 'Radiant')):
                with self.subTest(item=item + suffix):
                    gear = ['DA_Artifact_DeathsDefiance', item + suffix, 'DA_TitansResolve']
                    sim = Combat([[spec('DA_Jax19')], [spec('DA_Taric19', items=gear)]], traits=False)
                    attacker, holder = sim.units
                    attacker.next_action = holder.next_action = 10
                    full = holder.hp
                    sim.damage(attacker, holder, full * (1 - fraction + .05), 'true')
                    rules = holder.items_state['rules']
                    self.assertFalse(rules.get(item + suffix, {}).get('triggered'))
                    advance(sim, 4)
                    self.assertTrue(rules.get(item + suffix, {}).get('triggered'))
                    self.assertEqual(rules['DA_TitansResolve']['stacks'], 1)
                    if item in ('DA_Bloodthirster', 'DA_ProtectorsVow', 'DA_SteraksGage'):
                        self.assertEqual(len(holder.shields), 1)
                    else:
                        self.assertGreater(holder.status['untargetable'], sim.t)

    def test_deferred_health_loss_activates_plot_armor(self):
        sim = Combat([[spec('DA_Jax19')], [spec('DA_Taric19', items=['DA_Artifact_DeathsDefiance'])]],
                     traits=False, augments=[[], ['Plot Armor']])
        attacker, holder = sim.units
        attacker.next_action = holder.next_action = 10
        armor = holder.stat('armor')
        sim.damage(attacker, holder, holder.hp * .6, 'true')
        self.assertEqual(holder.stat('armor'), armor)
        # The eleventh deferred tick crosses half health before other queued hits.
        observed = []
        for time in (2.5, 2.75):
            sim.later(time, lambda: observed.append(holder.stat('armor')))
        advance(sim, 4)
        self.assertEqual(observed, [armor, armor + 30])
        self.assertEqual(holder.stat('armor'), armor + 30)

    def test_deaths_defiance_defers_only_damage_remaining_after_mitigation(self):
        items = ['DA_Artifact_DeathsDefiance', 'DA_SteadfastHeart']
        for order in (items, items[::-1]):
            with self.subTest(order=order):
                sim = Combat([[spec('DA_Jax19')], [spec('DA_Taric19', items=order)]], traits=False)
                attacker, holder = sim.units
                attacker.next_action = holder.next_action = 10
                start = holder.hp
                sim.damage(attacker, holder, 200, 'true')
                self.assertAlmostEqual(start - holder.hp, 85)
                advance(sim, 4)
                self.assertAlmostEqual(start - holder.hp, 170)

    def test_deaths_defiance_does_not_defer_redirected_damage(self):
        sim = Combat([[spec('DA_Jax19')], [spec('DA_Taric19', items=['DA_Artifact_DeathsDefiance'])]],
                     augments=[[], ['Sacrificial Dummy']], traits=False)
        attacker, holder, dummy = sim.units
        for unit in sim.units:
            unit.next_action = 10
        start, dummy_start = holder.hp, dummy.hp
        sim.damage(attacker, holder, 200, 'true')
        self.assertAlmostEqual(dummy_start - dummy.hp, 80)
        sim.damage(attacker, dummy, 100000, 'true')
        advance(sim, 4)
        self.assertEqual(holder.hp, start)
        sim.damage(attacker, holder, 200, 'true')
        self.assertAlmostEqual(start - holder.hp, 100)
        advance(sim, 4)
        self.assertAlmostEqual(start - holder.hp, 200)

    def test_deaths_defiance_defers_half_over_four_seconds_without_killing(self):
        sim = formation('DA_Artifact_DeathsDefiance')
        tank, _, _, enemy = sim.units
        start = tank.hp
        sim.damage(enemy, tank, 320, 'true')
        self.assertEqual(tank.hp, start - 160)
        advance(sim, 2)
        self.assertEqual(tank.hp, start - 240)
        advance(sim, 2)
        self.assertEqual(tank.hp, start - 320)
        sim.damage(enemy, tank, (tank.hp - 10) * 2, 'true')
        advance(sim, 4)
        self.assertEqual(tank.hp, 1)
        self.assertTrue(tank.alive)

    def test_hullcrusher_checks_adjacent_allies_at_start(self):
        base = formation().units[0]
        for adjacent in (True, False):
            with self.subTest(adjacent=adjacent):
                tank = formation('DA_Artifact_Hullcrusher', adjacent).units[0]
                self.assertEqual(tank.hp, base.hp + (0 if adjacent else 500))
                self.assertAlmostEqual(tank.stat('ad'), base.base_ad * (1 if adjacent else 1.15))
                self.assertEqual(tank.stat('ap'), base.stat('ap') + (0 if adjacent else 15))
                for stat in ('armor', 'mr'):
                    self.assertEqual(tank.stat(stat), base.stat(stat) + 60)

    def test_lightshield_targets_lowest_fraction_then_all_survivors_on_death(self):
        sim = formation('DA_Artifact_LightshieldCrest')
        tank, caster, carry, enemy = sim.units
        caster.hp *= .5
        carry.hp *= .65
        self.assertGreater(caster.hp, carry.hp)
        amount = .7 * (tank.stat('armor') + tank.stat('mr'))
        advance(sim, 2.95)
        self.assertFalse(caster.shields)
        sim.step()
        self.assertEqual(caster.shields, [[8, amount]])
        self.assertFalse(carry.shields)
        advance(sim, 1)
        sim.damage(enemy, tank, tank.hp, 'true')
        self.assertEqual(caster.shields, [[8, amount], [9, amount]])
        self.assertEqual(carry.shields, [[9, amount]])
        advance(sim, 5)
        self.assertFalse(caster.shields or carry.shields)

    def test_moguls_mail_caps_at_35_and_pays_every_eleven_seconds(self):
        sim = formation('DA_Artifact_MogulsMail')
        tank, _, _, enemy = sim.units
        base = formation().units[0]
        for n in range(1, 37):
            sim.damage(enemy, tank, 5, 'true')
            stacks = min(n, 35)
            self.assertEqual(tank.stat('max_hp'), base.hp + 300 + 3 * stacks)
            for stat in ('armor', 'mr'):
                self.assertEqual(tank.stat(stat), base.stat(stat) + stacks)
            self.assertEqual(tank.items_state.get('gold_estimate', 0), int(n >= 35))
        advance(sim, 10.95)
        self.assertEqual(tank.items_state['gold_estimate'], 1)
        sim.step()
        self.assertEqual(tank.items_state['gold_estimate'], 2)

    def test_zhonyas_threshold_protection_expires_and_does_not_rearm(self):
        sim = formation('DA_Artifact_ZhonyasParadox')
        tank, _, _, enemy = sim.units
        sim.damage(enemy, tank, tank.hp * .6 - 1, 'true')
        self.assertIn(tank, sim.nearest(enemy))
        sim.damage(enemy, tank, 1, 'true')
        advance(sim, 2.95)
        self.assertNotIn(tank, sim.nearest(enemy))
        self.assertFalse(sim.cc(tank, 'stun', 1, enemy))
        self.assertEqual(sim.damage(enemy, tank, 10, 'true'), 0)
        sim.step()
        self.assertEqual(sim.damage(enemy, tank, 10, 'true'), 10)
        self.assertIn(tank, sim.nearest(enemy))
        self.assertTrue(sim.cc(tank, 'stun', 1, enemy))
