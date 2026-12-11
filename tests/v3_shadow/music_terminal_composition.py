"""Label-free composition of already-admitted same-capture research decisions.

Research only. Does not replace original receipt auditors, select a production
BPM, regenerate features, or release a Hold on the authority of pause evidence.
The original P4/P6, guarded grid and B1b receipts remain independently scored.
"""
import math


def _source(board, value):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError("composition source shape")
    key = tuple(value)
    if (any(type(x) is not int for x in key) or not 0 <= key[0] < 8 or
            key[1] != 1 + 8192 * key[0] or key[2] <= 0 or key not in board):
        raise ValueError("composition source not on original board")
    bpm = board[key]
    if type(bpm) not in (int, float) or not math.isfinite(bpm) or not 30 <= bpm <= 360:
        raise ValueError("composition original candidate rate")
    return key


def _preference(board, value):
    if value is None:
        return None
    if not isinstance(value, (tuple, list)) or len(value) != 2:
        raise ValueError("composition preference shape")
    key = _source(board, value[0])
    if type(value[1]) not in (int, float) or value[1] != board[key]:
        raise ValueError("composition preference BPM differs from measured source")
    return key


def _profile(board, profile, anchor, selected):
    if profile is None or _source(board, profile["incumbent"]) != anchor:
        raise ValueError("composition original section anchor")
    keys = set()
    for row in profile["candidates"]:
        k = _source(board, row["source"])
        if k in keys or k[0] != anchor[0] or row["bpm"] != board[k]:
            raise ValueError("composition section source/measurement mismatch")
        keys.add(k)
    if anchor not in keys or selected not in keys:
        raise ValueError("composition selected source missing from section witness")
    return keys


def _decision(board, key, route):
    return {"source": None if key is None else list(key),
            "bpm": None if key is None else board[key], "route": route}


def compose(receipt, profile, actual, transition_witness, observed, grid,
            *, pause=None, active=None):
    """Consume only output of the original label-free admission functions.

    receipt/profile/actual/transition_witness/observed come from
    admit_grid_research; grid comes from admit_terminal_grid; pause/active
    from the existing PCM-bound B1b auditors. No family, labels or score enter.
    The third arm permits a pause correction only on an incumbent P4/P6
    scalar. Explicit holds, transition vetoes and separate grid decisions
    cannot be promoted or overridden by pause evidence.
    """
    original, strict = receipt
    if len(original) != 5 or len(strict) != 5 or original[:2] != strict[:2]:
        raise ValueError("composition original/strict receipt mismatch")
    base, metric_raw, pulse_raw, layers, unresolved = strict
    base_bpm, reason, board = base
    metric = _preference(board, metric_raw)
    pulse = _preference(board, pulse_raw)
    section = _preference(board, actual)
    if pulse is not None and pulse[0] != 4 or metric is not None and metric[0] != 4:
        raise ValueError("composition non-raw research source")
    if metric is not None and pulse is not None:
        raise ValueError("composition multiple prior scalar proposals")
    if layers is not None:
        if len(layers) != 2 or not unresolved:
            raise ValueError("composition pair witness shape")
        a, b = (_preference(board, row) for row in layers)
        if a is None or b is None or a == b or a[0] != 4 or b[0] != 4:
            raise ValueError("composition pair witness source")
    if (layers is not None or unresolved) and (metric is not None or pulse is not None or base_bpm is not None):
        raise ValueError("composition simultaneous layer and scalar evidence")
    if base_bpm is not None:
        if profile is None or metric is not None or pulse is not None:
            raise ValueError("composition incumbent profile missing or unrelated preference")
        base_source = _source(board, profile["incumbent"])
        if board[base_source] != base_bpm:
            raise ValueError("composition exact original terminal source")
        key = section if section is not None else base_source
        _profile(board, profile, base_source, key)
        if transition_witness != profile:
            raise ValueError("composition original transition profile mismatch")
        route = "section" if section is not None else "base"
    else:
        if profile is not None or section is not None:
            raise ValueError("composition section replacement of held terminal")
        base_source = None
        key = pulse if pulse is not None else metric
        route = "strict_pulse" if pulse is not None else "metric_phase" if metric is not None else "base"
    baseline = _decision(board, base_source, "base")
    if key is None:
        if transition_witness is not None or observed is not None:
            raise ValueError("composition transition without incumbent")
    else:
        anchor = base_source if base_source is not None else key
        members = _profile(board, transition_witness, anchor, key)
        if observed is not None:
            if not isinstance(observed, (tuple, list)) or len(observed) != 3:
                raise ValueError("composition transition witness shape")
            a, b = (_source(board, observed[i]) for i in (0, 1))
            if a == b or a not in members or b not in members or key not in (a, b):
                raise ValueError("composition transition witness source")
            if type(observed[2]) is not int or observed[2] <= 0:
                raise ValueError("composition transition boundary")
            key, route = None, "transition_veto"
    p4p6 = _decision(board, key, route)
    if set(grid) != {"source", "bpm", "route"}:
        raise ValueError("composition terminal grid shape")
    groute = grid["route"]
    if groute == "base":
        if grid["source"] is not None or grid["bpm"] != base_bpm:
            raise ValueError("composition terminal grid altered original baseline")
        with_grid = dict(p4p6)
    elif groute in ("promote", "veto"):
        gkey = _source(board, grid["source"])
        if (gkey[0] != 4 or base_bpm is not None or key is not None or
                route != "base" or layers is not None or reason not in ("base_unchanged", "recovery_conflict") or
                grid["bpm"] != (board[gkey] if groute == "promote" else None)):
            raise ValueError("composition unrelated or conflicting grid proposal")
        with_grid = _decision(board, gkey if groute == "promote" else None,
                              "grid_promote" if groute == "promote" else "grid_veto")
    else:
        raise ValueError("composition terminal grid route")
    result = {"baseline": baseline, "p4p6": p4p6, "p4p6_grid": with_grid,
              "pause_correction": None, "pause_gate": "not_captured"}
    if (pause is None) != (active is None):
        raise ValueError("composition incomplete pause evidence")
    if pause is None:
        return result
    result["pause_correction"] = dict(with_grid)
    if pause["source"] is None:
        if pause["reason"] == "unique_role":
            raise ValueError("composition pause missing selected source")
        result["pause_gate"] = "no_selected_pause_role"
        return result
    q = _source(board, pause["source"])
    if (q[0] != 4 or pause["reason"] != "unique_role" or
            _source(board, pause["proposed"]) != q or not pause["gaps"]):
        raise ValueError("composition pause original proposal/selection")
    roles = [r for r in pause["roles"] if tuple(r["source"]) == q]
    if len(roles) != 1 or roles[0]["bpm"] != board[q] or roles[0]["gate"] != "eligible" or roles[0]["local"] is not True:
        raise ValueError("composition pause missing original local role")
    if (type(active["active_regions"]) is not int or active["active_regions"] < 2 or
            active["pcm_flux_replay"] != "PASS_RELATIVE_TO_EMITTED_RAW_EVENTS" or
            type(active["pcm_flux_events"]) is not int or active["pcm_flux_events"] <= 0 or
            any(active[f] for f in ("strict", "pulse", "fusion", "uncovered"))):
        raise ValueError("composition pause PCM or structural conflict")
    # No release from Hold: the unrestricted B1b arm has seven newly unsafe
    # scalar outcomes in existing compound controls. Retain the old arm and
    # its actual receipts; this arm only corrects an existing admitted scalar.
    if p4p6["source"] is None:
        result["pause_gate"] = "hold_preserved"
        return result
    if with_grid != p4p6:
        raise ValueError("composition pause cannot override a grid decision")
    if list(q) == p4p6["source"]:
        result["pause_gate"] = "same_source"
        return result
    result["pause_correction"] = _decision(board, q, "pause_correction")
    result["pause_gate"] = "correct_existing_scalar"
    return result


