"""Distinct equipped matchups for the combat regression suite and Monte Carlo CLI."""
import json

from env.combat import augments
from env.game.state import ARTIFACTS
from training.matchups import POOLS, cases

ART = sorted(ARTIFACTS)
RADIANT = ("DA_BrambleVestRadiant", "DA_WarmogsArmorRadiant",
           "DA_DragonsClawRadiant", "DA_AdaptiveHelm_Radiant")
FRONT = ("SunfireCape", "BrambleVest", "DragonsClaw", "IonicSpark", "AdaptiveHelm",
         "WarmogsArmor", "GargoyleStoneplate", "SteadfastHeart")
MAGIC = ("BlueBuff", "JeweledGauntlet", "ArchangelsStaff", "SpearOfShojin", "HextechGunblade")
PHYSICAL = ("InfinityEdge", "Deathblade", "LastWhisper", "GuinsoosRageblade", "GiantSlayer")
BONUSES = ("Healing Orbs", "Glass Cannon", "Boxing Lessons", "Group Hug", "Piñata",
           "DA_JeweledLotus_II", "DA_FocusedFire", "DA_StandUnited", "DA_Ascension",
           "DA_CyberneticImplants_Gold", "DA_CyberneticUplink_Gold", "DA_GiantAndMighty")
HEROES = {row["rule"]["params"]["champion"]: key for key, row in augments.CATALOG.items()
          if key in augments.COMBAT_IDS and row["rule"]["kind"] == "hero"}


def equipped_cases():
    index = 0
    for size in POOLS:
        for case in cases(size):
            # Base pairs share their dictionaries. Give each loadout independent state.
            teams = []
            bonuses = []
            for side, original in enumerate(case["boards"]):
                units = [dict(u, position=u["position"][:], items=[]) for u in original]
                teams.append(units)
                tank = units[0]
                carry = next(u for u in units if u["position"][0] == 3)
                slot = units.index(carry)
                magic = "DA_JeweledGauntlet" in original[slot]["items"]
                pool = MAGIC if magic else PHYSICAL
                k = index + 5 * side
                tank["items"] = ["DA_" + FRONT[k % len(FRONT)]]
                carry["items"] = ["DA_" + pool[k % len(pool)]]
                if size >= 6:
                    carry["items"].append("DA_" + pool[(k+2) % len(pool)])
                if side == index % 2:
                    artifact = ART[index % len(ART)]
                    defensive = ("Aegis", "Mail", "Crest", "Hullcrusher", "Indomitable",
                                 "ForbiddenIdol", "Mittens", "TitanicHydra", "EternalPact")
                    holder = tank if any(tag in artifact for tag in defensive) else carry
                    holder["items"].append(artifact)
                elif size >= 7:
                    tank["items"][0] = RADIANT[(index // 2) % len(RADIANT)]
                if size in (6, 7) and k % 3 == 0:
                    units[1]["star"] = 3
                hero = next((HEROES[key] for u in units
                             if (key := "DA_" + u["champion"] + "19") in HEROES), None)
                bonuses.append([hero if hero and k % 3 == 1 else BONUSES[k % len(BONUSES)]])
            yield dict(case, name=f"loadout {index} {case['name']}", boards=teams, augments=bonuses)
            index += 1


if __name__ == "__main__":
    print(json.dumps(list(equipped_cases())))
