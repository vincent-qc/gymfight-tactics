import unittest
from unittest.mock import patch
from env.combat.engine import Combat, distance
from env.lib.hex import to_local
from env.tests.test_combat import spec


def fight(item):
    s = Combat([[spec('DA_Taric19', items=[item])],
                [spec(pos=[0, 3]), spec(pos=[0, 4]), spec(pos=[0, 5])]], traits=False)
    u, a, b, c = s.units
    u.pos, a.pos, b.pos, c.pos = (3, 3), (4, 3), (5, 3), (7, 0)
    for enemy in (a, b, c):
        enemy.next_action = 10
    return s, u, a, b, c


class ArtifactTargets(unittest.TestCase):
    def test_queued_effects_use_current_gargoyle_resists_after_fishbones_switch(self):
        for item, foe, deadline in [('LightshieldCrest', 'RenataGlasc', 6), ('AegisOfDusk', 'Jhin', 2.5)]:
            with self.subTest(item=item):
                gear = ['DA_GargoyleStoneplate', 'DA_Artifact_' + item]
                sim = Combat([[spec('DA_Taric19', items=gear), spec('DA_Ashe19', pos=[1, 3])],
                              [spec('DA_' + foe + '19', items=['Fishbones'], pos=[0, 2])]],
                             seed=1, traits=False)
                holder, ally, enemy = sim.units
                while sim.t < deadline - sim.dt:
                    sim.step()
                self.assertEqual(enemy.current_target, ally.uid)
                sim.step()
                events = [e for e in sim.events if e['t'] == deadline]
                if item == 'LightshieldCrest':
                    shields = [e['amount'] for e in events if e['kind'] == 'shield' and e['source'] == ally.uid]
                    self.assertEqual(shields, [.7 * (120 + 120)])
                else:
                    hits = [e['calculation']['raw'] for e in events
                            if e.get('label') == 'item' and e['source'] == holder.uid]
                    self.assertEqual(hits, [.18 * (135 + 3)])

    def test_gargoyle_counts_the_enemy_selected_by_fishbones(self):
        boards = [[spec('DA_Senna19', items=['Fishbones'])],
                  [spec('DA_Taric19', items=['DA_GargoyleStoneplate'], pos=[0, col])
                   for col in (3, 1)]]
        sim = Combat(boards, traits=False)
        attacker, near, far = sim.units
        near.next_action = far.next_action = 10
        attacker.stats['crit'] = 0
        self.assertEqual(attacker.target, near.uid)
        with patch.object(sim.rng, 'choice', return_value=far):
            while not attacker.attacks and sim.t < 1:
                sim.step()
        self.assertEqual(attacker.attacks, 1)
        self.assertEqual(near.hp, near.stat('max_hp'))
        self.assertAlmostEqual(far.stat('max_hp') - far.hp, attacker.stat('ad') / 1.75)
        self.assertEqual(far.stat('armor'), near.stat('armor') + 10)
        self.assertEqual(far.stat('mr'), near.stat('mr') + 10)
        self.assertEqual(attacker.snapshot()['target'], far.uid)
        attacker.mana = attacker.stat('max_mana')
        while not attacker.casts and sim.t < 2:
            sim.step()
        self.assertEqual([e['target'] for e in sim.events if e['kind'] == 'cast'], [near.uid])
        self.assertEqual(attacker.snapshot()['target'], near.uid)

    def test_cancelled_fishbones_windup_releases_the_random_target(self):
        sim, attacker, near, far, _ = fight('Fishbones')
        attacker.target = near.uid
        with patch.object(sim.rng, 'choice', return_value=far):
            sim.step()
        self.assertEqual(attacker.snapshot()['target'], far.uid)
        sim.cc(attacker, 'disarm', 1)
        self.assertEqual(attacker.snapshot()['target'], near.uid)

    def test_indomitable_pull_rotates_with_holder(self):
        boards = [[spec('DA_Taric19', pos=[0, 3], items=['The Indomitable'])],
                  [spec(pos=[1, 3])]]
        landings = []
        for side in (0, 1):
            sim = Combat(boards if side == 0 else boards[::-1], traits=False)
            holder, target = sim.units[side], sim.units[1-side]
            sim.pull_on_acquisition(holder, target)
            self.assertEqual(distance(holder.pos, target.pos), 1)
            landings.append(to_local(side, target.pos))
        self.assertEqual(landings[0], landings[1])

    def test_fishbones_filters_then_rolls_at_attack_start(self):
        s, u, a, b, c = fight('Fishbones')
        with patch.object(s.rng, 'choice', side_effect=lambda options: options[-1]) as roll, \
                patch('env.combat.timing.begin_attack') as attack:
            u.attack_ready_at = 1
            s.step()
            roll.assert_not_called()
            u.attack_ready_at = 0
            s.step()
            roll.assert_called_once_with([a, b])
            attack.assert_called_with(s, u, b)
            b.status['attack_untargetable'] = 5
            s.step()
            attack.assert_called_with(s, u, a)

    def test_indomitable_pulls_once_on_acquisition(self):
        s, u, a, b, c = fight('The Indomitable')
        a.pos = (6, 0)
        u.target = b.uid
        s.step()
        self.assertEqual(u.pos, (3, 3))
        self.assertEqual(distance(u.pos, b.pos), 1)
        b.pos = (5, 3)
        u.next_action = 0
        s.step()
        self.assertEqual(b.pos, (5, 3))

    def test_indomitable_respects_immunity(self):
        s, u, a, b, c = fight('The Indomitable')
        a.pos = (6, 0)
        u.target = b.uid
        b.status['immune'] = 5
        s.step()
        self.assertEqual(b.pos, (5, 3))
