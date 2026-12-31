"""Full fights for all accepted equipment absent from equipped matchups."""
import json
import unittest

from env.combat import augments, items, traits
from env.combat.engine import Combat
from training.loadouts import equipped_cases
from training.matchups import board


def team_and_slot(cid, spec):
    if cid in items.GU_FENG_SCROLLS:
        team = board("K/DA")
        team[-1]["champion"] = "Janna"
        return team, len(team) - 1
    if cid == "DA_Bard19_UniqueItem":
        team = board("Illbeats")
        return team, next(i for i, u in enumerate(team) if u["champion"] == "Bard")
    tags = spec.get("tags", [])
    # Ashe already has Beach Pop and Swiftstriker. Give those emblems to Ahri.
    caster = "Item.Equippable.Category.Magic" in tags or cid in (
        "DA_Oceansong19_Emblem", "DA_Swiftstriker19_Emblem")
    team = board("K/DA" if caster else "Beach Pop")
    row = 0 if "Item.Equippable.Category.Tank" in tags else 3
    return team, next(i for i, u in enumerate(team) if u["position"][0] == row)


class TeamItemTests(unittest.TestCase):
    def test_remaining_equipment(self):
        covered = {item for case in equipped_cases() for team in case["boards"]
                   for unit in team for item in unit["items"]}
        for cid, spec in sorted(items.CATALOG.items()):
            category = spec.get("rich_category", spec.get("category_source"))
            if cid in covered or category == "consumable" or cid in items.CONSUMABLE_IDS:
                continue
            with self.subTest(item=cid):
                team, slot = team_and_slot(cid, spec)
                team[slot]["items"] = [cid]
                sim = Combat([team, board("Rock", flip=True)], stage=4, seed=19)
                holder = list(augments.units(sim, 0))[slot]
                self.assertIn(cid, holder.items)
                if cid in traits.EMBLEMS:
                    added = traits.unit_traits(holder) - set(holder.definition["traits"])
                    self.assertEqual(added, set(traits.EMBLEMS[cid]))
                if "ThiefsGloves" in cid:
                    self.assertEqual(len(set(holder.items)), 3)
                result = sim.run()
                self.assertFalse(result["truncated"])
                self.assertTrue(any(e["kind"] == "damage" and e["source"] == holder.uid
                                    for e in result["events"]))
                json.dumps(result, allow_nan=False)
