#!/usr/bin/env python3
"""Same-attempt, post-host synthetic comparison. Never imported by either engine."""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
from pathlib import Path
from audit_smart_tempo_v3_probe_receipts import (project_scorecard_pair, ReceiptError,
                                                audit as audit_v3, audit_architecture_pair)
from audit_smart_tempo_v3_legacy_probe_receipts import audit as audit_legacy, single
from audit_smart_tempo_v3_scorecard import (audit as score, audit_v3_only, validate_inputs,
                                            validate_references, ScorecardError)

def assemble(manifest, v3_win32, v3_x64, legacy_win32, legacy_x64, projection, *,
             run_id, attempt, qualification_sha):
    # Re-admit ALL four raw measurements. Never trust a flattened projection
    # or label-generated test matrix as original-host measurement.
    expected = project_scorecard_pair(manifest, v3_win32, v3_x64, run_id=run_id,
                                     run_attempt=attempt, qualification_sha=qualification_sha)
    if projection != expected:
        raise ReceiptError("stored v3 projection differs from admitted raw host receipts")
    inputs = validate_inputs(manifest)
    runs = list(expected["runs"])
    ledger = {}
    observations = []
    for arch, raw in (("x86", legacy_win32), ("x64", legacy_x64)):
        proof = audit_legacy(manifest, raw, run_id, attempt, arch)
        by_id = {row["case_id"]: row for row in raw["fixtures"]}
        cases = []
        for admitted in proof["cases"]:
            cid = admitted["case_id"]
            original = by_id[cid]
            result = original["result"]
            source = admitted["source"]
            decoded = selected = None
            if source is not None:
                rows = result["trace"]
                board = [row for row in rows if row["stage"] == source["stage"]]
                creator = board[source["index"]]
                writer = single(rows, "writer_resolution")
                decoded = {"source_id": creator["stage"] + ":" + creator["candidate_id"],
                           "index": source["index"]}
                selected = {"source_id": source["stage"] + ":" + writer["parent_candidate_ids"][0],
                            "index": source["index"]}
                if decoded != selected:
                    raise ReceiptError("Legacy selected source differs from actual creator")
            ledger[(arch, cid)] = admitted["sdk_returned_frames"]
            cases.append({"case_id": cid, "input_pcm_sha256": original["pcm_sha256"],
                          "decoded_source": decoded, "selected_source": selected, "held": admitted["held"],
                          "bpm": admitted["bpm"], "beat_times": None, "confidence": admitted["confidence"],
                          "tsi": None, "segments": None, "resources": dict(admitted["resources"])})
        runs.append({"architecture": arch, "variant": "legacy", "engine_sha": raw["engine_sha"],
                     "run_id": raw["run_id"], "cases": cases})
        observations.append(proof)
    return {"schema": "smart_tempo_v3_native_receipts_v1", "runs": runs}, ledger, observations

def reject_mutations(manifest, v3w, v3x, lw, lx, projection, kwargs):
    # Negative controls are derived from actual admitted raw receipts.
    rejected = []
    def reject(name, args):
        try:
            assemble(manifest, *args, **kwargs)
        except (ValueError, KeyError, TypeError):
            rejected.append(name)
        else:
            raise ReceiptError("native matrix mutation accepted: " + name)
    bad = copy.deepcopy(lx)
    bad["run_id"] += "-stale"
    reject("stale_legacy_run", (v3w, v3x, lw, bad, projection))
    bad = copy.deepcopy(lw)
    bad["fixtures"].pop()
    reject("missing_legacy_case", (v3w, v3x, bad, lx, projection))
    bad = copy.deepcopy(lw)
    bad["fixtures"][0]["runtime"]["decode_frames"] += 1
    reject("forged_legacy_frame_total", (v3w, v3x, bad, lx, projection))
    bad = copy.deepcopy(projection)
    bad["runs"][0]["cases"][0]["resources"]["decode_frames"] += 1
    reject("forged_v3_projection", (v3w, v3x, lw, lx, bad))
    bad = copy.deepcopy(v3w)
    bad["fixtures"][0]["runtime"]["rss_bytes"] = 0
    reject("zero_v3_live_rss", (bad, v3x, lw, lx, projection))
    bad = copy.deepcopy(lw)
    bad["fixtures"][0]["runtime"]["rss_bytes"] = 0
    reject("zero_legacy_live_rss", (v3w, v3x, bad, lx, projection))
    reject("swapped_legacy_architecture", (v3w, v3x, lx, lw, projection))
    return rejected + reject_raw_v3_mutations(manifest, v3w, v3x, kwargs)


