"""19.2 paired artifact interactions and a check of every two-artifact loadout."""
from functools import lru_cache
from itertools import combinations
import unittest
from unittest.mock import patch

from env.combat import items
from env.combat.engine import Combat
from env.tests.test_artifact_edges import CARRY, GRANTS, MAGE, TANK, IDS, advance, hits
from env.tests.test_combat import spec


class ArtifactPairMatrix(unittest.TestCase):
    def test_all_pairs_in_both_orders(self):
        focused = [name.split('_')[1:] for name in unittest.defaultTestLoader.getTestCaseNames(ArtifactPairs)]
        self.assertCountEqual([a for a, b in focused], IDS)
        self.assertEqual(len({frozenset(pair) for pair in focused}), len(IDS))

        def mirror(champion, gear):
            def team(order):
                return [spec(champion, 2, order), spec(pos=[3, 1])]
            return Combat([team(gear), team(gear[::-1])], stage=4, traits=False)

        @lru_cache(None)
        def opening(champion, *gear):
            return mirror(champion, list(gear)).units[0].stats

        for i, (a, b) in enumerate(combinations(sorted(IDS), 2)):
            champion = GRANTS[(a, b)[i % 2]][0]
            with self.subTest(pair=(a, b), champion=champion):
                gear = [IDS[a], IDS[b]]
                base = opening(champion)
                left, right = (opening(champion, cid) for cid in gear)
                sim = mirror(champion, gear)
                holders = sim.units[0], sim.units[2]
                for u, order in zip(holders, (gear, gear[::-1])):
                    self.assertEqual(u.items, order)
                    # The raw starting stats add. Multipliers apply to effective stats later.
                    for stat in base:
                        expected = left[stat] + right[stat] - base[stat]
                        self.assertAlmostEqual(u.stats[stat], expected, msg=(u.uid, stat))
                    self.assertAlmostEqual(u.hp, u.stat('max_hp'))
                advance(sim, 4)
                for u in holders:
                    self.assertGreater(u.attacks + u.casts, 0)
                    self.assertGreaterEqual(u.hp, 0)
                    self.assertLessEqual(u.hp, u.stat('max_hp') + 1e-7)


def pair(first, second, champion=TANK):
    gear = [IDS[first], IDS[second]]
    holder = spec(champion, 2, gear)
    sim = Combat([[holder, spec(pos=[3, 1])], [spec(star=2), spec(pos=[3, 0])]],
                 stage=4, traits=False)
    for actor in sim.units:
        actor.next_action = 45
    return sim, *sim.units


def attack(sim, u, v):
    u.attacks += 1
    items.on_attack(sim, u, v)


