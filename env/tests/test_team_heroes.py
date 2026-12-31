"""Hero replacements in full, trait-enabled team fights."""
import unittest

from env.combat.engine import Combat
from training.loadouts import HEROES
from training.matchups import STAGES, board


# Level, allies, opponents, hero stars, allied augment, opposing augment.
MATCHUPS = (
    (5, "Jazz", "Beach Pop", 1, "Boxing Lessons", "Healing Orbs"),
    (6, "Classical", "Slayer", 2, "Healing Orbs", "Glass Cannon"),
    (7, "Jazz", "Prodigy", 2, "DA_StandUnited", "DA_Ascension"),
    (8, "Illbeats", "K/DA", 2, "DA_CyberneticUplink_Gold", "Group Hug"),
    (9, "Gu Feng", "Pentakill", 3, "DA_Ascension", "DA_StandUnited"),
)


def matchup(name, size, allies, opponents, star, bonus, counter, *, blade="Deathblade"):
    side = size % 2
    team = board(allies, size=size)
    cid = f"DA_{name}19"
    ranged = name in ("Olaf", "Annie")
    slot = next(i for i, unit in enumerate(team) if unit["position"][0] == 3) if ranged else 1
    physical = name in ("Olaf", "Sett", "Renekton")
    gear = [blade, "InfinityEdge"] if physical else ["RabadonsDeathcap", "JeweledGauntlet"]
    gear.append("SpearOfShojin" if ranged else "SteadfastHeart")
    team[slot].update(champion=cid, star=star, items=["DA_" + item for item in gear[:size-5]])
    if name == "Kennen":
        team[slot]["position"] = [1, 2]
        if size == 5:
            team[slot]["items"] = ["DA_BlueBuff"]
    if name == "Annie":
        team[0]["champion"] = "DA_Tibbers19"
    if size in (7, 8):
        # Same stars with fewer items, then lower stars with the same gear.
        team[2].update(champion=cid, star=2 if size == 7 else 1, items=[] if size == 7 else team[slot]["items"][:])
    pick = {"id": HEROES[cid], "state": {"kills_before": 3} if name == "Kennen" else {}}
    boards = [board(opponents, flip=True, size=size)]
    boards.insert(side, team)
    choices = [[counter]]
    choices.insert(side, [pick, bonus])
    sim = Combat(boards, seed=19 + size, stage=STAGES[size], augments=choices)
    return sim, sim.units[side * size + slot]


