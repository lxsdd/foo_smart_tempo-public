"""Reconcile actual rail membership and observed Supplemental competition.

Same measured BPM is a comparison, never a native object-identity claim.
No alternate selector, counterfactual eligibility or new acceptance gate.
"""
from __future__ import annotations

import math


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(x):
    require(type(x) in (int, float) and math.isfinite(x), "invalid competition metric")
    return x


def close(a, b):
    return abs(number(a) - number(b)) <= .001


def competition(rows):
    def group(stage):
        return [r for r in rows if r["stage"] == stage]

    def one(stage):
        found = group(stage)
        require(len(found) == 1, "missing or duplicate " + stage)
        return found[0]

    clusters = group("candidate_transform")
    rails = group("policy_filter")
    board = group("policy_eligibility")
    ids = [r["candidate_id"] for r in clusters]
    require(len(set(ids)) == len(ids), "duplicate collapsed source")
    require([r["candidate_id"] for r in rails] == ids, "incomplete or reordered rail ledger")
    by_cluster = {}
    for ordinal, row in enumerate(board):
        parents = row["parent_candidate_ids"]
        require(len(parents) == 1 and parents[0] in ids and parents[0] not in by_cluster,
                "invalid FullBoard origin")
        by_cluster[parents[0]] = (ordinal, row)
    for cluster, rail in zip(clusters, rails, strict=True):
        cid = cluster["candidate_id"]
        resolved = number(rail["metrics"]["score"])
        allowed = 40 <= resolved <= 220
        require(close(cluster["metrics"]["bpm"], rail["metrics"]["bpm"])
                and rail["outcome"] == ("included" if allowed else "excluded")
                and rail["reason_code"] == ("policy_rail_allowed" if allowed else "policy_rail_decisive_veto")
                and (cid in by_cluster) == allowed, "rail/FullBoard membership contradiction")
        if allowed:
            require(close(resolved, by_cluster[cid][1]["metrics"]["bpm"]), "rail resolved BPM drift")

    pointer = one("policy_pointer")
    writer = one("writer_resolution")
    initial = number(pointer["metrics"]["initial_fullboard_source_index"])
    require(initial == int(initial) and -1 <= initial < len(board), "invalid initial FullBoard index")
    initial = int(initial)
    selected = None
    if writer["metrics"]["source_kind"] == 2:
        matches = [i for i, row in enumerate(board) if writer["parent_candidate_ids"] == [row["candidate_id"]]]
        require(len(matches) == 1, "missing actual FullBoard writer")
        selected = matches[0]
    result = []
    for ordinal, diagnostic in enumerate(group("supplemental_diagnostic")):
        m = diagnostic["metrics"]
        bpm, score = number(m["bpm"]), number(m["score"])
        require(m["policy_fullboard_source_index"] == initial and close(m["policy_fullboard_bpm"],
                board[initial]["metrics"]["bpm"] if initial >= 0 else 0), "diagnostic reference index drift")
        same = [i for i, row in enumerate(board) if close(row["metrics"]["bpm"], bpm)]
        excluded = [i for i, rail in enumerate(rails) if rail["outcome"] == "excluded" and close(rail["metrics"]["score"], bpm)]
        def delta(i):
            return None if i is None or i < 0 else score - number(board[i]["metrics"]["score"])
        center = number(m["prior_center_bpm"])
        def distance(i):
            return None if center <= 0 or i is None or i < 0 else abs(number(board[i]["metrics"]["bpm"]) - center)
        result.append({"diagnostic_ordinal": ordinal, "reason": diagnostic["reason_code"], "bpm": bpm,
                       "comparison_gain": number(m["comparison_gain"]),
                       "initial_fullboard_gain": delta(initial), "terminal_fullboard_gain": delta(selected),
                       "same_bpm_fullboard_ordinals": same, "same_bpm_rail_excluded_cluster_ordinals": excluded,
                       "terminal_fullboard_same_bpm": selected in same,
                       "diagnostic_center_distance": abs(bpm-center) if center > 0 else None,
                       "terminal_fullboard_center_distance": distance(selected)})
    return result