def reject_raw_v3_mutations(manifest, v3w, v3x, kwargs):
    rejected = []
    # These controls target the raw auditor, NOT the stored projection:
    # rejection must arise from original event/geometry inconsistency.
    def reject_raw(name, bad, expected):
        try:
            audit_v3(manifest, bad)
        except ReceiptError as exc:
            if expected not in str(exc):
                raise ReceiptError("unexpected raw mutation rejection: " + name) from exc
            rejected.append(name)
        else:
            raise ReceiptError("raw v3 mutation accepted: " + name)
    dev = {row["case_id"] for row in manifest["fixtures"] if row["cohort"] == "development"}
    global_witness = local_witness = None
    for ci, case in enumerate(v3w["fixtures"]):
        if case["case_id"] not in dev:
            continue
        result = case["result"]
        for vi, view in enumerate(result["receipt"]["views"]):
            if vi == result["receipt"]["terminal_view"]:
                continue
            if global_witness is None:
                for candidate in view["board"]:
                    if candidate["matched"]:
                        global_witness = (ci, vi, candidate["matched"][0])
                        break
            if local_witness is None:
                for wi, window in enumerate(result["decision_evidence"]["views"][vi]["windows"]):
                    for candidate in window["board"]:
                        if candidate["matched"]:
                            local_witness = (ci, vi, wi, candidate["matched"][0])
                            break
                    if local_witness is not None:
                        break
    if global_witness is None or local_witness is None:
        raise ReceiptError("missing actual development nonterminal candidate mutation witnesses")
    ci, vi, frame = global_witness
    bad = copy.deepcopy(v3w)
    events = bad["fixtures"][ci]["result"]["decision_evidence"]["views"][vi]["events"]
    events[:] = [event for event in events if event[0] != frame]
    reject_raw("unobserved_nonterminal_global_match", bad, "unobserved candidate match")
    ci, vi, wi, frame = local_witness
    bad = copy.deepcopy(v3w)
    windows = bad["fixtures"][ci]["result"]["decision_evidence"]["views"][vi]["windows"]
    windows[wi]["events"][:] = [event for event in windows[wi]["events"] if event[0] != frame]
    reject_raw("unobserved_nonterminal_local_match", bad, "unobserved candidate match")
    bad = copy.deepcopy(v3w)
    bad["fixtures"][ci]["result"]["decision_evidence"]["views"][vi]["windows"].pop()
    reject_raw("missing_nonterminal_window", bad, "window plan count")
    # Forge a mathematically self-consistent score on an actual selected
    # development window. Recompute from events, not from the flattened projection.
    selected_witness = None
    for ci, case in enumerate(v3w["fixtures"]):
        if case["case_id"] not in dev:
            continue
        for vi, view in enumerate(case["result"]["decision_evidence"]["views"]):
            for wi, window in enumerate(view["windows"]):
                if window["selected_index"] is not None:
                    selected_witness = (ci, vi, wi)
                    break
            if selected_witness is not None:
                break
        if selected_witness is not None:
            break
    if selected_witness is None:
        raise ReceiptError("missing actual development selected-score witness")
    ci, vi, wi = selected_witness
    bad = copy.deepcopy(v3w)
    scores = bad["fixtures"][ci]["result"]["decision_evidence"]["views"][vi]["windows"][wi]["selected_evidence"]
    scores["occupancy"] *= .81
    scores["score"] *= .9
    reject_raw("self_consistent_forged_tracking_score", bad, "local tracking evidence differs")
    # A development ambiguity must have a complete ledger, not merely
    # a nonempty subset. Remove one of multiple measured alternatives
    # while leaving the first decisive gate and status unchanged.
    witness = next(((ci, vi) for ci, case in enumerate(v3w["fixtures"])
                    if case["case_id"] in dev
                    for vi, view in enumerate(case["result"]["decision_evidence"]["views"])
                    if len(view["tracking_diagnostics"]["alternative_sources"]) > 1), None)
    if witness is None:
        raise ReceiptError("missing actual development competitive-alternative witness")
    ci, vi = witness
    bad = copy.deepcopy(v3w)
    ledger = bad["fixtures"][ci]["result"]["decision_evidence"]["views"][vi][
        "tracking_diagnostics"]["alternative_sources"]
    ledger.pop(0)
    reject_raw("omitted_measured_alternative", bad, "missing measured alternative tracking source")
    bad = copy.deepcopy(v3w)
    ledger = bad["fixtures"][ci]["result"]["decision_evidence"]["views"][vi][
        "tracking_diagnostics"]["alternative_sources"]
    ledger.append(ledger[0])
    reject_raw("duplicated_measured_alternative", bad, "duplicate alternative tracking source")
    # Actual development measurements, not reference labels. Drop a
    # terminal beat while leaving all remaining beat frames genuine.
    witness = next(((ci, si) for ci, case in enumerate(v3w["fixtures"])
                    if case["case_id"] in dev
                    for si, segment in enumerate(case["result"]["receipt"]["segments"])
                    if len(segment) > 2), None)
    if witness is None:
        raise ReceiptError("missing actual development interval replay witness")
    ci, si = witness
    bad = copy.deepcopy(v3w)
    bad["fixtures"][ci]["result"]["receipt"]["segments"][si].pop()
    reject_raw("truncated_observed_beat_segment", bad, "terminal segments differ from selected beat replay")
    bad = copy.deepcopy(v3w)
    stats = next(view["tracking_diagnostics"]["stats"] for view in
                 bad["fixtures"][ci]["result"]["decision_evidence"]["views"]
                 if view["tracking_diagnostics"]["stats"] is not None)
    stats["interval_count"] += 1
    reject_raw("forged_observed_interval_count", bad, "interval stats differ from selected beat replay")
    # Prove the pair check itself rejects internally consistent mutations
    # before any comparison to a stored projection. Preserve BPM and frames.
    def reject_pair(name, bad, expected):
        audit_v3(manifest, bad)
        try:
            audit_architecture_pair(manifest, v3w, bad,
                                    run_id=kwargs["run_id"], run_attempt=kwargs["attempt"])
        except ReceiptError as exc:
            if expected not in str(exc):
                raise ReceiptError("unexpected architecture mutation rejection: " + name) from exc
            rejected.append(name)
        else:
            raise ReceiptError("architecture mutation accepted: " + name)
    witness = next(((ci, vi, wi) for ci, case in enumerate(v3x["fixtures"])
                    if case["case_id"] in dev
                    for vi, view in enumerate(case["result"]["decision_evidence"]["views"])
                    if vi != case["result"]["receipt"]["terminal_view"] and vi != 4
                    for wi, window in enumerate(view["windows"])
                    if window["selected_index"] is not None
                    and not view["tracking_diagnostics"]["alternative_sources"]), None)
    if witness is None:
        raise ReceiptError("missing actual development nonterminal selected-source witness")
    ci, vi, wi = witness
    bad = copy.deepcopy(v3x)
    window = bad["fixtures"][ci]["result"]["decision_evidence"]["views"][vi]["windows"][wi]
    window["board"][window["selected_index"]]["id"] = [4294967295, 4294967295]
    reject_pair("nonterminal_same_bpm_source_substitution", bad, "tracking window source mismatch")
    witness = next((ci for ci, case in enumerate(v3x["fixtures"])
                    if case["case_id"] in dev and case["result"]["source"] is not None
                    and len(case["result"]["receipt"]["views"][
                        case["result"]["receipt"]["terminal_view"]]["board"]) > 1), None)
    if witness is None:
        raise ReceiptError("missing actual development terminal reindex witness")
    bad = copy.deepcopy(v3x)
    result = bad["fixtures"][witness]["result"]
    receipt = result["receipt"]
    vi, ix = receipt["terminal_view"], receipt["terminal_index"]
    view = receipt["views"][vi]
    other = 1 if ix == 0 else 0
    board = view["board"]
    board[ix], board[other] = board[other], board[ix]
    for i, row in enumerate(board):
        row["index"] = i
    receipt["terminal_index"] = view["selected_index"] = other
    result["decision_evidence"]["views"][vi]["tracking_diagnostics"]["considered_global"]["index"] = other
    if vi == 4:
        # Keep the new receipt internally coherent; the old pair gate must
        # still reject the actual source reindex instead of a stale profile.
        profiles = result["subdivision_evidence"]["profiles"]
        for profile in profiles:
            if profile["index"] == ix:
                profile["index"] = other
            elif profile["index"] == other:
                profile["index"] = ix
        profiles.sort(key=lambda row: row["index"])
    if vi>=4:
        from audit_smart_tempo_v3_probe_receipts import _replay_raw_relation_view
        rows=result["noninteger_relation_evidence"]["views"]
        rows[vi-4]=_replay_raw_relation_view(board,result["decision_evidence"]["views"][vi]["events"],
            manifest["frames"],manifest["sample_rate"],vi,rows[vi-4].get("spectral_events"))
    reject_pair("same_bpm_terminal_index_swap", bad, "cross-architecture terminal_index")
    # The current stable development view has already passed the original
    # relation gate. Invent a noninteger relation between two real indexed
    # candidates and coherently rewrite the downstream status. It must fail
    # the reconstructed relation ledger, not the stored projection.
    witness = next(((ci, vi) for ci, case in enumerate(v3w["fixtures"])
                    if case["case_id"] in dev
                    for vi, view in enumerate(case["result"]["decision_evidence"]["views"])
                    if vi != case["result"]["receipt"]["terminal_view"]
                    and view["tracking_diagnostics"]["gate"] == "stable_global_source"
                    and len(case["result"]["receipt"]["views"][vi]["board"]) >= 2), None)
    if witness is None:
        raise ReceiptError("missing actual development noninteger relation negative witness")
    ci, vi = witness
    bad = copy.deepcopy(v3w)
    result = bad["fixtures"][ci]["result"]
    view = result["receipt"]["views"][vi]
    ev = result["decision_evidence"]["views"][vi]
    view["selected_index"] = None
    ev["status"] = "ambiguous"
    ev["tracking_diagnostics"].update(gate="noninteger_relations", considered_global=None,
        relations=[{"a": view["board"][0]["id"], "b": view["board"][1]["id"],
                    "numerator": 3, "denominator": 2, "exclusive_a": .5, "exclusive_b": .5}])
    reject_raw("invented_noninteger_relation", bad, "measured noninteger relation ledger count mismatch")
    # Preserve the measured local boards, but replace a strongly supported
    # nonterminal development path with all gaps and consistent Hold fields.
    witness = next(((ci, vi) for ci, case in enumerate(v3w["fixtures"])
                    if case["case_id"] in dev
                    for vi, view in enumerate(case["result"]["decision_evidence"]["views"])
                    if vi != case["result"]["receipt"]["terminal_view"]
                    and view["tracking_diagnostics"]["gate"] == "stable_global_source"
                    and any(w["selected_evidence"] is not None
                            and (w["owned"][1]-w["owned"][0]) / (3.*manifest["sample_rate"])
                            * (w["selected_evidence"]["score"]-.58) > .10 for w in view["windows"])), None)
    if witness is None:
        raise ReceiptError("missing actual development optimal-path mutation witness")
    ci, vi = witness
    bad = copy.deepcopy(v3w)
    result = bad["fixtures"][ci]["result"]
    ev = result["decision_evidence"]["views"][vi]
    for window in ev["windows"]:
        window.update(selected_index=None, selected_evidence=None)
    ev["status"] = "insufficient"
    ev["tracking_diagnostics"].update(gate="no_observed_intervals",
        selected_coverage=0., stats=None, considered_global=None,
        alternative_sources=[], relations=[])
    result["receipt"]["views"][vi]["selected_index"] = None
    reject_raw("discarded_measured_optimal_local_path", bad, "selected local rhythm path is suboptimal")
    # Mutate actual raw-full-view evidence independently of scalar terminal status.
    witness = next((ci for ci, case in enumerate(v3w["fixtures"])
                    if case["case_id"] in dev and
                    case["result"]["section_context_evidence"]["tempo_regions"]), None)
    if witness is None:
        raise ReceiptError("missing actual development tempo region witness")
    for name, field, value in (("foreign_tempo_region_source", "source", [4294967295, 4294967295]),
                               ("forged_tempo_region_rate", "observed_rate_bpm", 1.),
                               ("forged_tempo_region_extent", "observed_span", [0, 1])):
        bad = copy.deepcopy(v3w)
        bad["fixtures"][witness]["result"]["section_context_evidence"]["tempo_regions"][0][field] = value
        reject_raw(name, bad, "tempo region source, extent or measured rate mismatch")
    bad = copy.deepcopy(v3w)
    bad["fixtures"][witness]["result"]["section_context_evidence"]["tempo_regions"].pop()
    reject_raw("omitted_measured_tempo_region", bad, "tempo region count mismatch")
    witness = next((ci for ci,case in enumerate(v3w["fixtures"])
                    if case["case_id"] in dev and case["result"]["subdivision_evidence"]["profiles"]),None)
    if witness is None:
        raise ReceiptError("missing actual development subdivision witness")
    for name,key,value in (("foreign_subdivision_source","source",[4294967295,4294967295]),
                           ("forged_subdivision_shape","shape","invented")):
        bad=copy.deepcopy(v3w)
        bad["fixtures"][witness]["result"]["subdivision_evidence"]["profiles"][0][key]=value
        reject_raw(name,bad,"subdivision source or shape mismatch")
    bad=copy.deepcopy(v3w)
    bad["fixtures"][witness]["result"]["subdivision_evidence"]["profiles"].pop()
    reject_raw("omitted_subdivision_profile",bad,"subdivision profile count mismatch")
    bad=copy.deepcopy(v3w)
    bad["fixtures"][witness]["result"]["subdivision_evidence"]["profiles"][0]["halves"][0]["eligible"]+=1
    reject_raw("forged_subdivision_cell_count",bad,"subdivision cell count mismatch")
    witness = next((ci for ci,case in enumerate(v3w["fixtures"])
                    if case["case_id"] in dev and case["result"]["section_context_evidence"]["region_edge_support"]),None)
    if witness is None:
        raise ReceiptError("missing actual development region edge witness")
    for name,key,value in (("wrong_region_edge_index","region_index",4294967295),
                           ("unobserved_region_edge_frame","right_frames",[manifest["frames"]])):
        bad=copy.deepcopy(v3w)
        bad["fixtures"][witness]["result"]["section_context_evidence"]["region_edge_support"][0][key]=value
        reject_raw(name,bad,"region edge observed support mismatch")
    bad=copy.deepcopy(v3w)
    bad["fixtures"][witness]["result"]["section_context_evidence"]["region_edge_support"].pop()
    reject_raw("omitted_region_edge_row",bad,"region edge count mismatch")
    witness=next((ci for ci,case in enumerate(v3w["fixtures"]) if case["case_id"] in dev
                  and case["result"]["noninteger_relation_evidence"]["views"][0]["spectral_events"]),None)
    if witness is None:
        raise ReceiptError("missing actual development spectral event witness")
    bad=copy.deepcopy(v3w)
    bad["fixtures"][witness]["result"]["noninteger_relation_evidence"]["views"][0]["spectral_events"].pop()
    reject_raw("omitted_spectral_event",bad,"spectral event count mismatch")
    bad=copy.deepcopy(v3w)
    bad["fixtures"][witness]["result"]["noninteger_relation_evidence"]["views"][0]["spectral_events"][0][0]=manifest["frames"]
    reject_raw("foreign_spectral_event_frame",bad,"spectral event frame mismatch")
    pair_witness=next((ci for ci,case in enumerate(v3w["fixtures"]) if case["case_id"] in dev
                       and case["result"]["noninteger_relation_evidence"]["views"][0]["pairs"]),None)
    if pair_witness is None:
        raise ReceiptError("missing actual development spectral relation witness")
    for name,key,value in (("foreign_spectral_relation_source","source_a",[4294967295,4294967295]),
                           ("forged_spectral_layer_classification","spectral_layer",{})):
        bad=copy.deepcopy(v3w)
        bad["fixtures"][pair_witness]["result"]["noninteger_relation_evidence"]["views"][0]["pairs"][0][key]=value
        reject_raw(name,bad,"raw relation or spectral layer replay mismatch")
    bad=copy.deepcopy(v3w)
    bad["fixtures"][pair_witness]["result"]["noninteger_relation_evidence"]["views"][0]["pairs"].pop()
    reject_raw("omitted_measured_spectral_relation",bad,"raw relation or spectral layer replay mismatch")
    return rejected


