"""Run from the checkout with python3 -m training.agents.review."""

import argparse
import inspect
from pathlib import Path

from training.agents import evidence as ev
from training.agents import ledger, trials
from training.agents.approval import autoapprove
from training.agents.ledger import line, require
from training.runner import compare_previous, digest, read, save


def report(path):
    r = read(path)
    cases = read(path.parent / "cases.data.json")
    require(
        r["dataset_sha256"] == digest(cases)
        and r["seeds"] == [0, 1, 2]
        and {c["id"] for c in r["cases"]} == set(cases)
        and r["cases"]
        and all(
            c["status"] == "compared" and [s["seed"] for s in c["runs"]] == r["seeds"] for c in r["cases"]
        ),
        "Use complete, frozen runs with seeds 0 1 2",
    )
    return r, cases


def paired(before, after, case=None, local=False):
    base, cases = report(before)
    candidate, _ = report(after)
    require(base["trainer_sha256"] == candidate["trainer_sha256"], "Trainer changed")
    change = compare_previous(candidate, base)
    require(change["mean_delta"] is not None, "Unpaired comparison")
    if case:
        require(cases.get(case["id"]) == case, "Observed case is missing or changed")
    old, new = base["model_files"], candidate["model_files"]
    changed = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
    if local:
        require(
            changed
            and all(
                k.startswith(("combat/champions/", "combat/item/", "combat/trait/"))
                and "/" not in k.split("/", 2)[-1]
                and k.split("/")[-1] not in ("__init__.py", "helpers.py")
                for k in changed
            ),
            "Only local rule changes belong in this skill",
        )
    improved = [c["id"] for c in change["cases"] if c["delta"] < -1e-9]

    def wins(r):
        return {c["id"]: [s["winner"] for s in c["runs"]] for c in r["cases"]}

    left, right = wins(base), wins(candidate)
    return {
        "before": base["env_sha256"],
        "after": candidate["env_sha256"],
        "dataset": base["dataset_sha256"],
        "files": changed,
        "mean_delta": change["mean_delta"],
        "improved": improved,
        "regressed": change["regressed_cases"],
        "winner_changes": {k: [left[k], right[k]] for k in left if left[k] != right[k]},
        "cases": change["cases"],
    }


def log_path(meta):
    return ledger.LOGS / (meta["video"] + ".md")


def investigation(work, stage, action, followup=False):
    """Keep every observed mismatch tied to its search, alternatives and actual test."""
    folder = ev.stage_dir(work, stage)
    notes = read(folder / ("followup-investigation.data.json" if followup else "investigation.data.json"))
    rows = [
        f"**{label}** — {line(notes[key])}"
        for key, label in (
            ("hypothesis", "Hypothesis"),
            ("search", "Evidence search"),
            ("alternative", "Competing explanation"),
            ("counterexample", "Countercheck"),
            ("outcome", "Trial outcome"),
        )
    ]
    artifacts = {"notes": digest(notes)}
    for manifest in sorted(folder.glob("scrub-*.data.json")):
        proof = ev.verify_frames(folder, ev.context(work), manifest)
        artifacts[manifest.name] = digest(proof)
    if action == "investigated":
        require(len(artifacts) > 1, "Capture the usable event with scrub before closing a partial fight")
    if "trial" in notes:
        _, trial = trials.locations(work, stage, notes["trial"])
        delta = paired(
            folder / "before/report.data.json",
            trial / "after/report.data.json",
            read(folder / "case.data.json"),
        )
        require(delta["files"], "Trial did not change runtime behavior")
        artifacts["trial"] = digest(delta)
        artifacts["patch"] = ev.sha(trial / "candidate.patch")
        rows.append(
            f"**Isolated trial** — `{trial.name}/candidate.patch` · {', '.join(delta['files'])} · "
            f"mean loss change {delta['mean_delta']:+.6f} · "
            f"{len(delta['improved'])} improved, {len(delta['regressed'])} regressed."
        )
    elif action == "proposed":
        raise ValueError("A core proposal needs an isolated paired trial")
    elif action not in ("fixed", "reverted") and "probe" not in notes:
        rows.append(f"**Blocked experiment** — {line(notes['blocker'])}")
    if "probe" in notes:
        probe = folder / notes["probe"]
        require(
            probe.resolve().is_relative_to(folder.resolve()) and probe.name.endswith(".data.json"),
            "Use a stage-local probe report",
        )
        result = read(probe)
        for field in ("method", "baseline", "candidate", "counterexample"):
            line(result[field])
        artifacts["probe"] = digest(result)
        rows.append(
            f"**Focused test** — {result['method']} {result['baseline']} {result['candidate']} "
            f"{result['counterexample']}"
        )
    return rows, digest(artifacts)


