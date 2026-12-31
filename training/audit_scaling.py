"""Check one combat effect per champion at three stars and three stat profiles.

Run with python3 -m training.audit_scaling OUTPUT.data.json from the project root.
Inputs are the pinned units export (compound formulas) and timing export
(star-indexed variables). No observed boards or client damage are inferred.
"""

import collections
import hashlib
import heapq
import importlib
import json
import math
import re
import sys
from pathlib import Path

from env.combat.engine import CHAMPIONS, Combat
from env.combat.patch19_2 import PATCH, SPELLS

root = Path("data/rules/sources")
raw = json.loads((root / "units.data.json").read_text())
tim = {
    r["characterId"]: r
    for r in json.loads((root / "timing/champions.data.json").read_text())
}
mods = {
    cid: importlib.import_module("env.combat.champions." + u["module"])
    for cid, u in CHAMPIONS.items()
}


def formula(c):
    return [
        "".join(t.get("text", "") for t in f.get("formula", []))
        .replace("%i:scale", "")
        .replace("%", "")
        .replace(" × ", "")
        .replace(" + ", "+")
        for f in raw[CHAMPIONS[c]["source_id"]]["ability"]["calculations"].values()
    ]


sources = {}
for p in (root / "units.data.json", root / "timing/champions.data.json"):
    man = json.loads((p.parent / "manifest.data.json").read_text())
    source = man["units"] if "units" in man else man["sources"][p.name]
    assert hashlib.sha256(p.read_bytes()).hexdigest() == source["sha256"]
    sources[str(p)] = source


def profiles(stats, star):
    base = stats["attack_damage"] * 1.5 ** (star - 1)
    return [(base, 100), (base * 1.5, 100), (base, 150)]


def probe_physical(cid, star, ad, ap):
    m = mods[cid]
    sim = Combat(
        [
            [{"champion": cid, "star": star, "position": [0, 3]}],
            [{"champion": "DA_Sett19", "position": [0, 3]}],
        ],
        traits=False,
        seed=0,
    )
    u, v = sim.units
    v.hp = v.stats["max_hp"] = 1e8
    u.stats.update(ad=ad, ap=ap, crit=0)
    u.casts = 3 if cid in ["DA_Yasuo19", "DA_AkaliKDA19"] else 1
    u.attacks = 4 if cid == "DA_Jhin19" else 3
    sim.events.clear()
    if cid in ("DA_Jhin19", "DA_Kaisa19", "DA_Gnar19"):
        m.on_attack(sim, u, v)
    else:
        m.on_cast(sim, u, v)
        if cid in ("DA_Graves19", "DA_Yunara19", "DA_Ashe19"):
            m.on_attack(sim, u, v)
        if cid == "DA_Vayne19":
            m.basic_attack(sim, u, v)
    while sim.queue and sim.queue[0][0] <= 4:
        sim.t, _, callback = heapq.heappop(sim.queue)
        callback()
    hits = [
        e["calculation"]["raw"]
        for e in sim.events
        if e["kind"] == "damage"
        and e["damage_type"] == "physical"
        and e["source"] == u.uid
        and e["target"] == v.uid
        and "calculation" in e
    ]
    return hits, u


patched_dual_ad = {
    "Aphelios": "ADDamage",
    "Camille": "ADDamage",
    "Jinx": "DamagePerMissileAD",
    "Tristana": "ADDamage",
}

