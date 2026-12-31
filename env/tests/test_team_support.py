"""Matched equipment controls on early, midgame and late boards."""
import unittest

from env.combat.engine import Combat
from env.game.state import COMPONENTS, ITEMS
from training.matchups import STAGES, board


SUPPORT = {cid for cid, row in ITEMS.items() if row["category_source"] == "support"}

# Named slots are independent of the combat engine's distance function.
# size, side, allies, enemy, bonus, holder, row aura slots, adjacent aura slots
CASES = (
    (5, 0, "Jazz", "Prodigy", "Healing Orbs", 0, {0, 1}, {0}),
    (7, 1, "Classical", "Beach Pop", "DA_Ascension", 4, {3, 4, 5}, {4, 5}),
    (9, 0, "Gu Feng", "K/DA", "Boxing Lessons", 2, {0, 2, 3}, {1, 2, 3}),
)
COMPONENT_STATS = {
    "BFSword": {"ad": .10},
    "ChainVest": {"armor": 20},
    "FryingPan": {},
    "GiantsBelt": {"max_hp": 150},
    "NeedlesslyLargeRod": {"ap": 10},
    "NegatronCloak": {"mr": 20},
    "RecurveBow": {"as": .10},
    "SparringGloves": {"crit": .20},
    "Spatula": {},
    "TearOfTheGoddess": {"mana_regen": 1},
}
AURAS = {
    "ChaliceOfPower": {"ap": 25, "mana_regen": 1},
    "RanduinsOmen": {"armor": 40, "mr": 40},
    "ZekesHerald": {"as": .33},
    # Only the portal's health is pinned. Voidspawn stats remain unresolved.
    "ZZRotPortal": {},
}


def combat(case, item=None):
    size, side, allies, enemy, bonus, slot, _, _ = case
    team = board(allies, size=size)
    if size == 7:
        for unit, col in zip(team[3:], (0, 2, 3, 5)):
            unit["position"] = [3, col]
    if size == 9:
        # One adjacent ally off-row, same-row allies one, two and three hexes away.
        for unit, pos in zip(team, ([0, 1], [1, 3], [0, 3], [0, 4], [0, 6])):
            unit["position"] = pos
    team[slot]["items"] = [item] if item else []
    boards = [board(enemy, flip=True, size=size)]
    boards.insert(side, team)
    picks = [["Group Hug"]]
    picks.insert(side, [bonus])
    return Combat(boards, seed=190 + size, stage=STAGES[size], augments=picks)


class TeamSupportTests(unittest.TestCase):
    def check_item(self, case, control, cid, grants, recipients):
        size, side, _, _, _, slot, _, _ = case
        sim = combat(case, cid)
        holder = sim.units[side * size + slot]
        self.assertIn(cid, holder.items)
        for unit, bare in zip(sim.units, control.units):
            self.assertEqual(unit.uid, bare.uid)
            expected = dict(grants) if unit.uid in recipients else {}
            if unit is holder and cid in SUPPORT:
                expected["max_hp"] = 150
            # Compare flat stats before trait multipliers (especially Jazz HP).
            scale = {"ad": bare.base_ad, "as": bare.base_as}
            for key in bare.stats.keys() | unit.stats.keys():
                delta = unit.stats.get(key, 0) - bare.stats.get(key, 0)
                self.assertAlmostEqual(delta, expected.get(key, 0) * scale.get(key, 1),
                                       msg=f"{unit.uid} {unit.cid} {key}")
        self.assertAlmostEqual(holder.hp, holder.stat("max_hp"))
        replay = sim.run()
        self.assertFalse(replay["truncated"])
        self.assertGreater(holder.attacks + holder.casts, 0)

    def test_support(self):
        self.assertEqual({"DA_" + name for name in AURAS}, SUPPORT)
        for case in CASES:
            size, side, _, _, _, _, row, adjacent = case
            control = combat(case)
            for name, grants in AURAS.items():
                with self.subTest(item=name, size=size):
                    slots = adjacent if name == "RanduinsOmen" else row
                    self.check_item(case, control, "DA_" + name, grants,
                                    {f"{side}:{i}" for i in slots})

    def test_components(self):
        self.assertCountEqual(["DA_Component_" + name for name in COMPONENT_STATS], COMPONENTS)
        for case in CASES:
            size, side, _, _, _, slot, _, _ = case
            control = combat(case)
            for name, grants in COMPONENT_STATS.items():
                with self.subTest(item=name, size=size):
                    self.check_item(case, control, "DA_Component_" + name, grants, {f"{side}:{slot}"})
