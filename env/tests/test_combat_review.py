"""Review fixtures are synthetic and never enter the shared evidence ledger."""

import os
import shutil
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from env.lib.version import model_manifest
from training.agents import evidence as ev
from training.agents import ledger, review
from training.runner import digest, read, save

STAGE = "g001_2-1"
ITEM = "DA_AdaptiveHelm"
FFMPEG = os.getenv("FFMPEG") or shutil.which("ffmpeg")


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for obj, key, name in ((ev, "WORK", "local"), (ledger, "LOGS", "logs")):
            context = patch.object(obj, key, self.root / name)
            context.start()
            self.addCleanup(context.stop)
        self.work = ev.begin("https://www.twitch.tv/videos/123?t=2s", 100, "session")
        self.folder = self.work / STAGE
        self.meta = ev.context(self.work)
        self.proof = {"start": 100, "end": 106, "focus": 102}
        self.notes = {
            "side0": "player panel",
            "side1": "opponent panel",
            "observed": "actor moved",
            "recheck": "two frames show movement",
            "patch_evidence": "test fixture",
            "equips": [],
            "gaps": [],
            "continuous": True,
            "inventory_reviewed": True,
            "context_verified": True,
        }
        units = [
            {"id": f"{i}:0", "champion": cid, "position": [3 + i, 3], "star": 1, "items": [], "alive": True}
            for i, cid in enumerate(("DA_Taric19", "DA_Jax19"))
        ]
        self.raw = {
            "schema_version": 2,
            "id": "tv_123_g001_r21",
            "source": {
                "kind": "video",
                "uri": self.meta["url"],
                "set": 19,
                "source_origin_seconds": 100,
                "game_id": "tv_123_g001",
                "round": "2-1",
            },
            "config": {"stage": 2},
            "collection": {"interval_seconds": 5},
            "boards": [
                [{"champion": u["champion"], "position": [0, 3], "star": 1, "items": []}] for u in units
            ],
            "augments": {"0": [], "1": []},
            "modifiers": {"reviewed": True, "unmodeled_effects": False},
            "snapshots": [{"t": t, "terminal": t == 6, "units": deepcopy(units)} for t in [0, 5, 6]],
        }
        self.raw["snapshots"][-1]["units"][1]["alive"] = False

    def prepare(self):
        return ev.prepare(self.raw, self.notes, self.proof, self.meta, STAGE)

    def test_both_sides_even_mislabeled_economy(self):
        for team in ("0", "1"):
            for bad in (None, [{"id": "Unknown", "combat": True}], [{"id": "Unknown", "combat": False}]):
                self.raw["augments"][team] = bad
                with self.assertRaises(ValueError):
                    self.prepare()
            self.raw["augments"][team] = []

    def test_verified_early_equip_is_derived_without_relabeling(self):
        self.notes["equips"] = [{"t": 5, "unit": "1:0", "item": ITEM, "evidence": "equip frame"}]
        for shot in self.raw["snapshots"][1:]:
            shot["units"][1]["items"] = [ITEM]
        raw = deepcopy(self.raw)
        derived = self.prepare()
        self.assertTrue(derived["comparison"]["approximate"])
        self.assertEqual(derived["boards"][1][0]["items"], [])
        self.assertEqual(derived["snapshots"], raw["snapshots"])
        self.assertEqual(
            derived["config"]["item_events"], [{"unit": "1:0", "t": 5, "before": [], "after": [ITEM]}]
        )
        self.assertEqual(self.raw, raw)
        self.notes["equips"][0]["t"] = 5.001
        with self.assertRaisesRegex(ValueError, "Late"):
            self.prepare()

    def test_unreported_gain_and_gaps(self):
        self.raw["snapshots"][-1]["units"][0]["items"] = [ITEM]
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.prepare()
        self.raw["snapshots"][-1]["units"][0]["items"] = []
        self.notes["gaps"] = ["camera switch"]
        with self.assertRaisesRegex(ValueError, "gaps"):
            self.prepare()
        self.notes["gaps"] = []
        self.raw["id"] = "tv_999_g001_r21"
        with self.assertRaisesRegex(ValueError, "combat ID"):
            self.prepare()
        self.raw["id"] = "tv_123_g001_r21"
        del self.raw["snapshots"][1]
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            self.prepare()

    def test_promotion_deduplicates_and_reconsiders_counterevidence(self):
        for rule, needed in [("movement_order", 3), ("targeting_order", 5)]:
            p = {
                "id": "CORE-" + rule.replace("_", "-"),
                "rule": rule,
                "current": "old",
                "proposed": "new",
                "supports": True,
            }

            def cast(i, proposal=p):
                v = {
                    "video": str(i),
                    "agent_run": str(i % 3),
                    "champion": str(i % 3),
                    "source_sha256": str(i),
                }
                entry = ledger.vote(proposal, v)
                ledger.save_proposal(entry)
                return entry

            for i in range(needed - 1):
                self.assertEqual(cast(i)["status"], "ACCUMULATING")
            self.assertEqual(cast(needed - 1)["status"], "PASSED")
            self.assertEqual(len(cast(0)["votes"]), needed)
            p["supports"] = False
            with self.assertRaises(ValueError):
                cast(0)
            self.assertEqual(cast(needed)["status"], "PASSED" if needed == 3 else "ACCUMULATING")
            self.assertEqual(cast(needed + 1)["status"], "ACCUMULATING")
            with self.assertRaises(ValueError):
                ledger.pending(p["id"])

    def test_same_champion_or_agent_cannot_pass(self):
        votes = [
            {"video": i, "source_sha256": i, "supports": True, "champion": "same", "agent_run": i}
            for i in range(6)
        ]
        entry = {"confidence": "open", "votes": votes}
        self.assertEqual(ledger.status(entry), "ACCUMULATING")
        for i, v in enumerate(votes):
            v.update(champion=i, agent_run="same")
        self.assertEqual(ledger.status(entry), "ACCUMULATING")

    def test_cleanup_refuses_link_or_unlogged_stage(self):
        original = self.root / "supplied.mp4"
        original.write_bytes(b"original")
        media = self.work / "source.mp4"
        media.symlink_to(original)
        with self.assertRaises(ValueError):
            review.finish(self.work)
        media.unlink()
        media.write_bytes(b"new copy")
        review.skip(self.work, "g001_1-1", "Unsupported NPC")
        self.folder.mkdir()
        with self.assertRaises(FileNotFoundError):
            review.finish(self.work)
        self.assertTrue(media.exists())
        self.assertTrue(original.exists())

    def mock_report(self, name, loss=0.1, files=None):
        path = self.folder / name / "report.data.json"
        cases = {self.raw["id"]: self.raw}
        sample = {
            "id": self.raw["id"],
            "loss": loss,
            "status": "compared",
            "runs": [{"seed": s, "winner": 1, "comparison": {"mismatches": 1}} for s in range(3)],
        }
        save(path.parent / "cases.data.json", cases)
        save(
            path,
            {
                "method": "board_snapshots",
                "baseline_sha256": "a",
                "dataset_sha256": digest(cases),
                "trainer_sha256": "b",
                "comparison_sha256": "c",
                "env_sha256": model_manifest({})["sha256"],
                "model_files": files or {},
                "summary": {"failed": 0},
                "seeds": [0, 1, 2],
                "cases": [sample],
            },
        )
        return path

    def test_shared_change_rejected_and_worse_case_reported(self):
        before = self.mock_report("before")
        with self.assertRaisesRegex(ValueError, "local rule"):
            review.paired(
                before, self.mock_report("after", 0.2, {"combat/engine.py": "x"}), self.raw, local=True
            )
        candidate = self.mock_report("after", 0.2, {"combat/champions/da_jax19.py": "x"})
        self.assertEqual(
            review.paired(before, candidate, self.raw, local=True)["regressed"], [self.raw["id"]]
        )

    def submit_video(self, number=123, actor="DA_Jax19"):
        video = f"tv_{number}"
        self.work = ev.begin(f"https://www.twitch.tv/videos/{number}", 100, f"run-{number}")
        self.folder = self.work / STAGE
        self.raw["source"].update(uri=ev.context(self.work)["url"], game_id=video + "_g001")
        self.raw["id"] = video + "_g001_r21"
        media = self.make_video(number)
        self.complete_review(actor)
        return media, self.folder / self.notes["event_frames"][0]

    def make_video(self, number=123):
        media = self.work / "source.mp4"
        subprocess.run(
            [
                FFMPEG,
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"testsrc2=duration=7:size=160x90:rate={number - 103}",
                "-c:v",
                "mpeg4",
                str(media),
            ],
            check=True,
        )
        return media

    def investigation(self, **kwargs):
        save(
            self.folder / "investigation.data.json",
            dict(
                hypothesis="first mover can attack from start",
                search="checked earlier and later attacks",
                alternative="movement order",
                counterexample="melee attacks unchanged",
                outcome="earlier hit in trial",
                **kwargs,
            ),
        )

    @unittest.skipUnless(FFMPEG, "FFmpeg needed for frame extraction")
    def test_scrub_backward_and_preserve_partial_probe(self):
        media = self.make_video()
        ev.scrub(self.work, STAGE, 104, 106)
        ev.scrub(self.work, STAGE, 100, 102, 0.05)
        self.assertEqual(len(list(self.folder.glob("scrub-*.data.json"))), 2)
        with self.assertRaisesRegex(ValueError, "investigate"):
            review.skip(self.work, STAGE, "unsupported")
        self.investigation(probe="probe.data.json")
        probe = self.folder / "probe.data.json"
        result = {"method": "timing", "baseline": "4 s", "candidate": "3 s", "counterexample": "untouched"}
        save(probe, result)
        review.investigate(self.work, STAGE, "unknown enemy augment")
        self.assertFalse((self.folder / "case.data.json").exists())
        self.assertIn("Focused test", review.log_path(self.meta).read_text())
        save(probe, dict(result, candidate="2 s"))
        with self.assertRaisesRegex(ValueError, "Changed investigation"):
            review.finish(self.work)
        self.assertTrue(media.exists())
        save(probe, result)
        review.finish(self.work)
        self.assertFalse(media.exists())

    def complete_review(self, actor):
        review.skip(self.work, "g001_1-1", "Unsupported NPC")
        ev.capture(self.work, STAGE, 100, 106, 102)
        proof = read(self.folder / "capture.data.json")

        def closest(t):
            return min(proof["frames"], key=lambda f: abs(f["seconds"] - t))["file"]

        for shot in self.raw["snapshots"]:
            shot["evidence"] = [closest(100 + shot["t"])]
        self.notes["event_frames"] = [closest(101.9), closest(102.1)]
        save(self.folder / "observed.data.json", self.raw)
        save(self.folder / "review.data.json", self.notes)
        ev.check(self.work, STAGE)
        self.mock_report("before")
        result = {
            "action": "proposed",
            "simulated": "stayed still",
            "change": "vote",
            "improved": "none",
            "regressed": "none",
            "tests": "fixture",
            "proposal": {
                "id": "CORE-test",
                "rule": "movement_order",
                "champion": actor,
                "current": "wait",
                "proposed": "move",
                "supports": True,
            },
        }
        save(self.folder / "result.data.json", dict(result, action="matched"))
        with self.assertRaisesRegex(ValueError, "Investigate mismatches"):
            review.record(self.work, STAGE)
        save(self.folder / "result.data.json", result)
        self.investigation(blocker="waiting")
        with self.assertRaisesRegex(ValueError, "isolated paired trial"):
            review.record(self.work, STAGE)
        self.investigation(trial="reach")
        self.mock_report("trials/reach/after", 0.05, {"combat/engine.py": "x"})
        (self.folder / "trials/reach/candidate.patch").write_text("synthetic change")
        review.record(self.work, STAGE)

    @unittest.skipUnless(FFMPEG, "FFmpeg needed for frame extraction")
    def test_video_to_markdown_and_persistent_vote(self):
        media, frame = self.submit_video()
        logs = list(ledger.LOGS.glob("*.md"))
        self.assertEqual(len(logs), 1)
        self.assertIn("## 1-1", logs[0].read_text())
        self.assertIn("## 2-1", logs[0].read_text())
        saved = frame.read_bytes()
        frame.write_bytes(b"altered")
        with self.assertRaisesRegex(ValueError, "Evidence changed"):
            review.finish(self.work)
        self.assertTrue(media.exists())
        frame.write_bytes(saved)
        review.finish(self.work)
        self.assertFalse(media.exists())
        entry = read(ledger.proposal_path("CORE-test"))
        vote = entry["votes"][0]
        self.assertEqual(review.verify_vote(vote, entry), self.folder)
        diff = self.folder / "trials/reach/candidate.patch"
        diff.write_text("other patch")
        with self.assertRaisesRegex(ValueError, "trial evidence"):
            review.verify_vote(vote, entry)
        diff.write_text("synthetic change")
        for field, value in [("supports", False), ("champion", "DA_Taric19"), ("simulated", "other")]:
            with self.assertRaisesRegex(ValueError, "Vote differs"):
                review.verify_vote({**vote, field: value}, entry)
        with self.assertRaisesRegex(ValueError, "PASSED"):
            review.core("CORE-test")

    @unittest.skipUnless(FFMPEG, "FFmpeg needed for frame extraction")
    def test_core_reopens_all_bundles_and_preserves_decision(self):
        for i in range(3):
            self.submit_video(123 + i, "DA_Taric19" if i == 1 else "DA_Jax19")
            review.finish(self.work)
        review.core("CORE-test")
        decision = self.root / "decision.data.json"
        save(
            decision,
            {
                "outcome": "REVISE",
                "reason": "Alternative explanations remain",
                "tests": "Isolated replay",
                "evidence_check": "All three checked",
                "regressions": "No change retained",
            },
        )
        review.core("CORE-test", decision)
        entry = read(ledger.proposal_path("CORE-test"))
        self.assertEqual(entry["status"], "REVISE")
        self.assertEqual(len(entry["votes"]), 3)
        with self.assertRaisesRegex(ValueError, "PASSED"):
            review.core("CORE-test")


