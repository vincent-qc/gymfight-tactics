"""Three full fights per nonhero combat augment, with eligible units and equipment."""
import json
import unittest

from env.combat import augments
from env.combat.engine import Combat
from env.game.unlocks import UNLOCKS
from training.loadouts import HEROES
from training.matchups import STAGES, board

THEMES = {
    "DA_Heartsteel19": "Heartsteel", "DA_Jazz19": "Jazz", "DA_Virtuosos19": "Classical",
    "DA_IonicSpark19": "Ionic Spark", "DA_DemonVision19": "Rock", "DA_KDA19": "K/DA",
    "DA_Pentakill19": "Pentakill", "DA_TrueDamage19": "True Damage",
}
GEAR = {
    "vow": "ProtectorsVow", "solo_plate": "GargoyleStoneplate", "dragon": "Artifact_MogulsMail",
    "retribution": "HandOfJustice", "deadlier_blade": "Deathblade", "deadlier_cap": "RabadonsDeathcap",
    "infinity_shield": "Artifact_InfinityForce", "spirit": "SpiritVisage", "heart": "SteadfastHeart",
    "seraphim": "ArchangelsStaff", "gunblade": "HextechGunblade", "lucky_gloves": "ThiefsGloves",
    "spatula": "Arcanist19_Emblem", "flexible": "Arcanist19_Emblem", "stick": "Heartsteel19_Emblem",
}


def lineup(cid, size, flip):
    row = augments.CATALOG[cid]
    kind, params = row["rule"]["kind"], row["rule"]["params"]
    name = THEMES.get(row["trait"], {6: "Heartsteel", 7: "Jazz", 8: "Pentakill"}[size])
    if kind == "slay":
        name = "K/DA"
    if kind in ("stick", "bands") or params.get("max_members"):
        name = "Jazz"
    # Preserve the main tank, carry and signature champions across board sizes.
    if name in ("Jazz", "True Damage"):
        team = board(name, flip, min(size, 7))
        if size == 8:
            team.append(dict(champion="Jax", position=[1, 3], star=2, items=[]))
    elif name in ("Rock", "Ionic Spark", "K/DA", "Pentakill"):
        team = board(name, flip, 8)
        if size < 8:
            team.pop()
        if size == 6:
            team.pop(2)
            team[0]["items"].pop()
            team[3]["items"].pop()
    else:
        team = board(name, flip, size)
    if params.get("max_members"):
        team[0]["champion"], team[1]["champion"], team[3]["champion"] = "DA_KSante19", "Sett", "Ezreal"
    if kind == "fighter_flight" and size == 7:
        team[1]["champion"] = "Camille"
    if kind == "solo":
        return [next(u for u in team if u["position"][0] == 3)]
    if kind in ("manager", "fourcing"):
        team[0]["champion"] = "Leona"
        if kind == "manager":
            team[0]["position"] = [1, 2]
            team[-1]["champion"] = "Alune"
    if kind in ("five_cost", "gilded"):
        team[-1].update(champion="Aphelios", star=1)
    if kind == "double":
        team[1]["champion"] = team[0]["champion"]
    if kind == "twin":
        for u in team[2:]:
            if u["position"][0] == 0:
                u["position"][0] = 1
    if kind == "solo_plate":
        team[0]["position"] = [1, 3]
    if kind in ("duet", "group_hug"):
        team[0]["position"], team[1]["position"] = [0, 0], [0, 1]
        for u in team[2:]:
            if u["position"][0] == 0:
                u["position"][1] = 4 if u is team[2] else 5
    if kind == "rare" and size == 6:
        team[-1]["champion"] = "Alune"
    if kind == "corner" and not any(u["position"] == [3, 6] for u in team):
        next(u for u in team if u["position"][0] == 3)["position"] = [3, 6]
    if kind == "component":
        team[0]["items"].append(params["item"])
    if kind in GEAR:
        item = "DA_" + GEAR[kind]
        team[0]["items"] = [item]
    return team


def selection(cid, team, side, size):
    n = size - 5
    history = {f"{side}:{i}": n + i for i in range(len(team))}
    first = f"{side}:0"
    rule = augments.CATALOG[cid]["rule"]
    hp = rule["params"].get("hp", 0) * n
    context = dict(
        champion_uid=first, received_uids=[first], bias_uids=[first], manager_uids=[first],
        unlockable_ids=sorted(UNLOCKS), level=size, rounds_fought=n * 3, player_health=100 - 20*n,
        trait="DA_Heartsteel19", interest_earned=history, combats_fought_by_unit=history,
        permanent_health_by_unit={uid: hp if uid == first else 0 for uid in history},
        gifts=50*n, executions=n, bling=30*n,
        side="A", takedowns=n*2, partner_active_traits=["DA_Jazz19"], takedowns_by_unit=history,
        dummy_health=600*n, statue_health_fraction=.5, combats_remaining=n,
    )
    fields = rule.get("requires", [])
    return {"id": cid, "state": {key: context[key] for key in fields}}