def score_observed_regions(manifest, refs, win32, x64, *, include_edges=False):
    # This additional metric deliberately does not alter the frozen scalar
    # scorecard. A Hold can have observed local tempo regions. Match using
    # the existing frozen tolerances, no extrapolated song boundaries.
    from audit_smart_tempo_v3_scorecard import EXACT_BPM_TOLERANCE, SEGMENT_BOUNDARY_TOLERANCE_SECONDS
    expected = validate_references(refs, validate_inputs(manifest))
    report = []
    for run in (win32, x64):
        for case in run["fixtures"]:
            want = expected[case["case_id"]]
            if want["class"] != "piecewise":
                continue
            result = case["result"]
            rate = result["rate"]
            section=result["section_context_evidence"]
            regions = section["tempo_regions"]
            if include_edges:
                # The mandatory original-host audit has reconciled every edge
                # with the original raw events; no label influences extension.
                expanded=[]
                for region,edge in zip(regions,section["region_edge_support"],strict=True):
                    a,b=region["observed_span"]
                    expanded.append({**region,"observed_span":[
                        edge["left_frames"][0] if edge["left_frames"] else a,
                        edge["right_frames"][-1] if edge["right_frames"] else b]})
                regions=expanded
            # Disjoint observed spans: count overlap time at the correct
            # measured BPM, including uncovered intervals as zero.
            durations = []
            joint = 0
            for start, end, bpm in want["segments"]:
                correct = 0.
                matched = False
                for region in regions:
                    a, b = (x/rate for x in region["observed_span"])
                    if abs(region["candidate_bpm"]-bpm) <= EXACT_BPM_TOLERANCE:
                        correct += max(0., min(end,b)-max(start,a))
                        matched |= (abs(a-start)<=SEGMENT_BOUNDARY_TOLERANCE_SECONDS and
                                    abs(b-end)<=SEGMENT_BOUNDARY_TOLERANCE_SECONDS)
                durations.append({"expected_seconds": end-start, "correct_observed_seconds": correct})
                joint += int(matched)
            report.append({"architecture": run["architecture"], "scalar_held": result["source"] is None,
                           "expected_segments": len(want["segments"]), "observed_regions": len(regions),
                           "joint_boundary_bpm_matches": joint,
                           "correct_observed_seconds": sum(x["correct_observed_seconds"] for x in durations),
                           "expected_seconds": sum(x["expected_seconds"] for x in durations)})
    return {"schema": "v3_observed_region_edge_score_v1" if include_edges else "v3_observed_region_score_v1", "cases": report,
            "legacy_region_measurement": "UNAVAILABLE", "product_acceptance": "NOT_ATTESTED"}


