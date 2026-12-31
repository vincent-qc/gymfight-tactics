"""Emblem ownership across bench swaps, duplicate champions, merges and sales."""
import unittest

from env.combat.engine import Combat
from env.game.engine import Match


# Native one-stars just below a breakpoint, and expected tiers for zero,
# one and two additional points. Keep these independent of the trait resolver.
CASES = {
    "Arcanist": (["Annie"], (0, 2, 2)),
    "Bodyguard": (["Jax"], (0, 2, 2)),
    "Choreographer": (["Garen"], (0, 2, 3)),
    "DemonVision": (["Olaf", "Pyke"], (0, 3, 4)),
    "Frontman": (["Sett"], (0, 2, 2)),
    "GlitterBomb": (["Teemo"], (0, 2, 3)),
    "Heartsteel": (["Sett", "Ezreal"], (1, 3, 3)),
    "Hitmaker": (["Senna"], (0, 2, 2)),
    "Illbeats": (["Braum"], (0, 2, 3)),
    "IonicSpark": (["Lux", "Jinx"], (0, 3, 3)),
    "Jazz": (["Bard"], (0, 2, 3)),
    "Juggernaut": (["Vi"], (0, 2, 2)),
    "KDA": (["Leona", "Lillia"], (0, 3, 3)),
    "Manager": (["Leona"], (0, 2, 3)),
    "Mosher": (["Yasuo"], (0, 2, 2)),
    "OceanSong": (["Ashe", "Graves"], (0, 3, 3)),
    "Pentakill": (["Gnar", "Olaf"], (0, 3, 3)),
    "Prodigy": (["Lux"], (0, 2, 3)),
    "Renegade": (["Pyke"], (0, 2, 3)),
    "Swiftstriker": (["Ashe"], (0, 2, 3)),
    "TrueDamage": (["Ekko", "Senna"], (0, 3, 3)),
    "Virtuosos": (["Vladimir"], (0, 2, 2)),
}
ITEMS = {name: f"DA_{name}19_Emblem" for name in CASES}
ITEMS.update(Illbeats="DA_IllBeats19_Emblem", OceanSong="DA_Oceansong19_Emblem",
             LegacyProdigy="TFT_Emblem_CHANGEME")
HOLDER = "DA_Wukong19"
SECOND = "DA_LeeSin19"


class EmblemTransitions(unittest.TestCase):
    def prepare(self, names):
        self.game = Match(19)
        self.player = self.game.players[0]
        self.player.level = 6
        self.game.sell(self.player, 3)
        self.items = [ITEMS[name] for name in names]
        self.traits = ["Prodigy" if name == "LegacyProdigy" else name for name in names]
        for name in self.traits:
            for native in CASES[name][0]:
                self.place(f"DA_{native}19", len(self.player.board))

    def place(self, cid, slot):
        unit = self.game.acquire(self.player, cid)
        self.game.move_piece(self.player, self.player.slots.index(unit), slot)
        return unit

    def equip(self, slot):
        for item in self.items:
            self.game.add_item(self.player, item)
            self.game.apply(0, dict(type="equip", item=self.player.items.index(item), slot=slot))

    def check_board(self, points, slots):
        p = self.player
        self.assertEqual([s for s, u in p.board if u.items], slots)
        for s in slots:
            self.assertCountEqual(p.slots[s].items, self.items)
        board = self.game.combat_board(p)
        sim = Combat([board, self.game.combat_board(self.game.players[1])])
        units = {u.uid: u for u in sim.living(0)}
        active = self.game.active_traits(p)
        for name in self.traits:
            tid = f"DA_{name}19"
            natives, tiers = CASES[name]
            tier = tiers[points]
            count = len(natives) + points
            self.assertEqual(active.get(tid), count if tier else None)
            if not tier:
                self.assertNotIn(tid, sim.active_traits[0])
                continue
            info = sim.active_traits[0][tid]
            self.assertEqual((info["count"], info["tier"]), (count, tier))
            for i, (s, piece) in enumerate(p.board):
                unit = units[f"0:{i}"]
                self.assertEqual(unit.cid, piece.champion)
                self.assertCountEqual(unit.items, piece.items)
                native = piece.champion in {f"DA_{n}19" for n in natives}
                self.assertEqual(unit.traits_state[tid]["member"], native or s in slots)
        self.game.pool.audit(self.game)

    def bench_swap(self):
        self.place(HOLDER, 27)
        copy = self.game.acquire(self.player, HOLDER)
        bench = self.player.slots.index(copy)
        self.equip(bench)
        self.check_board(0, [])
        self.game.move_piece(self.player, bench, 27)
        self.check_board(1, [27])
        self.game.move_piece(self.player, 27, bench)
        self.assertCountEqual(copy.items, self.items)
        self.check_board(0, [])

    def duplicate(self):
        self.place(HOLDER, 6)
        self.place(HOLDER, 27)
        self.equip(27)
        self.check_board(1, [27])
        self.equip(6)
        self.check_board(1, [6, 27])
        self.game.sell(self.player, 6)
        self.check_board(1, [27])
        for item in self.items:
            self.assertEqual(self.player.items.count(item), 1)

    def merge(self):
        survivor = self.place(HOLDER, 6)
        copy = self.game.acquire(self.player, HOLDER)
        self.equip(self.player.slots.index(copy))
        self.check_board(0, [])
        merged = self.game.acquire(self.player, HOLDER)
        self.assertIs(merged, survivor)
        self.assertEqual(merged.star, 2)
        self.assertFalse(any(u.champion == HOLDER for u in self.player.slots[28:] if u))
        self.check_board(2 if "KDA" in self.traits else 1, [6])

    def distinct_sales(self):
        self.place(HOLDER, 6)
        self.place(SECOND, 27)
        self.equip(6)
        self.equip(27)
        self.check_board(2, [6, 27])
        self.game.sell(self.player, 27)
        self.check_board(1, [6])
        self.game.sell(self.player, 6)
        self.check_board(0, [])
        for item in self.items:
            self.assertEqual(self.player.items.count(item), 2)


def transition_test(names, scenario):
    def test(self):
        self.prepare(names)
        scenario(self)
    test.__name__ = f"test_{'_'.join(names)}_{scenario.__name__}"
    return test


for group in [(name,) for name in ITEMS] + [("Arcanist", "Bodyguard")]:
    for action in (EmblemTransitions.bench_swap, EmblemTransitions.duplicate,
                   EmblemTransitions.merge, EmblemTransitions.distinct_sales):
        method = transition_test(group, action)
        setattr(EmblemTransitions, method.__name__, method)
