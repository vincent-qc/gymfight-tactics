"""Every kit between an allied Eternal Pact and an opposing Ionic Spark."""
import unittest

from env.combat.engine import CHAMPIONS, Combat
from env.tests.test_champion_interrupts import PASSIVES, advance
from env.tests.test_combat import spec


PACT = 'DA_Artifact_EternalPact'
DAWN = 'DA_Artifact_Dawncore'


def encounter(cid, spark, near=True, lethal=False, free=False):
    # A lower-HP ally competes for the bond. Move the enemy, not the caster,
    # so a Spark outside the aura still observes the very same cast.
    gear = ['DA_Artifact_LichBane', 'DA_Prodigy19_Emblem', 'DA_Manager19_Emblem'] if free else [DAWN]
    allies = [dict(spec('DA_Lux19', items=[PACT], pos=[3, 0]), state={'manager_spotlight': True}),
              spec(cid, 2, gear), spec('DA_Zoe19', pos=[3, 4])]
    enemy = spec('DA_Braum19', 3, [spark], [0 if near else 3, 3])
    opponents = [enemy]
    if free:
        opponents.append(spec('DA_Amumu19', 3, pos=[0, 5]))
    sim = Combat([allies, opponents], seed=17, traits=False, stage=4)
    for unit in sim.units:
        unit.next_action = 45
    owner, bound, _, tank = sim.units[:4]
    bound.pos = (3, 3)  # Isolate range from Evelynn's pre-combat jump.
    if lethal:
        bound.hp = 1  # Allow first low-health transformations before the probe.
    sim.step()
    owner.mana = 0
    bound.mana = bound.stat('max_mana')
    bound.next_action = sim.t
    return sim, owner, bound, tank


class CastReactions(unittest.TestCase):
    def spell(self, cid):
        base = CHAMPIONS[cid]['base_stats']['max_mana']
        price = max(15, base - 10)
        # First hit should use mana actually spent, before the next discount.
        for spark, near, lethal, ratio in [('DA_IonicSpark', False, False, 0),
                                           ('DA_IonicSpark', True, False, 1.5),
                                           ('DA_IonicSparkRadiant', True, True, 3)]:
            with self.subTest(item=spark, in_range=near):
                sim, owner, bound, tank = encounter(cid, spark, near, lethal)
                self.assertEqual(owner.items_state['rules'][PACT]['bound'], bound.uid)
                self.assertEqual(bound.mana, price)
                if lethal:
                    bound.hp = 1
                sim.step()
                cast, = [e for e in sim.events if e['kind'] == 'cast']
                self.assertEqual((cast['source'], cast['mana_spent']), (bound.uid, price))
                self.assertAlmostEqual(bound.stat('max_mana'), max(15, .95 * price))
                reactions = [e for e in sim.events if e['parent_event_id'] == cast['id']]
                grant, = [e for e in reactions if e['kind'] == 'mana' and e['target'] == owner.uid]
                self.assertEqual(grant['amount'], 10)
                hits = [e for e in reactions if e['kind'] == 'damage' and e['source'] == tank.uid]
                self.assertEqual(len(hits), int(near))
                if near:
                    hit, = hits
                    self.assertEqual((hit['target'], hit['damage_type']), (bound.uid, 'magic'))
                    self.assertAlmostEqual(hit['calculation']['raw'], price * ratio)
                    self.assertLess(grant['id'], hit['id'])
                self.assertEqual(bound.alive, not lethal)
                self.assertAlmostEqual(owner.stat('ap'), 175 if lethal else 135)
                self.assertEqual(owner.stat('mana_regen'), 13 if lethal else 3)
                bound.next_action = 45
                advance(sim, 4)
                effects = [e['parent_event_id'] for e in sim.events if e['kind'] == 'cast_effect']
                self.assertEqual(effects, [] if lethal else [cast['id']])

    def passive(self, cid):
        # Ammo cycles and manaless attacks should trigger neither cast reaction.
        sim, owner, bound, tank = encounter(cid, 'DA_IonicSparkRadiant')
        self.assertEqual(bound.stat('max_mana'), CHAMPIONS[cid]['base_stats']['max_mana'])
        advance(sim, 6)
        self.assertGreater(bound.attacks, 0)
        self.assertFalse([e for e in sim.events if e['kind'] == 'cast' or
                          (e['kind'] == 'damage' and e['source'] == tank.uid)])
        self.assertAlmostEqual(owner.mana, 3 * (6 - sim.dt))
        self.assertIn([12, 270], bound.shields)

    def free_cast(self, cid):
        # Both abilities explicitly cast outside the usual mana loop. Only
        # cast effects should fire, with no spend for the enemy Spark.
        sim, owner, bound, tank = encounter(cid, 'DA_IonicSparkRadiant', free=True)
        maximum = bound.stat('max_hp')
        bound.next_action = 45
        if cid == 'DA_Pyke19':
            tank.hp = 1
            sim.step()
        else:
            advance(sim, 4)
        cast, = [e for e in sim.events if e['kind'] == 'cast']
        self.assertEqual((cast['source'], cast['mana_spent']), (bound.uid, 0))
        self.assertEqual([e['parent_event_id'] for e in sim.events if e['kind'] == 'cast_effect'],
                         [cast['id']])
        self.assertEqual(bound.stat('max_hp'), maximum)
        self.assertAlmostEqual(owner.mana, 3 * (sim.t - sim.dt) + 10)
        self.assertFalse([e for e in sim.events if e['kind'] == 'damage' and e['source'] == tank.uid])
        # One empowered auto on the surviving target, or a second enemy if
        # Pyke has already executed the first one.
        if not tank.alive:
            tank = sim.living(1)[0]
        for _ in range(2):
            sim.resolve_attack(bound, tank, bound.attack_generation)
        self.assertEqual([e['calculation']['raw'] for e in sim.events
                          if e.get('label') == 'item' and e['source'] == bound.uid], [375])


def case(cid):
    def test(self):
        if cid == 'DA_Smeech19':
            self.free_cast(cid)
        elif cid in PASSIVES:
            self.passive(cid)
        else:
            self.spell(cid)
            if cid == 'DA_Pyke19':
                self.free_cast(cid)
    return test


for champion in CHAMPIONS:
    setattr(CastReactions, 'test_pact_and_spark_' + champion, case(champion))
