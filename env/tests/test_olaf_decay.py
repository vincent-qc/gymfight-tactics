"""Olaf's passive can exhaust his health without an enemy landing a killing blow."""
import unittest

from env.combat.augments import state
from env.combat.engine import Combat


LUDEN = 'DA_Artifact_LudensTempest'
CAPPA = 'DA_Artifact_CappaJuice'


def duel(items=(), augments=()):
    return Combat([
        [{'champion': 'DA_Olaf19', 'position': [0, 0], 'items': list(items)}],
        [{'champion': 'DA_Sett19', 'position': [0, 0]}],
    ], traits=False, augments=[[], list(augments)])


class OlafDecayTests(unittest.TestCase):
    def decay(self, sim):
        olaf, enemy = sim.units
        sim.damage(enemy, olaf, olaf.hp, 'true')
        self.assertTrue(olaf.alive)
        self.assertEqual(olaf.hp, olaf.stat('max_hp'))
        # Advance the passive alone, without further attacks or healing.
        for tick in range(1, 92):
            sim.t = tick * sim.dt
            sim.invoke(olaf, 'on_tick', sim.dt)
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
        deaths = [e for e in sim.events if e['kind'] == 'death']
        self.assertEqual([(e['source'], e['target']) for e in deaths], [(enemy.uid, olaf.uid)])
