"""19.2 catalog regressions and defensive item interactions."""
import heapq
from itertools import permutations
import unittest

from env.combat import items
from env.combat.engine import Combat
from env.tests.test_combat import spec


def fight(*equipment):
    return Combat([[spec('DA_Taric19', items=list(equipment))], [spec()]], traits=False)


class ItemEffectsTests(unittest.TestCase):
    def test_offensive_multipliers_only_amplify_gains(self):
        for item, stat, grant, multiplier in (
            ('DA_Deathblade', 'ad', .60, 1.15),
            ('DA_DeathbladeRadiant', 'ad', 1., 1.30),
            ('DA_RabadonsDeathcap', 'ap', .60, 1.15),
            ('DA_RabadonsDeathcap_Radiant', 'ap', 1.15, 1.30),
        ):
            for star in (1, 2, 3):
                with self.subTest(item=item, star=star):
                    sim = Combat([[spec('DA_Taric19', star, [item])], [spec()]], traits=False)
                    u = sim.units[0]
                    base = 65 * 1.5 ** (star - 1) if stat == 'ad' else 100
                    expected = base + base * grant * multiplier
                    self.assertAlmostEqual(u.stat(stat), expected)
                    sim.buff(u, stat, 20, duration=.05)
                    self.assertAlmostEqual(u.stat(stat), expected + 20 * multiplier)
                    sim.step()
                    self.assertAlmostEqual(u.stat(stat), expected)
                    sim.buff(u, stat, -base * grant - 5)
                    self.assertAlmostEqual(u.stat(stat), base - 5)

    def test_stacked_multipliers_and_jhin_conversion(self):
        for gear in permutations(['DA_Deathblade', 'DA_DeathbladeRadiant', 'DA_Component_RecurveBow']):
            sim = Combat([[spec('DA_Jhin19', items=list(gear))], [spec()]], traits=False)
            u = sim.units[0]
            # The bow grants 10% AS, converted into 8% bonus AD.
            self.assertAlmostEqual(u.stat('ad') / u.base_ad, 1 + (.60 + 1 + .08) * 1.45)
        cap = fight('DA_RabadonsDeathcap', 'DA_RabadonsDeathcap').units[0]
        self.assertAlmostEqual(cap.stat('ap'), 100 + 120 * 1.30)

    def test_starting_mana_excludes_base_and_ignores_inventory_order(self):
        for helm, extra, blue, vow, opening in (
            ('DA_AdaptiveHelm', .15, 'DA_BlueBuff', 'DA_ProtectorsVow', 30),
            ('DA_AdaptiveHelm_Radiant', .30, 'DA_BlueBuff', 'DA_ProtectorsVow', 30),
            ('DA_AdaptiveHelm', .15, 'DA_BlueBuffRadiant', 'DA_ProtectorsVow', 40),
            ('DA_AdaptiveHelm', .15, 'DA_BlueBuff', 'DA_ProtectorsVowRadiant', 50),
        ):
            for gear in permutations([helm, blue, vow]):
                for bonuses in ([], ['DA_PromisedProtection']):
                    with self.subTest(items=gear, augments=bonuses):
                        team = [spec('DA_Taric19', items=list(gear))]
                        sim = Combat([team, [spec()]], traits=False, augments=[bonuses, []])
                        u = sim.units[0]
                        multiplier = 1 + extra + (.15 if bonuses else 0)
                        self.assertAlmostEqual(u.mana, min(90, 30 + opening * multiplier))
                        u.mana = 0
                        self.assertAlmostEqual(sim.gain_mana(u, 5), 5 * multiplier)
                        self.assertEqual(u.hp, u.base_hp + (175 if bonuses else 0))

    def test_late_vow_gives_promised_protection_without_starting_mana(self):
        team = [spec('DA_Taric19')]
        sim = Combat([team, [spec()]], traits=False, augments=[['DA_PromisedProtection'], []])
        u = sim.units[0]
        u.hp -= 50
        for count in (1, 2):
            sim.t = count
            event = dict(t=count, before=list(u.items), after=['DA_ProtectorsVow'] * count)
            before = u.mana
            items.equip(sim, u, event)
            self.assertEqual(sim.events[-1]['rule_id'], 'augments.DA_PromisedProtection.equip')
            self.assertEqual(u.mana, before)
            self.assertEqual(u.hp, u.base_hp - 50 + 175 * count)
            self.assertAlmostEqual(sim.gain_mana(u, 10), 10 * (1 + .15 * count))

    def test_manager_mana_regen_and_lux_kills_use_helm(self):
        sim = fight('DA_Manager19_Emblem', 'DA_AdaptiveHelm')
        u = sim.units[0]
        self.assertEqual(u.mana, 30)
        sim.step()
        self.assertAlmostEqual(u.mana, 30 + (2 + 3) * sim.dt * 1.15)
        lux = spec('DA_Lux19', items=['DA_AdaptiveHelm'])
        sim = Combat([[lux], [spec(), spec(pos=[0, 4])]], traits=False)
        u, first, second = sim.units
        u.mana_locked_until = 1
        first.hp = second.hp = 1
        sim.invoke(u, 'on_cast', first)
        self.assertAlmostEqual(u.mana, 2 * 8 * 1.15)

    def test_missing_catalog_hp(self):
        for cid, hp in [('DA_SteadfastHeartRadiant', 500), ('DA_ZekesHerald', 150),
                        ('DA_ChaliceOfPower', 150), ('DA_ZZRotPortal', 150)]:
            with self.subTest(item=cid):
                u = fight(cid).units[0]
                self.assertEqual(u.hp, u.base_hp + hp)

    def test_steadfast_durability_high_and_low(self):
        for cid, high, low in [('DA_SteadfastHeart', 85, 95), ('DA_SteadfastHeartRadiant', 70, 90)]:
            sim = fight(cid)
            u, enemy = sim.units
            self.assertAlmostEqual(sim.damage(enemy, u, 100, 'true'), high)
            u.hp = u.stat('max_hp') / 2
            self.assertAlmostEqual(sim.damage(enemy, u, 100, 'true'), low)

    def test_beast_combat_stats(self):
        self.assertEqual(items.base_stats('DA_Heavenscale19_DangerousItem'),
                         {'ad_pct': .2, 'ap': 20, 'vamp': .15, 'mana_regen': 3})

    def test_emblem_speed_and_uniqueness(self):
        for cid in ('DA_GlitterBomb19_Emblem', 'DA_Swiftstriker19_Emblem'):
            u = fight(cid).units[0]
            self.assertAlmostEqual(u.stat('as'), 1.2 * u.base_as)
        for cid in ('DA_KDA19_Emblem', 'DA_Swiftstriker19_Emblem', 'TFT_Emblem_CHANGEME'):
            with self.assertRaises(ValueError):
                items.resolve([cid, cid])
        with self.assertRaises(ValueError):
            items.resolve(['TFT_Emblem_CHANGEME', 'Prodigy Emblem'])

    def test_manager_only_sends_spent_mana_to_spotlight(self):
        ally = spec('DA_Jax19', pos=[0, 4])
        for marked in (False, True):
            ally['state'] = {'manager_spotlight': marked}
            sim = Combat([[spec('DA_Taric19', items=['DA_Manager19_Emblem']), ally],
                          [spec()]], traits=False)
            holder, target, enemy = sim.units
            items.on_cast(sim, holder)
            self.assertEqual(target.mana, 18 if marked else 0)
            self.assertEqual(enemy.mana, enemy.definition['base_stats']['starting_mana'])

    def test_overlapping_burns_keep_independent_expiration_and_owner(self):
        # Radiant Red Buff burns for 2% over 5s, Morellonomicon for 1% over 10s.
        for reverse in (False, True):
            sim = Combat([[spec(), spec(pos=[0, 4])], [spec()]], traits=False)
            strong, weak, target = sim.units
            effects = [(strong, .02, 5), (weak, .01, 10)]
            for source, rate, duration in effects[::(-1 if reverse else 1)]:
                sim.apply_burn(source, target, rate, duration)
            for unit in sim.units:
                unit.next_action = 20
            while sim.t < 11:
                sim.step()
            hits = [e for e in sim.events if e['kind'] == 'damage' and e.get('label') == 'burn']
            self.assertEqual([e['source'] for e in hits], [strong.uid] * 5 + [weak.uid] * 5)
            self.assertAlmostEqual(target.hp, .85 * target.stat('max_hp'))

    def test_mittens_blocks_burn_and_wound(self):
        sim = fight('DA_Artifact_Mittens')
        u, enemy = sim.units
        sim.apply_burn(enemy, u, .02, 5)
        self.assertNotIn('burn', u.kernel_state)
        self.assertNotIn('wound', u.status)

    def test_edge_cleanses_debuffs_without_removing_positive_statuses(self):
        for cid, heal in [('DA_EdgeOfNight', .15), ('DA_EdgeOfNightRadiant', 1)]:
            sim = fight(cid, 'DA_Quicksilver')
            u, enemy = sim.units
            immunity = u.status['immune']
            sim.cc(u, 'shred', 10, magnitude=.6)
            sim.apply_burn(enemy, u, .02, 5)
            u.hp = u.stat('max_hp') * .4
            items.on_damaged(sim, u, enemy, 1)
            self.assertEqual(u.status.get('immune'), immunity)
            self.assertNotIn('shred', u.status)
            self.assertNotIn('wound', u.status)
            self.assertNotIn('burn', u.kernel_state)
            self.assertAlmostEqual(u.hp, u.stat('max_hp') * (.4 + .6 * heal))
            sim.cc(u, 'shred', 1, magnitude=.2)
            self.assertEqual(sim.status_strength(u, 'shred', .3), .2)
            hp = u.hp
            while sim.queue and sim.queue[0][0] <= 1:
                sim.t, _, action = heapq.heappop(sim.queue)
                action()
            self.assertEqual(u.hp, hp)

    def test_arcanist_and_classical_trigger_on_specific_events(self):
        sim = fight('DA_Arcanist19_Emblem', 'DA_Virtuosos19_Emblem')
        u, enemy = sim.units
        mana = u.mana
        sim.damage(u, enemy, 5, 'magic', label='attack')
        self.assertNotIn('captivated', enemy.status)
        sim.damage(u, enemy, 5, 'magic', label='ability')
        self.assertEqual(enemy.status['captivated'], 3)
        self.assertEqual(u.mana, mana)
        sim.die(enemy, u)
        self.assertEqual(u.mana, mana + 10)

    def test_juggernaut_and_bodyguard_track_stats_without_drift(self):
        sim = fight('DA_Juggernaut19_Emblem', 'DA_Bodyguard19_Emblem')
        u, enemy = sim.units
        self.assertFalse(sim.cc(u, 'stun', 2, enemy))
        for _ in range(2):
            self.assertAlmostEqual(u.stat('amp'), .05 * u.stat('max_hp') / 1000)
            self.assertAlmostEqual(u.stat('ad'), u.base_ad * (1 + u.stat('armor') * .002))
            self.assertAlmostEqual(u.stat('ap'), 100 + u.stat('mr') * .2)
            for stat in ('max_hp', 'armor', 'mr'):
                sim.buff(u, stat, 20)
            items.tick(sim, u, .05)
            items.tick(sim, u, .05)

    def test_choreographer_uses_front_rows_on_both_teams(self):
        for row in (0, 1, 2, 3):
            board = [spec('DA_Taric19', items=['DA_Choreographer19_Emblem'], pos=[row, 3])]
            sim = Combat([board, board], traits=False)
            for u in sim.units:
                sim.shield(u, 100)
                self.assertEqual(u.shields[-1][1], 125 if row < 2 else 100)
                self.assertAlmostEqual(u.stat('as'), u.base_as * (1 if row < 2 else 1.2))

    def test_frontman_next_attack_every_five_seconds(self):
        sim = fight('DA_Frontman19_Emblem')
        u, enemy = sim.units
        for t in (4.99, 5, 5.2, 9.99, 10):
            sim.t = t
            items.on_attack(sim, u, enemy)
        hits = [e['calculation']['raw'] for e in sim.events if e.get('label') == 'item']
        self.assertEqual(hits, [.12 * u.stat('max_hp')] * 2)

    def test_swiftstriker_stage_and_arrow_scaling(self):
        sim = fight('DA_Swiftstriker19_Emblem')
        u, enemy = sim.units
        for stage in range(1, 8):
            sim.stage = stage
            u._item_hits = [(enemy, .45)]
            items.on_attack(sim, u, enemy)
        hits = [e['calculation']['raw'] for e in sim.events if e.get('label') == 'item']
        self.assertEqual(hits, [.45 * x for x in (12, 12, 22, 33, 42, 50, 50)])

    def test_slayer_missing_hp_and_renegade_crit(self):
        from unittest.mock import patch
        sim = fight('DA_Mosher19_Emblem', 'DA_Renegade19_Emblem')
        u, enemy = sim.units
        self.assertEqual(sim.damage(u, enemy, 100, 'true'), 100)
        enemy.hp = enemy.stat('max_hp') / 2
        self.assertAlmostEqual(sim.damage(u, enemy, 100, 'true'), 120)
        for roll, expected in ((.49, 180), (.5, 140)):
            enemy.hp = enemy.stat('max_hp')
            with patch.object(sim.rng, 'random', side_effect=[0, roll]):
                self.assertAlmostEqual(sim.damage(u, enemy, 100, 'true', label='attack'), expected)
