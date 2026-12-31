"""Equip, transfer and native-holder controls for every accepted Set 19 emblem."""
import unittest

from env.combat import traits
from env.combat.engine import CHAMPIONS, Combat
from env.game.engine import Match
from training.matchups import STAGES, board


# Each roster starts one point below the named breakpoint. The last column
# adjusts one champion where the supplied board already sits on a breakpoint.
BREAKPOINTS = {
    "DA_Arcanist19":     ("Hyperpop", 7, 4, {}),
    "DA_Bodyguard19":    ("Heartsteel", 8, 2, {}),
    "DA_Choreographer19": ("Beach Pop", 7, 3, {}),
    "DA_DemonVision19":  ("Slayer", 7, 4, {}),
    "DA_Frontman19":     ("Rock", 8, 2, {}),
    "DA_GlitterBomb19":  ("Hyperpop", 7, 5, {}),
    "DA_Heartsteel19":   ("Heartsteel", 7, 5, {}),
    "DA_Hitmaker19":     ("Jazz", 7, 2, {}),
    "DA_Illbeats19":     ("Jazz", 6, 3, {}),
    "DA_IonicSpark19":   ("Prodigy", 7, 5, {"Ekko": "Shyvana"}),
    "DA_Jazz19":         ("Illbeats", 8, 3, {}),
    "DA_Juggernaut19":   ("K/DA", 8, 2, {}),
    "DA_KDA19":          ("Heartsteel", 8, 3, {}),
    "DA_Manager19":      ("K/DA", 8, 2, {}),
    "DA_Mosher19":       ("Pentakill", 8, 2, {}),
    "DA_OceanSong19":    ("Beach Pop", 7, 5, {"Zoe": "Lux"}),
    "DA_Pentakill19":    ("Slayer", 7, 3, {}),
    "DA_Prodigy19":      ("Prodigy", 7, 5, {}),
    "DA_Renegade19":     ("K/DA", 8, 2, {}),
    "DA_Swiftstriker19": ("Rock", 8, 3, {}),
    "DA_TrueDamage19":   ("True Damage", 7, 5, {}),
    "DA_Virtuosos19":    ("Classical", 7, 4, {"Katarina": "Leona"}),
}
# The item catalog spells two names differently and still accepts a legacy Prodigy ID.
ITEM_NAMES = {"DA_OceanSong19": "DA_Oceansong19", "DA_Illbeats19": "DA_IllBeats19"}
EMBLEMS = {ITEM_NAMES.get(tid, tid) + "_Emblem": tid for tid in BREAKPOINTS}
EMBLEMS["TFT_Emblem_CHANGEME"] = "DA_Prodigy19"
BY_NAME = {v["name"]: cid for cid, v in CHAMPIONS.items()}


def lineup(tid, item):
    name, size, _, replacements = BREAKPOINTS[tid]
    game = Match(19)
    player = game.players[0]
    game.stage, player.level = STAGES[size], size
    game.sell(player, 3)
    for spec in board(name, size=size):
        champion = replacements.get(spec["champion"], spec["champion"])
        cid = BY_NAME.get(champion, champion)
        # K/DA counts stars. Transfer from one-star Sett to two-star Ezreal.
        star = 1 if tid == "DA_KDA19" and champion == "Sett" else spec["star"]
        piece = game.acquire(player, cid, star, items=spec["items"])
        row, col = spec["position"]
        game.move_piece(player, player.slots.index(piece), 7 * row + col)
    game.add_item(player, item)
    player.consumables["remover"] = 2
    return game, player


class TeamEmblemTests(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(traits.EMBLEMS, {item: [tid] for item, tid in EMBLEMS.items()})

    def check_fight(self, game, player, item, tid, slot, count, side, enemy, enemy_size):
        thresholds = [effect["minUnits"] for effect in traits.RESEARCH[tid]["effects"]]
        tier = max((t for t in thresholds if t <= count), default=0)
        self.assertEqual(game.active_traits(player).get(tid), count if tier else None)
        team = game.combat_board(player)
        owner = [s for s, _ in player.board].index(slot)
        self.assertEqual([i for i, u in enumerate(team) if item in u["items"]], [owner])
        teams = [board(enemy, flip=not side, size=enemy_size)]
        teams.insert(side, team)
        sim = Combat(teams, stage=game.stage, seed=enemy_size * 19)
        units = sim.living(side)
        holder = f"{side}:{owner}"
        self.assertEqual([u.uid for u in units if item in u.items], [holder])
        # A native holder still receives the emblem's stats, without an extra trait count.
        self.assertEqual({e["source"] for e in sim.events if e["kind"] == "buff"
                          and e["rule_id"] == f"items.{item}.base_stats" and e["value"]}, {holder})
        if tier:
            active = sim.active_traits[side][tid]
            self.assertEqual((active["count"], active["tier"]), (count, tier))
            for u in units:
                member = u.uid == holder or tid in CHAMPIONS[u.cid]["traits"]
                self.assertEqual(u.traits_state[tid]["member"], member)
        else:
            self.assertNotIn(tid, sim.active_traits[side])
        result = sim.run()
        self.assertFalse(result["truncated"])
        self.assertEqual([(e["count"], e["tier"]) for e in result["events"]
                          if e["kind"] == "trait" and e["team"] == side and e["trait"] == tid],
                         [(count, tier)] if tier else [])
        self.assertEqual(game.combat_board(player), team)
        game.pool.audit(game)

    def check_transfer(self, item):
        tid = EMBLEMS[item]
        game, player = lineup(tid, item)
        target = BREAKPOINTS[tid][2]
        native = [s for s, u in player.board if tid in CHAMPIONS[u.champion]["traits"]]
        recipients = [s for s, u in player.board if s not in native and not u.items]
        self.assertGreaterEqual(len(recipients), 2)
        original = sum(player.slots[s].star if tid == "DA_KDA19" else 1 for s in native)
        self.assertEqual(original, target - 1)
        self.assertIn(target, [row["minUnits"] for row in traits.RESEARCH[tid]["effects"]])
        control = next(s for s in native if len(player.slots[s].items) < 3)
        baseline = game.active_traits(player)
        transferred = target + 1 if tid == "DA_KDA19" else target
        cases = ((recipients[0], target, 0, "Jazz", 6),
                 (recipients[-1], transferred, 1, "Beach Pop", 8),
                 (control, original, 0, "True Damage", 7))
        for slot, count, side, enemy, size in cases:
            game.apply(0, dict(type="equip", item=player.items.index(item), slot=slot))
            with self.subTest(slot=slot, side=side, enemy=enemy):
                self.assertNotIn(item, player.items)
                self.check_fight(game, player, item, tid, slot, count, side, enemy, size)
            if slot != control:
                game.apply(0, dict(type="consumable", consumable="remover", slot=slot))
                self.assertEqual(player.items.count(item), 1)
                self.assertEqual(player.slots[slot].items, [])
                self.assertEqual(game.active_traits(player), baseline)
        self.assertEqual(player.consumables["remover"], 0)


def emblem_test(item):
    def test(self):
        self.check_transfer(item)
    return test


for emblem in EMBLEMS:
    setattr(TeamEmblemTests, "test_" + emblem, emblem_test(emblem))
