"""Artifact triggers with independent expectations from the pinned 19.2 item data."""
import unittest

from env.combat.engine import Combat, distance
from env.tests.test_combat import spec


def fight(team):
    enemies = [spec(pos=[0, 3]), spec('DA_Elise19', pos=[3, 3]), spec('DA_Lux19', pos=[3, 0])]
    sim = Combat([team, enemies], traits=False)
    for unit in sim.units:
        unit.next_action = 45  # Isolate triggered effects from ordinary attacks.
    return sim


def cast(sim, caster):
    caster.mana = caster.stat('max_mana')
    caster.next_action = 0
    sim.step()
    caster.next_action = 45


def advance(sim, until):
    while sim.t < until:
        sim.step()


class ArtifactCasts(unittest.TestCase):
    def test_pact_ties_use_local_hex_on_both_sides(self):
        pact = 'DA_Artifact_EternalPact'
        for side in (0, 1):
            for cols in ((1, 5), (5, 1)):
                boards = [[spec()], [spec()]]
                boards[side] = [spec('DA_19_Ahri', items=[pact], pos=[3, 3]),
                                *(spec(pos=[0, col]) for col in cols)]
                holder, first, second = Combat(boards, traits=False).living(side)
                expected = first if cols[0] == 1 else second
                self.assertEqual(holder.items_state['rules'][pact]['bound'], expected.uid)

    def test_pact_binds_after_ally_health_items_regardless_of_order(self):
        pact = 'DA_Artifact_EternalPact'
        ahri = spec('DA_19_Ahri', items=[pact], pos=[3, 3])
        taric = spec('DA_Taric19', items=['DA_WarmogsArmor'])
        sett = spec(pos=[0, 2])
        for team in ([ahri, taric, sett], [sett, taric, ahri]):
            with self.subTest(first=team[0]['champion']):
                sim = fight(team)
                allies = {u.cid: u for u in sim.living(0)}
                holder, tank, other = (allies[row['champion']] for row in (ahri, taric, sett))
                self.assertAlmostEqual(tank.stat('max_hp'), 1475)
                self.assertEqual(other.stat('max_hp'), 910)
                self.assertEqual(holder.items_state['rules'][pact]['bound'], tank.uid)
                advance(sim, 6)
                self.assertEqual(tank.shields, [[12, 270]])
                self.assertFalse(other.shields)
                holder.mana = 0
                cast(sim, tank)
                regen = holder.stat('mana_regen')
                self.assertAlmostEqual(holder.mana, 10 + regen * sim.dt)
                sim.damage(sim.living(1)[0], tank, 5000, 'true')
                self.assertFalse(tank.alive)
                self.assertEqual(holder.stat('ap'), 175)
                self.assertEqual(holder.stat('mana_regen'), regen + 10)

    def test_manazane_first_cast_only(self):
        # Amumu's short lock ends before the first tick and his 120 mana cap allows all 50.
        sim = fight([spec('DA_Amumu19', items=['DA_Artifact_Manazane']), spec('DA_19_Ahri', pos=[3, 3])])
        holder = sim.units[0]
        cast(sim, holder)
        advance(sim, 5.05)
        first = holder.mana
        cast(sim, holder)
        advance(sim, 10.1)
        self.assertEqual(holder.casts, 2)
        self.assertAlmostEqual(first - holder.mana, 110)
        ticks = [e for e in sim.events if e['kind'] == 'mana' and e['reason'] == 'effect'
                 and e['target'] == holder.uid]
        self.assertEqual(len(ticks), 50)
        for i, event in enumerate(ticks, 1):
            self.assertAlmostEqual(event['t'], sim.dt + i / 10)
            self.assertAlmostEqual(event['amount'], 2.2)

    def test_horizon_focus_only_on_successful_stun(self):
        sim = fight([spec('DA_Braum19', items=['DA_Artifact_HorizonFocus'])])
        holder, front, back, _ = sim.units
        back.status['immune'] = 5
        self.assertFalse(sim.cc(back, 'stun', 1, source=holder))
        cast(sim, holder)
        advance(sim, 2)
        hits = [e for e in sim.events if e.get('label') == 'item']
        self.assertEqual([(e['target'], e['damage_type']) for e in hits], [(front.uid, 'magic')])
        self.assertAlmostEqual(hits[0]['calculation']['raw'], .30 * front.stat('max_hp'))

    def test_void_gauntlet_stores_whole_seconds_with_cap_and_splits_within_four(self):
        for t, seconds in ((3.95, 3), (25, 24)):
            sim = fight([spec('DA_Taric19', items=['DA_Artifact_VoidGauntlet'])])
            holder, front, back, far = sim.units
            self.assertEqual([distance(holder.pos, v.pos) for v in (front, back, far)], [1, 4, 5])
            advance(sim, t)
            sim.damage(front, holder, 5000, 'true')
            hits = [e for e in sim.events if e.get('label') == 'item']
            self.assertCountEqual([e['target'] for e in hits], [front.uid, back.uid])
            for hit in hits:
                self.assertEqual(hit['damage_type'], 'magic')
                self.assertAlmostEqual(hit['calculation']['raw'], 1000 * (.30 + seconds * .025) / 2)

    def test_talisman_at_twenty_two_seconds(self):
        sim = fight([spec('DA_Taric19', items=['DA_Item_Artifact_TalismanOfAscension'])])
        holder = sim.units[0]
        advance(sim, 21.95)
        self.assertEqual(holder.stat('max_hp'), 1150)
        regen = holder.stat('mana_regen')
        self.assertEqual(holder.stat('amp'), 0)
        sim.step()
        self.assertEqual(holder.stat('max_hp'), 2300)
        self.assertEqual(holder.hp, 2300)
        self.assertEqual(holder.stat('mana_regen'), regen + 12)
        self.assertAlmostEqual(holder.stat('amp'), 1.2)