def development_diagnostics(manifest, win32, x64):
    """Bounded decision evidence for development fixtures only; no reference input.

    Caller has admitted the complete raw pair. Diagnostic previews are not a
    replacement for the full native provenance audit and must not select BPM.
    """
    ids = {row["case_id"] for row in manifest["fixtures"] if row["cohort"] == "development"}
    statuses = {"stable_research", "variable_research", "ambiguous", "partial", "insufficient"}
    reasons = {"base_unchanged", "coexisting_noninteger_pulses", "unresolved_metric_hierarchy",
               "recovery_conflict", "phase_corroborated_view"}
    def brief(candidate):
        return {"index": candidate["index"], "id": candidate["id"], "bpm": candidate["bpm"],
                "matched_count": len(candidate["matched"])}
    def selected(board, index):
        if index is None:
            return None
        if type(index) is not int or not 0 <= index < len(board):
            raise ReceiptError("development diagnostic selected index outside actual board")
        return brief(board[index])
    rows = []
    for run in (win32, x64):
        for case in sorted(run["fixtures"], key=lambda item: item["index"]):
            if case["case_id"] not in ids:
                continue
            result = case["result"]
            receipt = result["receipt"]
            if result["reason"] not in reasons or result["status"] not in statuses:
                raise ReceiptError("unknown development terminal diagnostic reason/status")
            views = []
            for view, evidence in zip(receipt["views"], result["decision_evidence"]["views"]):
                if evidence["status"] not in statuses:
                    raise ReceiptError("unknown development view status")
                board = view["board"]
                windows = evidence["windows"]
                local = [selected(w["board"], w["selected_index"]) for w in windows]
                views.append({"view": view["view"], "status": evidence["status"],
                              "selected": selected(board, view["selected_index"]),
                              "candidate_count": len(board), "board_preview": [brief(p) for p in board[:8]],
                              "window_count": len(windows), "selected_windows": sum(p is not None for p in local),
                              "local_selected_preview": local[:8],
                              "tracking_diagnostics": evidence["tracking_diagnostics"],
                              "local_selected_evidence": [w["selected_evidence"] for w in windows]})
            rows.append({"case_id": case["case_id"], "architecture": run["architecture"],
                         "terminal_status": result["status"], "reason": result["reason"],
                         "terminal_source": result["source"], "terminal_bpm": result["bpm"],
                         "terminal_view": receipt["terminal_view"],
                         "beat_count": sum(map(len, receipt["segments"])), "views": views})
    if len(rows) != 2 * len(ids) or len(ids) != 6:
        raise ReceiptError("development diagnostic cohort incomplete")
    return rows


