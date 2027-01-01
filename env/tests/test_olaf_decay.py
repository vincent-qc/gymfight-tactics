"""Olaf's passive can exhaust his health without an enemy landing a killing blow."""
import unittest

from env.combat.augments import state
from env.combat.engine import Combat


LUDEN = 'DA_Artifact_LudensTempest'
CAPPA = 'DA_Artifact_CappaJuice'


def duel(items=(), augments=(), dt=.05):
    return Combat([
        [{'champion': 'DA_Olaf19', 'position': [0, 0], 'items': list(items)}],
        [{'champion': 'DA_Sett19', 'position': [0, 0]}],
    ], traits=False, augments=[[], list(augments)], dt=dt)


class OlafDecayTests(unittest.TestCase):
    def decay(self, sim):
        olaf, enemy = sim.units
        sim.damage(enemy, olaf, olaf.hp, 'true')
        self.assertTrue(olaf.alive)
        self.assertAlmostEqual(olaf.hp, olaf.stat('max_hp') / 9)
        # Run the recovery queue and drain without any further attacks.
        olaf.next_action = enemy.next_action = 10
        while sim.t < 6.5:
            sim.step()
        self.assertFalse(olaf.alive)

    def test_decay_cannot_trigger_holder_kill_items(self):
        sim = duel([LUDEN, CAPPA])
        olaf, enemy = sim.units
        self.decay(sim)
        self.assertEqual(enemy.hp, enemy.stat('max_hp'))
        self.assertEqual(olaf.items_state['rules'][CAPPA]['hats'], 0)
        deaths = [e for e in sim.events if e['kind'] == 'death']
        self.assertEqual([(e['source'], e['target']) for e in deaths], [(None, olaf.uid)])

    def test_decay_preserves_death_and_assist_effects(self):
        sim = duel(augments=['Healing Orbs', "Challenger's Grace"])
        _, enemy = sim.units
        enemy.hp = 100
        challenger = state(enemy, 'DA_ChallengersGrace')
        initial = challenger['buff'][0]
        self.decay(sim)
        self.assertEqual(enemy.hp, 350)
        self.assertAlmostEqual(challenger['buff'][0], initial + sim.t)

    def test_real_kill_still_grants_a_hat(self):
        sim = duel([CAPPA])
        olaf, enemy = sim.units
        sim.damage(olaf, enemy, enemy.hp, 'true')
        self.assertEqual(olaf.items_state['rules'][CAPPA]['hats'], 1)

    def test_enemy_killing_blow_after_revive_still_counts(self):
        sim = duel()
        olaf, enemy = sim.units
        for _ in range(2):
            sim.damage(enemy, olaf, olaf.hp, 'true')
        while sim.t < 1:
            sim.step()
        self.assertEqual(olaf.hp, 0)
        self.assertFalse(olaf.alive)
        self.assertEqual(sum(e['kind'] == 'revive' for e in sim.events), 1)
        deaths = [e for e in sim.events if e['kind'] == 'death']
        self.assertEqual([(e['source'], e['target']) for e in deaths], [(enemy.uid, olaf.uid)])
