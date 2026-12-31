"""Every kit between an allied Eternal Pact and an opposing Ionic Spark."""
import unittest

from env.combat.engine import CHAMPIONS, Combat
from env.tests.test_champion_interrupts import PASSIVES, advance
from env.tests.test_combat import spec
from env.lib.hex import distance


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


class OpeningReactions(unittest.TestCase):
    def test_aura_entry_applies_before_first_attack_in_either_orientation(self):
        for side in (0, 1):
            for item, key, kind in [('Evenshroud', 'sunder', 'physical'), ('IonicSpark', 'shred', 'magic')]:
                with self.subTest(side=side, item=item):
                    gear = ['DA_' + item, 'DA_Artifact_WitsEnd']
                    boards = [[spec('DA_Taric19', pos=[2, 3], items=gear)], [spec('DA_Taric19')]]
                    sim = Combat(boards if side == 0 else boards[::-1], seed=0)
                    holder, = sim.living(side)
                    enemy, = sim.living(1 - side)
                    self.assertNotIn(key, sim.unit_snapshot(enemy)['status'])
                    advance(sim, .75)
                    hits = [e for e in sim.events if e['source'] == holder.uid and e['kind'] == 'damage'
                            and e['damage_type'] == kind]
                    self.assertTrue(hits)
                    self.assertEqual(hits[0]['calculation']['effective_resistance'], 28)
                    self.assertGreater(sim.unit_snapshot(enemy)['status'][key], sim.t)

    def test_aura_exit_preserves_only_independent_timed_debuffs(self):
        for gear, key in [('DA_EvenshroudRadiant', 'sunder'), ('DA_IonicSparkRadiant', 'shred')]:
            with self.subTest(item=gear):
                sim = Combat([[spec(items=[gear])], [spec()]], traits=False)
                holder, target = sim.units
                holder.next_action = target.next_action = 10
                sim.step()
                self.assertEqual(sim.status_strength(target, key, .3), .3)
                sim.cc(target, key, .2, magnitude=.2)
                self.assertEqual(sim.status_strength(target, key, .3), .3)
                home = holder.pos
                holder.pos = (0, 0)
                sim.step()
                self.assertEqual(sim.status_strength(target, key, .3), .2)
                advance(sim, .3)
                self.assertEqual(sim.status_strength(target, key, .3), 0)
                holder.pos = home
                sim.step()
                self.assertEqual(sim.status_strength(target, key, .3), .3)
                sim.die(holder, target)
                self.assertEqual(sim.status_strength(target, key, .3), 0)

    def test_losing_one_aura_keeps_other_holders_and_timed_shred(self):
        team = [spec(items=['DA_IonicSpark']), spec(items=['DA_IonicSpark'], pos=[0, 2])]
        sim = Combat([team, [spec()]], traits=False)
        first, second, victim = sim.units
        sim.step()
        sim.die(first, victim)
        self.assertEqual(sim.status_strength(victim, 'shred', .3), .3)
        sim.cc(victim, 'shred', .5)
        second.pos = (0, 0)
        self.assertEqual(sim.unit_snapshot(victim)['status']['shred'], .55)
        self.assertEqual(sim.status_strength(victim, 'shred', .3), .3)
        second.next_action = victim.next_action = 2
        advance(sim, .55)
        self.assertNotIn('shred', sim.unit_snapshot(victim)['status'])
        self.assertEqual(sim.status_strength(victim, 'shred', .3), 0)

    def test_briar_dash_removes_both_auras_before_allied_hits(self):
        team = [spec('DA_Briar19', 2, ['DA_IonicSpark', 'DA_Evenshroud']),
                spec('DA_Jhin19', pos=[3, 3], items=['DA_Artifact_WitsEnd'])]
        sim = Combat([team, [spec('DA_Taric19', 3), spec('DA_Senna19', 3, pos=[0, 6])]], seed=0)
        briar, jhin, taric, _ = sim.units
        advance(sim, 3.65)
        self.assertGreater(distance(briar.pos, taric.pos), 2)
        hits = [e for e in sim.events if e['kind'] == 'damage' and e['source'] == jhin.uid
                and e['target'] == taric.uid and e['t'] == sim.t]
        self.assertEqual({e['damage_type'] for e in hits}, {'physical', 'magic'})
        for hit in hits:
            self.assertEqual(hit['calculation']['effective_resistance'], 40)

    def test_timed_aura_applies_before_same_tick_damage(self):
        for gear, debuff in [('DA_IonicSpark', 'shred'), ('DA_Evenshroud', 'sunder')]:
            with self.subTest(gear=gear):
                event = dict(t=.55, unit='1:0', before=[], after=[gear])
                sim = Combat([[spec()], [spec('DA_Braum19')]], item_events=[event])
                target, holder = sim.units
                target.next_action = holder.next_action = 5
                seen = []
                sim.later(.55, lambda: seen.append(target.status.get(debuff)))
                advance(sim, .55)
                self.assertEqual(seen, [1.6])

    def test_aura_and_cast_defense_precede_spark_in_both_team_orders(self):
        for name, reduction in [('Akali_TrueDamage', .30), ('Mordekaiser', .40), ('Zac', .15)]:
            for side in (0, 1):
                with self.subTest(champion=name, side=side):
                    teams = [[spec('DA_' + name + '19')], [spec('DA_Braum19', 3, ['DA_IonicSpark'])]]
                    sim = Combat(teams[::-1] if side else teams, seed=0, traits=False)
                    caster = sim.units[side]
                    caster.mana = caster.stat('max_mana')
                    sim.step()
                    hit, = [e for e in sim.events if e.get('label') == 'item' and e['kind'] == 'damage']
                    self.assertAlmostEqual(hit['calculation']['effective_resistance'], caster.stat('mr') * .7)
                    self.assertAlmostEqual(hit['calculation']['durability_multiplier'], 1 - reduction)

    def test_lethal_spark_prevents_initial_healing(self):
        for name in ('Zac', 'Garen'):
            sim, _, caster, _ = encounter('DA_' + name + '19', 'DA_IonicSparkRadiant', lethal=True)
            caster.hp = 1
            sim.step()
            self.assertFalse(caster.alive)
            self.assertFalse(any(e['kind'] == 'heal' and e['target'] == caster.uid for e in sim.events))
