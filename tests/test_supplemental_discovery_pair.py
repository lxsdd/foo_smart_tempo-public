"""Positive and adversarial controls for the native discovery projection."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_supplemental_discovery_pair import audit, CASES, PHASE_DISCOVERY_CASES

SHA = "a" * 40


def row(stage, reason, cid=None, parents=(), **metrics):
    return {"stage": stage, "reason_code": reason, "outcome": "observed",
            "candidate_id": cid, "parent_candidate_ids": list(parents),
            "metrics": metrics}


def receipt(case, arch, offset=0):
    a, b = "c" + str(1 + offset), "c" + str(2 + offset)
    raw = ["c" + str(i + offset) for i in (5, 6, 10)]
    cluster = ["c" + str(i + offset) for i in (7, 8, 9)]
    zero = {"bpm": 0.0, "score": 0.0, "support": 0.0}
    return {"schema": "supplemental_reachability_observation_v4",
            "architecture": arch, "case": case, "source_sha": SHA,
            "wav_sha256": str(CASES.index(case)//2+1)*64,
            "cue_sha256": ("b" if case.endswith("_unmatched") else "c")*64,
            "original_hard_gate": "UNCHANGED_NOT_RUN_IN_DISCOVERY",
            "observed": {"NATIVE_SOURCE_INVENTORY_VERIFIED": 1,
                         "WRITE_GUARD_BLOCKED": 1, "WINDOWS_COMPLETE": 1,
                         "SUPPLEMENTAL_SELECTED_SOURCES": 0, "WRITER_SOURCE_INDEXED": 1},
            "lineage": [
                *[row("candidate_create", "raw_measured", cid, bpm=bpm)
                  for cid, bpm in zip(raw, (180, 90.02, 90.02), strict=True)],
                *[row("candidate_transform", "cluster_from_raw", cid, [src], bpm=bpm)
                  for cid, src, bpm in zip(cluster, raw, (180, 90.02, 90.02), strict=True)],
                *[dict(row("policy_filter", "policy_rail_allowed", cid, bpm=bpm, score=bpm),
                       outcome="included") for cid, bpm in zip(cluster, (180, 90.02, 90.02), strict=True)],
                row("policy_eligibility", "full_board_member", a, [cluster[1]], bpm=90.02, score=.6),
                row("policy_eligibility", "full_board_member", b, [cluster[2]], bpm=90.02, score=.6),
                row("policy_eligibility", "full_board_member", "c"+str(12+offset), [cluster[0]], bpm=180, score=.7),
                row("primary_select", "primary_auto", parents=[cluster[0]], bpm=180.01, cluster_bpm=180),
                row("policy_stage_path", "qualification_ready", **zero),
                row("policy_stage_path", "current_release_terminal", **zero),
                row("policy_branch", "current_release_05", **zero),
                row("policy_pointer", "pointer_native_fullboard_consistent", parents=[a],
                    initial_fullboard_source_index=0, initial_fullboard_bpm=90.02),
                row("policy_terminal", "measured_half_pulse_recovery", parents=[a]),
                row("writer_resolution", "mir_writer_override", parents=[a],
                    source_kind=2, source_bpm=90.02, bpm=90.02),
                row("measured_witness", "indexed_native_witness", parents=[a])]}


class PairTests(unittest.TestCase):
    def setUp(self):
        self.w = [receipt(c, "Win32") for c in CASES]
        self.x = [receipt(c, "x64", 100) for c in CASES]

    def test_native_ordinal_not_trace_local_id_or_bpm_alone(self):
        report = audit(self.w, self.x, SHA)
        self.assertEqual(len(report["paired_cases"]), 6)
        self.assertTrue(all(c["fullboard_half_recovery_preempted"] for c in report["paired_cases"]))
        self.assertEqual(report["phase_b"], "NOT_ATTESTED")
        altered = deepcopy(self.x)
        for r in altered[0]["lineage"][-4:]:
            r["parent_candidate_ids"] = ["c102"]
        with self.assertRaisesRegex(ValueError, "decision/index mismatch"):
            audit(self.w, altered, SHA)

    def test_phase_campaign_requires_its_exact_distinct_inventory(self):
        for matrix in (self.w, self.x):
            for receipt_, case in zip(matrix, PHASE_DISCOVERY_CASES, strict=True):
                receipt_["case"] = case
        report = audit(self.w, self.x, SHA, "phase")
        self.assertEqual(report["campaign"], "phase")
        self.assertEqual([r["case"] for r in report["paired_cases"]], list(PHASE_DISCOVERY_CASES))
        with self.assertRaisesRegex(ValueError, "foreign or duplicate"):
            audit(self.w, self.x, SHA)
        self.x[0]["case"] = CASES[0]
        with self.assertRaisesRegex(ValueError, "foreign or duplicate"):
            audit(self.w, self.x, SHA, "phase")

    def test_missing_duplicate_foreign_and_pcm(self):
        for changed in (self.x[:-1], self.x[:-1] + self.x[:1]):
            with self.assertRaises(ValueError):
                audit(self.w, changed, SHA)
        self.x[0]["wav_sha256"] = "d"*64
        with self.assertRaisesRegex(ValueError, "share PCM"):
            audit(self.w, self.x, SHA)

    def test_branch_index_and_provenance(self):
        for mutate in (
            lambda r: next(x for x in r["lineage"] if x["stage"] == "policy_branch").update(reason_code="hold_resolution_01"),
            lambda r: next(x for x in r["lineage"] if x["stage"] == "policy_pointer")["metrics"].update(initial_fullboard_source_index=2),
            lambda r: r.update(source_sha="b"*40),
            lambda r: r["observed"].update(WRITE_GUARD_BLOCKED=0),
            lambda r: r["lineage"][-1].update(parent_candidate_ids=["c102"]),
        ):
            changed = deepcopy(self.x)
            mutate(changed[0])
            with self.assertRaises(ValueError):
                audit(self.w, changed, SHA)

    def test_supplemental_source_distinct_from_fullboard(self):
        for matrix, offset in ((self.w, 0), (self.x, 100)):
            for receipt_ in matrix:
                d, s = "c"+str(3+offset), "c"+str(4+offset)
                rows = receipt_["lineage"]
                next(r for r in rows if r["stage"] == "policy_branch")["reason_code"] = "current_release_08"
                next(r for r in rows if r["stage"] == "policy_terminal")["reason_code"] = "measured_partial_bar_exact_half_recovery_gate"
                next(r for r in rows if r["stage"] == "policy_pointer")["reason_code"] = "pointer_native_supplemental_consistent"
                for r in rows[-4:]:
                    r["parent_candidate_ids"] = [s]
                rows[-2]["metrics"]["source_kind"] = 3
                rows[0:0] = [row("supplemental_diagnostic", "partial_bar_aggregate_source", d, bpm=90.02, score=.8,
                                 comparison_gain=.1, policy_fullboard_source_index=0, policy_fullboard_bpm=90.02, prior_center_bpm=85),
                             row("supplemental_diagnostic", "partial_bar_aggregate_source", "c"+str(11+offset), bpm=90.02, score=.9,
                                 comparison_gain=.2, policy_fullboard_source_index=0, policy_fullboard_bpm=90.02, prior_center_bpm=85),
                             row("supplemental_candidate", "partial_bar_aggregate_source", s, [d], bpm=90.02)]
                receipt_["observed"]["SUPPLEMENTAL_SELECTED_SOURCES"] = 1
        report = audit(self.w, self.x, SHA)
        self.assertTrue(all(c["writer_kind"] == 3 and not c["fullboard_half_recovery_preempted"]
                            for c in report["paired_cases"]))
        self.assertEqual(report["paired_cases"][0]["Win32_comparisons"][0]["comparison_gain"], .1)
        selected = next(r for r in self.x[0]["lineage"] if r["stage"] == "supplemental_candidate")
        selected["parent_candidate_ids"] = ["c111"]
        with self.assertRaisesRegex(ValueError, "decision/index mismatch"):
            audit(self.w, self.x, SHA)
        selected["parent_candidate_ids"] = ["c101"]
        with self.assertRaisesRegex(ValueError, "no original diagnostic"):
            audit(self.w, self.x, SHA)

    def test_primary_swap_with_equal_bpm_and_same_native_writer_kind(self):
        for matrix, offset in ((self.w, 0), (self.x, 100)):
            for receipt_ in matrix:
                rows = receipt_["lineage"]
                primary = next(r for r in rows if r["stage"] == "primary_select")
                primary["metrics"] = {"bpm": 90.02, "cluster_bpm": 90.02}
                primary["parent_candidate_ids"] = ["c"+str(8+offset)]
                writer = rows[-2]
                writer["reason_code"] = "mir_primary"
                writer["metrics"]["source_kind"] = 1
                writer["parent_candidate_ids"] = rows[-1]["parent_candidate_ids"] = ["c"+str(8+offset)]
        audit(self.w, self.x, SHA)
        rows = self.x[0]["lineage"]
        for r in rows:
            if r["stage"] in ("primary_select", "writer_resolution", "measured_witness"):
                r["parent_candidate_ids"] = ["c109"]
        with self.assertRaisesRegex(ValueError, "decision/index mismatch"):
            audit(self.w, self.x, SHA)


if __name__ == "__main__":
    unittest.main()
