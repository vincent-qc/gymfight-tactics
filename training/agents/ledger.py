"""One shared, reviewable proposal per rule hypothesis. Only provenanced votes count."""

import json
import re

from training.runner import PROJECT, STORE, read

LOGS = PROJECT / "combat-reviews"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def line(value):
    require(
        isinstance(value, str) and value.strip() and len(value.splitlines()) == 1,
        "Supply a nonempty single line of evidence",
    )
    return value.strip()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text)
    tmp.replace(path)


def proposal_path(key):
    require(re.fullmatch(r"CORE-[a-z0-9-]{1,64}", key), "Use CORE-<short-slug>")
    return LOGS / "core" / (key + ".json")


def save_proposal(entry):
    write(proposal_path(entry["id"]), json.dumps(entry, indent=2, allow_nan=False) + "\n")


def status(entry):
    if entry.get("decision"):
        return entry["decision"]["outcome"]
    # One original broadcast contributes at most one vote, even across many games.
    votes = entry["votes"]
    require(
        all(type(v["supports"]) is bool for v in votes)
        and all(len({v[field] for v in votes}) == len(votes) for field in ("video", "source_sha256")),
        "Duplicate source or invalid vote",
    )
    yes = [v for v in votes if v["supports"]]
    minimum, champions, runs, percent = (3, 2, 2, 75) if entry["confidence"] == "open" else (5, 3, 3, 85)
    if (
        len(yes) >= minimum
        and len(yes) * 100 >= percent * len(votes)
        and len({v["champion"] for v in yes}) >= champions
        and len({v["agent_run"] for v in yes}) >= runs
    ):
        return "PASSED"
    return "ACCUMULATING"


def vote(proposal, evidence):
    key = proposal["id"]
    path = proposal_path(key)
    require(type(proposal["supports"]) is bool, "Specify supports true or false")
    rules = {r["id"]: r for r in read(STORE / "rules/agents/gaps.data.json")}
    rule = rules[proposal["rule"]]
    definition = {
        "id": key,
        "rule": rule["id"],
        "confidence": rule["status"],
        "current": line(proposal["current"]),
        "proposed": line(proposal["proposed"]),
    }
    entry = read(path) if path.exists() else dict(**definition, votes=[])
    require(all(entry[k] == v for k, v in definition.items()), "Proposal or rule has changed")
    require("decision" not in entry, "Closed proposal. Reference its ID in a new revision")
    row = dict(**evidence, supports=proposal["supports"])
    for previous in entry["votes"]:
        if previous["video"] == row["video"] or previous["source_sha256"] == row["source_sha256"]:
            require(previous == row, "Existing source vote. Log further observations without a vote")
            return entry
    entry["votes"].append(row)
    entry["status"] = status(entry)
    return entry


def pending(key):
    entry = read(proposal_path(key))
    require(entry["id"] == key and status(entry) == "PASSED", "Only PASSED proposals can be tried")
    rule = next(r for r in read(STORE / "rules/agents/gaps.data.json") if r["id"] == entry["rule"])
    require(rule["status"] == entry["confidence"], "Rule changed since voting. Reassess")
    return entry
