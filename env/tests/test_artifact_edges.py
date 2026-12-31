"""Artifact controls and isolated trigger checks against pinned 19.2 item values."""
import unittest
from unittest.mock import patch

from env.combat import items
from env.combat.engine import Combat
from env.tests.test_combat import spec
from training.loadouts import ART


TANK = 'DA_Amumu19'
FIGHTER = 'DA_Sett19'
CARRY = 'DA_Ashe19'
MAGE = 'DA_Lux19'
COMPONENT = {TANK: 'ChainVest', FIGHTER: 'BFSword', CARRY: 'RecurveBow', MAGE: 'NeedlesslyLargeRod'}
IDS = {cid.rsplit('_', 1)[1]: cid for cid in ART}
# AD and AS grants are fractions of the unequipped base, even with a component.
GRANTS = {
    'AegisOfDawn': (TANK, 'max_hp', 400),
    'AegisOfDusk': (TANK, 'max_hp', 400),
    'BlightingJewel': (MAGE, 'ap', 20),
    'CappaJuice': (CARRY, 'ad', .25),
    'Dawncore': (MAGE, 'max_mana', -10),
    'DeathsDefiance': (FIGHTER, 'ad', .25),
    'EternalPact': (MAGE, 'mana_regen', 1),
    'Fishbones': (CARRY, 'ad', .35),
    'ForbiddenIdol': (TANK, 'mana_regen', 2),
    'GamblersBlade': (CARRY, 'as', .55),
    'GoldCollector': (CARRY, 'ad', .35),
    'HellfireHatchet': (FIGHTER, 'max_hp', 400 * 1.3),  # Sett gains 30% more HP.
    'HorizonFocus': (TANK, 'armor', 20),
    'Hullcrusher': (TANK, 'mr', 60),
    'InfinityForce': (FIGHTER, 'ad', .30),
    'LichBane': (MAGE, 'as', .10),
    'LightshieldCrest': (TANK, 'armor', 55),
    'LudensTempest': (MAGE, 'ad', .55),
    'Manazane': (MAGE, 'ap', 15),
    'Mittens': (FIGHTER, 'as', .65),
    'MogulsMail': (TANK, 'max_hp', 300),
    'NavoriFlickerblade': (CARRY, 'ap', 10),
    'RapidFireCannon': (CARRY, 'amp', .08),
    'SeekersArmguard': (MAGE, 'ap', 25),
    'SilvermereDawn': (FIGHTER, 'ad', 1.5),
    'SnipersFocus': (CARRY, 'as', .20),
    'StatikkShiv': (CARRY, 'as', .40),
    'TheIndomitable': (TANK, 'armor', 20),
    'TitanicHydra': (FIGHTER, 'ad', .20),
    'VoidGauntlet': (TANK, 'max_hp', 300),
    'WitsEnd': (FIGHTER, 'armor', 20),
    'ZhonyasParadox': (MAGE, 'mr', 25),
    'TalismanOfAscension': (FIGHTER, 'ad', .20),
}


def arena(name, equipped=True, **state):
    champion = GRANTS[name][0]
    gear = ['DA_Component_' + COMPONENT[champion]]
    if equipped:
        gear.append(IDS[name])
    holder = dict(spec(champion, 2, gear), state=state)
    sim = Combat([[holder, spec(pos=[3, 1])], [spec(star=2), spec(pos=[3, 0])]],
                 stage=4, traits=False)
    for actor in sim.units:
        actor.next_action = 45
    return sim


def advance(sim, until):
    while sim.t < until:
        sim.step()


def hits(sim):
    return [(e['target'], e['damage_type'], e['calculation']['raw'])
            for e in sim.events if e['kind'] == 'damage' and e['label'] == 'item']


def control(name, stat, grant):
    def test(self):
        plain, ally, *_ = arena(name, False).units
        holder, teammate, *_ = arena(name).units
        scale = {'ad': plain.base_ad, 'as': plain.base_as}.get(stat, 1)
        self.assertAlmostEqual(holder.stat(stat) - plain.stat(stat), scale * grant)
        self.assertAlmostEqual(teammate.stat(stat), ally.stat(stat))
    return test


class ArtifactControls(unittest.TestCase):
    def test_catalog_coverage(self):
        self.assertCountEqual(IDS, GRANTS)
        methods = unittest.defaultTestLoader.getTestCaseNames(ArtifactEdges)
        self.assertCountEqual(IDS, [method.split("_")[1] for method in methods])


