#!/usr/bin/env python3
"""Independent, oracle-blind complete native RAW-selector fate automaton.

CI-only numeric source IDs. This proves an executed RAW selector invocation
under strict host mode, never a collapsed-cluster veto or musical BPM truth.
No path, track identifiers, tags, external or user-supplied data are read.
"""
from __future__ import annotations
import math


class RawFateError(ValueError):
    pass


def reconcile_native_raw(rows: list[dict]) -> dict[str, int]:
    raw = [row for row in rows if row["stage"] == "candidate_create"]
    ids = [row["candidate_id"] for row in raw]
    bpm = {row["candidate_id"]: row["metrics"]["bpm"] for row in raw}
    if len(ids) != len(set(ids)):
        raise RawFateError("duplicate raw source IDs")
    # Keep positions in the ORIGINAL event stream, not just the filtered
    # RAW-only list: a valid-looking selector can otherwise be reordered
    # across candidate creation and the terminal pointer bridge.
    native_positions = [i for i, row in enumerate(rows) if row["stage"] in (
        "candidate_filter", "primary_rank", "primary_compare") and
        row["reason_code"].startswith("raw_") and
        row["reason_code"] not in ("raw_terminal_selected", "raw_cluster_resolved")]
    native = [rows[i] for i in native_positions]
    result = {
        "native_raw_complete_invocations": 0,
        "native_raw_first_decisive_alias": 0,
        "native_raw_first_decisive_support": 0,
        "native_raw_alias_fallback_sources": 0,
        "native_raw_support_fallback_sources": 0,
        "native_raw_compared_sources": 0,
        "native_raw_object_bridge_verified": 0,
        "native_raw_readmitted_displaced_incumbent_final": 0,
    }
    if not native:
        # No RAW selector execution may carry a terminal winner or resolved
        # cluster. Otherwise a partial/forged trace would appear as zero RAW.
        if any(row["reason_code"] in
               ("raw_terminal_selected", "raw_cluster_resolved") for row in rows):
            raise RawFateError("orphan raw terminal without selector chronology")
        return result
    if not ids:
        raise RawFateError("raw native events without input candidates")
    creation_positions = [i for i, row in enumerate(rows)
                          if row["stage"] == "candidate_create"]
    if creation_positions and native_positions[0] <= creation_positions[-1]:
        raise RawFateError("raw native selector ran before input inventory completed")
    cursor = 0

    def take(cid: str, reason: str, included: bool, stage="candidate_filter"):
        nonlocal cursor
        if cursor >= len(native):
            raise RawFateError("truncated raw selector chronology")
        row = native[cursor]
        cursor += 1
        if (row["stage"] != stage or row["candidate_id"] != cid or
                row["reason_code"] != reason or
                row["outcome"] != ("included" if included else "excluded") or
                row["metrics"]["bpm"] != bpm[cid]):
            raise RawFateError("wrong raw source, stage, BPM, order or polarity")

    # The first alias evaluation MUST cover every native raw input, exactly
    # once and in its source order. An absent veto cannot be waved away.
    alias_winner = []
    alias_excluded = []
    for cid in ids:
        if cursor >= len(native):
            raise RawFateError("raw alias sweep incomplete")
        reason = native[cursor]["reason_code"]
        if reason == "raw_alias_allowed":
            take(cid, reason, True)
            alias_winner.append(cid)
        elif reason == "raw_alias_provisional_exclusion":
            take(cid, reason, False)
            alias_excluded.append(cid)
        else:
            raise RawFateError("raw alias sweep skipped or reordered")
    readmitted = set()
    if alias_winner:
        for cid in alias_excluded:
            take(cid, "raw_alias_decisive_veto", False)
        active = alias_winner
        result["native_raw_first_decisive_alias"] = len(alias_excluded)
    else:
        for cid in ids:
            take(cid, "raw_alias_fallback_readmitted", True)
        active = ids
        readmitted.update(active)
        result["native_raw_alias_fallback_sources"] = len(ids)

    support_winner, support_excluded = [], []
    for cid in active:
        if cursor >= len(native):
            raise RawFateError("raw support sweep incomplete")
        reason = native[cursor]["reason_code"]
        if reason == "raw_support_allowed":
            take(cid, reason, True)
            support_winner.append(cid)
        elif reason == "raw_support_provisional_exclusion":
            take(cid, reason, False)
            support_excluded.append(cid)
        else:
            raise RawFateError("raw support sweep skipped or reordered")
    if support_winner:
        for cid in support_excluded:
            take(cid, "raw_support_decisive_veto", False)
        finalists = support_winner
        result["native_raw_first_decisive_support"] = len(support_excluded)
    else:
        for cid in active:
            take(cid, "raw_support_fallback_readmitted", True)
        finalists = active
        readmitted.update(finalists)
        result["native_raw_support_fallback_sources"] = len(active)

    last_winner = None
    displaced_incumbent = False
    for cid in finalists:
        take(cid, "raw_rank_scored", True, stage="primary_rank")
        if cursor >= len(native):
            raise RawFateError("raw rank missing native comparator")
        reason = native[cursor]["reason_code"]
        if reason == "raw_compare_won":
            take(cid, reason, True, stage="primary_compare")
            displaced_incumbent = last_winner is not None and last_winner != cid
            last_winner = cid
        elif reason == "raw_compare_lost":
            take(cid, reason, False, stage="primary_compare")
            if last_winner is None:
                raise RawFateError("raw comparator lost without incumbent")
        else:
            raise RawFateError("raw native comparator missing")
        result["native_raw_compared_sources"] += 1
    if cursor != len(native):
        raise RawFateError("extra or duplicate raw native event")
    if last_winner is None:
        raise RawFateError("nonempty native raw selector lacks winner")

    # Native pointer-to-pointer bridge, not a BPM-inferred raw winner.
    bridge = [(i, row) for i, row in enumerate(rows)
              if row["reason_code"] in
              ("raw_terminal_selected", "raw_cluster_resolved")]
    if len(bridge) != 2 or [r["reason_code"] for _, r in bridge] != [
            "raw_terminal_selected", "raw_cluster_resolved"]:
        raise RawFateError("native raw-to-cluster pointer bridge missing or duplicated")
    (raw_pos, raw_winner), (cluster_pos, resolved) = bridge
    if native_positions[-1] >= raw_pos:
        raise RawFateError("raw pointer bridge precedes final native comparator")
    if (cluster_pos != raw_pos + 1 or
            raw_winner["stage"] != "candidate_filter" or
            resolved["stage"] != "candidate_filter" or
            raw_winner["outcome"] != "included" or
            resolved["outcome"] != "included" or
            raw_winner["candidate_id"] != last_winner or
            raw_winner["metrics"]["bpm"] != bpm[last_winner]):
        raise RawFateError("native raw winning pointer or bridge order forged")
    collapsed = [(i, row) for i, row in enumerate(rows)
                 if row["stage"] == "candidate_transform"]
    matching = [(i, row) for i, row in collapsed if
                abs(row["metrics"]["bpm"] - bpm[last_winner]) < .001]
    if (not matching or matching[0][0] >= cluster_pos or
            resolved["candidate_id"] != matching[0][1]["candidate_id"]
            or resolved["metrics"]["bpm"] != matching[0][1]["metrics"]["bpm"]
            or last_winner not in matching[0][1].get("parent_candidate_ids", [])):
        raise RawFateError("raw winner not a parent of native resolved cluster")
    # Independently bind each bridge's measured support/score to the
    # original creation or first-match cluster record. Unlike legacy
    # zero-valued placeholders, these two bridge tuples have four fields.
    source_raw = next(r for r in raw if r["candidate_id"] == last_winner)
    expected_keys = {"bpm", "score", "support",
                     "tie_0", "tie_1", "tie_2", "tie_3"}
    for observed, source in ((raw_winner, source_raw),
                             (resolved, matching[0][1])):
        m, s = observed["metrics"], source["metrics"]
        if (set(m) != expected_keys or
                any(type(m[key]) not in (int, float) or
                    not math.isfinite(m[key]) for key in expected_keys)):
            raise RawFateError("native bridge metrics malformed")
        if (m["support"] != 0 or m["score"] != s["support"] or
                m["tie_0"] != s["winner_support"] or
                m["tie_1"] != s["score"] or
                m["tie_2"] != s["best_combined_score"] or
                m["tie_3"] != s["rows"]):
            raise RawFateError("native raw/cluster measured bridge mismatch")
    terminal = [(i, row) for i, row in enumerate(rows)
                if row["stage"] == "primary_terminal" and
                row["reason_code"] == "terminal_lane_choice"]
    if (len(terminal) != 1 or terminal[0][0] <= cluster_pos or
            terminal[0][1]["candidate_id"] != resolved["candidate_id"]):
        raise RawFateError("native raw bridge did not reach lane terminal")
    # The production selector may replace the lane choice during rescue.
    # Credit the RAW readmission only if its exact bridged cluster survives
    # to the final Primary choice. An equal BPM on another ID gives no credit.
    final = [(i, row) for i, row in enumerate(rows)
             if row["stage"] == "primary_terminal" and
             row["reason_code"] == "terminal_final_choice"]
    if len(final) > 1 or (final and final[0][0] <= terminal[0][0]):
        raise RawFateError("native raw bridge final choice duplicated or out of order")
    result["native_raw_readmitted_displaced_incumbent_final"] = int(
        last_winner in readmitted and displaced_incumbent and bool(final)
        and final[0][1]["candidate_id"] == resolved["candidate_id"]
        and final[0][1]["outcome"] == "selected"
    )
    result["native_raw_object_bridge_verified"] = 1
    result["native_raw_complete_invocations"] = 1
    return result