class TeamHeroes(unittest.TestCase):
    def fight(self, name, case, *, blade="Deathblade"):
        sim, hero = matchup(name, *case, blade=blade)
        self.assertEqual([u for u in sim.units if "augment_hero" in u.kernel_state], [hero])
        self.state = hero.kernel_state["augment_hero"]
        self.assertEqual(self.state["mode"], name.lower())
        self.ap = hero.stat("ap") / 100
        self.ad = hero.stat("ad") / hero.base_ad
        replay = sim.run()
        # Hero abilities can hit summons that did not exist at combat start.
        self.units = {u.uid: u for u in sim.units}
        self.assertFalse(replay["truncated"])
        self.events = replay["events"]
        self.own = [e for e in self.events if e["source"] == hero.uid]
        self.hits = [e for e in self.own if e["kind"] == "damage" and e["label"] == "ability"]
        return hero

    def test_olaf(self):
        for case in MATCHUPS:
            with self.subTest(size=case[0]):
                self.fight("Olaf", case)
                axes = [e["count"] for e in self.own if e["kind"] == "hero_axes"]
                self.assertGreaterEqual(len(axes), 2)
                self.assertEqual(axes, list(range(3, 3 + len(axes))))
                self.assertFalse(self.hits)

    def test_elise(self):
        for case in MATCHUPS:
            with self.subTest(size=case[0]):
                hero = self.fight("Elise", case)
                hit = self.hits[0]
                target = self.units[hit["target"]]
                raw = (250, 375, 600)[hero.star - 1] * self.ap
                if "Tank" in target.definition["role_source"]:
                    raw *= 1.4
                self.assertAlmostEqual(hit["calculation"]["raw"], raw)
                self.assertEqual(hit["damage_type"], "magic")

    def test_sett(self):
        for case in MATCHUPS:
            with self.subTest(size=case[0]):
                hero = self.fight("Sett", case)
                raw = (355, 535, 850)[hero.star - 1] * (self.ad + self.ap) / 2
                self.assertAlmostEqual(self.hits[0]["calculation"]["raw"], raw)
                self.assertEqual(self.hits[0]["damage_type"], "physical")
                if case[0] == 8:
                    # Only the radiant blade puts the first target below 14% HP.
                    first = self.hits[0]
                    cutoff = .14 * self.units[first["target"]].stat("max_hp")
                    self.assertGreaterEqual(first["calculation"]["hp_after"], cutoff)
                    self.assertFalse(any(e.get("label") == "augment_execute" and e["t"] == first["t"]
                                         for e in self.own))
                    self.fight("Sett", case, blade="DeathbladeRadiant")
                    hit = self.hits[0]
                    self.assertEqual(hit["target"], first["target"])
                    self.assertTrue(0 < hit["calculation"]["hp_after"] < cutoff)
                    execute = next(e for e in self.own if e.get("label") == "augment_execute")
                    self.assertEqual((execute["target"], execute["t"]), (hit["target"], hit["t"]))
                    self.assertEqual(execute["damage_type"], "true")

    def test_kennen(self):
        for case in MATCHUPS:
            with self.subTest(size=case[0]):
                self.fight("Kennen", case)
                bolts = [e for e in self.own if e.get("label") == "augment"]
                self.assertEqual(bolts[0]["calculation"]["raw"], 6)
                self.assertTrue(all(e["damage_type"] == "true" for e in bolts))
                kills = sum(e["kind"] == "death" for e in self.own)
                self.assertEqual(self.state["permanent_true_damage"], 6 + 2 * kills)

    def test_lillia(self):
        for case in MATCHUPS:
            with self.subTest(size=case[0]):
                hero = self.fight("Lillia", case)
                dusty = {u.uid for u in self.units.values()
                         if hero.uid in u.kernel_state.get("dream_dust", {})}
                targets = {e["target"] for e in self.own if e.get("label") == "dot"}
                self.assertTrue(targets)
                self.assertLessEqual(targets, dusty)
                self.assertAlmostEqual(hero.stat("vamp"), .18)

    def test_annie(self):
        for case in MATCHUPS:
            with self.subTest(size=case[0]):
                self.fight("Annie", case)
                dismount = next(e for e in self.own if e.get("reason") == "hero_dismount")
                bear = next(u for u in self.units.values() if u.cid == "DA_Tibbers19")
                death = next(e for e in self.events if e["kind"] == "death" and e["target"] == bear.uid)
                self.assertGreaterEqual(dismount["t"], death["t"])
                growth = [e for e in self.own if e.get("stat") == "ap" and e.get("value") == 4]
                self.assertTrue(growth)
                self.assertLessEqual(growth[-1]["t"], death["t"])

    def test_renekton(self):
        for case in MATCHUPS:
            with self.subTest(size=case[0]):
                hero = self.fight("Renekton", case)
                rescue, = [e for e in self.events if e["kind"] == "shield"
                           and e["rule_id"] == "champions.DA_Renekton19.on_tick"]
                ally = self.units[rescue["source"]]
                self.assertEqual(ally.team, hero.team)
                self.assertIsNot(ally, hero)
                self.assertAlmostEqual(rescue["amount"], (200, 300, 600)[hero.star - 1] * self.ap)
                self.assertEqual(rescue["duration"], 6)
                self.assertFalse(self.state["waiting"])
