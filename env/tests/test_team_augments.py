"""Full fights for combat selections absent from the equipped matchup suite."""
import json
import unittest

from env.combat import augments
from env.combat.engine import Combat
from training.loadouts import equipped_cases
from training.matchups import board


def selection(cid, team):
    history = {f"0:{i}": 2 for i in range(len(team))}
    context = dict(
        champion_uid="0:0", received_uids=["0:0"], bias_uids=["0:0"], manager_uids=["0:0"],
        unlockable_ids=[c if c.startswith("DA_") else f"DA_{c}19"
                        for c in (unit["champion"] for unit in team)],
        level=len(team), rounds_fought=3, player_health=70, trait="DA_Heartsteel19",
        interest_earned=2, combats_fought_by_unit=history, permanent_health_by_unit=history,
        gifts=50, executions=1, bling=30, side="A", takedowns=2,
        partner_active_traits=["DA_Jazz19"], takedowns_by_unit=history,
        dummy_health=1200, statue_health_fraction=.5, combats_remaining=0,
    )
    fields = augments.CATALOG[cid]["rule"].get("requires", [])
    return {"id": cid, "state": {key: context[key] for key in fields}}


class TeamAugmentTests(unittest.TestCase):
    def check_fight(self, teams, pick):
        choices = [[pick], []]
        result = Combat(teams, stage=5, seed=19, augments=choices).run()
        self.assertEqual(result["augments"], choices)
        self.assertEqual([(e["team"], e["augment"], e["combat"]) for e in result["events"]
                          if e["kind"] == "augment"], [(0, pick["id"], True)])
        self.assertFalse(result["truncated"])
        json.dumps(result, allow_nan=False)

    def test_remaining_combat_selections(self):
        covered = {augments.resolve_id(value) for case in equipped_cases()
                   for side in case["augments"] for value in side}
        for cid in sorted(augments.COMBAT_IDS - covered):
            with self.subTest(augment=cid):
                name = next((n for key, n in (("KDA", "K/DA"), ("ChanceOfSlay", "K/DA"),
                             ("Classical", "Classical"), ("IonicSpark", "Ionic Spark"),
                             ("Pentakill", "Pentakill"), ("Rock", "Rock")) if key in cid),
                            "Heartsteel")
                team = board(name)
                self.check_fight([team, board("Beach Pop", flip=True)], selection(cid, team))

    def test_active_solo_leveling_requires_one_champion(self):
        teams = [board("Heartsteel"), board("Beach Pop")]
        pick = {"id": "DA_SoloLeveling", "state": {"combats_remaining": 3}}
        with self.assertRaisesRegex(ValueError, "exactly one fielded champion"):
            Combat(teams, augments=[[pick], []])
        self.check_fight([teams[0][:1], teams[1]], pick)
