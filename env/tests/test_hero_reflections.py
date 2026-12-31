"""Rotate identical engagements through 180 degrees, including tied landing cells."""
import unittest

from env.combat.engine import Combat
from env.lib.hex import distance, to_local
from env.tests.test_combat import spec
from env.tests.test_mechanics import advance
from training.loadouts import HEROES


# Hero and ally columns, then enemy positions seen from the hero's side of
# the board (depth behind the opposing front, column), and mixed stat builds.
FORMATIONS = {
    'funnel': (3, 3, [(0, 3), (1, 3), (1, 2), (2, 4)], ['Artifact_InfinityForce']),
    'left_edge': (0, 1, [(0, 0), (1, 1), (0, 2), (3, 5)], ['Artifact_Dawncore', 'Deathblade']),
    'right_edge': (6, 5, [(0, 6), (0, 5), (1, 5), (3, 0)], ['Artifact_Dawncore', 'RabadonsDeathcap']),
    'wide': (2, 4, [(0, 2), (0, 4), (0, 0), (1, 6)], ['HandOfJustice', 'SpearOfShojin']),
    'staggered': (4, 2, [(0, 4), (1, 3), (1, 5), (2, 2)], ['Artifact_InfinityForce', 'BlueBuff']),
    'split': (3, 1, [(0, 2), (1, 3), (0, 5), (1, 5)], ['StrikersFlail', 'HandOfJustice']),
}


class HeroReflections(unittest.TestCase):
    def engage(self, cid, star, layout, side):
        col, ally_col, positions, build = FORMATIONS[layout]
        name = cid[3:-2]
        pick = dict(id=HEROES[cid], state={'kills_before': 4} if name == 'Kennen' else {})
        team = [spec(cid, star, ['DA_' + item for item in build], [1, col]),
                spec('DA_Tibbers19' if name == 'Annie' else 'DA_Taric19', 2, pos=[0, ally_col]),
                spec('DA_Lux19', pos=[3, 4]), spec('DA_Ziggs19', pos=[3, 1])]
        opponents = [spec('DA_Amumu19' if i == 0 else 'DA_Ashe19', 3, pos=[r, 6-c])
                     for i, (r, c) in enumerate(positions)]
        teams, picks = [team, opponents], [[pick], []]
        if side:
            teams.reverse()
            picks.reverse()
        sim = Combat(teams, traits=False, augments=picks, stage=4)
        hero, ally, *_ = sim.living(side)
        foes = sim.living(1-side)
        first = foes[0]
        for u in sim.units:
            u.next_action = 45
            u.stats['crit'] = 0
        rank = star - 1
        ap, ad = hero.stat('ap') / 100, hero.stat('ad') / hero.base_ad
        if name == 'Annie':
            advance(sim, 1)
            sim.execute(first, ally)
            sim.step()
            self.assertNotIn('invulnerable', hero.status)
            ap += .04 * (1.15 if 'RabadonsDeathcap' in build else 1)
        elif name == 'Renekton':
            ally.hp /= 2
            sim.invoke(hero, 'on_tick', sim.dt)
            hero.next_action = 45
            self.assertAlmostEqual(ally.shields[0][1], (200, 300, 600)[rank] * ap)
        elif name == 'Elise':
            first.hp = 1
            foes[1].hp = 1500  # Prefer the damaged target for the follow-up bite.
        elif name == 'Sett':
            first.stats['armor'] = 0
            first.hp = (355, 535, 850)[rank] * (ad + ap) / 2 * (1 + hero.stat('amp')) + 50

        sim.invoke(hero, 'on_cast', first)
        if name == 'Olaf':
            for target in (first, foes[1], first, foes[1]):
                sim.resolve_attack(hero, target, hero.attack_generation)
        advance(sim, 2.5)
        hits = [e for e in sim.events if e['kind'] == 'damage' and e['source'] == hero.uid]
        raw = [e['calculation']['raw'] if 'calculation' in e else e['amount'] for e in hits]
        victims = [e['target'] for e in hits]
        if name == 'Annie':
            self.assertEqual(distance(hero.pos, ally.pos), 1)
            near = [v for v in foes[1:] if distance(first.pos, v.pos) <= 2]
            near.sort(key=lambda v: distance(first.pos, v.pos))
            self.assertEqual(victims, [first.uid] + [v.uid for v in near[:2]])
            self.assertAlmostEqual(raw[0], (190, 285, 475)[rank] * ap)
            for value in raw[1:]:
                self.assertAlmostEqual(value, (60, 90, 145)[rank] * ap)
        elif name == 'Olaf':
            self.assertEqual(victims, [first.uid, foes[1].uid] * 2)
            for value in raw[:3]:
                self.assertAlmostEqual(value, (165, 250, 400)[rank] * (ad + ap) / 2)
            self.assertAlmostEqual(raw[-1], hero.stat('ad'))
        elif name == 'Elise':
            self.assertEqual(victims, [first.uid, foes[1].uid])
            self.assertEqual(distance(hero.pos, foes[1].pos), 1)
            self.assertAlmostEqual(raw[0], (250, 375, 600)[rank] * ap * 1.4)
            self.assertAlmostEqual(raw[1], raw[0] / 2)
        elif name == 'Sett':
            self.assertEqual(victims[:2], [first.uid, first.uid])
            self.assertAlmostEqual(raw[0], (355, 535, 850)[rank] * (ad + ap) / 2)
            self.assertEqual(hits[1]['label'], 'augment_execute')
            self.assertAlmostEqual(hits[1]['amount'], 50)
            for value in raw[2:]:
                self.assertAlmostEqual(value, (100, 150, 240)[rank] * ad)
        elif name == 'Kennen':
            self.assertGreater(len(raw), 0)
            self.assertEqual(len(raw) % 3, 0)
            for i in range(len(raw) // 3):
                self.assertAlmostEqual(raw[i], (25, 35, 60)[rank] * ap)
                j = len(raw) // 3 + 2 * i
                self.assertEqual(victims[j:j+2], [victims[i]] * 2)
                self.assertAlmostEqual(raw[j], (90, 135, 215)[rank] * ap)
                self.assertEqual(raw[j+1], 8)
        elif name == 'Lillia':
            nearby = [v.uid for v in foes if distance(hero.pos, v.pos) <= 1]
            self.assertGreaterEqual(len(nearby), 2)
            self.assertEqual(victims, nearby * 3)
            for i, value in enumerate(raw):
                amount = (20, 30, 45)[rank] if i < len(raw) // 3 else (215, 325, 500)[rank] / 16
                self.assertAlmostEqual(value, amount * ap)
        elif name == 'Renekton':
            self.assertEqual(distance(hero.pos, ally.pos), 1)
            nearby = [v.uid for v in foes if distance(hero.pos, v.pos) <= 3]
            self.assertEqual(victims, nearby + [first.uid] * 6)
            for i, value in enumerate(raw):
                self.assertAlmostEqual(value, ((120, 180, 270) if i < len(raw)-6 else (50, 75, 130))[rank] * ad)
        else:
            self.fail(name)
        targets = {u.uid: i for i, u in enumerate(foes)}
        return (to_local(side, hero.pos),
                [(e['t'], targets[e['target']], e['label'], e['amount'], e['damage_type']) for e in hits])


def mirrored(*args):
    def test(self):
        self.assertEqual(self.engage(*args, 0), self.engage(*args, 1))
    return test


for champion in HEROES:
    for stars in (1, 2, 3):
        for formation in FORMATIONS:
            setattr(HeroReflections, f'test_{champion}_{stars}_{formation}', mirrored(champion, stars, formation))
