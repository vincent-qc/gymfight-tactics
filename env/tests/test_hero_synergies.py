"""Opposing hero augments sharing a combat and interacting with equipment."""
import unittest

from env.combat.engine import Combat
from env.tests.test_combat import spec
from env.tests.test_mechanics import advance
from training.loadouts import HEROES


def clash(left, right, left_items=(), right_items=(), allies=()):
    one, two = [f'DA_{name}19' for name in (left, right)]
    sim = Combat([[spec(one, items=list(left_items)), *allies],
                  [spec(two, items=list(right_items))]],
                 augments=[[HEROES[one]], [HEROES[two]]], traits=False, dt=.01)
    for unit in sim.units:
        unit.next_action = 100
        unit.stats['crit'] = 0
    return sim, *sim.units


def hits(sim, source):
    return [e for e in sim.events if e['kind'] == 'damage' and e['source'] == source.uid]


class HeroSynergyTests(unittest.TestCase):
    def test_olaf_axes_trigger_bramble_then_sett_executes_without_revive(self):
        sim, olaf, sett = clash('Olaf', 'Sett', right_items=['DA_BrambleVest'])
        olaf.pos, sett.pos = (3, 3), (3, 4)
        sim.invoke(olaf, 'on_cast', sett)
        for _ in range(3):
            sim.resolve_attack(olaf, sett, olaf.attack_generation)
        self.assertEqual([e['calculation']['raw'] for e in hits(sim, olaf)], [165]*3)
        self.assertEqual([e['calculation']['raw'] for e in hits(sim, sett)], [100])
        olaf.stats['armor'] = 0
        olaf.hp = 355 + olaf.stat('max_hp')*.1
        sim.invoke(sett, 'on_cast', olaf)
        self.assertEqual([e['label'] for e in hits(sim, sett)[1:]], ['ability', 'augment_execute'])
        advance(sim, 4)
        self.assertFalse(olaf.alive)

    def test_elise_cannot_chain_from_tibbers_to_mounted_annie(self):
        sim, annie, bear, elise = clash('Annie', 'Elise', allies=[spec('DA_Tibbers19', pos=[1, 2])])
        elise.pos = (bear.pos[0], bear.pos[1]+1)
        advance(sim, 1.1)
        bear.hp = 1
        sim.invoke(elise, 'on_cast', annie)
        self.assertFalse(bear.alive)
        advance(sim, 2.1)
        self.assertEqual([e['target'] for e in hits(sim, elise)], [bear.uid])
        self.assertIn(annie, sim.nearest(elise))
        sim.invoke(annie, 'on_cast', elise)
        self.assertAlmostEqual(hits(sim, annie)[0]['calculation']['raw'], 190*1.04)

    def test_kennen_lightning_and_lillia_dust_use_opposing_shreds(self):
        sim, kennen, lillia = clash('Kennen', 'Lillia', ['DA_VoidStaff'], ['DA_VoidStaff'])
        kennen.pos, lillia.pos = (3, 3), (3, 4)
        lillia.hp /= 2
        sim.invoke(kennen, 'on_cast', lillia)
        sim.invoke(lillia, 'on_cast', kennen)
        advance(sim, 1.1)
        for hero, victim, label in [(kennen, lillia, 'ability'), (lillia, kennen, 'dot')]:
            opening, followup = hits(sim, hero)
            self.assertEqual(followup['label'], label)
            self.assertAlmostEqual(opening['calculation']['effective_resistance'], victim.stat('mr'))
            self.assertAlmostEqual(followup['calculation']['effective_resistance'], .7*victim.stat('mr'))
        self.assertAlmostEqual(lillia.kernel_state['healing_received'], .18*lillia.damage)

    def test_renekton_sunders_sett_for_the_last_five_hits(self):
        sim, renekton, sett = clash('Renekton', 'Sett', ['DA_LastWhisper'])
        sim.step()
        renekton.next_action = 100
        self.assertEqual(renekton.casts, 1)
        advance(sim, 2)
        packets = hits(sim, renekton)
        self.assertEqual(len(packets), 6)
        for i, hit in enumerate(packets):
            self.assertAlmostEqual(hit['calculation']['effective_resistance'],
                                   sett.stat('armor')*(.7 if i else 1))
        self.assertGreater(packets[1]['amount'], packets[0]['amount'])
