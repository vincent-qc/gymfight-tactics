"""Visible-board calibration and shared geometry regressions."""
import math
import unittest
from types import SimpleNamespace
from env.lib.hex import cube, from_cube, distance, hex_line, neighbors, xy, to_global, to_local
from env.combat.engine import Combat
from env.combat.projectiles import ray_hits, segment_hits
from env.tests.test_combat import spec
from training.compare import compare


class HexCalibrationTests(unittest.TestCase):
    def test_hex_lines_stay_on_board_and_rotate_with_caster(self):
        cells = [(r, c) for r in range(8) for c in range(7)]
        def rotate(p):
            return 7 - p[0], 6 - p[1]

        for a in cells:
            for b in cells:
                path = list(hex_line(0, a, b))
                self.assertEqual((path[0], path[-1]), (a, b))
                self.assertEqual(len(path), distance(a, b) + 1)
                self.assertTrue(all(q in neighbors(p) for p, q in zip(path, path[1:])))
                self.assertEqual(path, list(hex_line(0, b, a))[::-1])
                mirrored = hex_line(1, rotate(a), rotate(b))
                self.assertEqual(path, list(map(rotate, mirrored)))

    def test_visible_frontline_diagonal_is_adjacent(self):
        # K3 source207.75: Kobuko3,4 and Katarina4,3 engage without moving.
        self.assertEqual(distance((3, 4), (4, 3)), 1)
        self.assertIn((3, 4), list(neighbors((4, 3))))
        sim = Combat([[spec('DA_Kobuko19', pos=[0, 4])],
                      [spec('DA_Katarina19', pos=[0, 3])]], traits=False, max_time=1)
        replay = sim.run()
        self.assertFalse(any(e['kind'] == 'move' for e in replay['events']))

    def test_visible_bottom_row_shifts_right(self):
        # Bottom global row0 lies half a hex right of global row1.
        self.assertAlmostEqual(xy((0, 0))[0] - xy((1, 0))[0], .5)
        self.assertAlmostEqual(xy((2, 0))[0] - xy((3, 0))[0], .5)

    def test_all_hexes_round_trip_and_all_edges_have_unit_length(self):
        for r in range(8):
            for c in range(7):
                p = (r, c)
                self.assertEqual(from_cube(cube(p)), p)
                for q in neighbors(p):
                    self.assertEqual(distance(p, q), 1)
                    self.assertIn(p, list(neighbors(q)))
                    self.assertAlmostEqual(math.dist(xy(p), xy(q)), 1)
                team = int(r >= 4)
                self.assertEqual(to_global(team, to_local(team, p)), p)

    def test_rotation_preserves_distances_and_adjacency(self):
        cells = [(r, c) for r in range(8) for c in range(7)]
        rotate = lambda p: (7 - p[0], 6 - p[1])
        for a in cells:
            for b in cells:
                self.assertEqual(distance(a, b), distance(rotate(a), rotate(b)))

    def test_projectile_grazes_are_ordered_by_id_on_both_sides(self):
        for side in (0, 1):
            def orient(r, c):
                return (7 - r, 6 - c) if side else (r, c)

            caster = SimpleNamespace(pos=orient(0, 0))
            a, b = [SimpleNamespace(pos=orient(i, 1), uid=str(i), star=1,
                                    kernel_state={}, status={}) for i in (0, 1)]
            sim = SimpleNamespace(t=0, enemies=lambda _: [b, a])
            self.assertEqual(segment_hits(sim, caster, orient(2, 3), .25), [a, b])
            self.assertEqual(ray_hits(sim, caster, caster.pos, orient(3, 5), width=.25), [a, b])
            self.assertEqual(segment_hits(sim, caster, orient(2, 3), .24999), [])
            a.star = b.star = 2
            self.assertEqual(segment_hits(sim, caster, orient(2, 3), .25), [a, b])

    def test_projectiles_and_comparator_share_calibrated_geometry(self):
        caster = SimpleNamespace(pos=(3, 4))
        blocker = SimpleNamespace(pos=(4, 3), uid='on', star=1, kernel_state={}, status={})
        off_path = SimpleNamespace(pos=(4, 4), uid='off', star=1, kernel_state={}, status={})
        sim = SimpleNamespace(t=0, enemies=lambda _: [off_path, blocker])
        self.assertEqual(segment_hits(sim, caster, (5, 3), .1), [blocker])
        replay = {'snapshots': [{'t': 0, 'units': [{'id': 'x', 'position': [4, 3]}]}]}
        reference = {'snapshots': [{'t': 0, 'units': [{'id': 'x', 'position': [3, 4]}]}]}
        self.assertEqual(compare(replay, reference)['comparisons'][0]['error'], 1)


if __name__ == '__main__':
    unittest.main()