def append(work, stage, body, receipt, entry=None, followup=False):
    meta = ev.context(work)
    path = log_path(meta)
    folder = ev.stage_dir(work, stage)
    destination = folder / ("followup-receipt.data.json" if followup else "receipt.data.json")
    require(not destination.exists(), "This stage has already been logged")
    marker = f"<!-- {work.name}/{stage}{'/followup' if followup else ''} -->"
    heading = f"## {stage.split('_')[1]} · {stage.split('_')[0]}"
    original = path.read_text() if path.exists() else f"# [{meta['video']}]({meta['url']})\n"
    anchor = "\n" + heading + "\n"
    start = original.find(anchor)
    title = heading if start < 0 else "### Follow-up"
    section = f"\n{title}\n\n{body}\n{marker}\n"
    if marker in original:
        require(section in original, "Stage already logged with different contents")
    else:
        end = original.find("\n## ", start + len(anchor)) if start >= 0 else -1
        end = len(original) if end < 0 else end
        ledger.write(path, original[:end] + section + original[end:])
    if entry:
        ledger.save_proposal(entry)
    save(destination, dict(**receipt, section=section))
    print(path)


def investigate(work, stage, reason):
    """Keep diagnostic evidence even when the full fight is excluded."""
    ev.source(work, ev.context(work))
    folder = ev.stage_dir(work, stage)
    require(not (folder / "checked.data.json").exists(), "Use record for a checked fight")
    rows, token = investigation(work, stage, "investigated")
    append(
        work,
        stage,
        "\n\n".join([f"**Excluded from scoring** — {line(reason)}", *rows]),
        {"skipped": True, "investigation": token, "action": "investigated"},
    )


def skip(work, stage, reason):
    folder = ev.stage_dir(work, stage)
    require(
        not (folder / "checked.data.json").exists()
        and not (folder / "investigation.data.json").exists()
        and not any(folder.glob("scrub-*.data.json")),
        "Resolve the existing review with record or investigate",
    )
    meta = ev.context(work)
    ev.source(work, meta)
    append(
        work, stage, f"**Skipped** — {line(reason)}\n\nNo change or vote. No comparison.", {"skipped": True}
    )


