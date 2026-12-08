"""Canonical native source ancestry for a paired discovery receipt.

Trace IDs are local. Resolve them through original stage order, not BPM,
including the collapsed source behind FullBoard and diagnostic behind
Supplemental. The complete original trace is audited before projection.
"""
from __future__ import annotations

import math

STAGES = ("candidate_create", "candidate_transform", "policy_eligibility",
          "supplemental_diagnostic", "supplemental_candidate")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def close(a, b):
    return (type(a) in (int, float) and type(b) in (int, float)
            and math.isfinite(a) and math.isfinite(b) and abs(a-b) <= .001)


def canonical_origins(rows, primary, pointer, writer):
    groups = {stage: [r for r in rows if r["stage"] == stage] for stage in STAGES}
    index = {}
    for stage, group in groups.items():
        for ordinal, row in enumerate(group):
            cid = row["candidate_id"]
            require(isinstance(cid, str) and cid not in index, "duplicate or invalid ancestry ID")
            index[cid] = (stage, ordinal, row)

    def get(cid, stage):
        require(cid in index and index[cid][0] == stage, "foreign ancestry source: " + stage)
        return index[cid][1:]

    def parent(row):
        parents = row["parent_candidate_ids"]
        require(len(parents) == 1, "missing or ambiguous ancestry parent")
        return parents[0]

    def cluster(cid):
        ordinal, row = get(cid, "candidate_transform")
        raw = [get(p, "candidate_create")[0] for p in row["parent_candidate_ids"]]
        require(bool(raw) and len(set(raw)) == len(raw), "missing or duplicate raw ancestry")
        return [ordinal, raw]

    def fullboard(cid):
        ordinal, row = get(cid, "policy_eligibility")
        return [ordinal, cluster(parent(row))]

    def supplemental(cid):
        ordinal, row = get(cid, "supplemental_candidate")
        diag_ordinal, diag = get(parent(row), "supplemental_diagnostic")
        require(row["reason_code"] == diag["reason_code"]
                and close(row["metrics"]["bpm"], diag["metrics"]["bpm"]),
                "Supplemental diagnostic object mismatch")
        return [ordinal, diag_ordinal, diag["reason_code"]]

    primary_origin = None
    if primary["parent_candidate_ids"]:
        cid = parent(primary)
        _, row = get(cid, "candidate_transform")
        require(close(row["metrics"]["bpm"], primary["metrics"]["cluster_bpm"]),
                "Primary cluster BPM mismatch")
        primary_origin = cluster(cid)
    else:
        require(primary["metrics"]["bpm"] == 0, "Primary BPM without ancestry")

    initial_index = pointer["metrics"]["initial_fullboard_source_index"]
    initial_origin = None
    if initial_index >= 0:
        require(initial_index == int(initial_index) and initial_index < len(groups["policy_eligibility"]),
                "initial FullBoard ancestry index out of range")
        initial_origin = fullboard(groups["policy_eligibility"][int(initial_index)]["candidate_id"])

    policy_origin = None
    if pointer["parent_candidate_ids"]:
        cid = parent(pointer)
        reason = pointer["reason_code"]
        if reason == "pointer_native_fullboard_consistent":
            policy_origin = [2, fullboard(cid)]
        elif reason == "pointer_native_supplemental_consistent":
            policy_origin = [3, supplemental(cid)]
        else:
            raise ValueError("unindexed Policy pointer has ancestry")

    writer_origin = None
    kind = writer["metrics"]["source_kind"]
    if kind in (1, 2, 3):
        cid = parent(writer)
        stage = STAGES[{1: 1, 2: 2, 3: 4}[kind]]
        _, source = get(cid, stage)
        require(close(source["metrics"]["bpm"], writer["metrics"]["source_bpm"]),
                "writer BPM differs from ancestry source")
        origin = {1: cluster, 2: fullboard, 3: supplemental}[kind](cid)
        writer_origin = [kind, origin]
        require(origin == primary_origin if kind == 1 else writer_origin == policy_origin,
                "writer ancestry contradicts native selection")
    else:
        require(kind == 0 and not writer["parent_candidate_ids"], "invalid writer ancestry")

    return {"primary_origin": primary_origin, "initial_origin": initial_origin,
            "policy_origin": policy_origin, "writer_origin": writer_origin}