class ArtifactPairs(unittest.TestCase):
    def test_AegisOfDawn_AegisOfDusk(self):
        sim, u, _, v, _ = pair('AegisOfDawn', 'AegisOfDusk')
        armor, mr = v.stat('armor'), v.stat('mr')
        advance(sim, 2.5)
        self.assertEqual(v.stat('armor'), armor - 6)
        self.assertEqual(v.stat('mr'), mr - 6)
        self.assertEqual(len(hits(sim)), 2)

    def test_ForbiddenIdol_LightshieldCrest(self):
        sim, u, *_ = pair('ForbiddenIdol', 'LightshieldCrest')
        u.hp -= 500
        hp = u.stat('max_hp')
        advance(sim, 3)
        half = .35 * (u.stat('armor') + u.stat('mr'))
        self.assertEqual(u.shields, [[8, half]])
        self.assertAlmostEqual(u.stat('max_hp'), hp + half)

    def test_TheIndomitable_AegisOfDusk(self):
        sim, u, _, v, _ = pair('TheIndomitable', 'AegisOfDusk')
        v.pos = (5, 3)
        sim.pull_on_acquisition(u, v)
        advance(sim, 2.5)
        self.assertEqual(hits(sim), [(v.uid, 'magic', .18 * u.stat('mr'))])

    def test_VoidGauntlet_ForbiddenIdol(self):
        sim, u, _, v, _ = pair('VoidGauntlet', 'ForbiddenIdol')
        hp = u.hp
        sim.shield(u, 300, 2)
        sim.damage(v, u, 9999, 'true')
        self.assertEqual(hits(sim), [(v.uid, 'magic', .30 * (hp + 150))])

    def test_DeathsDefiance_HellfireHatchet(self):
        sim, u, _, v, _ = pair('DeathsDefiance', 'HellfireHatchet', 'DA_Jax19')
        speed = u.stat('as')
        sim.damage(v, u, u.hp * .4, 'true')
        self.assertAlmostEqual(u.stat('as'), speed + .30 * u.base_as)
        advance(sim, 4.1)
        self.assertAlmostEqual(u.stat('as'), speed + .60 * u.base_as)

    def test_ZhonyasParadox_DeathsDefiance(self):
        sim, u, _, v, _ = pair('ZhonyasParadox', 'DeathsDefiance', 'DA_Jax19')
        hp = u.hp
        sim.damage(v, u, hp * .8, 'true')
        self.assertAlmostEqual(u.hp, .6 * hp)
        self.assertNotIn('invulnerable', u.status)
        sim.damage(v, u, hp * .5, 'true')
        self.assertEqual(sim.damage(v, u, 100, 'true'), 0)

    def test_Mittens_HellfireHatchet(self):
        sim, u, _, v, _ = pair('Mittens', 'HellfireHatchet', 'DA_Jax19')
        v.stats['armor'] = 0
        hp = v.hp
        attack(sim, u, v)
        self.assertAlmostEqual(hp - v.hp, u.hp * .03 * 1.15)

    def test_SilvermereDawn_HorizonFocus(self):
        sim, u, _, v, _ = pair('SilvermereDawn', 'HorizonFocus', 'DA_Jax19')
        attack(sim, u, v)
        self.assertAlmostEqual(v.status['stun'], .8)
        self.assertEqual(hits(sim), [(v.uid, 'magic', .30 * v.stat('max_hp'))])

    def test_Dawncore_Manazane(self):
        sim, u, *_ = pair('Dawncore', 'Manazane', MAGE)
        price = u.stat('max_mana')
        u.mana = 0
        items.on_cast(sim, u)
        advance(sim, 5.1)
        self.assertAlmostEqual(u.mana, price * .95)
        self.assertEqual(u.mana, u.stat('max_mana'))

    def test_Manazane_LichBane(self):
        sim, u, _, v, _ = pair('Manazane', 'LichBane', MAGE)
        u.mana = 0
        for t in (.2, .4):
            items.on_cast(sim, u)
            advance(sim, t)
            attack(sim, u, v)
        self.assertEqual(hits(sim), [(v.uid, 'magic', 375)] * 2)
        self.assertAlmostEqual(u.mana, 8.8 + .4 * u.stat('mana_regen'))

    def test_EternalPact_SeekersArmguard(self):
        sim, u, ally, v, _ = pair('EternalPact', 'SeekersArmguard', MAGE)
        ap = u.stat('ap')
        sim.damage(u, v, 9999, 'true')
        advance(sim, 6)
        self.assertEqual(ally.shields, [[12, 2 * (ap + 20)]])

    def test_NavoriFlickerblade_StatikkShiv(self):
        sim, u, _, v, _ = pair('NavoriFlickerblade', 'StatikkShiv', CARRY)
        for _ in range(6):
            attack(sim, u, v)
        raw = [value for _, _, value in hits(sim)]
        self.assertEqual(len(raw), 4)
        self.assertAlmostEqual(raw[2] - raw[0], 2 * .35)

    def test_GamblersBlade_GoldCollector(self):
        sim, u, _, v, _ = pair('GamblersBlade', 'GoldCollector', CARRY)
        speed = u.stat('as')
        v.hp = 100
        with patch.object(sim.rng, 'random', return_value=.1):
            sim.damage(u, v, 5, 'true')
        sim.step()
        self.assertFalse(v.alive)
        self.assertAlmostEqual(u.stat('as'), speed + .01 * u.base_as)

    def test_GoldCollector_RapidFireCannon(self):
        sim, u, _, v, _ = pair('GoldCollector', 'RapidFireCannon', CARRY)
        reach = u.stat('range')
        v.hp = 100
        sim.damage(u, v, 5, 'true')
        self.assertFalse(v.alive)
        self.assertEqual(u.stat('range'), reach + 1)

    def test_RapidFireCannon_SnipersFocus(self):
        sim, u, _, v, _ = pair('RapidFireCannon', 'SnipersFocus', CARRY)
        u.pos, v.pos = (3, 0), (3, 4)
        self.assertAlmostEqual(sim.damage(u, v, 100, 'true'), 148)
        v.pos = (3, 2)
        self.assertAlmostEqual(sim.damage(u, v, 100, 'true'), 108)

    def test_Fishbones_SnipersFocus(self):
        sim, u, _, near, far = pair('Fishbones', 'SnipersFocus', CARRY)
        u.pos, near.pos, far.pos = (3, 0), (3, 1), (3, int(u.stat('range')))
        u.next_action = 0
        with patch.object(sim.rng, 'choice', return_value=far) as roll, \
                patch('env.combat.timing.begin_attack') as begin:
            sim.step()
            roll.assert_called_once_with([near, far])
            begin.assert_called_once_with(sim, u, far)
        self.assertAlmostEqual(sim.damage(u, far, 100, 'true'), 140)

    def test_SnipersFocus_LichBane(self):
        sim, u, _, _, far = pair('SnipersFocus', 'LichBane', MAGE)
        far.stats['mr'] = 0
        hp = far.hp
        items.on_cast(sim, u)
        attack(sim, u, far)
        self.assertAlmostEqual(hp - far.hp, 375 * 1.4)

    def test_LudensTempest_BlightingJewel(self):
        sim, u, _, a, b = pair('LudensTempest', 'BlightingJewel', MAGE)
        mr = b.stat('mr')
        sim.damage(u, a, a.hp + 20, 'true')
        self.assertEqual(hits(sim), [(b.uid, 'magic', 150)])
        self.assertEqual(b.stat('mr'), mr - 2)

    def test_BlightingJewel_AegisOfDusk(self):
        sim, u, _, v, _ = pair('BlightingJewel', 'AegisOfDusk')
        mr = v.stat('mr')
        advance(sim, 2.5)
        self.assertEqual(v.stat('mr'), mr - 3 - 2)

    def test_TitanicHydra_HellfireHatchet(self):
        sim, u, _, v, _ = pair('TitanicHydra', 'HellfireHatchet', 'DA_Jax19')
        attack(sim, u, v)
        self.assertCountEqual(hits(sim), [
            (v.uid, 'physical', .02 * u.hp + .04 * u.stat('ad')),
            (v.uid, 'physical', .03 * u.hp),
        ])

    def test_HellfireHatchet_TheIndomitable(self):
        sim, u, _, v, _ = pair('HellfireHatchet', 'TheIndomitable', 'DA_Jax19')
        attack(sim, u, v)
        self.assertAlmostEqual(u.stats['max_hp'], u.base_hp + 400 + 500)
        self.assertAlmostEqual(u.hp, u.stats['max_hp'] + .15 * u.base_hp)
        self.assertEqual(hits(sim), [(v.uid, 'physical', .03 * u.hp)])

    def test_TalismanOfAscension_TitanicHydra(self):
        sim, u, _, v, _ = pair('TalismanOfAscension', 'TitanicHydra', 'DA_Jax19')
        hp = u.hp
        attack(sim, u, v)
        advance(sim, 22)
        attack(sim, u, v)
        before, after = hits(sim)
        self.assertAlmostEqual(after[2] - before[2], .02 * hp)

    def test_CappaJuice_TitanicHydra(self):
        sim, u, _, a, b = pair('CappaJuice', 'TitanicHydra', 'DA_Jax19')
        attack(sim, u, a)
        sim.damage(u, a, 9999, 'true')
        attack(sim, u, b)
        before, after = hits(sim)
        self.assertAlmostEqual(after[2] - before[2], .04 * u.base_ad * .01)

    def test_InfinityForce_TitanicHydra(self):
        sim, u, _, v, _ = pair('InfinityForce', 'TitanicHydra', 'DA_Jax19')
        base = Combat([[spec('DA_Jax19', 2)], [spec()]], traits=False).units[0]
        attack(sim, u, v)
        expected = .02 * (base.hp + 300 + 300) + .04 * base.base_ad * 1.5
        self.assertAlmostEqual(hits(sim)[0][2], expected)

    def test_Hullcrusher_TitanicHydra(self):
        sim, u, _, v, _ = pair('Hullcrusher', 'TitanicHydra', 'DA_Jax19')
        base = Combat([[spec('DA_Jax19', 2)], [spec()]], traits=False).units[0]
        attack(sim, u, v)
        expected = .02 * (base.hp + 500 + 300) + .04 * base.base_ad * 1.35
        self.assertAlmostEqual(hits(sim)[0][2], expected)

    def test_LightshieldCrest_AegisOfDawn(self):
        sim, u, ally, *_ = pair('LightshieldCrest', 'AegisOfDawn')
        ally.hp /= 2
        defenses = u.stat('armor') + u.stat('mr')
        advance(sim, 3)
        self.assertEqual(ally.shields, [[8, .7 * (defenses + 3)]])

    def test_AegisOfDusk_LightshieldCrest(self):
        sim, u, ally, *_ = pair('AegisOfDusk', 'LightshieldCrest')
        ally.hp /= 2
        defenses = u.stat('armor') + u.stat('mr')
        advance(sim, 6)
        self.assertEqual(ally.shields, [[8, .7 * (defenses + 3)], [11, .7 * (defenses + 6)]])

    def test_MogulsMail_LightshieldCrest(self):
        sim, u, ally, v, _ = pair('MogulsMail', 'LightshieldCrest')
        defenses = u.stat('armor') + u.stat('mr')
        for _ in range(4):
            sim.damage(v, u, 10, 'true')
        ally.hp /= 2
        advance(sim, 3)
        self.assertEqual(ally.shields, [[8, .7 * (defenses + 8)]])

    def test_SeekersArmguard_AegisOfDawn(self):
        sim, u, _, _, b = pair('SeekersArmguard', 'AegisOfDawn')
        armor = u.stat('armor')
        sim.damage(u, b, 9999, 'true')
        u.hp -= 200
        before = u.hp
        advance(sim, 2.5)
        self.assertAlmostEqual(u.hp - before, .2 * (armor + 20 + 3))

    def test_HorizonFocus_BlightingJewel(self):
        sim, u, _, v, _ = pair('HorizonFocus', 'BlightingJewel', 'DA_Braum19')
        mr = v.stat('mr')
        sim.cc(v, 'stun', 1, source=u)
        self.assertEqual(v.stat('mr'), mr - 2)
        self.assertEqual(hits(sim), [(v.uid, 'magic', .3 * v.stat('max_hp'))])

    def test_WitsEnd_BlightingJewel(self):
        sim, u, _, v, _ = pair('WitsEnd', 'BlightingJewel', 'DA_Jax19')
        u.hp -= 200
        mr = v.stat('mr')
        before = u.hp
        attack(sim, u, v)
        attack(sim, u, v)
        self.assertEqual(v.stat('mr'), mr - 4)
        expected = sum(.25 * 65 * 100 / (100 + resist) for resist in (mr, mr - 2))
        self.assertAlmostEqual(u.hp - before, expected)

    def test_StatikkShiv_BlightingJewel(self):
        sim, u, _, a, b = pair('StatikkShiv', 'BlightingJewel', CARRY)
        original = [v.stat('mr') for v in (a, b)]
        for _ in range(3):
            attack(sim, u, a)
        for v, mr in zip((a, b), original):
            self.assertEqual(v.stat('mr'), mr - 2)

    def test_LichBane_BlightingJewel(self):
        sim, u, _, v, _ = pair('LichBane', 'BlightingJewel', MAGE)
        v.stats['mr'] = 0
        u.mana = 0
        items.on_cast(sim, u)
        attack(sim, u, v)
        self.assertEqual(u.mana, 2)
        self.assertEqual(hits(sim), [(v.uid, 'magic', 375)])
