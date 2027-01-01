"""Independent arithmetic checks for the concrete source equations."""
import heapq
import unittest
from env.combat.engine import Combat
from env.tests.test_combat import spec


class FormulaTests(unittest.TestCase):
    def duel(self, champion, star=1):
        sim = Combat([[spec(champion, star)], [spec('DA_Sett19')]], traits=False)
        target = sim.units[1]
        target.stats.update(max_hp=50000, armor=0, mr=0, durability=0)
        target.hp = target.stat('max_hp')
        return sim, sim.units[0], target

    def test_star_scaling(self):
        sim, unit, _ = self.duel('DA_Jax19', 3)
        self.assertAlmostEqual(unit.stat('max_hp'), 750 * 1.8 ** 2)
        self.assertAlmostEqual(unit.stat('ad'), 15 * 1.5 ** 2)

    def test_jax_ap_packets_and_damage_heal(self):
        for star, coefficient in ((1, 190), (2, 285), (3, 450)):
            with self.subTest(star=star):
                sim, unit, target = self.duel('DA_Jax19', star)
                unit.stats.update(ap=150, crit=0)
                unit.hp = 100
                before = target.hp
                sim.invoke(unit, 'on_cast', target)
                self.assertAlmostEqual(before - target.hp, coefficient * 1.5)
                self.assertAlmostEqual(unit.hp, 100 + coefficient * 1.5 * .2)

    def test_sett_hybrid_heal_and_two_hp_hits(self):
        sim, unit, target = self.duel('DA_Sett19', 2)
        unit.stats.update(ap=150, crit=0)
        unit.hp = 100
        max_hp = unit.stat('max_hp')
        before = target.hp
        sim.invoke(unit, 'on_cast', target)
        self.assertAlmostEqual(unit.hp, 100 + 210 * 1.5 + .04 * max_hp)
        self.assertAlmostEqual(before - target.hp, .07 * max_hp)
        while sim.queue:
            when, _, callback = heapq.heappop(sim.queue)
            sim.t = when
            callback()
        self.assertAlmostEqual(before - target.hp, 2 * .07 * max_hp)

    def test_olaf_hybrid_attack_heal(self):
        sim, unit, target = self.duel('DA_Olaf19', 2)
        unit.stats['ap'] = 150
        unit.hp = 100
        sim.invoke(unit, 'on_attack', target)
        self.assertAlmostEqual(unit.hp, 100 + 16 * 1.5 + .01 * unit.stat('max_hp'))

    def test_critical_multiplier_and_excess_chance(self):
        sim, unit, target = self.duel('DA_Jax19')
        unit.stats.update(crit=1, crit_mult=1.4)
        self.assertAlmostEqual(sim.damage(unit, target, 100, label='attack'), 140)
        unit.stats['crit'] = 1.4
        self.assertAlmostEqual(sim.damage(unit, target, 100, label='attack'), 160)


