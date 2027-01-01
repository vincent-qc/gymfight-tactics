import unittest

from env.combat.engine import Combat
from env.tests.test_combat import spec
from env.tests.test_mechanics import advance, attack, damage, fixture


class EncoreTests(unittest.TestCase):
    def test_varus_repeats_around_a_new_target_only_after_a_lethal_volley(self):
        cases = [
            (False, True, [[275], [137.5], [], [137.5]]),
            (True, False, [[275, 68.75], [137.5, 34.375], [], [137.5, 34.375]]),
            (True, True, [[275], [137.5, 68.75], [34.375], [137.5]]),
        ]
        for encore, lethal, expected in cases:
            with self.subTest(encore=encore, lethal=lethal):
                allies = ['Varus', 'Ezreal'] if encore else ['Varus']
                sim, varus, victims = fixture(allies, [(1, 2), (2, 1), (2, 0), (1, 3)], traits=True)
                varus.pos = (6, 3)
                primary, nearest, beyond, _ = victims
                if lethal:
                    primary.hp = 1
                sim.invoke(varus, 'on_cast', primary)
                self.assertEqual(primary.alive, not lethal)
                self.assertEqual([damage(sim, v) for v in victims], expected)
                self.assertEqual(sim.status_strength(beyond, 'slow', 0), .2 if encore and lethal else 0)
                self.assertEqual(len(nearest.kernel_state['status_effects']['slow']), 1)

    def test_varus_has_no_repeat_target_after_wiping_the_group(self):
        sim, varus, victims = fixture(['Varus', 'Ezreal'], [(3, 2), (3, 3)], traits=True)
        for victim in victims:
            victim.hp = 1
        sim.invoke(varus, 'on_cast', victims[0])
        self.assertFalse(sim.enemies(varus))
        self.assertEqual([damage(sim, v) for v in victims], [[275], [137.5]])

    def test_neeko_confetti_grant_matches_the_next_round_with_the_same_gear(self):
        for gear in ([], ['DA_Component_NeedlesslyLargeRod'], ['DA_RabadonsDeathcap']):
            for encore in (False, True):
                with self.subTest(gear=gear, encore=encore):
                    carry = dict(spec('DA_Neeko19', items=gear), state={'permanent_ap_percent': .03})
                    allies = [carry, spec('DA_Ezreal19', pos=[3, 0])] if encore else [carry]
                    boards = [allies, [spec('DA_Ashe19')]]
                    sim = Combat(boards)
                    neeko, victim = sim.units[0], sim.units[-1]
                    victim.hp = 1
                    sim.invoke(neeko, 'on_cast', victim)
                    self.assertFalse(victim.alive)
                    saved = neeko.champion_state['permanent_ap_percent']
                    self.assertAlmostEqual(saved, .04)
                    carry['state'] = {'permanent_ap_percent': saved}
                    self.assertAlmostEqual(neeko.stat('ap'), Combat(boards).units[0].stat('ap'))

    def test_lucian_retargets_both_shots_when_his_target_dies_during_windup(self):
        for friend, packets in (('Jax', [98, 98]), ('Ezreal', [98, 24.5, 98, 24.5])):
            with self.subTest(friend=friend):
                sim, lucian, (first, second) = fixture(['Lucian', friend], [(3, 2), (3, 3)], traits=True)
                lucian.mana = lucian.stat('max_mana')
                lucian.next_action = 0
                sim.step()
                self.assertEqual([e['target'] for e in sim.events if e['kind'] == 'cast'], [first.uid])
                sim.die(first, sim.units[1])
                advance(sim, 1)
                self.assertEqual(damage(sim, second, 'ability'), packets)

    def test_tiers_and_projectiles(self):
        for name, hits in [('Neeko', 3), ('Varus', 1), ('Lucian', 2), ('Taliyah', 3),
                           ('Ezreal', 1), ('Yuumi', 1)]:
            for count, scale in [(1, 0), (2, .25), (4, .5)]:
                with self.subTest(name=name, count=count):
                    allies = [name] + [n for n in ('Neeko', 'Varus', 'Lucian', 'Yuumi')
                                       if n != name][:count-1]
                    sim, u, (v, other) = fixture(allies, [(3, 2), (3, 3)], traits=True)
                    sim.invoke(u, 'on_cast', v)
                    advance(sim, 1)
                    packets = damage(sim, v)
                    self.assertEqual(len(packets), hits * (2 if scale else 1))
                    if scale:
                        self.assertAlmostEqual(packets[1], packets[0] * scale, places=3)
                        if name in ('Varus', 'Ezreal'):
                            splash = damage(sim, other)
                            self.assertAlmostEqual(splash[1], splash[0] * scale, places=3)
                        if name == 'Yuumi':
                            self.assertEqual(u.champion_state['discs:' + v.uid], packets)

    def test_wave_is_not_projectile(self):
        sim, u, (v,) = fixture(['Taliyah', 'Varus'], [(3, 2)], traits=True)
        u.casts = 3
        sim.invoke(u, 'on_cast', v)
        self.assertEqual(len(damage(sim, v)), 1)

    def test_violin_only(self):
        sim, u, (v,) = fixture(['Jhin', 'Varus'], [(3, 2)], traits=True)
        attack(sim, u, v)
        self.assertEqual(len(damage(sim, v, 'attack')), 1)
        first, repeat = damage(sim, v, 'passive')
        self.assertAlmostEqual(repeat, first * .25)
