import math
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
    def test_kraken_counts_attacks_since_each_copy_was_equipped(self):
        normal = "DA_KrakensFury"
        bow = "DA_Component_RecurveBow"
        for before in ([], [bow], [normal], [normal + "_Radiant"]):
            with self.subTest(before=before):
                after = [i for i in before if i != bow] + [normal]
                equip = dict(unit="0:0", t=.1, before=before, after=after)
                sim = Combat([[spec("DA_Senna19", items=before)], [spec()]],
                             traits=False, dt=.1, item_events=[equip])
                holder, enemy = sim.units
                holder.next_action = enemy.next_action = 1
                enemy.hp = enemy.stats["max_hp"] = 100000
                for _ in range(15):
                    sim.resolve_attack(holder, enemy, holder.attack_generation)
                sim.step()
                ad, speed = holder.stat("ad"), holder.stat("as")
                for count in range(1, 16):
                    sim.resolve_attack(holder, enemy, holder.attack_generation)
                    self.assertAlmostEqual(holder.stat("ad"), ad + count * .035 * holder.base_ad)
                    if count < 15:
                        self.assertAlmostEqual(holder.stat("as"), speed)
                self.assertGreater(holder.stat("as"), speed)

    def test_urf_grants_speed_and_mana_on_each_new_component(self):
        for first, second in (("Spatula", "FryingPan"), ("FryingPan", "Spatula")):
            with self.subTest(first=first):
                a, b = "DA_Component_" + first, "DA_Component_" + second
                events = [event(.1, a), dict(unit="0:0", t=.2, before=[a], after=[a, b])]
                sim = Combat(self.boards, traits=False, dt=.1, augments=[["DA_URF"], []], item_events=events)
                holder, enemy = sim.units
                regen = holder.stat("mana_regen")
                holder.next_action = enemy.next_action = 1
                for count in (1, 2, 2):
                    before = holder.mana
                    sim.step()
                    self.assertAlmostEqual(holder.stat("as"), holder.base_as * (1 + .2 * count))
                    self.assertAlmostEqual(holder.mana - before, (regen + 3 * count) * sim.dt)

    def test_deadlier_caps_grants_regen_when_completed_mid_combat(self):
        cap = "DA_RabadonsDeathcap"
        for before in ([], [ROD], [cap, ROD]):
            with self.subTest(before=before):
                after = [cap] * (before.count(cap) + 1)
                pick = dict(id="DA_DeadlierCaps", state={"takedowns_by_unit": {"0:0": 0}})
                boards = [[spec("DA_Ashe19", items=before)], [spec()]]
                equip = dict(unit="0:0", t=.1, before=before, after=after)
                sim = Combat(boards, traits=False, dt=.1, augments=[[pick], []], item_events=[equip])
                holder, enemy = sim.units
                holder.next_action = enemy.next_action = 1
                initial = holder.mana
                sim.step()
                self.assertEqual(holder.stat("mana_regen"), len(after))
                self.assertAlmostEqual(holder.mana - initial, len(after) * sim.dt)

    def test_periodic_items_fire_on_first_step_at_each_deadline(self):
        for item, kind, period in (
            (VISAGE, "heal", 1),
            ("DA_GuinsoosRageblade", "buff", 1),
            ("DA_DragonsClaw", "heal", 2),
            ("DA_Artifact_LightshieldCrest", "shield", 3),
        ):
            for dt in (.05, .15, .24):
                with self.subTest(item=item, dt=dt):
                    boards = [[spec("DA_Taric19", items=[item])], [spec("DA_Garen19")]]
                    sim = Combat(boards, traits=False, dt=dt, max_time=10.3)
                    holder, enemy = sim.units
                    holder.next_action = enemy.next_action = 20
                    holder.hp *= .2
                    times = [e["t"] for e in sim.run()["events"]
                             if e["source"] == holder.uid and e["kind"] == kind and e["t"] > 0]
                    expected = [round(math.ceil(t / dt) * dt, 2) for t in range(period, 11, period)]
                    self.assertEqual(times, expected)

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

    def test_overflow_tracks_equipped_components_through_crafting(self):
        for bonus, part, finished, stat, extra in (
            ("DA_BeltOverflow", BELT, "DA_WarmogsArmor", "max_hp", 85),
            ("DA_SwordOverflow", "DA_Component_BFSword", "DA_Deathblade", "as", .04),
            ("DA_WandOverflow", ROD, "DA_RabadonsDeathcap", "as", .05),
        ):
            for before, after in (([], part), ([part], finished)):
                with self.subTest(bonus=bonus, after=after):
                    boards = [[spec("DA_Senna19", items=before)], self.boards[1]]
                    sim = Combat(boards, traits=False, augments=[[bonus], []],
                                 item_events=[event(.05, after, before)])
                    plain = Combat([[spec("DA_Senna19", items=[after])], self.boards[1]],
                                   traits=False).units[0]
                    unit = sim.units[0]
                    unit.hp -= 75
                    sim.step()
                    gain = extra if stat == "max_hp" else plain.base_as * extra
                    self.assertAlmostEqual(unit.stat(stat), plain.stat(stat) + (gain if after == part else 0))
                    self.assertAlmostEqual(unit.hp, unit.stat("max_hp") - 75)

    def test_crafted_hand_of_justice_grants_retribution(self):
        gloves = ["DA_Component_SparringGloves"]
        sim = Combat([[spec("DA_Senna19", items=gloves)], self.boards[1]], traits=False,
                     augments=[["DA_Retribution"], []],
                     item_events=[event(.05, "DA_HandOfJustice", gloves)])
        sim.step()
        unit = sim.units[0]
        self.assertAlmostEqual(unit.stat("crit"), .60)
        self.assertTrue(unit.kernel_state.get("augment_precision"))

    def test_team_health_tracks_item_counts_on_eligible_holders(self):
        boards = [[spec("DA_Jhin19", pos=[3, 0]), spec("DA_Alistar19")], [spec("DA_Garen19")]]
        fourcing = dict(id="DA_18_FOURcing", state={"champion_uid": "0:0"})
        for bonus, gain, ally_gain in (("DA_SweetTreats", 16, 16), (fourcing, 120, 0)):
            with self.subTest(bonus=bonus):
                events = [event(.05, BELT), event(.10, "DA_WarmogsArmor", [BELT]),
                          event(.15, ROD, unit="0:1")]
                sim = Combat(boards, traits=False, augments=[[bonus], []], item_events=events)
                control = Combat(boards, traits=False, item_events=events)
                for unit in sim.units[:2]:
                    unit.hp -= 75
                for expected in (gain, gain, gain + ally_gain):
                    sim.step()
                    control.step()
                    for unit, plain in zip(sim.units[:2], control.units[:2]):
                        self.assertAlmostEqual(unit.stat("max_hp"), plain.stat("max_hp") + expected)
                        self.assertAlmostEqual(unit.hp, plain.hp + expected - 75)

    def test_running_wild_item_counts_in_either_augment_order(self):
        boards = [[spec("DA_Neeko19")], [spec("DA_Garen19")]]
        wild = "DA_KDA19_RunningWild"
        plain = Combat(boards, augments=[[wild], []], seed=0).units[0]
        self.assertTrue(plain.items)
        for bonus, hp, ad in (("DA_CyberneticImplants_Gold", 100, .15),
                              ("DA_MakeshiftArmorI", 0, 0), ("DA_SweetTreats", 16, 0)):
            for order in ([wild, bonus], [bonus, wild]):
                with self.subTest(order=order):
                    unit = Combat(boards, augments=[order, []], seed=0).units[0]
                    self.assertEqual(unit.items, plain.items)
                    self.assertEqual(unit.hp, plain.hp + hp)
                    self.assertAlmostEqual(unit.stat("ad"), plain.stat("ad") + plain.base_ad * ad)
                    for stat in ("armor", "mr"):
                        self.assertEqual(unit.stat(stat), plain.stat(stat))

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