def record(work, stage):
    folder = ev.stage_dir(work, stage)
    require((folder / "checked.data.json").exists(), "Check evidence before running the baseline")
    case, review, proof, token = ev.check(work, stage)
    meta = ev.context(work)
    followup = (folder / "receipt.data.json").exists()
    if followup:
        previous = read(folder / "receipt.data.json")
        require(
            previous.get("token") == token
            and "proposal" not in previous
            and previous["result_sha256"] == digest(read(folder / "result.data.json"))
            and previous["section"] in log_path(meta).read_text(),
            "Original review missing or already voted",
        )
    result = read(folder / ("followup.data.json" if followup else "result.data.json"))
    action = result["action"]
    require(action in ("fixed", "reverted", "matched", "proposed", "observed"), "Unknown action")
    base = folder / "before/report.data.json"
    baseline, cases = report(base)
    require(cases.get(case["id"]) == case, "Baseline differs from checked evidence")
    row = next(c for c in baseline["cases"] if c["id"] == case["id"])
    body = [
        f"**{action.capitalize()}** · [Source at {proof['focus']} s]({meta['url']}{'&' if '?' in meta['url'] else '?'}t={int(proof['focus'])}s) · {proof['start']}–{proof['end']} s",
        f"**Evidence** — {review['observed']} {review['recheck']}",
        f"**Checks** — {review['side0']} {review['side1']} {review['patch_evidence']}",
        f"**Simulation** — {line(result['simulated'])} Mean loss {row['loss']:.6f} across seeds 0, 1, 2.",
        f"**Change** — {line(result['change'])}",
        f"**Improved** — {line(result['improved'])}",
        f"**Regressed** — {line(result['regressed'])}",
        f"**Verification** — {line(result['tests'])}",
        f"Case `{case['id']}` · build `{baseline['env_sha256'][:12]}` · evidence `{token[:16]}`",
    ]
    if review["equips"]:
        body.append(
            "**Timed equips** — applied on the first simulation tick at or after each observation. "
            + ", ".join(f"{g['unit']} {g['item']} at {g['t']} s ({g['evidence']})" for g in review["equips"])
        )
    receipt = {"token": token, "skipped": False, "result_sha256": digest(result)}
    if action == "matched":
        require(
            not followup and all(not s["comparison"]["mismatches"] for s in row["runs"]),
            "Investigate mismatches first",
        )
    else:
        rows, receipt["investigation"] = investigation(work, stage, action, followup)
        receipt["action"] = action
        body.extend(rows)
    if action in ("fixed", "reverted"):
        from env.lib.version import model_manifest

        delta = paired(base, folder / "after/report.data.json", case, local=True)
        require(
            model_manifest({})["sha256"] == delta["after" if action == "fixed" else "before"],
            "Working build does not match the reported outcome",
        )
        receipt["comparison"] = delta
        own = next(x for x in delta["cases"] if x["id"] == case["id"])

        def names(ids):
            return ", ".join(f"`{cid}`" for cid in ids) or "none"

        flips = (
            ", ".join(
                f"`{cid}` seed {seed} from {a} to {b}"
                for cid, (old, new) in delta["winner_changes"].items()
                for seed, (a, b) in enumerate(zip(old, new))
                if a != b
            )
            or "none"
        )
        body.extend(
            [
                f"Trial `{delta['after'][:12]}` · {', '.join(delta['files'])}",
                f"Stage loss {own['before']:.6f} → {own['after']:.6f}. Overall change {delta['mean_delta']:+.6f}.",
                f"Lower loss on {names(delta['improved'])}. Higher loss on {names(delta['regressed'])}.",
                f"Winner changes by team ID — {flips}.",
            ]
        )
    else:
        from env.lib.version import model_manifest

        require(model_manifest({})["sha256"] == baseline["env_sha256"], "Unexpected changes after baseline")
    entry = None
    if action == "proposed":
        p = result["proposal"]
        require(not review["equips"], "Approximate fights cannot vote")
        require(p["champion"] in {u["champion"] for b in case["boards"] for u in b}, "Actor missing")
        entry = ledger.vote(
            p,
            {
                "followup": followup,
                "investigation": receipt["investigation"],
                "video": meta["video"],
                "source_sha256": meta["source_sha256"],
                "agent_run": meta["agent_run"],
                "stage": stage,
                "review": work.name,
                "champion": p["champion"],
                "token": token,
                "source_seconds": proof["focus"],
                "observed": review["observed"],
                "simulated": result["simulated"],
            },
        )
        body.append(
            f"[{p['id']}](core/{p['id']}.json) · {'supports' if p['supports'] else 'contradicts'} · {entry['status']} at review."
        )
        receipt["proposal"] = p["id"]
    append(work, stage, "\n\n".join(body), receipt, entry, followup)


def verify_vote(v, entry):
    require(len(v["review"]) == 32 and v["review"].isalnum(), "Invalid review ID")
    work = ev.WORK / v["review"]
    meta = ev.context(work)
    folder = ev.stage_dir(work, v["stage"])
    case, review, proof, token = ev.check(work, v["stage"])
    require(
        token == v["token"]
        and meta["video"] == v["video"]
        and meta["agent_run"] == v["agent_run"]
        and proof["source_sha256"] == v["source_sha256"]
        and proof["focus"] == v["source_seconds"]
        and not review["equips"]
        and review["observed"] == v["observed"],
        "Recheck original evidence",
    )
    receipt = read(folder / ("followup-receipt.data.json" if v.get("followup") else "receipt.data.json"))
    result = read(folder / ("followup.data.json" if v.get("followup") else "result.data.json"))
    require(
        receipt["investigation"]
        == v["investigation"]
        == investigation(work, v["stage"], "proposed", v.get("followup", False))[1],
        "Recheck trial evidence",
    )
    proposal = result["proposal"]
    require(
        receipt["token"] == token and receipt["section"] in log_path(meta).read_text(), "Missing video log"
    )
    require(
        receipt["result_sha256"] == digest(result)
        and result["action"] == "proposed"
        and result["simulated"] == v["simulated"]
        and receipt["proposal"] == entry["id"]
        and all(proposal[k] == entry[k] for k in ("id", "rule", "current", "proposed"))
        and proposal["supports"] is v["supports"]
        and proposal["champion"] == v["champion"]
        and v["champion"] in {u["champion"] for b in case["boards"] for u in b},
        "Vote differs from the original review",
    )
    return folder


