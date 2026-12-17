"""Local-only video review. Retain timestamped frames and original annotations."""

import hashlib
import math
import os
import re
import subprocess
from collections import Counter
from copy import deepcopy
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

from training.agents.ledger import line, require
from training.runner import STORE, digest, read, readiness, save

WORK = STORE / "reviews"


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def begin(url, offset, agent_run):
    u = urlparse(url)
    require(u.scheme == "https" and math.isfinite(offset) and offset >= 0, "Check URL and offset")
    if u.hostname in ("www.twitch.tv", "twitch.tv") and re.fullmatch("/videos/[0-9]+/?", u.path):
        video = "tv_" + u.path.split("/")[2]
        url = "https://www.twitch.tv/videos/" + video[3:]
    else:
        require(
            u.hostname in ("www.youtube.com", "youtube.com", "youtu.be"), "Use original YouTube or Twitch URL"
        )
        key = u.path.strip("/") if u.hostname == "youtu.be" else parse_qs(u.query)["v"][0]
        require(re.fullmatch("[a-zA-Z0-9_-]{11}", key), "Check YouTube ID")
        video, url = "yt_" + key, "https://www.youtube.com/watch?v=" + key
    work = WORK / uuid4().hex
    work.mkdir(parents=True)
    save(work / "run.data.json", {"video": video, "url": url, "offset": offset, "agent_run": line(agent_run)})
    return work


def context(work):
    require(
        work.resolve().parent == WORK.resolve()
        and not work.is_symlink()
        and re.fullmatch("[0-9a-f]{32}", work.name),
        "Use the review directory from begin",
    )
    meta = read(work / "run.data.json")
    require(re.fullmatch(r"tv_[0-9]+|yt_[\w-]{11}", meta["video"]), "Invalid video ID")
    return meta


def stage_dir(work, stage):
    require(re.fullmatch(r"g[0-9]{3}_[1-9][0-9]?-[1-9][0-9]?", stage), "Use g001_2-1 etc.")
    folder = work / stage
    require(not folder.is_symlink(), "Stage must be a real directory")
    return folder


def source(work, meta):
    path = work / "source.mp4"
    require(
        path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1 and path.stat().st_size > 0,
        "Use only a new private download named source.mp4",
    )
    identity = [path.stat().st_ino, path.stat().st_size, path.stat().st_mtime_ns]
    if "identity" not in meta:
        meta.update(identity=identity, source_sha256=sha(path))
        save(work / "run.data.json", meta)
    require(identity == meta["identity"], "Source changed during review")
    return path


def capture(work, stage, start, end, focus):
    meta = context(work)
    path = source(work, meta)
    folder = stage_dir(work, stage)
    require(meta["offset"] <= start < focus < end <= start + 45, "Supply source seconds spanning one fight")
    require(
        not (folder / "capture.data.json").exists() and not (folder / "receipt.data.json").exists(),
        "Already captured or recorded",
    )
    return _extract(folder, path, meta, start, end, focus, 0.5, folder / "capture.data.json")


def scrub(work, stage, start, end, interval=0.1):
    """Collect another independent source window, even after freezing a fight."""
    meta = context(work)
    path = source(work, meta)
    folder = stage_dir(work, stage)
    require(meta["offset"] <= start < end <= start + 45 and 0 < interval <= 0.5, "Invalid window or interval")
    require(not (folder / "receipt.data.json").exists(), "Use a new run for an already closed stage")
    manifest = folder / ("scrub-" + uuid4().hex[:12] + ".data.json")
    return _extract(folder, path, meta, start, end, (start + end) / 2, interval, manifest)


