import unittest
from unittest.mock import patch
from env.combat.engine import Combat, distance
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