class DuelTests(unittest.TestCase):
    """Natural combat against a center tank, with no injected damage or mana."""

    def duel(self, name, star=1, item=None, *, ranged=False, allies=()):
        holder = spec(f'DA_{name}19', star, [item] if item else [], [3 if ranged else 0, 3])
        return Combat([[holder, *allies], [spec('DA_Alistar19')]], stage=4, seed=0)

    def advance(self, sim, until):
        while sim.t < until and sim.living(0) and sim.living(1):
            sim.step()
        self.assertGreaterEqual(sim.t, until)
        return sim.units[0]

    def test_yunara_second_orb(self):
        sim = self.duel('Yunara', 2, ranged=True)
        u = self.advance(sim, 17)
        self.assertEqual(u.casts, 2)
        self.assertEqual(u.champion_state['orb'], 2)
        self.assertAlmostEqual(sim.attack_speed(u), .7)
        self.assertEqual(sim.run()['winner'], 1)

    def test_yunara_rageblade(self):
        sim = self.duel('Yunara', 2, "Guinsoo's Rageblade", ranged=True)
        u = self.advance(sim, 10)
        self.assertAlmostEqual(sim.attack_speed(u), .7 * (1.1 + 10 * .07))
        self.assertEqual(sim.run()['winner'], 0)
        self.assertGreaterEqual(u.casts, 3)

    def test_jhin_rageblade(self):
        sim = self.duel('Jhin', 1, "Guinsoo's Rageblade", ranged=True)
        u = self.advance(sim, 3)
        self.assertAlmostEqual(sim.attack_speed(u), .84)
        self.assertAlmostEqual(u.stat('ad'), 30 * 1.08 * (1 + 3 * .07 * .8))
        notes = [e['calculation']['raw'] for e in sim.events if e['kind'] == 'damage'
                 and e['source'] == u.uid and e['label'] == 'passive']
        self.assertEqual(len(notes), 1 + 2 + 3)
        for amount in notes:
            self.assertAlmostEqual(amount, 25 * 1.08)

    def test_jhin_volley(self):
        sim = self.duel('Jhin', ranged=True)
        self.assertEqual(sim.run()['winner'], 1)
        shots = []
        for event in sim.events:
            if event['kind'] != 'damage' or event['source'] != sim.units[0].uid:
                continue
            if event['label'] == 'attack':
                shots.append([])
            shots[-1].append(event['calculation'])
        self.assertGreaterEqual(len(shots), 16)
        for i, (attack, *notes) in enumerate(shots, 1):
            if i % 4 == 0:
                self.assertEqual(notes.pop()['raw'], 80 + 14)
            self.assertEqual(len(notes), 3 if i > 12 else i % 4)
            for note in notes:
                self.assertEqual(note['critical'], attack['critical'])
                self.assertEqual(note['raw'], 25)

    def test_garen_ascends(self):
        sim = self.duel('Garen', 1, 'Talisman of Ascension')
        u = self.advance(sim, 21.6)
        self.assertEqual(u.stat('max_hp'), 1750)
        self.advance(sim, 22.6)
        self.assertEqual(u.stat('max_hp'), 3500)
        self.assertEqual(sim.run()['winner'], 0)

    def test_olaf_sustain(self):
        sim = self.duel('Olaf', 2, 'Spirit Visage')
        u = self.advance(sim, 32)
        self.assertEqual(u.stat('max_hp'), 1470)
        self.assertGreater(u.hp, u.stat('max_hp') / 2)
        self.assertFalse(any(e['kind'] == 'revive' for e in sim.events))
        self.assertEqual(sim.run()['winner'], 0)

    def test_jax_titans(self):
        sim = self.duel('Jax', 2, "Titan's Resolve")
        u = sim.units[0]
        self.assertAlmostEqual(sim.attack_speed(u), .75 * 1.3)
        self.advance(sim, 16)
        self.assertAlmostEqual(u.stat('max_hp'), 1350 * 1.15)
        self.assertEqual(u.stat('ap'), 150)
        self.assertEqual(sim.run()['winner'], 0)
        self.assertEqual(u.stat('ap'), 150)

    def test_yuumi_shojin(self):
        sim = self.duel('Yuumi', 1, 'Spear of Shojin', ranged=True)
        u = self.advance(sim, .5)
        self.assertEqual(u.attacks, 1)
        self.assertAlmostEqual(u.mana, 7 + 5 + 3 * .5)
        self.advance(sim, 3)
        self.assertGreaterEqual(u.casts, 1)
        self.assertEqual(sim.run()['winner'], 0)

    def stoneplate(self, position, resist):
        sim = self.duel('Amumu', 1, 'Gargoyle Stoneplate', allies=[spec('DA_Ziggs19', pos=position)])
        u = self.advance(sim, 3.1)
        self.assertEqual((u.stat('armor'), u.stat('mr')), (resist, resist))
        self.assertAlmostEqual(u.hp, 1300 - 2 * 60 * 100 / (100 + resist))
        self.assertEqual(sim.run()['winner'], 0)
        self.assertEqual(len(sim.living(0)), 2)

    def test_amumu_isolated(self):
        self.stoneplate([3, 3], 120)

    def test_amumu_adjacent(self):
        self.stoneplate([0, 2], 95)