def _extract(folder, path, meta, start, end, focus, interval, manifest):
    # Decode the whole interval, retaining a denser window around the focal event.
    folder.mkdir(exist_ok=True)
    frames = folder / ("frames-" + uuid4().hex[:8])
    frames.mkdir()
    select = f"select='isnan(prev_selected_t)+gte(t-prev_selected_t,{interval}-0.000001)+between(t,{focus - start - 0.4},{focus - start + 0.4})'"
    result = subprocess.run(
        [
            os.getenv("FFMPEG", "ffmpeg"),
            "-nostdin",
            "-xerror",
            "-hide_banner",
            "-ss",
            str(start - meta["offset"]),
            "-i",
            str(path),
            "-an",
            "-sn",
            "-t",
            str(end - start + 0.08),
            "-vf",
            f"setpts=PTS-STARTPTS,trim=duration={end - start + 0.08},showinfo,{select},showinfo",
            "-fps_mode",
            "passthrough",
            "-q:v",
            "2",
            str(frames / "%05d.jpg"),
        ],
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    require(result.returncode == 0, "Decode failed. Skip this fight. " + result.stderr[-300:])

    def timestamps(index):
        return [
            float(t)
            for t in re.findall(
                r"Parsed_showinfo_" + str(index) + r" [^\n]*?\bpts_time:([-+.e\d]+)", result.stderr
            )
        ]

    decoded, selected = timestamps(2), timestamps(4)
    images = sorted(frames.glob("*.jpg"))
    require(
        decoded
        and decoded[0] == 0
        and decoded[-1] >= end - start - 0.1
        and all(0 < b - a <= 0.25 for a, b in zip(decoded, decoded[1:])),
        "Timestamp gap or missing endpoint",
    )
    require(
        len(images) == len(selected)
        and len(images) >= 3
        and any(t < focus - start for t in selected)
        and any(t > focus - start for t in selected),
        "Event needs verified frames on both sides",
    )
    proof = {
        "start": start,
        "end": end,
        "focus": focus,
        "source_sha256": meta["source_sha256"],
        "frames": [
            {"file": str(p.relative_to(folder)), "seconds": round(start + t, 6), "sha256": sha(p)}
            for p, t in zip(images, selected)
        ],
    }
    save(manifest, proof)
    return frames


def verify_frames(folder, meta, manifest=None):
    proof = read(manifest or folder / "capture.data.json")
    require(proof["source_sha256"] == meta["source_sha256"] and len(proof["frames"]) >= 3, "Wrong capture")
    for frame in proof["frames"]:
        path = folder / frame["file"]
        require(
            path.resolve().is_relative_to(folder.resolve()) and sha(path) == frame["sha256"],
            "Evidence changed or missing",
        )
    return proof


def prepare(raw, review, proof, meta, stage):
    """Validate the observed case, scheduling only verified early equips."""
    from env.combat.augments import resolve, resolve_id

    case = deepcopy(raw)
    src = case["source"]
    require(
        case["schema_version"] == 2
        and src["kind"] == "video"
        and src["uri"] == meta["url"]
        and src["round"] == stage.split("_")[1]
        and src["game_id"] == meta["video"] + "_" + stage.split("_")[0]
        and src["source_origin_seconds"] == proof["start"],
        "Source, game, clock or round mismatch",
    )
    require(case["id"] == src["game_id"] + "_r" + src["round"].replace("-", ""), "Wrong combat ID")
    require(case["config"]["stage"] == int(src["round"].split("-")[0]), "Wrong stage config")
    require(
        review["gaps"] == []
        and review["continuous"] is True
        and review["inventory_reviewed"] is True
        and review["context_verified"] is True,
        "Skip gaps, edits or unresolved inputs",
    )
    for key in ("side0", "side1", "observed", "recheck", "patch_evidence"):
        line(review[key])
    require(review["observed"] != review["recheck"], "Record an independent second visual check")
    require(
        not case.get("training_exclusion") and "item-added" not in case.get("tags", []),
        "Existing exclusion. Skip this case",
    )
    resolve(case["augments"])  # Reject unknown economy tags too, even when marked noncombat.
    for tags in case["augments"].values():
        for tag in tags:
            if tag.get("id") and tag.get("name"):
                require(resolve_id(tag["id"]) == resolve_id(tag["name"]), "Augment ID and name disagree")
    shots = case["snapshots"]
    require(
        shots[0]["t"] == 0
        and abs(shots[-1]["t"] + proof["start"] - proof["end"]) < 0.001
        and all(
            0 < b["t"] - a["t"] <= case["collection"]["interval_seconds"] + 0.001
            for a, b in zip(shots, shots[1:])
        ),
        "Missing checkpoint or wrong clock",
    )
    items = read(STORE / "rules/items.data.json")
    roster = {f"{team}:{i}": u for team, board in enumerate(case["boards"]) for i, u in enumerate(board)}
    for board in case["boards"]:
        require(len({tuple(u["position"]) for u in board}) == len(board), "Duplicate starting hex")
    owned = {}
    for uid, u in roster.items():
        require(
            type(u["star"]) is int
            and 1 <= u["star"] <= 3
            and isinstance(u["items"], list)
            and all(item in items for item in u["items"]),
            "Missing stars or unknown items",
        )
        owned[uid] = Counter(u["items"])
    gains = review["equips"]
    require(isinstance(gains, list), "List every equip on both teams")
    require("item_events" not in case["config"], "Derive the schedule from reviewed evidence")
    events = []
    for gain in gains:
        require(
            type(gain["t"]) in (float, int)
            and 0 < gain["t"] <= min(5, shots[-1]["t"])
            and gain["unit"] in roster
            and gain["item"] in items,
            "Late or uncertain equip. Skip",
        )
        line(gain["evidence"])
        uid = gain["unit"]
        before = list(owned[uid].elements())
        if "replaces" in gain:
            component = gain["replaces"]
            require(owned[uid][component] > 0, "Missing recipe component")
            owned[uid][component] -= 1
        owned[uid][gain["item"]] += 1
        events.append({"t": gain["t"], "unit": uid, "before": before, "after": list(owned[uid].elements())})
    for shot in shots:
        ids = [case.get("unit_map", {}).get(u["id"], u["id"]) for u in shot["units"]]
        require(len(ids) == len(set(ids)), "Ambiguous actor mapping")
        for u in shot["units"]:
            uid = case.get("unit_map", {}).get(u["id"], u["id"])
            if uid not in roster:
                continue
            expected = Counter(roster[uid]["items"])
            for event in events:
                if event["unit"] == uid and event["t"] <= shot["t"]:
                    expected = Counter(event["after"])
            require(
                isinstance(u.get("items"), list) and Counter(u["items"]) == expected,
                "Unverified inventory change or missing inventory",
            )
            if shot["t"] == 0:
                require(
                    u["champion"] == roster[uid]["champion"]
                    and u["star"] == roster[uid]["star"]
                    and u["position"] is not None
                    and u["alive"] is True,
                    "Starting roster mismatch",
                )
    if gains:
        case["config"]["item_events"] = events
        case["comparison"] = {**case.get("comparison", {}), "approximate": True, "early_equips": gains}
    require(all(len(u["items"]) <= 3 for u in roster.values()), "Check item ownership")
    reasons = readiness(case)
    require(not reasons, " / ".join(reasons))
    return case


def references(folder, raw, review, proof):
    times = {frame["file"]: frame["seconds"] for frame in proof["frames"]}
    before, after = review["event_frames"]
    require(
        times[before] < proof["focus"] < times[after] and times[after] - times[before] <= 1,
        "Recheck frames bracketing the event",
    )
    refs = list(review.get("extra_frames", []))
    for selections in raw["augments"].values():
        for tag in selections:
            refs.extend(tag.get("evidence", []))
    for shot in raw["snapshots"]:
        require(
            any(abs(times.get(f, -100) - proof["start"] - shot["t"]) <= 0.55 for f in shot["evidence"]),
            "Each checkpoint needs a matching capture frame",
        )
        refs.extend(shot["evidence"])
        refs.extend(note["frame"] for note in shot.get("unit_evidence", {}).values() if "frame" in note)
    extra = {}
    for name in set(refs) - set(times):
        path = folder / name
        require(
            path.resolve().is_relative_to(folder.resolve())
            and path.suffix.lower() in (".jpg", ".jpeg", ".png")
            and path.is_file()
            and path.stat().st_size > 0,
            "Missing supporting still",
        )
        extra[name] = sha(path)
    return extra


def check(work, stage):
    meta = context(work)
    folder = stage_dir(work, stage)
    proof = verify_frames(folder, meta)
    raw, review = [read(folder / (name + ".data.json")) for name in ("observed", "review")]
    case = prepare(raw, review, proof, meta, stage)
    extra = references(folder, raw, review, proof)
    token = digest([meta, proof, raw, review, case, extra])
    lock = folder / "checked.data.json"
    if lock.exists():
        require(read(lock) == token and read(folder / "case.data.json") == case, "Frozen evidence changed")
    else:
        save(folder / "case.data.json", case)
        save(lock, token)
    return case, review, proof, token
