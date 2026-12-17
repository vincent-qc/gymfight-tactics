"""Derive replay inputs from verified inventory transitions without altering archived labels."""

from collections import Counter
from copy import deepcopy

from env.combat.items import schedule


def verify_inventories(case, events, restore=False):
    owners = {
        f"{team}:{i}": unit for team, board in enumerate(case["boards"]) for i, unit in enumerate(board)
    }
    mapping = case.get("unit_map", {})
    for shot in case["snapshots"]:
        current = {uid: u["items"] for uid, u in owners.items()}
        for event in events:
            if event["t"] <= shot["t"] + 1e-8:
                current[event["unit"]] = event["after"]
        for u in shot["units"]:
            uid = mapping.get(u["id"], u["id"])
            if uid not in owners:
                continue
            if restore and any(e["unit"] == uid for e in events):
                u["items"] = list(current[uid])
            elif u.get("items") is not None and Counter(u["items"]) != Counter(current[uid]):
                raise ValueError(f"Unexpected inventory for {uid} at {shot['t']} s")


def validate(case):
    config = case["config"]
    limit = min(5, config.get("max_time", 45), case["snapshots"][-1]["t"])
    events = schedule(case["boards"], config["item_events"], limit)
    if not events or "item-added" in case.get("tags", []):
        raise ValueError("Missing scheduled events or an existing item exclusion")
    verify_inventories(case, events)


def derive(original, timing="midpoint"):
    """Restore the archived pre-equip inventory and replay the measured changes."""
    if timing not in ("early", "midpoint", "late"):
        raise ValueError("Choose early, midpoint or late")
    case = deepcopy(original)
    if case["config"].get("item_events"):
        validate(case)
        return case
    changes = case.get("inventory_changes") or case.get("equip_adjustments")
    if not changes or not case.get("comparison", {}).get("approximate"):
        return case
    events = []
    for row in changes:
        start, end = row["t"] if "t" in row else (row["t_min"], row["t_max"])
        if not 0 < start <= end <= 5 or not row.get("evidence"):
            raise ValueError("Need an evidenced equip window within five seconds")
        t = {"early": start, "midpoint": (start + end) / 2, "late": end}[timing]
        events.append(
            {
                "t": round(t, 8),
                "unit": row.get("unit", row.get("id")),
                "before": row["before"],
                "after": row["after"],
            }
        )
    events.sort(key=lambda e: e["t"])
    for uid in sorted({e["unit"] for e in events}):
        team, index = map(int, uid.split(":"))
        board_unit = case["boards"][team][index]
        chain = [e for e in events if e["unit"] == uid]
        if Counter(board_unit["items"]) != Counter(chain[-1]["after"]):
            raise ValueError("Archived loadout does not match the final equip")
        if "visible_boards" in case and Counter(case["visible_boards"][team][index]["items"]) != Counter(
            chain[0]["before"]
        ):
            raise ValueError("Starting inventory contradicts visible evidence")
        for shot in case["snapshots"]:
            for u in shot["units"]:
                if (
                    case.get("unit_map", {}).get(u["id"], u["id"]) == uid
                    and u.get("items") is not None
                    and Counter(u["items"]) != Counter(board_unit["items"])
                ):
                    raise ValueError("Only restore previously normalized inventories")
        board_unit["items"] = list(chain[0]["before"])
    case["config"]["item_events"] = events
    verify_inventories(case, events, restore=True)
    validate(case)
    case["comparison"]["timing"] = timing
    case["comparison"]["basis"] = "Timed inventory changes from measured frame brackets"
    case["assumptions"] = [a for a in case.get("assumptions", []) if "training loadout at t=0" not in a]
    return case


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    from training.runner import load_cases, readiness, save

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--timing", choices=("early", "midpoint", "late"), default="midpoint")
    args = parser.parse_args()
    converted = [derive(c, args.timing) for _, c in load_cases(args.inputs)]
    for case in converted:
        reasons = readiness(case)
        if reasons:
            parser.error(f"{case['id']} blocked. {' / '.join(reasons)}")
    args.output.mkdir(parents=True, exist_ok=False)
    for case in converted:
        save(args.output / (case["id"] + ".data.json"), case)
    print(len(converted), "cases prepared in", args.output)
