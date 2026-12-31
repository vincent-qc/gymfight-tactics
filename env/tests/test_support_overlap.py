"""Stacking, partial coverage and exclusion for support items on Jazz boards."""
from itertools import product
import unittest

from env.combat.engine import Combat
from training.matchups import board


ITEMS = {
    "chalice": "DA_ChaliceOfPower",
    "randuin": "DA_RanduinsOmen",
    "zeke": "DA_ZekesHerald",
}

# Galio and Sett hold the pair. Bard holds the third item in triple tests.
# Coordinates are local row/column digits, preserving the same layout on both teams.
FORMATIONS = {
    "front_left": "00 01 02 03 04 10 11",
    "back_right": "36 35 34 33 32 26 25",
    "shared_middle": "12 14 10 13 16 03 24",
    "shared_edge": "21 25 23 20 26 11 34",
    "split_centers": "02 05 03 04 00 12 14",
    "even_diagonal": "23 12 13 22 24 32 33",
    "odd_diagonal": "13 24 23 12 14 03 04",
    "even_miss": "23 14 13 24 12 25 11",
    "odd_miss": "13 22 23 12 24 11 25",
    "vertical": "13 23 03 33 14 22 24",
    "sandwich": "03 23 13 12 02 24 33",
    "opposite_corners": "06 30 05 31 16 20 03",
}


def covers(item, source, target):
    row, col = source
    r, c = target
    if item != "randuin":
        return row == r and abs(col - c) <= 2
    # In local coordinates odd rows sit half a column to the right.
    dx = c + (r % 2) / 2 - col - (row % 2) / 2
    return dx * dx + .75 * (r - row) ** 2 <= 1


class SupportOverlap(unittest.TestCase):
    def check_formation(self, formation, items):
        positions = [list(map(int, cell)) for cell in FORMATIONS[formation].split()]
        for side in (0, 1):
            with self.subTest(side=side):
                team = board("Jazz", size=7)
                team[1]["champion"] = "DA_Sett19"
                for spec, position in zip(team, positions):
                    spec.update(position=position, items=[])
                teams = [board("Prodigy", size=7)]
                teams.insert(side, team)
                picks = [[]]
                picks.insert(side, ["DA_Sett19_HeroAugment"])
                control = Combat(teams, stage=3, augments=picks)
                for spec, item in zip(team, items):
                    spec["items"] = [ITEMS[item]]
                sim = Combat(teams, stage=3, augments=picks)
                self.assertIn("augment_hero", sim.units[side * 7 + 1].kernel_state)
                self.assertEqual(len(sim.units), 14)
                for unit, bare in zip(sim.units, control.units):
                    self.assertEqual(unit.uid, bare.uid)
                    slot = int(unit.uid.split(":")[1])
                    allied = unit.team == side
                    hits = [item for source, item in zip(positions, items)
                            if allied and covers(item, source, positions[slot])]
                    hp = 150 if allied and slot < len(items) else 0
                    deltas = {
                        "max_hp": hp,
                        "armor": 40 * hits.count("randuin"),
                        "mr": 40 * hits.count("randuin"),
                        "ap": 25 * hits.count("chalice"),
                        "mana_regen": hits.count("chalice"),
                        "as": .33 * bare.base_as * hits.count("zeke"),
                    }
                    for key in unit.stats.keys() | bare.stats.keys() | deltas.keys():
                        change = unit.stats.get(key, 0) - bare.stats.get(key, 0)
                        self.assertAlmostEqual(change, deltas.get(key, 0), msg=f"{unit.uid} {key}")
                    # Preserve the control's health scaling, including Jazz.
                    scale = bare.stat("max_hp") / bare.stats["max_hp"]
                    self.assertAlmostEqual(unit.hp, bare.hp + scale * hp, msg=unit.uid)
                    self.assertAlmostEqual(unit.hp, unit.stat("max_hp"))

    def test_triple_row(self):
        self.check_formation("shared_middle", ("chalice", "zeke", "randuin"))

    def test_triple_diagonal(self):
        self.check_formation("even_diagonal", ("randuin", "chalice", "zeke"))

    def test_triple_vertical(self):
        self.check_formation("vertical", ("zeke", "randuin", "chalice"))


def pair_test(formation, first, second):
    def test(self):
        self.check_formation(formation, (first, second))

    test.__name__ = f"test_{formation}_{first}_{second}"
    return test


for case in product(FORMATIONS, ITEMS, ITEMS):
    method = pair_test(*case)
    setattr(SupportOverlap, method.__name__, method)