single = {
    "Ashe": "ArrowDamageAD",
    "BaronNashor": "ADDamageBase",
    "Briar": "DamageAOEAD",
    "Garen": "Damage",
    "Gnar": "ADDamage",
    "KSante": "ADDamage",
    "Pyke": "BigBoomADDamage",
    "Renekton": "DamageAD",
    "Smeech": "AoEDamageAD",
    "Vayne": "DamageAD",
    "Vi": "ADDamageOnTarget",
    "Wukong": "DamageAD",
    "Yone": "PrimaryDamage",
}
magic = {
    "Ahri": "APDamageBase",
    "Akali_TrueDamage": "SlashTotalDamage",
    "Alistar": "Damage",
    "Alune": "Damage",
    "Amumu": "SpellDamageAP",
    "Annie": "TargetDamageAP",
    "Aurora": "PrimaryDamageAP",
    "Bard": "MeepsDamage",
    "Braum": "DamageAP",
    "DrMundo": "AOEDamageAP",
    "Ekko": "BaseDamageAP",
    "Elise": "Damage",
    "Evelynn": "DamageTarget",
    "Galio": "Damage",
    "Gragas": "DamageAP",
    "Gwen": "RowDamageAP",
    "Illaoi": "APDamage",
    "Janna": "MissileDamageAP",
    "Jax": "APDamage",
    "Karthus": "APDamage",
    "Katarina": "AoEDamageAp",
    "Kayle": "AOEDamageAP",
    "Kennen": "Damage",
    "Kobuko": "APHeal",
    "Leona": "LaserDamageAP",
    "Lillia": "Damage",
    "Locke": "APDamageBase",
    "Lulu": "WhimsyASAP",
    "Lux": "PrimaryDamageAP",
    "Malzahar": "DamageAP",
    "Mel": "APDamage",
    "Mordekaiser": "YeetDamage",
    "Nasus": "SelfHPSAP",
    "Neeko": "DamageAP",
    "Nidalee": "PounceDamageAP",
    "Nunu": "Damage",
    "Olaf": "HealPerAutoAP",
    "Rakan": "APDamage",
    "Rell": "ShieldAmount",
    "RenataGlasc": "ToxinDamageAP",
    "SeraphineIndie": "DamageAP",
    "Sett": "HealAmount",
    "Shyvana": "ShieldAP",
    "Sona": "ActiveDamage",
    "Swain": "MaxHealthGainAP",
    "Syndra": "PrimaryDamageAP",
    "Taliyah": "SmallSpellDamageAP",
    "Taric": "ShieldAmountAP",
    "Teemo": "CastDamage",
    "Thresh": "APHealBase",
    "Tibbers": "ShieldAP",
    "TwistedFate": "PrimaryTargetDamage",
    "Vladimir": "APDamage",
    "Yorick": "APHeal",
    "Yuumi": "DoTDamageAP",
    "Zac": "DamageAP",
    "Ziggs": "InitialDamage",
    "Zoe": "SpellDamageAP",
}


