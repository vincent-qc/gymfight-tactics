import unittest

from env.tests.test_mechanics import advance, attack, damage, fixture


class EncoreTests(unittest.TestCase):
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