class PairedItemTests(unittest.TestCase):
    """Change one equipped item while preserving both formations."""

    def fight(self, front, carry, opponent, item, *, tank=False):
        def team(tank_spec, carry_spec, equipment, on_tank=False):
            holder_row = 0 if on_tank else 3
            return [spec(f'DA_{name}19', star, [equipment] if row == holder_row else [], [row, 3])
                    for row, (name, star) in ((0, tank_spec), (3, carry_spec))]

        boards = [team(front, carry, item, tank), team(*opponent)]
        return Combat(boards, stage=4, seed=0, domain_randomization=True)

    def draven(self, item):
        return self.fight(('Braum', 1), ('Draven', 1),
                          (('Kennen', 2), ('Senna', 1), 'Infinity Edge'), item)

    def test_draven_infinity_edge(self):
        sim = self.draven('Infinity Edge')
        carry = sim.units[1]
        self.assertAlmostEqual(carry.stat('crit'), .60)
        self.assertEqual(round(carry.stat('ad')), 65)
        self.assertEqual(sim.run()['winner'], 1)

    def test_draven_deathblade(self):
        sim = self.draven('Deathblade')
        carry = sim.units[1]
        self.assertAlmostEqual(carry.stat('crit'), .25)
        self.assertEqual(round(carry.stat('ad')), 81)
        self.assertEqual(sim.run()['winner'], 1)

    def neeko(self, item):
        return self.fight(('Gragas', 2), ('Neeko', 2),
                          (('Kobuko', 2), ('Lulu', 2), 'Blue Buff'), item)

    def test_neeko_jeweled_gauntlet(self):
        sim = self.neeko('Jeweled Gauntlet')
        carry = sim.units[1]
        self.assertAlmostEqual(carry.stat('crit'), .60)
        self.assertEqual(carry.hp, 900)
        self.assertEqual(sim.run()['winner'], 1)

    def test_neeko_blighting_jewel(self):
        sim = self.neeko('Blighting Jewel')
        carry = sim.units[1]
        self.assertAlmostEqual(carry.stat('crit'), .25)
        other = self.neeko('Jeweled Gauntlet').units[1]
        self.assertEqual(other.stat('ap') - carry.stat('ap'), 15)
        self.assertEqual(sim.run()['winner'], 1)

    def senna(self, item):
        return self.fight(('Kennen', 2), ('Senna', 2),
                          (('Renekton', 2), ('Ashe', 2), "Guinsoo's Rageblade"), item)

    def test_senna_statikk_shiv(self):
        sim = self.senna('Statikk Shiv')
        carry = sim.units[1]
        self.assertAlmostEqual(sim.attack_speed(carry), 1.05)
        self.assertEqual(carry.stat('ap'), 125)
        self.assertEqual(sim.run()['winner'], 0)

    def test_senna_infinity_edge(self):
        sim = self.senna('Infinity Edge')
        carry = sim.units[1]
        self.assertAlmostEqual(sim.attack_speed(carry), .75)
        self.assertAlmostEqual(carry.stat('crit'), .60)
        self.assertEqual(sim.run()['winner'], 0)

    def yuumi(self, item):
        sim = self.fight(('Illaoi', 2), ('Yuumi', 1),
                         (('Leona', 1), ('Kaisa', 2), 'Infinity Edge'), item)
        while sim.t < .5:
            sim.step()
        self.assertEqual(sim.units[1].attacks, 1)
        return sim

    def test_yuumi_shojin_behind_illaoi(self):
        sim = self.yuumi('Spear of Shojin')
        self.assertAlmostEqual(sim.units[1].mana, 7 + 5 + 3 * .5)
        self.assertEqual(sim.run()['winner'], 0)

    def test_yuumi_lich_bane_behind_illaoi(self):
        sim = self.yuumi('Lich Bane')
        self.assertAlmostEqual(sim.units[1].mana, 7 + 2 * .5)
        self.assertAlmostEqual(sim.attack_speed(sim.units[1]), .88)
        self.assertEqual(sim.run()['winner'], 0)

    def nasus(self, item):
        return self.fight(('Nasus', 1), ('Samira', 1),
                          (('Galio', 1), ('Bard', 1), "Guinsoo's Rageblade"), item, tank=True)

    def test_nasus_stoneplate(self):
        sim = self.nasus('Gargoyle Stoneplate')
        tank = sim.units[0]
        self.assertEqual((tank.hp, tank.stat('armor'), tank.stat('mr')), (1050, 90, 90))
        self.assertEqual(sim.run()['winner'], 1)

    def test_nasus_dragons_claw(self):
        sim = self.nasus("Dragon's Claw")
        tank = sim.units[0]
        self.assertAlmostEqual(tank.hp, 950 * 1.09)
        self.assertEqual((tank.stat('armor'), tank.stat('mr')), (45, 105))
        self.assertEqual(sim.run()['winner'], 0)


if __name__ == '__main__':
    unittest.main()