def probe_nonphysical(row, m, name, var, b):
    key = magic[name]
    assert "@" + key + "@" in row["template"]
    row.update(type="other", variable=key, values=var[key][1:4], results=[])
    for star in [1, 2, 3]:
        for ad, ap in profiles(b, star):
            sim = Combat(
                [
                    [{"champion": row["id"], "star": star, "position": [0, 3]}],
                    [{"champion": "DA_Sett19", "position": [0, 3]}],
                ],
                traits=False,
                seed=0,
            )
            u, v = sim.units
            v.stats["max_hp"] = v.hp = 1e8
            u.stats.update(ad=ad, ap=ap, crit=0)
            u.casts = 1
            u.attacks = 1
            if name == "Nidalee":
                u.champion_state["form"] = "cougar"
            hp = u.stat("max_hp")
            counts = collections.defaultdict(list)

            def wrap(k, fn, u=u, v=v, counts=counts):
                def observe(*args, **kw):
                    if args[0] is u and (k != "damage" or args[1] is v):
                        counts[k].append(
                            args[2] if k in ("damage", "dot", "buff") else args[1]
                        )
                    return fn(*args, **kw)

                return observe

            for k in ("damage", "heal", "shield", "buff"):
                setattr(sim, k, wrap(k, getattr(sim, k)))
            if name in ("Nunu", "Kennen"):
                # An elapsed argument alone does not advance the combat clock.
                sim.t = 1.
                m.on_tick(sim, u, 1)
            elif name == "Olaf":
                m.on_attack(sim, u, v)
            else:
                m.on_cast(sim, u, v)
                if name == "Gragas":
                    m.on_attack(sim, u, v)
                if name == "TwistedFate":
                    m.basic_attack(sim, u, v)
            until = 15 if name == "RenataGlasc" else 5
            while sim.queue and sim.queue[0][0] <= until:
                sim.t, _, callback = heapq.heappop(sim.queue)
                callback()
            kind = (
                "heal"
                if name in ("Kobuko", "Olaf", "Nasus", "Sett", "Thresh", "Yorick")
                else "shield"
                if name in ("Shyvana", "Rell", "Taric", "Tibbers")
                else "buff"
                if name in ("Lulu", "Swain")
                else "damage"
            )
            row["event"] = kind
            expect = var[key][star] * ap / 100
            if name == "Akali_TrueDamage" and "Tank" in v.definition["role_source"]:
                expect *= 1.5
            if name == "DrMundo":
                expect += hp * var["AOEDamageHealth"][star] / 100
            if name == "Gragas":
                expect = (expect + 0.06 * hp) * (
                    1.12 if star == 3 and "DA_KDA19" in u.definition["traits"] else 1
                )
            if name in ("Kobuko", "Olaf"):
                expect += 0.01 * hp
            if name == "Sett":
                expect += 0.04 * hp
            if name == "Shyvana":
                expect += 0.10 * hp
            if name == "Yorick":
                expect += 0.08 * hp
            if name == "Taliyah" and u.casts % var["WaveEveryNthCast"][star] == 0:
                expect = (
                    ap
                    / 100
                    * (
                        var["SpellDamageAP"][star]
                        + var["PercentMaxHPDamageAP"][star] / 100 * v.stat("max_hp")
                    )
                )
            if name == "Lulu":
                expect = u.base_as * (0.35 + expect / 100)
            if name == "Mordekaiser":
                expect *= 1.25
            if name == "RenataGlasc":
                expect *= 2
            values = counts[kind]
            actual = values[0] if values else None
            if name == "Malzahar":
                # The two beam pulses precede each splash packet.
                actual = sum(values[::3]) + sum(values[1::3]) if len(values) == 12 else None
            elif name == "RenataGlasc":
                actual = sum(values) if len(values) == 60 else None
            elif name == "Nasus":
                actual = sum(values[:2])
            elif name in ("SeraphineIndie", "Yorick"):
                actual = sum(values)
            row["results"].append(
                {
                    "star": star,
                    "ad": ad,
                    "ap": ap,
                    "expected": round(expect, 6),
                    "actual": None if actual is None else round(actual, 6),
                    "first_three": values[:3],
                    "match": actual is not None
                    and math.isclose(expect, actual, abs_tol=1e-5),
                }
            )
    row["formula_status"] = (
        "pass"
        if all(x["match"] for x in row["results"])
        else "mismatch"
        if all(x["actual"] is not None for x in row["results"])
        else "unresolved"
    )


