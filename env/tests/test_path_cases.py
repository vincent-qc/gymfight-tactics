"""Shortest chases and target changes on both halves of the combat board."""
from collections import deque
import unittest

from env.combat.engine import Combat


def separation(a, b):
    """Squared center distance in half-hex units on a staggered lattice."""
    dx = 2 * (a[1] - b[1]) - a[0] % 2 + b[0] % 2
    return dx * dx + 3 * (a[0] - b[0]) ** 2


CELLS = {(r, c) for r in range(8) for c in range(7)}
ADJ = {p: {q for q in CELLS if separation(p, q) == 4} for p in CELLS}


def costs(goal, reach, walls):
    # Two one-star radii plus the ranged attack allowance, in half-hex units.
    limit = 4 if reach == 1 else (2 * (reach + .6)) ** 2
    free = CELLS - walls - {goal}
    cost = {p: 0 for p in free if separation(p, goal) <= limit}
    queue = deque(cost)
    while queue:
        p = queue.popleft()
        for q in ADJ[p] & free:
            if q not in cost:
                cost[q] = cost[p] + 1
                queue.append(q)
    return cost


def orient(team, cell):
    r, c = cell
    return (7 - r, 6 - c) if team else cell


def setup(team, reach, allies, enemies):
    def board(cells):
        return [dict(champion='DA_Sett19', position=list(divmod(i, 7)))
                for i in range(len(cells))]

    boards = [board(allies), board(enemies)]
    sim = Combat(boards[::-1] if team else boards, traits=False)
    sim.t = 1
    friends, foes = sim.living(team), sim.living(1 - team)
    for u, cell in zip(friends + foes, allies + enemies):
        u.pos = orient(team, cell)
        u.next_action = 100
    actor = friends[0]
    actor.stats.update(range=reach, max_mana=0)
    actor.next_action = 0
    actor.target = foes[0].uid
    return sim, actor, friends[1:], foes


# Origin, destination, stationary allies. Closed formations lose one blocker
# after the first failed chase, forcing a new route through the opening.
ROUTES = {
    'cross_board': ((0, 0), (7, 6), []),
    'even_row': ((2, 0), (2, 6), [(2, 1), (2, 2), (1, 2)]),
    'odd_row': ((5, 6), (5, 0), [(5, 4), (4, 4), (6, 4), (6, 3)]),
    'left_boundary': ((0, 0), (7, 0), [(2, 0), (2, 1), (3, 2)]),
    'right_boundary': ((1, 6), (7, 6), [(2, 6), (4, 5), (4, 6)]),
    'single_gap': ((0, 3), (7, 3), [(2, c) for c in range(6)]),
    'switchback': ((0, 1), (7, 5), [(1, c) for c in range(5)] +
                   [(3, c) for c in range(2, 7)]),
    'sealed_row': ((0, 4), (7, 4), [(2, c) for c in range(7)]),
    'boxed_corner': ((0, 6), (7, 0), [(0, 5), (1, 6)]),
    'surrounded': ((1, 3), (7, 1), sorted(ADJ[1, 3])),
}


