#!/usr/bin/env python3
"""Pair native discovery receipts, never certify the fixed positive gate.

All original trace and mutation checks precede this projection. IDs are local
to each trace: compare the selected object's ordinal and native decision, not
an invented cross-host object identity or equal BPM alone.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re

from audit_smart_tempo_b_policy_branch import reconcile
from audit_supplemental_discovery_origin import canonical_origins
from generate_supplemental_phase_reset import PHASE_CASES

CASES = tuple("SYNTHETIC_supplemental_discovery_" + case + "_" + route
              for case in ("single_a", "single_b", "single_c")
              for route in ("unmatched", "matched"))
PHASE_DISCOVERY_CASES = tuple("SYNTHETIC_supplemental_discovery_" + case + "_" + route
                              for case, _ in PHASE_CASES
                              for route in ("unmatched", "matched"))
CAMPAIGNS = {"single": CASES, "phase": PHASE_DISCOVERY_CASES}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(value, length):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{%d}" % length, value) is not None


def number(value):
    require(type(value) in (float, int) and math.isfinite(value), "invalid native numeric field")
    return value


def close(a, b):
    return abs(number(a) - number(b)) <= .001


def admit(receipt, arch, source_sha):
    require(receipt["schema"] == "supplemental_reachability_observation_v3"
            and receipt["architecture"] == arch
            and receipt["source_sha"] == source_sha
            and receipt["original_hard_gate"] == "UNCHANGED_NOT_RUN_IN_DISCOVERY"
            and sha(receipt["wav_sha256"], 64) and sha(receipt["cue_sha256"], 64),
            "discovery provenance mismatch")
    rows = receipt["lineage"]

    def group(stage):
        return [r for r in rows if r["stage"] == stage]

    def one(stage):
        found = group(stage)
        require(len(found) == 1, "missing or duplicate " + stage)
        return found[0]

    branch = reconcile(rows, required=True)["policy_branch_token"]
    path = [r["reason_code"] for r in group("policy_stage_path")]
    board = group("policy_eligibility")
    diagnostics = group("supplemental_diagnostic")
    supplemental = group("supplemental_candidate")
    identities = [r["candidate_id"] for r in board + diagnostics + supplemental]
    require(all(isinstance(i, str) and re.fullmatch(r"c[0-9]+", i) for i in identities)
            and len(set(identities)) == len(identities), "duplicate or invalid source ID")
    for row in supplemental:
        require(len(row["parent_candidate_ids"]) == 1
                and row["parent_candidate_ids"][0] in [r["candidate_id"] for r in diagnostics],
                "selected supplemental source has no original diagnostic")
    primary, pointer, terminal, writer, witness = map(
        one, ("primary_select", "policy_pointer", "policy_terminal",
              "writer_resolution", "measured_witness"))
    pm = pointer["metrics"]
    index = number(pm["initial_fullboard_source_index"])
    require(index == int(index), "nonintegral initial FullBoard index")
    index = int(index)
    require((index == -1 and pm["initial_fullboard_bpm"] == 0)
            or (0 <= index < len(board)
                and close(board[index]["metrics"]["bpm"], pm["initial_fullboard_bpm"])),
            "initial FullBoard index/BPM mismatch")
    require(pointer["parent_candidate_ids"] == terminal["parent_candidate_ids"],
            "Policy pointer/terminal source mismatch")
    kind = writer["metrics"]["source_kind"]
    selected = writer["parent_candidate_ids"]
    obs = receipt["observed"]
    require(obs["NATIVE_SOURCE_INVENTORY_VERIFIED"] == 1
            and obs["WRITE_GUARD_BLOCKED"] == 1
            and obs["WINDOWS_COMPLETE"] == 1
            and obs["SUPPLEMENTAL_SELECTED_SOURCES"] == len(supplemental),
            "incomplete original trace evidence")
    ordinal = None
    if kind in (1, 2, 3):
        require(len(selected) == 1 and selected[0] in witness["parent_candidate_ids"]
                and obs["WRITER_SOURCE_INDEXED"] == 1, "indexed writer/witness mismatch")
        if kind == 1:
            require(selected == primary["parent_candidate_ids"], "Primary writer source mismatch")
        else:
            require(selected == pointer["parent_candidate_ids"], "Policy writer source mismatch")
            candidates = board if kind == 2 else supplemental
            ids = [r["candidate_id"] for r in candidates]
            require(selected[0] in ids, "writer source not in selected board")
            ordinal = ids.index(selected[0])
            require(close(candidates[ordinal]["metrics"]["bpm"], writer["metrics"]["source_bpm"]),
                    "writer source BPM differs from indexed object")
    else:
        require(kind == 0 and not selected and obs["WRITER_SOURCE_INDEXED"] == 0,
                "invalid unindexed writer")
    # This is the actual early FullBoard recovery, not a guess about a later
    # Supplemental gate's counterfactual eligibility.
    preempted = (branch == "current_release_05"
                 and terminal["reason_code"] == "measured_half_pulse_recovery"
                 and kind == 2)
    if preempted:
        require(not supplemental, "early FullBoard return contradicts Supplemental selection")
    origins = canonical_origins(rows, primary, pointer, writer)
    return {**origins, "branch": branch, "path": path, "policy_reason": terminal["reason_code"],
            "writer_reason": writer["reason_code"], "writer_kind": kind,
            "writer_ordinal": ordinal, "writer_bpm": number(writer["metrics"]["bpm"]),
            "initial_index": index, "initial_bpm": number(pm["initial_fullboard_bpm"]),
            "fullboard_half_recovery_preempted": preempted,
            "supplemental_selected": len(supplemental)}


def audit(win32, x64, source_sha, campaign="single"):
    require(sha(source_sha, 40), "invalid source SHA")
    require(campaign in CAMPAIGNS, "unknown discovery campaign")
    cases = CAMPAIGNS[campaign]
    def inventory(rows, arch):
        require(len(rows) == len(cases), "incomplete discovery matrix")
        result = {}
        for row in rows:
            case = row["case"]
            require(case in cases and case not in result, "foreign or duplicate discovery case")
            result[case] = (row, admit(row, arch, source_sha))
        for case in cases[::2]:
            matched = case.removesuffix("_unmatched") + "_matched"
            a, b = result[case][0], result[matched][0]
            require(a["wav_sha256"] == b["wav_sha256"] and a["cue_sha256"] != b["cue_sha256"],
                    "matched/unmatched inputs do not share PCM with separate CUEs")
        return result
    left, right = inventory(win32, "Win32"), inventory(x64, "x64")
    paired = []
    for case in cases:
        a, pa = left[case]
        b, pb = right[case]
        require(a["wav_sha256"] == b["wav_sha256"] and a["cue_sha256"] == b["cue_sha256"],
                "cross-architecture fixture identity mismatch")
        require(all(close(pa[k], pb[k]) if k in ("writer_bpm", "initial_bpm")
                    else pa[k] == pb[k] for k in pa),
                "cross-architecture decision/index mismatch: " + case)
        # Preserve actual comparison gains independently per architecture. No
        # projected gain, however positive, can certify the fixed native gate.
        def comparisons(receipt):
            return [{"diagnostic_ordinal": i, "reason": row["reason_code"],
                     "bpm": number(row["metrics"]["bpm"]),
                     "comparison_gain": number(row["metrics"]["comparison_gain"])}
                    for i, row in enumerate(r for r in receipt["lineage"]
                                           if r["stage"] == "supplemental_diagnostic")]
        paired.append({"case": case, **pa, "Win32_comparisons": comparisons(a),
                       "x64_comparisons": comparisons(b)})
    return {"source_sha": source_sha, "campaign": campaign, "paired_cases": paired,
            "phase_b": "NOT_ATTESTED", "fixed_positive_gate": "UNCHANGED_NOT_RUN_IN_DISCOVERY"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--campaign", choices=tuple(CAMPAIGNS), default="single")
    parser.add_argument("--win32", required=True, type=Path)
    parser.add_argument("--x64", required=True, type=Path)
    args = parser.parse_args()
    def read(path):
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    result = audit(read(args.win32), read(args.x64), args.source_sha, args.campaign)
    print("SUPPLEMENTAL_DISCOVERY_PAIRED=" + json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