def audit():
    rows = []
    for c, m in mods.items():
        k = CHAMPIONS[c]["source_id"]
        src = tim[k]
        p = m.PLAN
        name = c[3:-2]
        t = src["ability"]
        var = {x["name"]: x["value"] for x in t["variables"]}
        fields = SPELLS.get(c, {})
        patched = dict(var)
        for key, (values, *_) in fields.items():
            patched[key] = [values[0], *values, values[-1]]
        b = {**CHAMPIONS[c]["base_stats"], **m.BASE_STATS_OVERRIDES}
        diff = {
            key: [b[key], src["stats"][x]]
            for key, x in zip(
                [
                    "health",
                    "attack_damage",
                    "attack_speed",
                    "armor",
                    "magic_resist",
                    "attack_range",
                    "starting_mana",
                    "max_mana",
                ],
                [
                    "hp",
                    "damage",
                    "attackSpeed",
                    "armor",
                    "magicResist",
                    "range",
                    "initialMana",
                    "mana",
                ],
            )
            if b[key] != src["stats"][x]
        }
        matches = m.SOURCE_VARIABLES == patched
        for values, *paths in fields.values():
            for idx, *term in paths:
                packet = p["cast"][idx]
                if term:
                    packet = packet["terms"][term[0]]
                matches &= packet["values"] == values
        if c == "DA_19_Ahri":
            matches = (list(m.FOX_FIRES_PER_CAST) == patched["FoxFiresPerCast"][1:4]
                       and p["cast"][0]["values"] == patched["APDamageBase"][1:4]
                       and p["cast"][1]["values"] == patched["APDamageSecondary"][1:4])
        row = {
            "id": c,
            "source_id": k,
            "module": m.__file__.split("/env/")[-1],
            "module_sha256": hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest(),
            "variables_match": m.SOURCE_VARIABLES == var,
            "patched_variables_match": matches,
            "cast_lock_match": (
                p.get("source_cast_seconds"),
                p.get("mana_lock_seconds"),
            )
            == (src["cast"]["castSeconds"], src["cast"]["lockSeconds"]),
            "stat_differences_vs_tftraits": diff,
            "formula_status": "not tested",
        }
        rows.append(row)
        dual = next(
            (
                re.fullmatch(r"([\d/]+)AD\+([\d/]+)AP", f)
                for f in formula(c)
                if "AD+" in f
            ),
            None,
        )
        if not dual and name not in single:
            row["template"] = t["descriptionTemplate"]
            probe_nonphysical(row, m, k[3:-2], patched, b)
            continue
        if dual:
            aa, bb = [[float(x) for x in g.split("/")] for g in dual.groups()]
            assert any(
                calc["value"][:3] == [a + b for a, b in zip(aa, bb)]
                for calc in raw[k]["ability"]["calculations"].values()
            ), c
            assert all(any(v[1:4] == a for v in var.values()) for a in [aa, bb]), c
            if name in patched_dual_ad:
                key = patched_dual_ad[name]
                assert var[key][1:4] == aa, c
                aa = patched[key][1:4]
        else:
            aa = patched[single[name]][1:4]
            bb = [0, 0, 0]
        index = {"Draven": 1, "Jhin": 1, "Yasuo": 1}.get(name, 0)
        row.update(
            type="AD+AP" if dual else "other AD",
            ad=aa,
            ap=bb,
            template=t["descriptionTemplate"],
            selected_physical_hit=index + 1,
            results=[],
        )
        for star in (1, 2, 3):
            for ad, ap in profiles(b, star):
                hits, u = probe_physical(c, star, ad, ap)
                ratio = ad / (b["attack_damage"] * 1.5 ** (star - 1))
                expect = (
                    aa[star - 1] * (max(ratio, ap / 100) if name == "Yone" else ratio)
                    + bb[star - 1] * ap / 100
                )
                if name == "Renekton":
                    expect += 0.08 * u.stat("max_hp")
                if name == "Tristana":
                    expect *= 2
                actual = hits[index] if len(hits) > index else None
                row["results"].append(
                    {
                        "star": star,
                        "ad": ad,
                        "ap": ap,
                        "expected": round(expect, 6),
                        "actual": None if actual is None else round(actual, 6),
                        "physical_hit_count": len(hits),
                        "first_three": hits[:3],
                        "match": actual is not None
                        and math.isclose(expect, actual, abs_tol=1e-5),
                    }
                )
        row["formula_status"] = (
            "pass"
            if all(x["match"] for x in row["results"])
            else "mismatch"
            if all(x["actual"] is not None for x in row["results"])
            else "unresolved"
        )
    for row in rows:
        if not row["patched_variables_match"] and row["formula_status"] == "pass":
            row["formula_status"] = "variable mismatch"
    data = {
        "patch": PATCH,
        "sources": sources,
        "method": "Normalized AD relative to unmodified star-specific attack damage. 94 active modules checked for declarations. Direct isolated champion hooks, one adjacent high-health enemy, traits disabled, seed 0, up to 5s of scheduled effects (15s for Renata). Physical cases use first raw physical hit except Draven vortex, Jhin fourth shot and Yasuo third-cast AoE. Tristana last bomb doubled. Yone uses higher stat. Renekton includes current max HP. Other cases compare the named hook input before mitigation or caps. Taliyah uses her wave at three stars, Nidalee uses cougar, Twisted Fate uses empowered basic attack. Only the selected component is scored. This is a source consistency test, not client certification.",
        "rows": rows,
    }
    return data


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 -m training.audit_scaling OUTPUT.data.json")
    result = audit()
    Path(sys.argv[1]).write_text(json.dumps(result, indent=2) + "\n")
    failures = [r["id"] for r in result["rows"] if r["formula_status"] != "pass"]
    print(collections.Counter((r["type"], r["formula_status"]) for r in result["rows"]))
    if failures:
        sys.exit("Failed effects: " + ", ".join(failures))
