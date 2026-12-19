"""Independent complete raw-selector state-machine adversarial regressions."""
from __future__ import annotations
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_smart_tempo_b_raw_fates import reconcile_native_raw, RawFateError


def row(stage, cid, reason, outcome, bpm=128.0, parents=()):
    return dict(stage=stage, candidate_id=cid, reason_code=reason,
                outcome=outcome, parent_candidate_ids=list(parents),
                metrics=dict(bpm=bpm, score=0.0, support=0.0,
                             **({"winner_support": 0.0,
                                 "best_combined_score": 0.0, "rows": 0}
                                if stage in ("candidate_create", "candidate_transform")
                                else {})))


def sample(scenario):
    """Six independent frozen event sequences from the original C++ contract.

    The public numeric BPM is deliberately IDENTICAL for c0 and c1: never
    infer selector identity from the BPM value alone.
    """
    A = "raw_alias_"
    S = "raw_support_"
    R = "raw_rank_scored"
    W = "raw_compare_won"
    # tuple: native source index, exact event reason, polarity
    cases = {
        0: [
            (0,A+"provisional_exclusion",0),(1,A+"provisional_exclusion",0),
            (0,A+"fallback_readmitted",1),(1,A+"fallback_readmitted",1),
            (0,S+"provisional_exclusion",0),(1,S+"provisional_exclusion",0),
            (0,S+"fallback_readmitted",1),(1,S+"fallback_readmitted",1),
            (0,R,1),(0,W,1),(1,R,1),(1,W,1)],
        1: [
            (0,A+"provisional_exclusion",0),(1,A+"allowed",1),
            (0,A+"decisive_veto",0),(1,S+"allowed",1),(1,R,1),(1,W,1)],
        2: [
            (0,A+"provisional_exclusion",0),(1,A+"provisional_exclusion",0),
            (0,A+"fallback_readmitted",1),(1,A+"fallback_readmitted",1),
            (0,S+"provisional_exclusion",0),(1,S+"allowed",1),
            (0,S+"decisive_veto",0),(1,R,1),(1,W,1)],
        3: [
            (0,A+"provisional_exclusion",0),(1,A+"allowed",1),
            (0,A+"decisive_veto",0),(1,S+"allowed",1),(1,R,1),(1,W,1)],
        4: [
            (0,A+"provisional_exclusion",0),(1,A+"allowed",1),
            (0,A+"decisive_veto",0),(1,S+"provisional_exclusion",0),
            (1,S+"fallback_readmitted",1),(1,R,1),(1,W,1)],
        5: [
            (0,A+"allowed",1),(1,A+"allowed",1),
            (0,S+"provisional_exclusion",0),(1,S+"allowed",1),
            (0,S+"decisive_veto",0),(1,R,1),(1,W,1)],
    }
    rows = [row("candidate_create","c0","raw_topk","observed"),
            row("candidate_create","c1","raw_topk","observed"),
            row("candidate_transform","c2","cluster_from_raw","observed",
                parents=("c0","c1"))]
    # The source records carry the original measured support and score.
    for original in rows[:2]:
        original["metrics"].update(score=.95, support=.85,
                                   winner_support=.10, best_combined_score=.20,
                                   rows=1)
    rows[2]["metrics"].update(score=1.90, support=.85,
                              winner_support=.10, best_combined_score=.20,
                              rows=2)
    for index, reason, included in cases[scenario]:
        stage = ("primary_rank" if reason == R else
                 "primary_compare" if reason.startswith("raw_compare_") else
                 "candidate_filter")
        rows.append(row(stage, f"c{index}", reason,
                        "included" if included else "excluded"))
    rows.append(row("candidate_filter", "c1", "raw_terminal_selected", "included"))
    rows.append(row("candidate_filter", "c2", "raw_cluster_resolved", "included"))
    rows[-2]["metrics"].update(score=.85, tie_0=.10, tie_1=.95,
                               tie_2=.20, tie_3=1)
    rows[-1]["metrics"].update(score=.85, tie_0=.10, tie_1=1.90,
                               tie_2=.20, tie_3=2)
    rows.append(row("primary_terminal", "c2", "terminal_lane_choice", "selected"))
    return rows


