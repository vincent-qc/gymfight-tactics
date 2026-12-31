"""Independent recipient and timing checks for three simultaneous combat picks."""
from itertools import combinations, product
import unittest

from env.combat.engine import Combat
from env.tests.test_combat import spec


def ashe(row, col, *items):
    return spec("DA_Ashe19", items=list(items), pos=[row, col])


def fight(team, picks, contexts=None):
    choices = [{"id": "DA_" + name, "state": (contexts or {}).get(name, {})} for name in picks]
    sim = Combat([team, [ashe(0, 0)]], traits=False, dt=.1, augments=[choices, []])
    for unit in sim.units:
        unit.next_action = 1000
    return sim


def advance(sim, second):
    while sim.t < second:
        sim.step()


class CombinedAugments(unittest.TestCase):
    def timers(self, *picks):
        sim = fight([ashe(0, 1)], picks)
        ally, enemy = sim.units
        # Check both sides of the final soul stack and the shared 12s deadline.
        for second in (0, 3, 5, 8, 9, 9.9, 10, 11.9, 12, 15):
            advance(sim, second)
            stats = .04 if "TonsOfStatsI" in picks else 0
            growth = stats
            if "SoulAwakening" in picks:
                growth += min(int(second), 10) * .015
            if "BaronsLair" in picks:
                growth += max(int(second) - 8, 0) * .04
            ad = growth
            if "FocusedFire" in picks:
                ad += .1 + .04 * (second // 5)
            speed = stats
            if "ClockworkAccelerator" in picks:
                speed += .12 * (second // 3)
            if "ThatsThatEspresso" in picks:
                speed += .1 if second < 12 else .3
            regen = (1 if second < 12 else 3) if "CryMeARiver" in picks else 0
            amp = .35 if "Ascension" in picks and second >= 12 else 0
            for key, expected in [("ap", 100 * growth), ("ad", ally.base_ad * ad),
                                  ("as", ally.base_as * speed), ("mana_regen", regen), ("amp", amp)]:
                self.assertAlmostEqual(ally.stat(key) - enemy.stat(key), expected, msg=(second, key))
            self.assertEqual(ally.kernel_state.get("augment_true_damage_bonus", 0),
                             .1 if "SoulAwakening" in picks and second >= 10 else 0)

    def health(self, *picks):
        team = [ashe(0, 3), ashe(0, 6), ashe(3, 0)]
        contexts = {
            "InvestmentStrategy": {"interest_earned": {"0:1": 5, "0:2": 1}},
            "CookingPot": {"permanent_health_by_unit": {"0:0": 70, "0:1": 0, "0:2": 140}},
            "NoScoutNoPivot": {"combats_fought_by_unit": {"0:0": 0, "0:1": 9, "0:2": 4}},
            "ComebackStory": {"player_health": 27},
        }
        sim = fight(team, picks, contexts)
        base = sim.living(1)[0].hp
        flat = {"InvestmentStrategy": (0, 50, 10), "CookingPot": (70, 0, 140),
                "ComebackStory": (292,) * 3, "GiantAndMighty": (225,) * 3,
                "TwinGuardians": (100, 100, 0), "TonsOfStatsII": (88,) * 3}
        percent = {"GiantAndMighty": (10,) * 3, "FindYourCenter": (25, 0, 0),
                   "NoScoutNoPivot": (0, 9, 4)}
        for i, unit in enumerate(sim.living(0)):
            hp = base + sum(flat[p][i] for p in picks if p in flat)
            hp *= 1 + sum(percent[p][i] for p in picks if p in percent) / 100
            self.assertAlmostEqual(unit.stat("max_hp"), hp)
            self.assertAlmostEqual(unit.hp, hp)

    def formation(self, hug, duet, armor, layout):
        # Same-row columns make adjacency explicit. Ends of a chain have one
        # neighbor too, but their neighbor cannot form an exclusive pair.
        cols, degrees, paired = {
            "split": ([0, 1, 5], [1, 1, 0], {0, 1}),
            "chain": ([2, 3, 4], [1, 2, 1], set()),
            "pairs": ([0, 1, 5, 6], [1, 1, 1, 1], set(range(4))),
            "mixed": ([0, 1, 2, 5, 6], [1, 2, 1, 1, 1], {3, 4}),
        }[layout]
        team = [ashe(0, c) for c in cols]
        team[1]["items"] = [BELT]
        sim = fight(team, [hug, duet, armor])
        base = sim.living(1)[0]
        for i, u in enumerate(sim.living(0)):
            resists = degrees[i] * HUG[hug] + (0 if i == 1 else ARMOR[armor])
            for key in ("armor", "mr"):
                self.assertEqual(u.stat(key), base.stat(key) + resists)
            amp, durability = DUET[duet] if i in paired else (0, 0)
            self.assertAlmostEqual(u.stat("amp"), amp)
            self.assertAlmostEqual(u.stat("durability"), durability)

    def equipment(self, cyber, armor, extra):
        team = [ashe(0, 0), ashe(0, 2, BELT), ashe(0, 4, BELT, BELT)]
        sim = fight(team, [cyber, armor, extra])
        plain = fight(team, [])
        for n, (u, base) in enumerate(zip(sim.living(0), plain.living(0))):
            bonus = {"SweetTreats": 48, "BeltOverflow": 85 * n, "TonsOfStatsI": 44,
                     "GiantAndMighty": 225}.get(extra, 0)
            hp = base.hp + bonus + (100 if n else 0)
            self.assertAlmostEqual(u.hp, hp * (1.1 if extra == "GiantAndMighty" else 1))
            resist = {"TonsOfStatsI": 4, "PlotArmor": 10}.get(extra, 0)
            for key in ("armor", "mr"):
                self.assertEqual(u.stat(key) - base.stat(key), resist + (0 if n else ARMOR[armor]))
            ad = .15 if n and cyber == "CyberneticImplants_Gold" else 0
            ad += {"TonsOfStatsI": .04, "FocusedFire": .1}.get(extra, 0)
            self.assertAlmostEqual(u.stat("ad") - base.stat("ad"), ad * u.base_ad)
            regen = 2 if n and cyber == "CyberneticUplink_Gold" else 0
            self.assertEqual(u.stat("mana_regen") - base.stat("mana_regen"), regen)

    def overheal(self, drop, blessing, extra, mode):
        sim = fight([ashe(0, 3), ashe(0, 5)], [drop, blessing, extra])
        # The second ally receives the pulse without dealing the Drop damage.
        u = sim.living(0)[1]
        cap = BLESSING[blessing]
        initial = cap - 10 if mode == "near_cap" else 0
        if initial:
            sim.heal(u, initial)
        base = sim.living(1)[0].hp
        bonus = {"TonsOfStatsI": 44, "TonsOfStatsII": 88, "TwinGuardians": 100, "GiantAndMighty": 225}
        full = (base + bonus[extra]) * (1.1 if extra == "GiantAndMighty" else 1)
        self.assertAlmostEqual(u.hp, full)
        u.hp -= 20
        advance(sim, 11.9)
        self.assertEqual(sum(s[1] for s in u.shields), initial)
        self.assertEqual(u.hp, full - 20)
        advance(sim, 12)
        self.assertAlmostEqual(u.hp, full)
        expected = min(initial + full * DROP[drop] - 20, cap)
        self.assertAlmostEqual(sum(s[1] for s in u.shields), expected)
        sim.heal(u, cap)
        self.assertAlmostEqual(sum(s[1] for s in u.shields), cap)


BELT = "DA_Component_GiantsBelt"
HUG = {"GroupHugI": 7, "GroupHugII": 10}
ARMOR = {"MakeshiftArmorI": 30, "MakeshiftArmorII": 55}
DUET = {"StrangeDuet": (.05, .03), "StrangeDuetII": (.08, .05), "StrangeDuetIII": (.14, .08)}
BLESSING = {"CelestialBlessingI": 200, "CelestialBlessingII": 400, "CelestialBlessingIII": 1000}
DROP = {"TheDrop": .12, "TheDropGold": .16}


def register(check, cases):
    for args in cases:
        name = "_".join(("test", check.__name__, *args))
        setattr(CombinedAugments, name, lambda self, args=args: check(self, *args))


register(CombinedAugments.timers, combinations([
    "Ascension", "BaronsLair", "ClockworkAccelerator", "CryMeARiver",
    "FocusedFire", "SoulAwakening", "ThatsThatEspresso", "TonsOfStatsI"], 3))
register(CombinedAugments.health, combinations([
    "CookingPot", "ComebackStory", "FindYourCenter", "GiantAndMighty",
    "InvestmentStrategy", "NoScoutNoPivot", "TonsOfStatsII", "TwinGuardians"], 3))
register(CombinedAugments.formation, product(HUG, DUET, ARMOR, ["split", "chain", "pairs", "mixed"]))
register(CombinedAugments.equipment, product(
    ["CyberneticImplants_Gold", "CyberneticUplink_Gold"], ARMOR,
    ["SweetTreats", "BeltOverflow", "TonsOfStatsI", "PlotArmor", "GiantAndMighty", "FocusedFire"]))
register(CombinedAugments.overheal, product(
    DROP, BLESSING, ["TonsOfStatsI", "TonsOfStatsII", "TwinGuardians", "GiantAndMighty"],
    ["empty", "near_cap"]))


class RetaliationAugments(unittest.TestCase):
    def test_nested_kill_rewards_only_living_recipients(self):
        storm = {"id": "DA_Pentakill19_GatheringStorm", "state": {"executions": 0}}
        for picks, expected in (([storm], 58), (["DA_HealingOrbsI"], 300),
                                ([storm, "DA_HealingOrbsI"], 308)):
            with self.subTest(picks=picks):
                team = [spec("DA_Yorick19", items=["DA_BrambleVest"]),
                        spec("DA_Olaf19", pos=[0, 2]), spec("DA_Gnar19", pos=[0, 1])]
                sim = Combat([team, [spec()]], augments=[picks, []])
                yorick, olaf, _, sett = sim.units[:4]
                yorick.hp = sett.hp = 1
                olaf.hp = 50
                sim.resolve_attack(sett, yorick, sett.attack_generation)
                self.assertFalse(sett.alive)
                self.assertFalse(yorick.alive)
                self.assertEqual(yorick.hp, 0)
                self.assertEqual(olaf.hp, expected)