def summarize(report, observations, refs, manifest, *, run_id, attempt, qualification_sha, rejected):
    a, b = [{row["case_id"]: row for row in item["cases"]} for item in observations]
    selected_pairs = [cid for cid in a if not a[cid]["held"] and not b[cid]["held"]]
    source_diff = [cid for cid in selected_pairs if a[cid]["source"] != b[cid]["source"]]
    axis = []
    for item in report["scores"]:
        axis.append({key: item[key] for key in ("architecture", "variant", "exact_bpm", "tempo_family",
                     "ambiguous_allowed_family", "no_tempo_false_accepts", "beat_f1_mean",
                     "beat_measurement_coverage", "piecewise_segment_metrics", "resources_median")})
    by_ref = validate_references(refs, validate_inputs(manifest))
    cases = []
    for arch, pairs in report["paired_same_pcm"].items():
        cases.append({"architecture": arch, "cases": [
            {"case_id": row["case_id"], "class": by_ref[row["case_id"]]["class"],
             "legacy_bpm": row["legacy_bpm"], "v3_bpm": row["v3_bpm"],
             "legacy_held": row["legacy_held"], "v3_held": row["v3_held"]}
            for row in pairs]})
    return {"schema": "smart_tempo_v3_native_comparison_summary_v1", "qualification_sha": qualification_sha,
            "run_id": run_id, "run_attempt": attempt, "metrics_version": report["metrics_version"],
            "scores": axis, "cases": cases, "architecture_parity": report["architecture_parity"],
            "paired_counts": report["paired_summary"], "actual_matrix_mutations_rejected": rejected,
            "legacy_trace_local_source_agreement": {"jointly_selected": len(selected_pairs),
                "same_recorded_id_index_stage": len(selected_pairs)-len(source_diff),
                "different_recorded_id_index_stage": source_diff,
                "interpretation": "Trace-local IDs; equality or difference is not cross-host object identity."},
            "legacy_sampling": [{"architecture": x["architecture"],
                "sdk_returned_frames": sum(c["sdk_returned_frames"] for c in x["cases"]),
                "analysis_consumed_frames": sum(c["analysis_consumed_frames"] for c in x["cases"])}
                for x in observations],
            "resource_scope": "live isolated host startup through receipt observation before shutdown; peak working set via Windows API",
            "performance_comparison": "NOT_MEASURED: different sampling and integrity instrumentation; raw process observations only",
            "qualification_limit": "Synthetic comparison only; independent musical acceptance, full safety and superiority NOT_ATTESTED."}

