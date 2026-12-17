"""Evaluate a measured shared change against the frozen panel before adoption."""

from pathlib import Path

from env.lib.version import model_manifest
from training.agents import ledger
from training.agents.ledger import line, require
from training.runner import STORE, read


def summarize(cases, before, after, primary):
    """Measure the trigger separately from fights in independent broadcasts."""
    left, right = ({c["id"]: c for c in r["cases"]} for r in (before, after))
    require(len(left) == len(before["cases"]) and len(right) == len(after["cases"]), "Duplicate case")
    sources = {cases[cid]["source"]["uri"] for cid in primary}
    controls = [cid for cid, c in cases.items() if c["source"]["uri"] not in sources]
    require(
        len(controls) >= 25 and len({cases[k]["source"]["uri"] for k in controls}) >= 3,
        "Need 25 controls from at least three other broadcasts",
    )
    fights = set()
    for c in cases.values():
        src = c["source"]
        key = src["uri"], src["game_id"], src["round"]
        require(src["kind"] == "video" and key not in fights, "Only distinct video fights count")
        fights.add(key)
        if c.get("comparison", {}).get("approximate"):
            require(
                c["config"].get("item_events"), "Replay approximate starting items at their measured times"
            )
    clean = [
        cid
        for cid in controls
        if not cases[cid].get("comparison", {}).get("approximate")
        and not cases[cid]["config"].get("item_events")
    ]
    require(len(clean) >= 15, "Need at least 15 controls without timed equipment")

    def metrics(ids):
        old, new = [sum(r[k]["loss"] for k in ids) / len(ids) for r in (left, right)]
        require(old > 0, "No baseline loss to improve")
        wins = [0, 0]
        errors = [0, 0]
        for k in ids:
            case = cases[k]
            last = case["snapshots"][-1]
            teams = {
                case.get("unit_map", {}).get(u["id"], u["id"]).split(":")[0]
                for u in last["units"]
                if u.get("alive") is True
            }
            require(
                last.get("terminal")
                and len(teams) == 1
                and teams <= {"0", "1"}
                and all(isinstance(u.get("alive"), bool) for u in last["units"]),
                "Need unambiguous winners",
            )
            winner = int(next(iter(teams)))
            for i, r in enumerate((left, right)):
                wins[i] += sum(s["winner"] == winner for s in r[k]["runs"])
                errors[i] += sum(s["comparison"]["mismatches"] for s in r[k]["runs"])
        return {
            "fights": len(ids),
            "before": old,
            "after": new,
            "relative_gain": (old - new) / old,
            "improved": sum(right[k]["loss"] < left[k]["loss"] - 1e-9 for k in ids),
            "regressed": sum(right[k]["loss"] > left[k]["loss"] + 1e-9 for k in ids),
            "correct_winners": wins,
            "mismatches": errors,
        }

    return {
        "trigger": metrics(sorted(primary)),
        "controls": metrics(controls),
        "without_equips": metrics(clean),
    }


def qualifies(summary):
    trigger, panel = summary["trigger"], summary["controls"]
    n = panel["fights"]
    old, new = panel["correct_winners"]
    return (
        trigger["relative_gain"] >= 0.10
        and trigger["mismatches"][1] < trigger["mismatches"][0]
        and panel["relative_gain"] >= 0.03
        and panel["improved"] * 3 >= n * 2
        and panel["mismatches"][1] < panel["mismatches"][0]
        and (old - new) * 100 <= 3 * 3 * n
        and summary["without_equips"]["relative_gain"] > 0
    )


def autoapprove(key, before, after, verification=None):
    """Check a private build first. Record acceptance only when that build is installed and tested."""
    from training.agents.review import paired, report, verify_vote
    from training.constraints import validate_policy

    entry = read(ledger.proposal_path(key))
    require(entry["id"] == key and "decision" not in entry and entry["votes"], "Need a pending proposal")
    ledger.status(entry)
    require(all(v["supports"] for v in entry["votes"]), "Counterevidence requires independent review")
    # Each vote is bound to this exact rule, wording, actor and independent
    # source by ledger.status and verify_vote. Controls are never votes.
    if len({v["champion"] for v in entry["votes"]}) < 2:
        return {"status": "NEEDS_REVIEW", "reason": "Need two distinct champions supporting this hypothesis"}
    rule = next(r for r in read(STORE / "rules/agents/gaps.data.json") if r["id"] == entry["rule"])
    require(
        rule["status"] == entry["confidence"] and rule["status"] in ("open", "confirmed_project_decision"),
        "Only open behavior and project estimates qualify",
    )
    folders = [verify_vote(v, entry) for v in entry["votes"]]
    primary = [read(f / "case.data.json") for f in folders]
    before, after = Path(before), Path(after)
    delta = paired(before, after)
    require(
        delta["files"]
        and all(k.startswith("combat/") and k.endswith(".py") and k in rule["files"] for k in delta["files"]),
        "Change only the proposed combat rule files",
    )
    base, cases = report(before)
    candidate, _ = report(after)
    require(all(cases.get(c["id"]) == c for c in primary), "Replay each verified voting case unchanged")
    for path, r in ((before, base), (after, candidate)):
        frozen = path.parent / "rules/env"
        manifest = model_manifest({}, frozen)
        require(
            manifest["sha256"] == r["env_sha256"] and manifest["files"] == r["model_files"],
            "Frozen model changed",
        )
        require(not validate_policy(STORE / "baseline/env", frozen), "Source policy violation")
    summary = summarize(cases, base, candidate, {c["id"] for c in primary})
    if not qualifies(summary):
        return {"status": "NEEDS_REVIEW", "metrics": summary}
    live = model_manifest({})["sha256"]
    require(live in (delta["before"], delta["after"]), "Live simulator differs from the measured pair")
    if verification is None:
        return {"status": "AUTOAPPROVED", "build": delta["after"], "metrics": summary}
    require(live == delta["after"], "Install and test the measured candidate before recording adoption")
    entry.update(
        status="ACCEPTED",
        decision={
            "outcome": "ACCEPTED",
            "method": "automatic paired comparison",
            "tests": line(verification),
            "metrics": summary,
            "comparison": delta,
            "reports": [str(p.relative_to(STORE.parent)) for p in (before.resolve(), after.resolve())],
        },
    )
    ledger.save_proposal(entry)
    return {"status": entry["status"], "metrics": summary}
