"""Directional hero vs hero fights. Only the attacking side brings an artifact."""
import unittest
from itertools import permutations

from env.combat.engine import Combat
from training.loadouts import HEROES
from training.matchups import STAGES, board


# Allied and opposing cores, physical and magic artifacts.
CONTEXTS = {
    5: ("Jazz", "Classical", "HellfireHatchet", "BlightingJewel"),
    6: ("Classical", "Jazz", "WitsEnd", "WitsEnd"),
    7: ("Jazz", "Classical", "TitanicHydra", "LichBane"),
    8: ("Illbeats", "Classical", "NavoriFlickerblade", "Dawncore"),
}
NAMES = ("Olaf", "Annie", "Elise", "Kennen", "Lillia", "Sett", "Renekton")
PHYSICAL = ("Olaf", "Sett", "Renekton")


def lineup(name, level, side):
    core = CONTEXTS[level][side]
    team = board(core, flip=bool(side), size=level)
    ranged = name in ("Olaf", "Annie")
    slot = next(u for u in team if u["position"][0] == 3) if ranged else team[1]
    cid = f"DA_{name}19"
    physical = name in PHYSICAL
    gear = ["Deathblade" if physical else "RabadonsDeathcap",
            "InfinityEdge" if physical else "JeweledGauntlet",
            "SpearOfShojin" if ranged else "SteadfastHeart"]
    if name == "Olaf":
        gear = ["SpearOfShojin", "Deathblade", "InfinityEdge"]
    if not side:
        gear.insert(0, "Artifact_" + CONTEXTS[level][2 if physical else 3])
    slot.update(champion=cid, star=3 if level == 8 else 2,
                items=["DA_" + item for item in gear[:min(level - 4, 3)]])
    if name == "Annie":
        team[0]["champion"] = "DA_Tibbers19"
    if name in ("Kennen", "Elise", "Lillia"):
        slot["position"] = [1, 4 if side else 2]
    state = {"kills_before": level - 4} if name == "Kennen" else {}
    return team, [{"id": HEROES[cid], "state": state}]