def summarize(arm, corpus, rows):
    """Score only after independent admission; never use labels in compose()."""
    from collections import Counter, defaultdict
    import hashlib
    import json
    expected = {"original": 1000, "prospective": 300}
    if corpus not in expected or len(rows) != expected[corpus] or arm not in ("A0", "R01"):
        raise ValueError("composition exact cohort scope")
    ids, pcms, decisions = set(), set(), []
    counts = defaultdict(Counter)
    for row in rows:
        cid, pcm = row["case_id"], row["pcm_sha256"]
        if cid in ids or pcm in pcms or len(pcm) != 64:
            raise ValueError("composition duplicate case or PCM")
        ids.add(cid); pcms.add(pcm)
        d = row["terminal_composition"]
        pair = row.get("terminal_pair_reference", row["pair_reference"])
        names = ("baseline", "p4p6", "p4p6_grid", "pause_correction")
        if (d["pause_correction"] is None) != (arm == "A0"):
            raise ValueError("composition pause arm coverage")
        if d["baseline"]["outcome"] != row["terminal_grid"]["before"] or d["p4p6"]["outcome"] != row["before"]:
            raise ValueError("composition original outcome ledger disagreement")
        def category(x):
            if pair:
                return "pair_hold" if x["bpm"] is None else "pair_scalar_release"
            outcome = x["outcome"]
            return "held" if outcome.startswith("held_") else "wrong" if outcome.startswith("wrong_") else outcome
        for k in ("all", row["family"]):
            c = counts[k]; c["cases"] += 1
            for name in names:
                x = d[name]
                if x is not None:
                    c[name + "_" + category(x)] += 1
                    c[name + "_route_" + x["route"]] += 1
            c["pause_gate_" + d["pause_gate"]] += 1
            if d["pause_correction"] is not None:
                a,b=d["p4p6_grid"],d["pause_correction"]
                if a["bpm"] is None and b["bpm"] is not None:
                    raise ValueError("composition forbidden pause scalar release")
                c["pause_wrong_to_correct"] += int(category(a)=="wrong" and category(b)=="correct")
                c["pause_correct_to_wrong"] += int(category(a)=="correct" and category(b)=="wrong")
        decisions.append({"case_id":cid,"pcm_sha256":pcm,**d})
    report={"schema":"v3_terminal_composition_v1","arm":arm,"corpus":corpus,
            "cases":len(rows),"by_family":{k:dict(v) for k,v in counts.items()},
            "decision_sha256":hashlib.sha256(json.dumps(decisions,sort_keys=True,allow_nan=False).encode("ascii")).hexdigest(),
            "scope":"PORTABLE_COUNTERFACTUAL_TERMINAL","product_change":"NONE","native":"NOT_RUN"}
    print(json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    return report