class PathCases(unittest.TestCase):
    def test_mirrored_detours(self):
        for allies, goal, step in [([(1, 0), (1, 1)], (1, 2), (0, 0)),
                                   ([(2, 3), (3, 3), (3, 4)], (4, 3), (2, 2))]:
            for team in (0, 1):
                with self.subTest(team=team, goal=goal):
                    sim, actor, _, _ = setup(team, 1, allies, [goal])
                    sim.step()
                    self.assertEqual(actor.pos, orient(team, step))

    def chase(self, team, reach, layout):
        origin, goal, walls = ROUTES[layout]
        sim, actor, blockers, (target,) = setup(team, reach, [origin] + walls, [goal])
        fixed = [u.pos for u in blockers]
        cost = costs(target.pos, reach, set(fixed))
        if layout in ('sealed_row', 'boxed_corner', 'surrounded'):
            self.assertNotIn(actor.pos, cost)
            start = actor.pos
            sim.step()
            self.assertEqual(actor.pos, start)
            self.assertFalse(any(e['kind'] in ('move', 'attack_start') for e in sim.events))
            blockers[0].alive = False
            blockers[0].hp = 0
            cost = costs(target.pos, reach, set(fixed[1:]))
            sim.t = actor.next_action

        self.assertGreater(cost[actor.pos], 0)
        for remaining in range(cost[actor.pos], 0, -1):
            old = actor.pos
            options = [p for p in ADJ[old] if cost.get(p) == remaining - 1]
            mark = len(sim.events)
            sim.step()
            self.assertIn(actor.pos, options)
            self.assertEqual(separation(actor.pos, target.pos),
                             min(separation(p, target.pos) for p in options))
            moves = [e for e in sim.events[mark:] if e['kind'] == 'move']
            self.assertEqual([(e['source'], e['previous'], e['position']) for e in moves],
                             [(actor.uid, list(old), list(actor.pos))])
            self.assertAlmostEqual(actor.next_action, sim.t + .25)
            self.assertEqual([u.pos for u in blockers], fixed)
            sim.t = actor.next_action
        landing = actor.pos
        sim.step()
        self.assertEqual(actor.pos, landing)
        self.assertEqual([e['target'] for e in sim.events if e['kind'] == 'attack_start'],
                         [target.uid])

    def acquire(self, team, scenario, layout):
        reach, start, far, close, alternate = layout
        firing = costs(start, reach, set())
        self.assertGreater(firing[far], 0)
        self.assertEqual(firing[close], 0)
        self.assertEqual(firing[alternate], 0)
        sim, actor, _, (old, new) = setup(team, reach, [start], [far, close])
        actor.action_kind = 'move'
        expected, reason = new, None
        if scenario == 'after_move':
            reason = 'after_move'
        elif scenario == 'before_chase':
            actor.action_kind = 'attack'
            reason = 'in_range_before_chase'
        elif scenario == 'keep_incumbent':
            old.pos = orient(team, alternate)
            new.star = 3
            self.assertIs(sim.nearest(actor, role_priority=True)[0], new)
            expected = old
        elif scenario == 'swap_positions':
            old.pos, new.pos = new.pos, old.pos
            expected = old
        else:
            old.pos = orient(team, alternate)
            if scenario == 'dead':
                old.alive, old.hp = False, 0
            elif scenario == 'hidden':
                old.status['untargetable'] = 2
            elif scenario == 'attack_hidden':
                old.status['attack_untargetable'] = 2
                self.assertIn(old, sim.nearest(actor))
                self.assertNotIn(old, sim.nearest(actor, for_attack=True))
            elif scenario == 'expires_on_tick':
                old.status['untargetable'] = sim.t + sim.dt
                self.assertNotIn(old, sim.nearest(actor))
                expected = old
        sim.step()
        self.assertEqual(actor.target, expected.uid)
        self.assertFalse(any(e['kind'] == 'move' for e in sim.events))
        self.assertEqual([(e['source'], e['target']) for e in sim.events
                          if e['kind'] == 'attack_start'], [(actor.uid, expected.uid)])
        changes = [(e['previous_target'], e['target'], e['reason'])
                   for e in sim.events if e['kind'] == 'retarget']
        self.assertEqual(changes, [(old.uid, new.uid, reason)] if reason else [])


# Range, actor, out-of-range incumbent, challenger, reachable incumbent.
# Last layout puts the incumbent five graph edges away but within ranged reach.
DUELS = {
    'corner': (1, (0, 0), (7, 6), (0, 1), (1, 1)),
    'frontline': (1, (3, 3), (6, 3), (4, 2), (4, 3)),
    'flank': (2, (2, 6), (2, 3), (1, 6), (2, 4)),
    'backline': (3, (1, 3), (5, 4), (3, 3), (4, 3)),
    'diagonal': (4, (7, 5), (3, 1), (5, 3), (3, 2)),
}


def register(name, check, *args):
    def test(self):
        check(self, *args)
    test.__name__ = name
    setattr(PathCases, name, test)


for side in (0, 1):
    for route in ROUTES:
        for attack_range in (1, 2, 3, 4):
            register(f'test_{route}_range{attack_range}_team{side}',
                     PathCases.chase, side, attack_range, route)
    for duel, positions in DUELS.items():
        for state in ('after_move', 'before_chase', 'keep_incumbent', 'swap_positions',
                      'dead', 'hidden', 'attack_hidden', 'expires_on_tick'):
            register(f'test_{duel}_{state}_team{side}', PathCases.acquire, side, state, positions)