class HeroMatchups(unittest.TestCase):
    def fight(self, attacker, defender, level):
        names = attacker, defender
        boards, bonuses = zip(*(lineup(n, level, i) for i, n in enumerate(names)))
        if names == ("Sett", "Kennen") and level == 6:
            # Stand behind Braum so Kennen survives long enough to test the bolts.
            boards[1][1]["position"] = [1, 1]
        sim = Combat(list(boards), stage=STAGES[level], seed=190 + level, augments=list(bonuses))
        heroes = [u for u in sim.units if "augment_hero" in u.kernel_state]
        self.assertEqual([(u.team, u.cid) for u in heroes], [(i, f"DA_{n}19") for i, n in enumerate(names)])
        initial = [tuple(u.stat(k) for k in ("ad", "ap", "max_hp", "max_mana")) for u in heroes]
        # Renekton gains AD while waiting and can gain HP on entering combat.
        # Sample the holder at impact, before further trait buffs or deaths.
        impacts = []
        olaf_attacks = []
        damage = sim.damage

        def record(source, target, *args, **kwargs):
            if source is heroes[0] and kwargs.get("label") == "item" and target.alive:
                impacts.append((source.stat("ad"), source.stat("max_hp")))
            if kwargs.get("label") == "attack" and source.cid == "DA_Olaf19":
                olaf_attacks.append((source.stat("ad"), source.stat("ap")))
            return damage(source, target, *args, **kwargs)

        sim.damage = record
        result = sim.run()
        self.assertFalse(result["truncated"])
        units = {u.uid: u for u in sim.units}
        events = result["events"]
        for name, hero, stats in zip(names, heroes, initial):
            with self.subTest(hero=name):
                own = [e for e in events if e["source"] == hero.uid]
                hits = [e for e in own if e["kind"] == "damage" and e["label"] == "ability"]
                ad, ap = stats[0] / hero.base_ad, stats[1] / 100
                high = hero.star == 3
                if name == "Olaf":
                    axes = [e["count"] for e in own if e["kind"] == "hero_axes"]
                    self.assertTrue(axes)
                    self.assertEqual(axes, list(range(3, 3 + len(axes))))
                    self.assertFalse(hits)
                    # Count charges from completed casts and resolved attacks independently
                    # of Olaf's internal counter. A final cast can outlive the fight.
                    remaining = 0
                    attacks = 0
                    packets = [e for e in own if e["kind"] == "damage" and e["label"] == "attack"]
                    self.assertEqual(len(packets), hero.attacks)
                    for event in own:
                        if event["kind"] == "hero_axes":
                            remaining = event["count"]
                        elif event["kind"] == "attack":
                            live_ad, live_ap = olaf_attacks[attacks]
                            packet = packets[attacks]
                            self.assertEqual(packet["target"], event["target"])
                            self.assertEqual(packet["damage_type"], "physical")
                            expected = live_ad
                            if remaining:
                                expected = (400 if high else 250) * (live_ad / hero.base_ad + live_ap / 100) / 2
                                remaining -= 1
                            self.assertAlmostEqual(packet["calculation"]["raw"], expected)
                            attacks += 1
                    self.assertEqual(attacks, hero.attacks)
                    self.assertEqual(remaining, hero.kernel_state["augment_hero"]["axes"])
                elif name == "Annie":
                    bear, = [u for u in units.values() if u.cid == "DA_Tibbers19"]
                    death = next((e["t"] for e in events if e["kind"] == "death"
                                  and e["target"] == bear.uid), float("inf"))
                    growth = [e["t"] for e in own if e.get("stat") == "ap" and e.get("value") == 4]
                    self.assertTrue(growth)
                    self.assertLessEqual(growth[-1], death)
                    self.assertFalse(any(e["kind"] == "damage" and e["target"] == hero.uid
                                         and e["t"] < death for e in events))
                elif name == "Kennen":
                    kills = 0
                    bolts = 0
                    for e in own:
                        if e["kind"] == "death":
                            kills += 1
                        if e.get("label") == "augment" and e["kind"] == "damage":
                            self.assertEqual(e["damage_type"], "true")
                            self.assertEqual(e["calculation"]["raw"], 2 * (level - 4 + kills))
                            bolts += 1
                    self.assertGreater(bolts, 0)
                elif name == "Renekton":
                    shields = [e for e in events if e["kind"] == "shield"
                               and e["rule_id"] == "champions.DA_Renekton19.on_tick"]
                    shield, = shields
                    self.assertEqual(units[shield["source"]].team, hero.team)
                    self.assertNotEqual(shield["source"], hero.uid)
                    self.assertAlmostEqual(shield["amount"], (600 if high else 300) * ap)
                    self.assertEqual(shield["duration"], 6)
                elif name == "Lillia":
                    ticks = [e for e in own if e.get("label") == "dot" and e["kind"] == "damage"]
                    self.assertTrue(ticks)
                    self.assertIn(hero.uid, units[ticks[0]["target"]].kernel_state["dream_dust"])
                    self.assertAlmostEqual(ticks[0]["calculation"]["raw"], (500 if high else 325) * ap / 16)
                else:
                    self.assertTrue(hits)
                    if name == "Elise":
                        tank = "Tank" in units[hits[0]["target"]].definition["role_source"]
                        expected = (600 if high else 375) * ap * (1.4 if tank else 1)
                    else:
                        expected = (850 if high else 535) * (ad + ap) / 2
                    self.assertAlmostEqual(hits[0]["calculation"]["raw"], expected)
                    self.assertEqual(hits[0]["damage_type"], "magic" if name == "Elise" else "physical")
        self.check_artifact(heroes[0], initial[0][-1], events, impacts)

    def check_artifact(self, hero, mana, events, impacts):
        item = hero.items[0]
        procs = [e for e in events if e["rule_id"].startswith(f"items.{item}.")]
        if item.endswith("Dawncore"):
            self.assertGreater(hero.casts, 0)
            self.assertAlmostEqual(hero.stat("max_mana"), max(15, mana * .95 ** hero.casts))
        elif item.endswith("BlightingJewel"):
            self.assertTrue(any(e.get("stat") == "mr" and e["value"] == -2 for e in procs))
        elif item.endswith("NavoriFlickerblade"):
            stacks = [e for e in procs if e.get("stat") == "as" and e["rule_id"].endswith("on_attack_primary")]
            self.assertGreater(hero.attacks, 0)
            self.assertEqual(len(stacks), hero.attacks)
        else:
            ad, hp = impacts[0]
            raw = {"HellfireHatchet": .03 * hp, "WitsEnd": 45, "TitanicHydra": .02 * hp + .04 * ad,
                   "LichBane": 275}[item.split("_")[-1]]
            hits = [e for e in procs if e["kind"] == "damage" and e["source"] == hero.uid]
            self.assertTrue(hits)
            self.assertAlmostEqual(hits[0]["calculation"]["raw"], raw)


def matchup(attacker, defender, level):
    def test(self):
        self.fight(attacker, defender, level)
    return test


for left, right in permutations(NAMES, 2):
    for size in CONTEXTS:
        setattr(HeroMatchups, f"test_{left}_vs_{right}_level_{size}", matchup(left, right, size))