def checked_json(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ReceiptError("frozen manifest hash mismatch")
    return json.loads(data)

def assemble_v3(manifest, v3_win32, v3_x64, projection, *, run_id, attempt, qualification_sha):
    """Readmit both original V3 hosts before any references are opened."""
    expected = project_scorecard_pair(manifest, v3_win32, v3_x64, run_id=run_id,
                                     run_attempt=attempt, qualification_sha=qualification_sha)
    if projection != expected:
        raise ReceiptError("stored v3 projection differs from admitted raw host receipts")
    return {"schema": "smart_tempo_v3_independent_receipts_v1", "runs": expected["runs"]}


def reject_v3_mutations(manifest, v3w, v3x, projection, kwargs):
    rejected = []
    def reject(name, args):
        try:
            assemble_v3(manifest, *args, **kwargs)
        except (ValueError, KeyError, TypeError):
            rejected.append(name)
        else:
            raise ReceiptError("independent native V3 mutation accepted: " + name)
    bad = copy.deepcopy(projection)
    bad["runs"][0]["cases"][0]["resources"]["decode_frames"] += 1
    reject("forged_v3_projection", (v3w, v3x, bad))
    bad = copy.deepcopy(v3w)
    bad["fixtures"][0]["runtime"]["rss_bytes"] = 0
    reject("zero_v3_live_rss", (bad, v3x, projection))
    bad = copy.deepcopy(v3x)
    bad["run_id"] += "-stale"
    reject("stale_v3_run", (v3w, bad, projection))
    bad = copy.deepcopy(v3w)
    bad["fixtures"].pop()
    reject("missing_v3_case", (bad, v3x, projection))
    reject("swapped_v3_architecture", (v3x, v3w, projection))
    return rejected + reject_raw_v3_mutations(manifest, v3w, v3x, kwargs)


def run_independent_v3(a, manifest, kwargs):
    raw = [json.loads(path.read_text(encoding="utf-8")) for path in
           (a.v3_win32, a.v3_x64, a.projection)]
    matrix = assemble_v3(manifest, *raw, **kwargs)
    rejected = reject_v3_mutations(manifest, *raw, kwargs)
    development = development_diagnostics(manifest, raw[0], raw[1])
    # Labels enter only after complete raw source/PCM/architecture admission
    # and the original actual-receipt adversarial controls.
    refs = checked_json(a.references, a.references_sha256)
    report = audit_v3_only(manifest, refs, matrix)
    summary = {"schema": "smart_tempo_v3_independent_native_matrix_v1",
               "qualification_sha": a.qualification_sha, "run_id": a.ci_run_id,
               "run_attempt": a.ci_run_attempt, "engine_sha": raw[0]["engine_sha"],
               "manifest_sha256": a.manifest_sha256, "references_sha256": a.references_sha256,
               "cases_per_arch": 12, "v3_host_observations": 24,
               "metrics_version": report["metrics_version"],
               "scores": report["scores"], "architecture_parity": report["architecture_parity"],
               "actual_matrix_mutations_rejected": rejected,
               "v3_tracking_parity": raw[2]["architecture_audit"]["tracking_parity"],
               "v3_observed_region_score": score_observed_regions(manifest, refs, raw[0], raw[1]),
               "v3_observed_region_edge_score": score_observed_regions(manifest, refs, raw[0], raw[1], include_edges=True),
               "historical_legacy_comparison": "ARCHIVE_ONLY", "original_release_comparison": "NOT_RUN",
               "resource_scope": raw[2]["resource_scope"],
               "performance_comparison": "NOT_MEASURED", "product_acceptance": "NOT_ATTESTED"}
    # Preserve the existing descriptive inventory as distinct, unscored evidence.
    summary["v3_subdivision_observations"] = [
        {"architecture":run["architecture"],
         "profile_counts":{shape:sum(p["shape"]==shape for case in run["fixtures"]
                           for p in case["result"]["subdivision_evidence"]["profiles"])
                           for shape in ("unresolved","straight_binary","late_binary","early_binary")},
         "accuracy":"NOT_MEASURED"} for run in raw[:2]]
    classes=("sustained_distinct_spectral_layers","covered_grid_distinct_spectral_layers",
             "covered_grid","joint_pulses_unresolved_spectrum","localized_or_unresolved")
    summary["v3_spectral_relation_observations"]=[
        {"architecture":run["architecture"],
         "classification_counts":{name:sum(p["spectral_layer"]["classification"]==name for case in run["fixtures"]
             for p in case["result"]["noninteger_relation_evidence"]["views"][0]["pairs"]) for name in classes},
         "accuracy":"NOT_MEASURED"} for run in raw[:2]]
    with a.output.open("x", encoding="utf-8") as out:
        json.dump({"summary": summary, "scorecard": report, "development_diagnostics": development},
                  out, sort_keys=True, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False))
    for row in development:
        print("SMART_TEMPO_V3_DEVELOPMENT_DIAGNOSTIC="+json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--v3-only", action="store_true")
    for name in ("manifest", "references", "v3-win32", "v3-x64", "projection", "output"):
        p.add_argument("--"+name, type=Path, required=True)
    for name in ("legacy-win32", "legacy-x64"):
        p.add_argument("--"+name, type=Path)
    for name in ("manifest-sha256", "references-sha256", "ci-run-id", "ci-run-attempt", "qualification-sha"):
        p.add_argument("--"+name, required=True)
    a = p.parse_args()
    manifest = checked_json(a.manifest, a.manifest_sha256)
    if a.v3_only:
        if a.legacy_win32 is not None or a.legacy_x64 is not None:
            p.error("independent V3 scorecard does not accept historical inputs")
        run_independent_v3(a, manifest, dict(run_id=a.ci_run_id, attempt=a.ci_run_attempt,
                                             qualification_sha=a.qualification_sha))
        return
    if a.legacy_win32 is None or a.legacy_x64 is None:
        p.error("historical comparison requires both historical inputs")
    raw = [json.loads(path.read_text(encoding="utf-8")) for path in
           (a.v3_win32, a.v3_x64, a.legacy_win32, a.legacy_x64, a.projection)]
    kwargs = dict(run_id=a.ci_run_id, attempt=a.ci_run_attempt, qualification_sha=a.qualification_sha)
    matrix, ledger, observations = assemble(manifest, *raw, **kwargs)
    rejected = reject_mutations(manifest, *raw, kwargs)
    development = development_diagnostics(manifest, raw[0], raw[1])
    # First reference read is strictly after both engines and admission.
    refs = checked_json(a.references, a.references_sha256)
    if refs["seed"] != manifest["seed"]:
        raise ReceiptError("reference/input seed mismatch")
    report = score(manifest, refs, matrix, audited_legacy_frames=ledger)
    summary = summarize(report, observations, refs, manifest, rejected=rejected, **kwargs)
    summary["v3_tracking_parity"] = raw[4]["architecture_audit"]["tracking_parity"]
    summary["v3_observed_region_score"] = score_observed_regions(manifest, refs, raw[0], raw[1])
    summary["v3_observed_region_edge_score"] = score_observed_regions(manifest, refs, raw[0], raw[1], include_edges=True)
    # Descriptive profile inventory only; no frozen swing annotations exist.
    summary["v3_subdivision_observations"] = [
        {"architecture":run["architecture"],
         "profile_counts":{shape:sum(p["shape"]==shape for case in run["fixtures"]
                           for p in case["result"]["subdivision_evidence"]["profiles"])
                           for shape in ("unresolved","straight_binary","late_binary","early_binary")},
         "accuracy":"NOT_MEASURED"} for run in raw[:2]]
    classes=("sustained_distinct_spectral_layers","covered_grid_distinct_spectral_layers",
             "covered_grid","joint_pulses_unresolved_spectrum","localized_or_unresolved")
    summary["v3_spectral_relation_observations"]=[
        {"architecture":run["architecture"],
         "classification_counts":{name:sum(p["spectral_layer"]["classification"]==name for case in run["fixtures"]
             for p in case["result"]["noninteger_relation_evidence"]["views"][0]["pairs"]) for name in classes},
         "accuracy":"NOT_MEASURED"} for run in raw[:2]]
    with a.output.open("x", encoding="utf-8") as out:
        json.dump({"summary": summary, "scorecard": report, "development_diagnostics": development}, out, sort_keys=True, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False))
    for row in development:
        print("SMART_TEMPO_V3_DEVELOPMENT_DIAGNOSTIC="+json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False))
    print("SMART_TEMPO_V3_LEGACY_PAIRED_SCORECARD=SYNTHETIC_48_CASES_AUDITED")

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, TypeError, KeyError) as exc:
        raise SystemExit("Native comparison rejected: " + str(exc)) from exc