class NativeRawFateTests(unittest.TestCase):
    def test_six_distinct_native_qualification_sequences(self):
        expected = {
            0: (0,0,2,2,2),
            1: (1,0,0,0,1),
            2: (0,1,2,0,1),
            3: (1,0,0,0,1),
            4: (1,0,0,1,1),
            5: (0,1,0,0,1),
        }
        for case, values in expected.items():
            with self.subTest(case=case):
                result = reconcile_native_raw(sample(case))
                self.assertEqual(result["native_raw_complete_invocations"], 1)
                self.assertEqual(result["native_raw_object_bridge_verified"], 1)
                self.assertEqual(tuple(result[name] for name in (
                    "native_raw_first_decisive_alias",
                    "native_raw_first_decisive_support",
                    "native_raw_alias_fallback_sources",
                    "native_raw_support_fallback_sources",
                    "native_raw_compared_sources")), values)

    def test_readmitted_raw_displaces_incumbent_and_reaches_final_by_source(self):
        final_reason = "terminal_final_choice"
        metric = "native_raw_readmitted_displaced_incumbent_final"
        for scenario in range(6):
            with self.subTest(scenario=scenario):
                rows = sample(scenario)
                rows.append(row("primary_terminal", "c2", final_reason, "selected"))
                self.assertEqual(reconcile_native_raw(rows)[metric], int(scenario == 0))

        rows = sample(0)
        rows.insert(3, row("candidate_transform", "c3", "cluster_from_raw",
                           "observed", parents=("c0",)))
        rows.append(row("primary_terminal", "c3", final_reason, "selected"))
        self.assertEqual(reconcile_native_raw(rows)[metric], 0)
        rows[-1]["candidate_id"] = "c2"
        self.assertEqual(reconcile_native_raw(rows)[metric], 1)
        forged = copy.deepcopy(rows)
        for event in forged:
            if event["candidate_id"] == "c1" and event["reason_code"] == "raw_compare_won":
                event["candidate_id"] = "c0"
        with self.assertRaises(RawFateError):
            reconcile_native_raw(forged)
        rows.insert(-1, rows.pop())
        with self.assertRaisesRegex(RawFateError, "out of order"):
            reconcile_native_raw(rows)

    def test_native_nonraw_lane_does_not_claim_raw_coverage(self):
        other = [row("candidate_create","c0","raw_topk","observed")]
        self.assertEqual(reconcile_native_raw(other)["native_raw_complete_invocations"],0)

    def test_nonraw_lane_rejects_orphan_terminal_or_cluster(self):
        for reason in ("raw_terminal_selected", "raw_cluster_resolved"):
            with self.subTest(reason=reason):
                other = [row("candidate_create", "c0", "raw_topk", "observed")]
                other.append(row("candidate_filter", "c0", reason, "included"))
                with self.assertRaisesRegex(RawFateError, "orphan raw terminal"):
                    reconcile_native_raw(other)

    def test_adversarial_native_raw_fate_mutations_fail(self):
        for scenario in range(6):
            original = sample(scenario)
            indices = [i for i,r in enumerate(original)
                       if r["reason_code"].startswith("raw_") and r["stage"] in (
                           "candidate_filter","primary_rank","primary_compare")]
            for name in ("truncate","duplicate","swap","wrong_id","wrong_bpm",
                         "wrong_outcome","wrong_stage","orphan_rank","terminal"):
                with self.subTest(scenario=scenario, mutation=name):
                    bad = copy.deepcopy(original)
                    start = indices[0]
                    if name == "truncate":
                        del bad[indices[-1]]
                    elif name == "duplicate":
                        bad.insert(indices[-1], copy.deepcopy(bad[indices[-1]]))
                    elif name == "swap":
                        bad[indices[0]],bad[indices[1]]=bad[indices[1]],bad[indices[0]]
                    elif name == "wrong_id":
                        bad[start]["candidate_id"] = "c1"
                    elif name == "wrong_bpm":
                        bad[start]["metrics"]["bpm"] = 127.5
                    elif name == "wrong_outcome":
                        bad[start]["outcome"] = ("excluded" if bad[start]["outcome"]=="included"
                                                 else "included")
                    elif name == "wrong_stage":
                        bad[start]["stage"] = "primary_rank"
                    elif name == "orphan_rank":
                        bad.insert(indices[-1], row(
                            "primary_rank","c0","raw_rank_scored","included"))
                    else:
                        bad[-1]["candidate_id"] = "c0"
                    with self.assertRaises(RawFateError):
                        reconcile_native_raw(bad)

    def test_raw_pointer_bridge_adversarial_mutations(self):
        for scenario in range(6):
            original = sample(scenario)
            for mutation in ("missing_raw", "missing_cluster", "duplicate",
                             "swap", "wrong_raw_id", "wrong_cluster_id",
                             "wrong_cluster_bpm", "wrong_parent",
                             "wrong_polarity", "wrong_score"):
                with self.subTest(scenario=scenario, mutation=mutation):
                    bad = copy.deepcopy(original)
                    raw_pos = next(i for i, r in enumerate(bad)
                                   if r["reason_code"] == "raw_terminal_selected")
                    cluster_pos = raw_pos + 1
                    if mutation == "missing_raw":
                        del bad[raw_pos]
                    elif mutation == "missing_cluster":
                        del bad[cluster_pos]
                    elif mutation == "duplicate":
                        bad.insert(raw_pos, copy.deepcopy(bad[raw_pos]))
                    elif mutation == "swap":
                        bad[raw_pos], bad[cluster_pos] = bad[cluster_pos], bad[raw_pos]
                    elif mutation == "wrong_raw_id":
                        bad[raw_pos]["candidate_id"] = "c0"
                    elif mutation == "wrong_cluster_id":
                        bad[cluster_pos]["candidate_id"] = "c0"
                    elif mutation == "wrong_cluster_bpm":
                        bad[cluster_pos]["metrics"]["bpm"] = 127.0
                    elif mutation == "wrong_parent":
                        bad[2]["parent_candidate_ids"] = ["c0"]
                    elif mutation == "wrong_polarity":
                        bad[raw_pos]["outcome"] = "excluded"
                    else:
                        bad[raw_pos]["metrics"]["score"] = 1.0
                    with self.assertRaises(RawFateError):
                        reconcile_native_raw(bad)

    def test_measured_bridge_forgery_and_cross_source_mismatch_fail(self):
        changes = (
            ("raw_support", 0, "score", .81),
            ("raw_score_sum", 0, "tie_1", .90),
            ("raw_winner_support", 0, "tie_0", 1.01),
            ("raw_rows", 0, "tie_3", 1.5),
            ("raw_missing_tuple", 0, "tie_2", None),
            ("cluster_support", 1, "score", .81),
            ("cluster_score_sum", 1, "tie_1", 1.80),
            ("cluster_winner_support", 1, "tie_0", -0.1),
            ("cluster_rows", 1, "tie_3", -1),
            ("cluster_nonfinite", 1, "tie_2", float("nan")),
            ("raw_wrong_in_range_winner", 0, "tie_0", .11),
            ("raw_wrong_in_range_best", 0, "tie_2", .21),
            ("raw_wrong_in_range_rows", 0, "tie_3", 2),
            ("cluster_wrong_in_range_winner", 1, "tie_0", .11),
            ("cluster_wrong_in_range_best", 1, "tie_2", .21),
            ("cluster_wrong_in_range_rows", 1, "tie_3", 1),
        )
        for scenario in range(6):
            for name, position, metric, forged in changes:
                with self.subTest(scenario=scenario, mutation=name):
                    bad = copy.deepcopy(sample(scenario))
                    index = next(i for i, r in enumerate(bad)
                                 if r["reason_code"] == "raw_terminal_selected")
                    if forged is None:
                        del bad[index + position]["metrics"][metric]
                    else:
                        bad[index + position]["metrics"][metric] = forged
                    with self.assertRaises(RawFateError):
                        reconcile_native_raw(bad)

    def test_tampered_creation_sources_cannot_rebind_a_valid_bridge(self):
        for scenario in range(6):
            for source_index, key, delta in (
                    (1, "winner_support", .02),
                    (1, "best_combined_score", .02),
                    (1, "rows", 1),
                    (2, "winner_support", .02),
                    (2, "best_combined_score", .02),
                    (2, "rows", 1)):
                bad = copy.deepcopy(sample(scenario))
                bad[source_index]["metrics"][key] += delta
                with self.subTest(scenario=scenario, source=source_index, key=key):
                    with self.assertRaises(RawFateError):
                        reconcile_native_raw(bad)

    def test_provisional_veto_without_native_resolution_is_rejected(self):
        rows = sample(1)
        rows = [r for r in rows if r["reason_code"] != "raw_alias_decisive_veto"]
        with self.assertRaises(RawFateError):
            reconcile_native_raw(rows)

    def test_original_event_stream_chronology_not_filtered_only(self):
        # Each sequence keeps the same selector events in their filtered order.
        # The old automaton would accept all three as a complete RAW pass.
        for scenario in range(6):
            original = sample(scenario)
            with self.subTest(scenario=scenario):
                good = copy.deepcopy(original)
                # Non-RAW diagnostics may legitimately interleave events.
                good.insert(4, row("diagnostic", "c0", "counter", "observed"))
                self.assertEqual(reconcile_native_raw(good)[
                    "native_raw_object_bridge_verified"], 1)

                # A RAW selector may not run before the last input was created.
                bad = copy.deepcopy(original)
                later_input = bad.pop(1)
                bad.insert(4, later_input)
                with self.assertRaisesRegex(RawFateError, "inventory"):
                    reconcile_native_raw(bad)

                # A RAW terminal pair cannot precede the last comparator.
                bad = copy.deepcopy(original)
                start = next(i for i, event in enumerate(bad)
                             if event["reason_code"] == "raw_terminal_selected")
                bridge = bad[start:start + 2]
                del bad[start:start + 2]
                bad[4:4] = bridge
                with self.assertRaisesRegex(RawFateError, "bridge"):
                    reconcile_native_raw(bad)

                # The resolved native object must exist before its bridge.
                bad = copy.deepcopy(original)
                created_cluster = bad.pop(2)
                pos = next(i for i, event in enumerate(bad)
                           if event["reason_code"] == "raw_cluster_resolved")
                bad.insert(pos + 1, created_cluster)
                with self.assertRaisesRegex(RawFateError, "parent"):
                    reconcile_native_raw(bad)

    def test_source_integration_and_privacy_guards(self):
        src=(Path(__file__).resolve().parents[1] / "tools" /
             "audit_smart_tempo_ci_pipeline_trace.py").read_text(encoding="utf-8")
        ci=(Path(__file__).resolve().parents[1] / ".github" /
            "workflows" / "source.yml").read_text(encoding="utf-8")
        self.assertIn("reconcile_native_raw(rows)",src)
        self.assertIn("RawFateError",src)
        self.assertIn("test_smart_tempo_b_raw_fates.py",ci)
        for forbidden in ("reference_bpm","owner_path","artist","filename","genre"):
            self.assertNotIn(forbidden, Path(__file__).resolve().parents[1].joinpath(
                "tools/audit_smart_tempo_b_raw_fates.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