def finish(work):
    meta = ev.context(work)
    require("identity" in meta, "No registered private download to clean up")
    path = ev.source(work, meta)
    stages = [p for p in work.iterdir() if p.is_dir()]
    require(stages, "No reviewed stages")
    for folder in stages:
        stage = folder.name
        receipt = read(ev.stage_dir(work, stage) / "receipt.data.json")
        require(receipt["section"] in log_path(meta).read_text(), "Missing log section")
        if "investigation" in receipt:
            require(
                investigation(work, stage, receipt["action"])[1] == receipt["investigation"],
                "Changed investigation evidence",
            )
        if (folder / "followup.data.json").exists():
            follow = read(folder / "followup-receipt.data.json")
            require(
                follow["section"] in log_path(meta).read_text()
                and follow["result_sha256"] == digest(read(folder / "followup.data.json"))
                and investigation(work, stage, follow["action"], True)[1] == follow["investigation"],
                "Recheck follow-up",
            )
            if "proposal" in follow:
                entry = read(ledger.proposal_path(follow["proposal"]))
                vote = next(v for v in entry["votes"] if v["token"] == follow["token"])
                verify_vote(vote, entry)
        if not receipt["skipped"]:
            require(
                ev.check(work, stage)[-1] == receipt["token"]
                and digest(read(folder / "result.data.json")) == receipt["result_sha256"],
                "Evidence mismatch",
            )
            if "proposal" in receipt:
                entry = read(ledger.proposal_path(receipt["proposal"]))
                v = next((v for v in entry["votes"] if v["token"] == receipt["token"]), None)
                require(v and verify_vote(v, entry).resolve() == folder.resolve(), "Missing ledger entry")
    require(ev.sha(path) == meta["source_sha256"], "Source hash changed")
    path.unlink()
    save(work / "cleanup.data.json", {"removed": meta["source_sha256"], "bytes": meta["identity"][1]})
    print("Deleted private download only", meta["identity"][1])


def core(key, decision=None):
    entry = ledger.pending(key)
    folders = [verify_vote(v, entry) for v in entry["votes"]]
    if decision is None:
        for f in folders:
            print(f)
        return
    result = read(decision)
    outcome = result["outcome"]
    require(outcome in ("ACCEPTED", "REVERTED", "REVISE"), "Unknown decision")
    info = {
        "outcome": outcome,
        "reason": line(result["reason"]),
        "tests": line(result["tests"]),
        "evidence_check": line(result["evidence_check"]),
        "regressions": line(result["regressions"]),
    }
    if outcome != "REVISE":
        from env.lib.version import model_manifest

        delta = paired(Path(result["before"]), Path(result["after"]))
        cases = read(Path(result["before"]).parent / "cases.data.json")
        ids = {read(f / "case.data.json")["id"] for f in folders}
        sources = {ev.context(f.parent)["url"] for f in folders}
        require(
            all(cases.get(c["id"]) == c for c in (read(f / "case.data.json") for f in folders))
            and any(cases[k]["source"]["uri"] not in sources for k in set(cases) - ids),
            "Compare all votes and independent regression cases",
        )
        require(
            delta["files"]
            and model_manifest({})["sha256"] == delta["after" if outcome == "ACCEPTED" else "before"],
            "Restore or apply the evaluated build before recording the decision",
        )
        info.update(holdout=line(result["holdout"]), comparison=delta)
    entry.update(status=outcome, decision=info)
    ledger.save_proposal(entry)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for func in (
        ev.begin,
        ev.capture,
        ev.scrub,
        ev.check,
        trials.isolate,
        trials.experiment,
        investigate,
        skip,
        record,
        finish,
        core,
        autoapprove,
    ):
        sub = commands.add_parser(func.__name__)
        sub.set_defaults(func=func)
        for arg in inspect.signature(func).parameters:
            kind = (
                Path
                if arg in ("work", "decision")
                else float
                if arg in ("offset", "start", "end", "focus", "interval")
                else str
            )
            param = inspect.signature(func).parameters[arg]
            opt = {} if param.default is inspect.Parameter.empty else {"nargs": "?", "default": param.default}
            sub.add_argument(arg, type=kind, **opt)
    args = vars(parser.parse_args())
    func = args.pop("func")
    args.pop("command")
    try:
        value = func(**args)
        if value is not None:
            print(value[-1] if func == ev.check else value)
    except (OSError, ValueError, KeyError, TypeError, IndexError, StopIteration) as error:
        parser.exit(2, f"Blocked. {error}\n")


if __name__ == "__main__":
    main()
