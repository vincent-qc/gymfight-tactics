"""One independently runnable regression per equipment and augment matchup."""
import unittest

from env.combat.engine import Combat
from env.combat import augments, items
from training.loadouts import ART, HEROES, RADIANT, equipped_cases


class LoadoutTests(unittest.TestCase):
    def test_catalog_coverage(self):
        cases = list(equipped_cases())
        gear = {item for c in cases for b in c["boards"] for u in b for item in u["items"]}
        self.assertFalse(set(ART + list(RADIANT)) - gear)
        self.assertFalse(set(HEROES.values()) - {a[0] for c in cases for a in c["augments"]})
        self.assertEqual(len({str((c["boards"], c["augments"])) for c in cases}), 568)

    def check_case(self, case, seed):
        sim = Combat(case["boards"], stage=case["stage"], augments=case["augments"],
                     seed=seed, domain_randomization=True, snapshot_interval=1)
        for side, board in enumerate(case["boards"]):
            bonus = case["augments"][side][0]
            for unit, spec in zip(augments.units(sim, side), board, strict=True):
                self.assertEqual(list(unit.items), spec["items"])
                self.assertEqual(unit.star, spec["star"])
                for item in unit.items:
                    if item in ("DA_Artifact_Fishbones", "DA_Artifact_RapidFireCannon"):
                        added = items.CATALOG[item]["effects"]["BaseRangeIncrease"]
                        self.assertGreaterEqual(unit.stat("range"), unit.definition["base_stats"]["attack_range"] + added)
                if bonus.startswith("DA_Cybernetic"):
                    hp = augments.CATALOG[bonus]["rule"]["params"]["hp"]
                    grants = [e["value"] for e in sim.events if e["source"] == unit.uid
                              and e.get("stat") == "max_hp" and e["rule_id"] == f"augments.{bonus}.start"]
                    self.assertEqual(grants, [hp] if unit.items else [])
            if bonus in HEROES.values():
                self.assertTrue(any(u.kernel_state.get("augment_hero") for u in sim.living(side)))
        result = sim.run()
        self.assertFalse(result["truncated"])
        self.assertTrue(any(e["kind"] == "damage" for e in result["events"]))
        for frame in result["snapshots"]:
            occupied = set()
            for u in frame["units"]:
                if not u["alive"]:
                    continue
                pos = tuple(u["position"])
                self.assertNotIn(pos, occupied, (frame["t"], u["id"], pos))
                occupied.add(pos)
                self.assertTrue(0 <= pos[0] < 8 and 0 <= pos[1] < 7)
                self.assertLessEqual(u["hp"], u["max_hp"] + .001)
                self.assertGreaterEqual(u["shield"], 0)


def regression(case, seed):
    def test(self):
        self.check_case(case, seed)
    test.__doc__ = case["name"]
    return test


for index, matchup in enumerate(equipped_cases()):
    setattr(LoadoutTests, f"test_loadout_{index:03}", regression(matchup, 31000 + index))