class AutomaticReviewTests(unittest.TestCase):
    def setUp(self):
        self.metrics = {
            "trigger": {"relative_gain": 0.20, "mismatches": [99, 77]},
            "controls": {
                "relative_gain": 0.037,
                "fights": 25,
                "improved": 18,
                "regressed": 6,
                "correct_winners": [60, 58],
                "mismatches": [3022, 2890],
            },
            "without_equips": {"relative_gain": 0.024},
        }

    def test_autoapproval_requires_distinct_supporting_champions(self):
        from training.agents.approval import autoapprove

        entry = {"id": "CORE-test", "confidence": "open", "votes": [
            {"video": i, "source_sha256": i, "supports": True, "champion": "same", "agent_run": i}
            for i in range(4)
        ]}
        with patch("training.agents.approval.read", return_value=entry):
            self.assertEqual(autoapprove(entry["id"], None, None)["status"], "NEEDS_REVIEW")
            entry["votes"][0].update(champion="other", supports=False)
            with self.assertRaisesRegex(ValueError, "Counterevidence"):
                autoapprove(entry["id"], None, None)

    def test_strong_gain_with_bounded_regressions(self):
        from training.agents.approval import qualifies

        self.assertTrue(qualifies(self.metrics))
        self.metrics["controls"].update(improved=17, regressed=7)
        self.assertTrue(qualifies(self.metrics))
        for section, field, value in [
            ("trigger", "relative_gain", 0.02),
            ("controls", "correct_winners", [60, 57]),

            ("controls", "relative_gain", 0.025),
            ("controls", "improved", 16),
            ("without_equips", "relative_gain", -0.01),
        ]:
            metrics = deepcopy(self.metrics)
            metrics[section][field] = value
            self.assertFalse(qualifies(metrics), field)

    def test_independent_controls_required(self):
        from training.agents.approval import summarize

        cases = {str(i): {"source": {"uri": "same"}} for i in range(26)}
        report = {"cases": [{"id": k} for k in cases]}
        with self.assertRaisesRegex(ValueError, "25 controls"):
            summarize(cases, report, report, {"0"})
