import unittest
from copy import deepcopy

from env.combat import items
from env.combat.engine import Combat, simulate
from env.tests.test_combat import spec
from training.timed_items import derive, validate

BELT = "DA_Component_GiantsBelt"
VISAGE = "DA_SpiritVisage"
ROD = "DA_Component_NeedlesslyLargeRod"


def event(t, item, before=None, unit="0:0"):
    return {"unit": unit, "t": t, "before": before or [], "after": [item]}


class TimedItemsTests(unittest.TestCase):
    def setUp(self):
        self.boards = [[spec("DA_Senna19")], [spec("DA_Jax19")]]

    def test_first_timed_item_removes_makeshift_once(self):
        base = Combat(self.boards, traits=False).units[0]
        for bonus, resists in (("DA_MakeshiftArmorI", 30), ("DA_MakeshiftArmorII", 55)):
            with self.subTest(bonus=bonus):
                events = [event(.05, ROD), event(.10, BELT, [ROD])]
                events[1]["after"] = [ROD, BELT]
                sim = Combat(self.boards, traits=False, augments=[[bonus], []], item_events=events)
                unit = sim.units[0]
                for stat in ("armor", "mr"):
                    self.assertEqual(unit.stat(stat), base.stat(stat) + resists)
                for _ in events:
                    sim.step()
                    for stat in ("armor", "mr"):
                        self.assertEqual(unit.stat(stat), base.stat(stat))

    def test_first_timed_item_activates_cybernetics_once(self):
        for bonus, stat in (("DA_CyberneticImplants_Gold", "ad"),
                            ("DA_CyberneticUplink_Gold", "mana_regen")):
            with self.subTest(bonus=bonus):
                events = [event(.05, ROD), event(.10, BELT, [ROD])]
                events[1]["after"] = [ROD, BELT]
                sim = Combat(self.boards, traits=False, augments=[[bonus], []], item_events=events)
                unit = sim.units[0]
                hp, base = unit.stat("max_hp"), unit.stat(stat)
                expected = base + (unit.base_ad * .15 if stat == "ad" else 2)
                sim.step()
                self.assertEqual(unit.stat("max_hp"), hp + 100)
                self.assertAlmostEqual(unit.stat(stat), expected)
                sim.step()
                self.assertEqual(unit.stat("max_hp"), hp + 100 + items.base_stats(BELT)["max_hp"])
                self.assertAlmostEqual(unit.stat(stat), expected)

    def test_no_early_bonus_and_reproducible_event_time(self):
        events = [event(0.101, ROD, unit="1:0")]
        sim = Combat(self.boards, item_events=events, traits=False)
        unit = sim.units[1]
        ap = unit.stat("ap")
        sim.step()
        sim.step()
        self.assertEqual(unit.stat("ap"), ap)
        sim.step()
        self.assertEqual(unit.stat("ap"), ap + items.base_stats(ROD)["ap"])
        self.assertEqual(unit.initial_items, [])
        self.assertEqual([e["t"] for e in sim.events if e["kind"] == "item_equip"], [0.15])
        self.assertEqual(sim.model_config["item_events"], events)
        self.assertEqual(self.boards[1][0]["items"], [])

    def test_component_consumed_without_healing_previous_damage(self):
        sim = Combat(self.boards, traits=False, item_events=[event(0.05, BELT), event(0.1, VISAGE, [BELT])])
        u = sim.units[0]
        base = u.stat("max_hp")
        u.hp -= 100
        sim.step()
        self.assertEqual(u.stat("max_hp"), base + items.base_stats(BELT)["max_hp"])
        sim.step()
        self.assertEqual(u.items, [VISAGE])
        self.assertEqual(u.stat("max_hp"), base + items.base_stats(VISAGE)["max_hp"])
        self.assertEqual(u.hp, u.stat("max_hp") - 100)
        self.assertTrue(any(abs(t - 1.1) < 1e-8 for t, *_ in sim.queue))

    def test_no_retroactive_combat_start_or_repeated_existing_hooks(self):
        helm = "DA_AdaptiveHelm"
        self.boards[0][0]["items"] = [helm]
        sim = Combat(
            self.boards,
            traits=False,
            item_events=[{"t": 0.05, "unit": "0:0", "before": [helm], "after": [helm, "DA_BlueBuff"]}],
        )
        unit = sim.units[0]
        old = unit.items_state["mana_gain_multiplier"]
        mana = unit.mana
        sim.step()
        self.assertEqual(unit.items_state["mana_gain_multiplier"], old)
        self.assertLess(unit.mana - mana, 2)

    def test_dead_actor_and_no_events(self):
        sim = Combat(self.boards, item_events=[event(0.1, ROD)])
        sim.units[0].alive = False
        sim.step()
        sim.step()
        self.assertFalse(sim.units[0].items)
        self.assertTrue(any(e["kind"] == "item_equip_skipped" for e in sim.events))
        self.assertEqual(
            simulate(self.boards, max_time=0.2), simulate(self.boards, max_time=0.2, item_events=[])
        )

    def test_invalid_transitions_and_late_training_exclusion(self):
        for entry in (
            event(0.2, ROD, [BELT]),
            event(0.2, ROD, unit="2:0"),
            event(-1, ROD),
            event(float("nan"), ROD),
        ):
            with self.assertRaises(ValueError):
                Combat(self.boards, item_events=[entry])
        with self.assertRaises(ValueError):
            Combat(self.boards, item_events=[event(0.05, BELT), event(0.1, "DA_LastWhisper", [BELT])])
        Combat(self.boards, item_events=[event(6, ROD)])
        with self.assertRaises(ValueError):
            validate(
                {"boards": self.boards, "config": {"item_events": [event(6, ROD)]}, "snapshots": [{"t": 7}]}
            )

    def test_restore_legacy_without_mutation(self):
        self.boards[0][0]["items"] = [ROD]
        shots = [{"t": t, "units": [{"id": "0:0", "items": [ROD]}]} for t in [0, 5]]
        case = {
            "boards": self.boards,
            "config": {},
            "comparison": {"approximate": True},
            "snapshots": shots,
            "inventory_changes": [
                {
                    "unit": "0:0",
                    "before": [],
                    "after": [ROD],
                    "t_min": 0.1,
                    "t_max": 0.3,
                    "evidence": ["frame"],
                }
            ],
        }
        original = deepcopy(case)
        for mode, t in [("early", 0.1), ("midpoint", 0.2), ("late", 0.3)]:
            result = derive(case, mode)
            self.assertEqual(result["snapshots"][0]["units"][0]["items"], [])
            self.assertEqual(result["config"]["item_events"], [event(t, ROD)])
        self.assertEqual(original, case)
