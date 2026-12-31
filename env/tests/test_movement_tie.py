import unittest
from env.combat.engine import Combat
from env.lib.hex import distance, to_local
from env.tests.test_combat import spec


class PathTests(unittest.TestCase):
    def test_evelynn_rotates_a_tied_back_row_landing(self):
        boards = [[spec('DA_Evelynn19', pos=[0, 0])], [spec('DA_Ashe19', pos=[3, 5])]]
        landings = []
        for side in (0, 1):
            sim = Combat(boards if side == 0 else boards[::-1], traits=False)
            eve, enemy = sim.units[side], sim.units[1-side]
            self.assertEqual(distance(eve.pos, enemy.pos), 1)
            landings.append(to_local(side, eve.pos))
        self.assertEqual(*landings)

    def test_ksante_rechecks_immunity_after_stun_damage(self):
        for gear in ([], ['DA_Artifact_ZhonyasParadox'], ['DA_EdgeOfNight']):
            for side in (0, 1):
                with self.subTest(gear=gear, side=side):
                    boards = [[spec('DA_KSante19', items=['DA_Artifact_HorizonFocus'])],
                              [spec('DA_Taric19', items=gear)]]
                    sim = Combat(boards if side == 0 else boards[::-1], traits=False)
                    caster, target = sim.units[side], sim.units[1-side]
                    target.hp *= .55
                    start = caster.pos, target.pos
                    sim.invoke(caster, 'on_cast', target)
                    self.assertTrue(any(e.get('label') == 'item' for e in sim.events))
                    self.assertEqual(sim.cc_immune(target), 'DA_Artifact_ZhonyasParadox' in gear)
                    self.assertEqual('stun' in target.status, 'DA_EdgeOfNight' not in gear)
                    self.assertEqual(target.pos == start[1], bool(gear))
                    self.assertEqual(caster.pos == start[0], bool(gear))

    def test_shortest_path_tie_and_blocker(self):
        def unit(row, col):
            return dict(champion='DA_Sett19', position=[row,col], star=1, items=[])
        for blockers, expected in [([], (3,3)), ([unit(0,3)], (2,3))]:
            sim = Combat([[unit(1,2), *blockers], [unit(0,2)]], traits=False)
            actor, target = sim.units[0], sim.units[-1]
            sim.move(actor,target)
            self.assertEqual(actor.pos,expected)

    def test_baron_summons_rotate_in_spawn_order(self):
        boards = [[spec('DA_BaronNashor19')], [spec('DA_Alistar19', 3)]]
        placements = []
        for side in (0, 1):
            sim = Combat(boards if not side else boards[::-1])
            sim.invoke(sim.living(side)[0], 'on_cast', sim.living(1-side)[0])
            cells = [to_local(side, u.pos) for u in sim.units[2:]]
            self.assertEqual(len(set(cells)), 9)
            placements.append(cells)
        self.assertEqual(*placements)

    def test_pentakill_ghoul_rotates_when_statue_occupies_victim_hex(self):
        team = [spec(f'DA_{name}19', pos=[0, i]) for i, name in enumerate(('Yorick', 'Olaf', 'Gnar'))]
        statue = dict(id='DA_Classical19_CombatAugment', state={'statue_health_fraction': .5})
        placements = []
        for side in (0, 1):
            boards, bonuses = [team, [spec()]], [[], [statue]]
            if side:
                boards.reverse()
                bonuses.reverse()
            sim = Combat(boards, augments=bonuses)
            victim = sim.living(1-side)[0]
            sim.damage(sim.living(side)[0], victim, 9999, 'true')
            dummy, ghoul = sim.units[-2:]
            self.assertEqual(dummy.pos, victim.pos)
            self.assertEqual(ghoul.cid, 'PentakillGhoul')
            self.assertEqual(distance(ghoul.pos, victim.pos), 1)
            placements.append(to_local(side, ghoul.pos))
        self.assertEqual(*placements)

    def test_mordekaiser_pull_rotates_with_blocked_landing(self):
        boards = [[spec('DA_Mordekaiser19', 2)],
                  [spec('DA_Amumu19', 3), spec('DA_Ashe19', 2, pos=[2, 2])]]
        placements = []
        for side in (0, 1):
            sim = Combat(boards if not side else boards[::-1])
            caster, = sim.living(side)
            blocker, target = sim.living(1-side)
            sim.invoke(caster, 'on_cast', blocker)
            self.assertEqual(distance(caster.pos, target.pos), 1)
            self.assertNotEqual(blocker.pos, target.pos)
            placements.append(to_local(side, target.pos))
        self.assertEqual(*placements)

    def test_mordekaiser_does_not_replace_a_killed_pull_target(self):
        cells = [(0, 3), (0, 4), (1, 3), (1, 4), (3, 3)]
        enemies = [spec('DA_Amumu19', 3, pos=list(p)) for p in cells]
        sim = Combat([[spec('DA_Mordekaiser19', 2)], enemies], traits=False)
        caster, first, _, _, fourth, last = sim.units
        first.hp = 1
        start = last.pos
        sim.invoke(caster, 'on_cast', last)
        self.assertFalse(first.alive)
        self.assertEqual(distance(caster.pos, fourth.pos), 1)
        hits = {e['target']: e['calculation']['raw'] for e in sim.events
                if e['kind'] == 'damage' and e['source'] == caster.uid}
        self.assertEqual(hits[fourth.uid], 1.25 * hits[last.uid])
        self.assertEqual(last.pos, start)

    def test_mordekaiser_drops_targets_that_disappear_on_impact(self):
        sim = Combat([[spec('DA_Mordekaiser19', 2)],
                      [spec('DA_Ashe19', 1, ['DA_EdgeOfNight'], [2, 3])]], traits=False)
        caster, target = sim.units
        target.hp = .41 * target.stat('max_hp')
        start = target.pos
        sim.invoke(caster, 'on_cast', target)
        self.assertGreater(target.status['untargetable'], sim.t)
        self.assertEqual(target.pos, start)

    def test_displacement_and_taunt_respect_immunity_boundaries(self):
        for name in ('Mordekaiser', 'KSante'):
            for time, immune in ((17.95, True), (18, False), (37.95, False), (38, True)):
                with self.subTest(caster=name, time=time):
                    boards = [[spec(f'DA_{name}19'), spec(pos=[0, 0])],
                              [spec('DA_Ashe19', 3, ['DA_Quicksilver'], [1, 3])]]
                    sim = Combat(boards, traits=False)
                    sim.t = time
                    sim.sync_overtime()
                    caster, ally, target = sim.units
                    target.target = ally.uid
                    start, hp = target.pos, target.hp
                    sim.invoke(caster, 'on_cast', target)
                    self.assertLess(target.hp, hp)
                    self.assertEqual(target.pos == start, immune)
                    if name == 'KSante':
                        self.assertEqual(target.target, ally.uid if immune else caster.uid)
                        self.assertEqual('taunted' in target.status, not immune)
