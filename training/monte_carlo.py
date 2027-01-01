"""Seeded local matchup estimates. See training/MONTE_CARLO.md."""
import argparse
from collections import Counter
import json
import math
import statistics
import sys

from env import simulate
from training.runner import digest, read, save


def wilson(wins, n):
    """Two-sided 95% Wilson interval for a win against any non-win."""
    if not n:
        return None
    z = 1.959963984540054
    p = wins / n
    center = wins + z*z/2
    radius = z * math.sqrt(n*p*(1-p) + z*z/4)
    return [max(0., (center-radius)/(n+z*z)), min(1., (center+radius)/(n+z*z))]


def run_case(case, *, iterations=200, seed=0, stage=None, domain_randomization=None):
    if type(iterations) is not int or iterations < 1 or type(seed) is not int:
        raise ValueError("Expected a positive integer iteration count and an integer seed")
    if not isinstance(case, dict) or "boards" not in case:
        raise ValueError("Each case must be an object containing boards")
    settings = {"stage": 2, "domain_randomization": False, "dt": .05,
                "max_time": 45, "traits": True, "augments": None, "item_events": None}
    if "priors" in case:
        settings["priors"] = case["priors"]
    unknown = set(case) - settings.keys() - {"boards", "name"}
    if unknown:
        raise ValueError(f"Unknown case keys: {sorted(unknown)}")
    settings.update({k: case[k] for k in settings if k in case})
    if stage is not None:
        settings["stage"] = stage
    if domain_randomization is not None:
        settings["domain_randomization"] = domain_randomization
    settings["snapshot_interval"] = 45
    outcomes = Counter()
    durations = []
    survivors = Counter()
    first = {}
    replays = []
    model = None
    for i in range(seed, seed + iterations):
        result = simulate(case["boards"], seed=i, **settings)
        if model is None:
            model = result["model_sha256"]
            patch = result["patch"]
            first = {u["id"]: Counter() for u in result["snapshots"][0]["units"]}
        elif model != result["model_sha256"]:
            raise RuntimeError("Simulator changed during this case. Repeat with a fixed build.")
        replays.append(digest([i, result["resolution"], result["winner"],
                               result["events"], result["snapshots"]]))
        if result["truncated"]:
            outcomes["truncated"] += 1
            continue
        outcome = "draw" if result["draw"] else ("win" if result["winner"] == 0 else "loss")
        outcomes[outcome] += 1
        durations.append(result["duration"])
        survivors[tuple(sorted(u["id"] for u in result["survivors"]))] += 1
        targets = {}
        for event in result["events"]:
            if event["kind"] == "attack":
                targets.setdefault(event["source"], event["target"])
        for uid, counts in first.items():
            counts[targets.get(uid, "no_attack")] += 1

    n = len(durations)
    counts = {k: outcomes[k] for k in ("win", "draw", "loss", "truncated")}
    return {
        "name": case.get("name"), "patch": patch, "settings": settings,
        "seed": seed, "iterations": iterations, "completed": n, "counts": counts,
        "win_rate": counts["win"]/n if n else None,
        "win_rate_95_wilson": wilson(counts["win"], n),
        "half_draw_score": (counts["win"] + .5*counts["draw"])/n if n else None,
        "duration_seconds": {"mean": statistics.fmean(durations) if n else None,
                             "sd": statistics.stdev(durations) if n > 1 else None,
                             "median": statistics.median(durations) if n else None},
        "survivor_sets": [{"units": list(ids), "count": count}
                          for ids, count in survivors.most_common()],
        "first_attack_targets": {uid: dict(c) for uid, c in first.items()},
        "model_sha256": model, "boards_sha256": digest(case["boards"]),
        "replay_sha256": digest([model, case["boards"], settings, replays]),
    }


def run(payload, **kwargs):
    if isinstance(payload, list):
        if not payload:
            raise ValueError("Empty batch")
        return [run_case(case, **kwargs) for case in payload]
    return run_case(payload, **kwargs)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="JSON case or list of cases, or - for stdin")
    parser.add_argument("--output", help="Optional .data.json destination")
    parser.add_argument("--iterations", type=int, default=200)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--stage", type=int)
    parser.add_argument("--domain-randomization", action=argparse.BooleanOptionalAction)
    args = parser.parse_args(argv)
    try:
        payload = read(args.input) if args.input != "-" else json.load(sys.stdin)
        results = run(payload, iterations=args.iterations, seed=args.seed, stage=args.stage,
                      domain_randomization=args.domain_randomization)
        if args.output:
            save(args.output, results)
        else:
            print(json.dumps(results, indent=2, allow_nan=False))
    except (ValueError, KeyError, TypeError, RuntimeError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
