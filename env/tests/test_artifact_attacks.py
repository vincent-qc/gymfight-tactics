"""Attack artifacts. Values from data/sources/cdragon-19.2.data.json, except
Sniper's Focus, which appears only in the pinned data/rules/items.data.json.
"""
import unittest
from unittest.mock import patch

from env.combat.engine import Combat, distance
from env.tests.test_combat import spec


def fight(item=None, enemies=1):
    holder = spec('DA_Taric19', items=[item] if item else [])
    return Combat([[holder], [spec(pos=[0, i]) for i in range(enemies)]], traits=False)


def attack(sim):
    u, target = sim.units[:2]
    sim.resolve_attack(u, target, u.attack_generation)


class ArtifactAttackTests(unittest.TestCase):
    def test_ludens_excludes_the_pending_victim_of_a_lethal_attack(self):
        holder = spec('DA_Taric19', items=['DA_Artifact_VoidGauntlet', 'DA_Artifact_LudensTempest'])
        foes = [spec('DA_Taric19', pos=[0, col], items=['DA_BrambleVest'] if col == 3 else [])
                for col in (3, 2, 1, 0)]
        sim = Combat([[holder], foes], traits=False)
        caster, tank, secondary, left, right = sim.units
        caster.hp = tank.hp = secondary.hp = 1
        caster.stats['crit'] = 0
        attack(sim)
        hits = [e for e in sim.events if e['kind'] == 'damage']
        self.assertEqual([e['label'] for e in hits if e['target'] == tank.uid], ['attack'])
        lethal = [e for e in hits if e['target'] in (tank.uid, secondary.uid)]
        self.assertEqual(len(lethal), 2)
        expected = sorted(130 + e['calculation']['overkill'] for e in lethal)
        for survivor in (left, right):
            bolts = sorted(e['calculation']['raw'] for e in hits if e['target'] == survivor.uid
                           and 'LudensTempest' in e['rule_id'])
            self.assertEqual(bolts, expected)

    def test_ludens_skips_untargetable_enemies_but_can_hit_attack_immune_units(self):
        for item in ('DA_EdgeOfNight', 'DA_Artifact_ZhonyasParadox', None):
            with self.subTest(item=item):
                enemies = [spec('DA_Taric19', pos=p, items=[item] if item and p == [0, 2] else [])
                           for p in ([0, 3], [0, 2], [0, 4], [3, 1])]
                sim = Combat([[spec('DA_Senna19', items=['DA_Artifact_LudensTempest'])], enemies],
                             traits=False)
                attacker, victim, near, other, far = sim.units
                if item:
                    sim.damage(attacker, near, near.hp * .7, 'true')
                    self.assertGreater(near.status['untargetable'], sim.t)
                else:
                    sim.cc(near, 'attack_untargetable', 5)
                sim.damage(attacker, victim, victim.hp + 50, 'true')
                hits = [e['target'] for e in sim.events if e.get('label') == 'item']
                self.assertCountEqual(hits, [other.uid, far.uid if item else near.uid])

    def test_takedowns_credit_contributors_but_range_requires_the_kill(self):
        gear = ['DA_Artifact_SeekersArmguard', 'DA_Artifact_CappaJuice', 'DA_Artifact_RapidFireCannon']
        team = [spec(pos=[0, col], items=gear) for col in (1, 3, 5)]
        sim = Combat([team, [spec(), spec(pos=[1, 3])]], traits=False)
        helper, killer, idle, victim, _ = sim.units
        for _ in range(2):
            sim.damage(helper, victim, 10, 'true')
        sim.damage(killer, victim, 2000, 'true')
        for member in (helper, killer):
            self.assertEqual(member.stat('armor'), idle.stat('armor') + 20)
            self.assertEqual(member.stat('mr'), idle.stat('mr') + 20)
            self.assertEqual(member.stat('ap'), idle.stat('ap') + 21)
            self.assertAlmostEqual(member.stat('ad'), idle.stat('ad') + idle.base_ad * .01)
        self.assertEqual(helper.stat('range'), idle.stat('range'))
        self.assertEqual(killer.stat('range'), idle.stat('range') + 1)

    def test_ludens_overkill_hits_two_nearest_survivors(self):
        holder = spec(items=['DA_Artifact_LudensTempest'])
        enemies = [spec(pos=cell) for cell in ([0, 3], [0, 2], [0, 4], [3, 1])]
        sim = Combat([[holder], enemies], traits=False)
        caster, victim, left, right, _ = sim.units
        sim.damage(caster, victim, victim.hp + 50, 'true')
        hits = [(e['target'], e['calculation']['raw']) for e in sim.events
                if e['kind'] == 'damage' and e['label'] == 'item']
        self.assertCountEqual(hits, [(left.uid, 180), (right.uid, 180)])

    def test_collector_below_twelve_percent_and_champion_only_gold(self):
        for roll, summon, gold in ((.249, False, 1), (.25, False, 0), (.1, True, 0)):
            with self.subTest(roll=roll, summon=summon):
                sim = fight('DA_Artifact_GoldCollector')
                u, target = sim.units
                target.kernel_state['summon'] = summon
                # Keep the attack nonlethal so the item must execute the target.
                u.stats['crit'] = 0
                target.hp = target.stat('max_hp') * .12 + 1
                with patch.object(sim.rng, 'random', return_value=roll):
                    sim.damage(u, target, 1, 'true', label='ability')
                    self.assertTrue(target.alive)
                    attack(sim)
                self.assertFalse(target.alive)
                self.assertEqual(sum(e.get('label') == 'execute' for e in sim.events), 1)
                self.assertEqual(u.items_state.get('gold_estimate', 0), gold)

    def test_infinity_force_six_stats_once(self):
        base, u = fight().units[0], fight('DA_Artifact_InfinityForce').units[0]
        self.assertEqual(u.hp, base.hp + 300)
        for stat in ('armor', 'mr', 'ap'):
            self.assertEqual(u.stat(stat), base.stat(stat) + 30)
        for stat in ('ad', 'as'):
            self.assertAlmostEqual(u.stat(stat), base.stat(stat) * 1.3)

    def test_flickerblades_stack_on_every_hit_and_every_third_hit(self):
        sim = fight('DA_Artifact_NavoriFlickerblade')
        u = sim.units[0]
        for n in range(1, 7):
            attack(sim)
            self.assertAlmostEqual(u.stat('as'), u.base_as * (1.2 + .04 * n))
            self.assertAlmostEqual(u.stat('ad'), u.base_ad * (1 + .02 * (n // 3)))
            self.assertEqual(u.stat('ap'), 110 + 2 * (n // 3))

    def test_silvermere_speed_lock_and_stuns(self):
        sim = fight('DA_Artifact_SilvermereDawn')
        u, target = sim.units
        sim.buff(u, 'as', 1)
        self.assertEqual(sim.attack_speed(u), .5)
        sim.cc(u, 'stun', 2, source=target)
        self.assertLessEqual(u.status.get('stun', 0), sim.t)
        attack(sim)
        self.assertAlmostEqual(target.status['stun'] - sim.t, .8)

    def test_snipers_focus_adds_amp_at_four_hexes(self):
        sim = fight('DA_Artifact_SnipersFocus')
        u, target = sim.units
        sim.buff(u, 'amp', .2)
        u.pos = (3, 0)
        for hexes, expected in ((3, 120), (4, 160)):
            target.pos = (3, hexes)
            self.assertEqual(distance(u.pos, target.pos), hexes)
            self.assertAlmostEqual(sim.damage(u, target, 100, 'true'), expected)

    def test_statikk_shiv_third_attack_hits_six_distinct_enemies(self):
        sim = fight('DA_Artifact_StatikkShiv', 7)
        for expected in (0, 0, 6, 0, 0, 6):
            start = len(sim.events)
            attack(sim)
            hits = [e for e in sim.events[start:] if e['kind'] == 'damage' and e['label'] == 'item']
            self.assertEqual(len(hits), expected)
            self.assertEqual(len({e['target'] for e in hits}), expected)
            for hit in hits:
                self.assertEqual(hit['damage_type'], 'magic')
                self.assertAlmostEqual(hit['calculation']['raw'], 15 + .35 * 125)
