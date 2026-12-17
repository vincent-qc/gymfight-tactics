"""Try a runtime change on a private copy of a frozen baseline."""

import difflib
import re
import shutil

from env.lib.version import model_manifest
from training.agents import evidence as ev
from training.agents.ledger import require
from training.runner import read, run, save


def locations(work, stage, name):
    ev.context(work)
    folder = ev.stage_dir(work, stage)
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,60}", name), "Use a short trial name")
    trial = folder / "trials" / name
    require(trial.resolve().is_relative_to(folder.resolve()), "Invalid trial directory")
    return folder, trial


def isolate(work, stage, name):
    folder, trial = locations(work, stage, name)
    require((folder / "checked.data.json").exists(), "Freeze observations before a trial")
    case = ev.check(work, stage)[0]
    before = folder / "before"
    report = read(before / "report.data.json")
    require(read(before / "cases.data.json").get(case["id"]) == case, "Wrong baseline")
    source = before / "rules"
    require(model_manifest({}, source / "env")["sha256"] == report["env_sha256"], "Baseline changed")
    trial.mkdir(parents=True, exist_ok=False)
    for part in ("env", "data"):
        shutil.copytree(source / part, trial / part)
    return trial / "env"


def experiment(work, stage, name):
    folder, trial = locations(work, stage, name)
    require(not (trial / "after").exists(), "Use a new trial name for each experiment")
    before = folder / "before"
    case = ev.check(work, stage)[0]
    base = read(before / "report.data.json")
    cases = read(before / "cases.data.json")
    require(cases.get(case["id"]) == case, "Wrong trial case")
    old, new = before / "rules/env", trial / "env"
    original = model_manifest({}, old)
    candidate = model_manifest({}, new)
    require(original["sha256"] == base["env_sha256"], "Baseline changed")
    require(original["files"].keys() == candidate["files"].keys(), "Change existing runtime files only")
    patch = []
    for key, value in candidate["files"].items():
        if original["files"][key] != value:
            require(
                key.startswith("combat/") and key.endswith(".py"), "Keep scoring, geometry and data fixed"
            )
            patch.extend(
                difflib.unified_diff(
                    (old / key).read_text().splitlines(True),
                    (new / key).read_text().splitlines(True),
                    "a/env/" + key,
                    "b/env/" + key,
                )
            )
    require(patch, "Edit the private candidate before running it")
    inputs = trial / "inputs"
    for cid, frozen in cases.items():
        require(re.fullmatch(r"[\w-]+", cid) and cid == frozen["id"], "Invalid case ID")
        save(inputs / (cid + ".data.json"), frozen)
    (trial / "candidate.patch").write_text("".join(patch))
    result = run(
        [inputs],
        trial / "after",
        previous=before / "report.data.json",
        source=new,
        seeds=tuple(base["seeds"]),
        memory_mb=800,
    )
    require(result["before_after"]["mean_delta"] is not None, "Trial incomplete. Inspect worker logs")
    return result["before_after"]