for name, (_, stat, grant) in GRANTS.items():
    setattr(ArtifactControls, 'test_' + name + '_component', control(name, stat, grant))


class ArtifactEdges(unittest.TestCase):
    def check_steal(self, name, stat):
        sim = arena(name)
        u, _, near, far = sim.units
        near.stats[stat] = 2
        start, distant = u.stat(stat), far.stat(stat)
        advance(sim, 5)
        self.assertEqual(near.stat(stat), 0)
        self.assertEqual(u.stat(stat), start + 2)
        self.assertEqual(far.stat(stat), distant)

    def test_AegisOfDawn_depleted_armor(self):
        self.check_steal('AegisOfDawn', 'armor')

    def test_AegisOfDusk_depleted_mr(self):
        self.check_steal('AegisOfDusk', 'mr')

    def test_BlightingJewel_dot_cooldown_per_enemy(self):
        sim = arena('BlightingJewel')
        u, _, a, b = sim.units
        for v in (a, b):
            before = v.stat('mr')
            for _ in range(2):
                sim.damage(u, v, 10, 'magic', label='dot')
            self.assertEqual(v.stat('mr'), before - 2)
        advance(sim, .5)
        before = a.stat('mr')
        sim.damage(u, a, 10, 'magic', label='dot')
        self.assertEqual(a.stat('mr'), before - 2)

    def test_CappaJuice_carried_hats_and_loss(self):
        sim = arena('CappaJuice', hats=10)
        u, _, v, _ = sim.units
        self.assertEqual(u.stat('ap'), arena('CappaJuice').units[0].stat('ap') + 10)
        sim.damage(v, u, 9999, 'true')
        self.assertEqual(u.items_state['rules'][IDS['CappaJuice']]['hats'], 8)

    def test_Dawncore_compounds_until_floor(self):
        sim = arena('Dawncore')
        u = sim.units[0]
        cost = u.stat('max_mana')
        for i in range(1, 61):
            items.on_cast(sim, u)
            self.assertAlmostEqual(u.stat('max_mana'), max(15, cost * .95**i))

    def test_DeathsDefiance_overlapping_debts(self):
        sim = arena('DeathsDefiance')
        u, _, v, _ = sim.units
        start = u.hp
        sim.damage(v, u, 160, 'true')
        advance(sim, 2)
        sim.damage(v, u, 320, 'true')
        advance(sim, 4)
        self.assertAlmostEqual(start - u.hp, 400)
        advance(sim, 6)
        self.assertAlmostEqual(start - u.hp, 480)

    def test_EternalPact_live_ap_and_no_self_binding(self):
        sim = arena('EternalPact')
        u, ally, *_ = sim.units
        sim.buff(u, 'ap', 50)
        advance(sim, 6)
        self.assertEqual(ally.shields, [[12, 2 * u.stat('ap')]])
        self.assertFalse(u.shields)

    def test_Fishbones_uses_extended_range(self):
        sim = arena('Fishbones')
        u, _, a, b = sim.units
        u.pos, a.pos, b.pos = (3, 0), (3, 1), (3, int(u.stat('range')))
        self.assertEqual(u.stat('range'), arena('Fishbones', False).units[0].stat('range') + 2)
        u.next_action = 0
        with patch.object(sim.rng, 'choice', return_value=b) as roll, \
                patch('env.combat.timing.begin_attack') as attack:
            sim.step()
            roll.assert_called_once_with([a, b])
            attack.assert_called_once_with(sim, u, b)

    def test_ForbiddenIdol_conversion_outlasts_shield(self):
        sim = arena('ForbiddenIdol')
        u = sim.units[0]
        start = u.hp
        sim.shield(u, 200, 1)
        self.assertEqual(u.shields, [[1, 100]])
        advance(sim, 1.05)
        self.assertFalse(u.shields)
        self.assertEqual(u.hp, start + 100)
        self.assertEqual(u.stat('max_hp'), start + 100)

    def test_GamblersBlade_spending_after_cap(self):
        sim = arena('GamblersBlade')
        u = sim.units[0]
        start = u.stat('as')
        for bank in (42, 7, 0):
            sim.set_gold(u.team, bank)
            sim.step()
            self.assertAlmostEqual(u.stat('as'), start + u.base_as * .01 * min(bank, 30))

    def test_GoldCollector_excludes_dot(self):
        sim = arena('GoldCollector')
        u, _, v, _ = sim.units
        v.hp = 100
        sim.damage(u, v, 5, 'true', label='dot')
        self.assertEqual(v.hp, 95)
        sim.damage(u, v, 5, 'true', label='ability')
        self.assertFalse(v.alive)

    def test_HellfireHatchet_missing_health_speed_and_hit(self):
        sim = arena('HellfireHatchet')
        u, _, v, _ = sim.units
        start = u.stat('as')
        sim.damage(v, u, u.hp / 2, 'true')
        self.assertAlmostEqual(u.stat('as'), start + .75 * u.base_as)
        items.on_attack(sim, u, v)
        self.assertEqual(hits(sim), [(v.uid, 'physical', .03 * u.stat('max_hp'))])

    def test_HorizonFocus_stun_source(self):
        sim = arena('HorizonFocus')
        u, ally, a, b = sim.units
        self.assertTrue(sim.cc(a, 'stun', 1, source=ally))
        self.assertTrue(sim.cc(b, 'stun', 1, source=u))
        self.assertEqual(hits(sim), [(b.uid, 'magic', .30 * b.stat('max_hp'))])

    def test_Hullcrusher_bonus_persists_after_regrouping(self):
        sim = arena('Hullcrusher')
        u, ally, *_ = sim.units
        ally.pos = (u.pos[0], u.pos[1] + 1)
        advance(sim, 2)
        self.assertEqual(u.stat('max_hp'), arena('Hullcrusher', False).units[0].hp + 500)

    def test_InfinityForce_current_health_and_defenses(self):
        base = arena('InfinityForce', False).units[0]
        u = arena('InfinityForce').units[0]
        self.assertEqual(u.hp, base.hp + 300 * 1.3)
        for stat in ('armor', 'mr', 'ap'):
            self.assertEqual(u.stat(stat), base.stat(stat) + 30)

    def test_LichBane_repeated_casts_arm_one_attack(self):
        sim = arena('LichBane')
        u, _, a, b = sim.units
        items.on_attack(sim, u, a)
        items.on_cast(sim, u)
        items.on_cast(sim, u)
        items.on_attack(sim, u, b)
        items.on_attack(sim, u, a)
        self.assertEqual(hits(sim), [(b.uid, 'magic', 375)])

    def test_LightshieldCrest_reselects_at_each_pulse(self):
        sim = arena('LightshieldCrest')
        u, ally, *_ = sim.units
        ally.hp *= .8
        advance(sim, 3)
        self.assertEqual(len(ally.shields), 1)
        u.hp *= .5
        sim.buff(u, 'mr', 50)
        advance(sim, 6)
        self.assertEqual(len(ally.shields), 1)
        self.assertEqual(u.shields, [[11, .7 * (u.stat('armor') + u.stat('mr'))]])

    def test_LudensTempest_exact_lethal_one_survivor(self):
        sim = arena('LudensTempest')
        u, _, a, b = sim.units
        sim.damage(u, a, a.hp, 'true')
        self.assertEqual(hits(sim), [(b.uid, 'magic', 130)])

    def test_Manazane_ticks_stop_on_death(self):
        sim = arena('Manazane')
        u, _, v, _ = sim.units
        u.mana = 0
        items.on_cast(sim, u)
        advance(sim, .25)
        sim.damage(v, u, 9999, 'true')
        advance(sim, 1)
        ticks = [e['t'] for e in sim.events if e['kind'] == 'mana' and e['target'] == u.uid
                 and e['reason'] == 'effect']
        self.assertEqual(ticks, [.1, .2])

    def test_Mittens_blocks_debuffs_but_not_stun(self):
        sim = arena('Mittens')
        u, _, v, _ = sim.units
        for key in ('slow', 'burn', 'wound'):
            self.assertFalse(sim.cc(u, key, 1, source=v))
        self.assertTrue(sim.cc(u, 'stun', 1, source=v))

    def test_MogulsMail_gold_clock_starts_at_cap(self):
        sim = arena('MogulsMail')
        u, _, v, _ = sim.units
        for _ in range(34):
            sim.damage(v, u, 1, 'true')
        advance(sim, 2)
        sim.damage(v, u, 1, 'true')
        advance(sim, 12.95)
        self.assertEqual(u.items_state['gold_estimate'], 1)
        sim.step()
        self.assertEqual(u.items_state['gold_estimate'], 2)

    def test_NavoriFlickerblade_multiple_arrows_one_stack(self):
        sim = arena('NavoriFlickerblade')
        u, _, a, b = sim.units
        speed, ap = u.stat('as'), u.stat('ap')
        u.attacks = 3
        u._item_hits = [(a, .5), (b, .5)]
        items.on_attack(sim, u, a)
        self.assertAlmostEqual(u.stat('as'), speed + .04 * u.base_as)
        self.assertEqual(u.stat('ap'), ap + 2)

    def test_RapidFireCannon_consecutive_kills(self):
        sim = arena('RapidFireCannon')
        u, _, a, b = sim.units
        start = u.stat('range')
        for n, v in enumerate((a, b), 1):
            sim.damage(u, v, 9999, 'true')
            self.assertEqual(u.stat('range'), start + n)

    def test_SeekersArmguard_no_credit_for_idle_then_assist(self):
        sim = arena('SeekersArmguard')
        u, ally, a, b = sim.units
        start = u.stat('ap')
        sim.damage(ally, a, 9999, 'true')
        self.assertEqual(u.stat('ap'), start)
        sim.damage(u, b, 10, 'true')
        sim.damage(ally, b, 9999, 'true')
        self.assertEqual(u.stat('ap'), start + 20)

    def test_SilvermereDawn_stun_respects_immunity(self):
        sim = arena('SilvermereDawn')
        u, _, a, b = sim.units
        sim.cc(a, 'immune', 2)
        items.on_attack(sim, u, a)
        items.on_attack(sim, u, b)
        self.assertNotIn('stun', a.status)
        self.assertAlmostEqual(b.status['stun'], .8)

    def test_SnipersFocus_rechecks_after_movement(self):
        sim = arena('SnipersFocus')
        u, _, v, _ = sim.units
        u.pos = (3, 0)
        for col, expected in ((5, 140), (1, 100)):
            v.pos = (3, col)
            self.assertAlmostEqual(sim.damage(u, v, 100, 'true', label='ability'), expected)

    def test_StatikkShiv_uses_current_ap_on_small_board(self):
        sim = arena('StatikkShiv')
        u, _, a, b = sim.units
        sim.buff(u, 'ap', 50)
        u.attacks = 3
        items.on_attack(sim, u, a)
        self.assertCountEqual(hits(sim), [(v.uid, 'magic', 15 + .35 * u.stat('ap')) for v in (a, b)])

    def test_TheIndomitable_percent_uses_base_health(self):
        sim = arena('TheIndomitable')
        u, _, v, _ = sim.units
        base = arena('TheIndomitable', False).units[0]
        self.assertAlmostEqual(u.hp, base.hp + 500 + .15 * base.base_hp)
        self.assertFalse(sim.cc(u, 'stun', 1, source=v))

    def test_TitanicHydra_splash_centered_on_victim(self):
        sim = arena('TitanicHydra')
        u, _, a, b = sim.units
        u.pos, a.pos, b.pos = (3, 1), (3, 2), (3, 3)
        items.on_attack(sim, u, a)
        raw = .02 * u.stat('max_hp') + .04 * u.stat('ad')
        self.assertCountEqual(hits(sim), [(v.uid, 'physical', raw) for v in (a, b)])

    def test_VoidGauntlet_immediate_death_one_nearby_enemy(self):
        sim = arena('VoidGauntlet')
        u, _, a, _ = sim.units
        sim.damage(a, u, 9999, 'true')
        self.assertEqual(hits(sim), [(a.uid, 'magic', .30 * u.stat('max_hp'))])

    def test_WitsEnd_heals_from_magic_only(self):
        sim = arena('WitsEnd')
        u, _, v, _ = sim.units
        u.hp -= 200
        start = u.hp
        sim.damage(u, v, 100, 'physical', label='ability')
        self.assertEqual(u.hp, start)
        dealt = sim.damage(u, v, 100, 'magic', label='ability')
        self.assertGreater(dealt, 0)
        self.assertAlmostEqual(u.hp - start, .25 * dealt)

    def test_ZhonyasParadox_second_crossing_unprotected(self):
        sim = arena('ZhonyasParadox')
        u, _, v, _ = sim.units
        start = u.hp
        sim.damage(v, u, .65 * start, 'true')
        self.assertEqual(sim.damage(v, u, 10, 'true'), 0)
        advance(sim, 3.05)
        sim.heal(u, start, u)
        self.assertEqual(u.hp, start)
        sim.damage(v, u, .65 * start, 'true')
        self.assertEqual(sim.damage(v, u, 10, 'true'), 10)

    def test_TalismanOfAscension_damage_after_delay(self):
        sim = arena('TalismanOfAscension')
        u, _, v, _ = sim.units
        self.assertAlmostEqual(sim.damage(u, v, 100, 'true'), 100)
        advance(sim, 22)
        self.assertAlmostEqual(sim.damage(u, v, 100, 'true'), 220)
