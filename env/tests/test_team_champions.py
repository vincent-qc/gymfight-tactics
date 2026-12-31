"""Late-game team fights for champions absent from the standard matchup pools."""
import unittest

from env.combat.engine import Combat
from env.game.engine import Match
from env.game.state import Piece, Player
from training.matchups import board


class TeamChampionTests(unittest.TestCase):
    def setUp(self):
        self.match = Match(19)
        self.player = Player(0, level=9)

    def field(self, slot, name, *items, star=2):
        self.player.slots[slot] = Piece(name, f"DA_{name}19", star, ["DA_" + i for i in items])

    def unlock(self, name):
        cid = f"DA_{name}19"
        self.match.check_unlocks(self.player)
        self.assertNotIn(cid, self.player.unlocked)
        self.match.check_unlocks(self.player, post_combat=True)
        self.assertIn(cid, self.player.unlocked)

    def fight(self, *names):
        team = self.match.combat_board(self.player)
        self.assertEqual(len(team), 9)
        sim = Combat([team, board("Pentakill", size=9)], stage=5, seed=19)
        result = sim.run()
        self.assertFalse(result["truncated"])
        casts = {event["source"] for event in result["events"] if event["kind"] == "cast"}
        for name in names:
            actor = next(u for u in sim.units if u.team == 0 and u.cid == f"DA_{name}19")
            self.assertIn(actor.uid, casts, name)

    def test_jazz_smeech(self):
        self.field(3, "Galio", "WarmogsArmor", "GargoyleStoneplate")
        self.field(1, "KSante")
        self.field(5, "Illaoi")
        self.field(2, "Leona")
        self.field(4, "DrMundo", star=1)
        self.field(21, "Lucian")
        self.field(23, "Zoe")
        self.field(25, "Yuumi")
        self.field(27, "Mel", star=1)
        self.assertGreaterEqual(len(self.match.active_traits(self.player, nonunique=True)), 9)
        self.unlock("Smeech")
        self.field(2, "Smeech", "InfinityEdge", "Bloodthirster", star=1)
        self.fight("Smeech")

    def test_classical_vladimir(self):
        self.field(3, "Nasus", "WarmogsArmor", "GargoyleStoneplate")
        self.field(15, "Katarina")
        self.field(16, "Annie")
        self.field(19, "Galio")
        self.field(21, "Jhin", "InfinityEdge", "LastWhisper")
        self.field(23, "RenataGlasc")
        self.field(25, "Lucian")
        self.field(27, "Bard")
        self.unlock("Vladimir")
        for old in (15, 16, 19):
            self.player.slots[old - 14], self.player.slots[old] = self.player.slots[old], None
        self.field(4, "Vladimir", "HextechGunblade", "JeweledGauntlet", star=1)
        self.fight("Vladimir")

    def test_ionic_spark_tibbers_and_aurora(self):
        self.field(3, "Annie", "WarmogsArmor")
        self.field(1, "Nasus")
        self.field(5, "Shyvana")
        self.field(2, "Elise")
        self.field(21, "Aurora", "SpearOfShojin", "JeweledGauntlet")
        self.field(23, "Lux")
        self.field(25, "Neeko")
        self.field(13, "Briar")
        self.unlock("Tibbers")
        self.field(4, "Tibbers", "GargoyleStoneplate", "DragonsClaw")
        self.fight("Tibbers", "Aurora")