class TeamAugmentTests(unittest.TestCase):
    def check_fight(self, cid, size, side, enemy):
        team = lineup(cid, size, flip=size == 7)
        pick = selection(cid, team, side, size)
        teams = [team, board(enemy, flip=size != 7, size=size)]
        choices = [[pick], []]
        if side:
            teams.reverse()
            choices.reverse()
        sim = Combat(teams, stage=STAGES[size], seed=size * 19, augments=choices)
        row = augments.CATALOG[cid]
        kind, params = row["rule"]["kind"], row["rule"]["params"]
        if row["trait"]:
            self.assertIn(row["trait"], sim.active_traits[side])
        units = augments.units(sim, side)
        holder = units[0]
        effects = [e for e in sim.events if e["rule_id"] == f"augments.{cid}.start"]
        buffs = {(e["source"], e["stat"]): e["value"] for e in effects
                 if e["kind"] == "buff" and e["value"]}
        if kind in ("component", "vow", "dragon", "retribution", "deadlier_cap", "deadlier_blade",
                    "spatula", "shipping", "manager", "solo_plate", "solo"):
            targets = {uid for uid, _ in buffs}
            if kind in ("manager", "solo_plate"):
                targets = {u.uid for u in units if u.kernel_state.get("augment_hp_multiplier")}
            self.assertEqual(targets, {holder.uid})
        if kind in ("solo", "vow", "dragon", "shipping"):
            self.assertEqual(buffs[holder.uid, "max_hp"], params.get("hp", params.get("max_hp")))
        if kind in ("makeshift", "cybernetic"):
            self.assertEqual({uid for uid, _ in buffs},
                             {u.uid for u in units if bool(u.items) == (kind == "cybernetic")})
        if kind == "infinity_shield":
            self.assertEqual({e["source"] for e in effects if e["kind"] == "shield"},
                             {u.uid for u in units if u.pos[0] == holder.pos[0]})
        if kind == "lucky_gloves":
            self.assertEqual(len(holder.items), 3)
            self.assertTrue(set(holder.items[1:]) <= set(augments.recommended(holder)))
        if kind == "dummy":
            self.assertTrue(any(u.kernel_state.get("augment_dummy") for u in sim.living(side)))
        if kind == "running":
            self.assertEqual(sum(e["kind"] == "augment_item" for e in effects), 2)
        if kind == "fourcing":
            for u in units:
                self.assertEqual(buffs[u.uid, "max_hp"], params["hp_per_item"] * len(holder.items))
        if kind == "bodyguard":
            self.assertEqual(buffs[holder.uid, "armor"], params["base"] + size * params["per_level"])
        if kind == "slay":
            self.assertEqual(set(sim.augment_runtime[side][cid]), {"DA_Kaisa19", "DA_Evelynn19"})
        result = sim.run()
        self.assertEqual(result["augments"], choices)
        self.assertEqual([(e["team"], e["augment"], e["combat"]) for e in result["events"]
                          if e["kind"] == "augment"], [(side, cid, True)])
        self.assertFalse(result["truncated"])
        self.check_effect(sim, side, cid, kind, units, pick["state"])
        json.dumps(result, allow_nan=False)

    def check_effect(self, sim, side, cid, kind, units, context):
        runtime = sim.augment_runtime[side][cid]
        states = [u.kernel_state.get("augments", {}).get(cid, {}) for u in units]
        if kind == "deathbringer":
            # The simulator tracks credit even though the Infernal Idol is unmodeled.
            self.assertGreater(runtime["takedowns"], context["takedowns"])
        elif kind == "statues":
            self.assertGreater(runtime["count"], 0)
        elif kind == "hearts":
            self.assertIn("mana", runtime)
        elif kind in ("seraphim", "fighter_flight", "electro", "pit"):
            key = {"seraphim": "regen", "fighter_flight": "move", "electro": "ready_at", "pit": "ticks"}[kind]
            self.assertTrue(any(s.get(key, 0) > 0 for s in states))
        elif kind == "challenger":
            self.assertTrue(all(s["buff"][1] == "as" and s["buff"][2] > 0 for s in states))
        elif kind == "slay":
            self.assertEqual({e["source"] for e in sim.events if e["kind"] == "buff"
                              and e["stat"] == "crit" and e["rule_id"] == "kernel.attack"},
                             set(runtime.values()))
        elif kind == "gunblade":
            self.assertTrue(any(e["kind"] == "heal" and e["source"] == units[0].uid
                                and e["rule_id"] == f"augments.{cid}.heal" and e["amount"] > 0
                                for e in sim.events))
            self.assertTrue(any(e["kind"] == "heal" and e["source"] == units[0].uid
                                and e["rule_id"] == "kernel.attack" and e["amount"] > 0 for e in sim.events))
        elif kind == "orbs":
            self.assertTrue(any(e["kind"] == "heal" and e["source"] == e["target"]
                                and e["rule_id"] == "kernel.death" and e["amount"] > 0
                                and e["source"] in {u.uid for u in units} for e in sim.events))
        elif kind not in ("dummy", "infinity_shield", "lucky_gloves", "manager", "solo_plate"):
            event = {"light_sky": "damage", "drop": "damage", "viktor": "status", "spirit": "heal"}.get(kind, "buff")
            self.assertTrue(any(e["kind"] == event and e["rule_id"].startswith(f"augments.{cid}.")
                                and e.get("value", 1) for e in sim.events), event)

    def test_active_solo_leveling_requires_one_champion(self):
        teams = [board("Heartsteel"), board("Beach Pop")]
        pick = {"id": "DA_SoloLeveling", "state": {"combats_remaining": 3}}
        with self.assertRaisesRegex(ValueError, "exactly one fielded champion"):
            Combat(teams, augments=[[pick], []])


def fight_test(cid):
    def test(self):
        for size, side, enemy in ((6, 0, "Prodigy"), (7, 1, "Slayer"), (8, 0, "Beach Pop")):
            with self.subTest(size=size, side=side, enemy=enemy):
                self.check_fight(cid, size, side, enemy)
    return test


for augment_id in sorted(augments.COMBAT_IDS - set(HEROES.values())):
    setattr(TeamAugmentTests, "test_" + augment_id, fight_test(augment_id))
