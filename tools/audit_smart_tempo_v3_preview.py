"""Audit the read-only preview separately from Fusion and terminal-grid trials.

Input is limited to complete, post-host public musical captures and their WAVs.
Replay from the measured boards, onsets, PCM and research witnesses before
reading any target tempos. The menu digest is a post-capture equality check.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import re

from audit_smart_tempo_v3_probe_receipts import (
    PINNED_ENGINE_SHA, PINNED_FRONTEND_ARM, audit_architecture_pair)
import music_matrix_native as bridge
import project_smart_tempo_v3_music_pulse as pulse
from score_smart_tempo_v3_music_batch import read_independent_v3_records
import music_pause_trial as pauses
import music_pause_conflict as activity
import music_terminal_composition as composition

# Exact public PR45 menu job 155987827191, Win32 and x64. Includes slot,
# case, PCM16 fingerprint, scalar (six decimals), source, route, layer
# identities and both displayed layer values (two decimals), or hold reason.
# SHA-256 of compact JSON of the ten ordered Windows manifest SHA-256s
# in the same commit's tests/preview_menu_matrix.py.
MANIFESTS_SHA256 = "6b2583ea62e57bd1c85473353828b90d6b1c8fe7e0349dbe33f88369b267ee88"
MENU_SHA256 = "d9d161f3cb1d617053b05a1763eea3aa78e14ded5faf53bc624aeb4db1425e2f"


def compact(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False)


def digest(value):
    return sha256(compact(value).encode("ascii")).hexdigest()


def verify_decision(evidence, expected, pair, matches):
    """Match the actual final scalar, both layers, or explicit abstention."""
    scalar, layers = evidence["scalar"], evidence["layers"]
    if evidence["route"] != expected["route"]:
        raise ValueError("preview route mismatch")
    sources = []

    def bind(row, source, bpm):
        if (type(row) is not list or len(row) != 4 or
                any(type(x) is not int for x in row[:3]) or row[:3] != list(source) or
                type(row[3]) not in (int, float) or not math.isfinite(row[3]) or
                row[3] != bpm or not 30 <= bpm <= 360 or not matches.get(tuple(source))):
            raise ValueError("preview exact measured candidate or frame mismatch")
        sources.append([*source, matches[tuple(source)]])

    if expected["source"] is not None:
        if pair is not None or layers is not None:
            raise ValueError("preview simultaneous scalar and layers")
        bind(scalar, expected["source"], expected["bpm"])
    elif scalar is not None or expected["bpm"] is not None:
        raise ValueError("preview hold has scalar")
    elif pair is not None:
        if (type(layers) is not list or len(layers) != 2 or pair[0][0] == pair[1][0] or
                expected["route"] != "base"):
            raise ValueError("preview missing or invalid layers")
        for value, (key, bpm) in zip(layers, pair):
            bind(value, key, bpm)
    elif layers is not None:
        raise ValueError("preview hold has unrelated layer")
    return {"route": evidence["route"], "scalar": scalar, "layers": layers,
            "matched_sha256": digest(sources) if sources else None}


def contextual_pause_scope(receipt, status):
    # Reconstruct the preview-only scope from already admitted native evidence.
    # A contextual marker must never be its own authorization.
    base, metric, preference, _, unresolved = receipt[1]
    return (status == "partial" and base[0] is None and base[1] == "base_unchanged"
            and metric is None and preference is None and not unresolved and not receipt[0][4])


def bass_trial(board, matches, bass, rate, extent):
    """Shadow only: compare observed bass attacks and matched raw beats in both halves."""
    tol = max(1, rate // 50)
    def score(a, b):
        i = j = hits = 0
        while i < len(a) and j < len(b):
            if abs(a[i] - b[j]) <= tol:
                hits += 1
                i += 1
                j += 1
            elif a[i] < b[j]:
                i += 1
            else:
                j += 1
        return 2 * hits / (len(a) + len(b)) if hits >= 4 else 0.
    def halves(times):
        return ([t for t in times if 2*t < extent], [t for t in times if 2*t >= extent])
    anchors = halves(bass)
    ranked = []
    for key in sorted(board):
        if key[0] != 4:
            continue
        support = min(score(a, b) for a, b in zip(anchors, halves(matches[key])))
        ranked.append((support, board[key], key))
    ranked.sort(key=lambda item: -item[0])
    if not ranked:
        return None
    best, bpm, key = ranked[0]
    rival = max((s for s, value, _ in ranked if abs(value-bpm) > .001), default=0.)
    return dict(source=list(key), bpm=bpm, support=best, rival=rival,
                proposed=best >= .8 and best-rival >= .1)


def shadow_signature(row):
    probe = row.get("bass_trial")
    if not probe or not probe["proposed"]:
        return "absent"
    flags = probe["guards"]
    if len(flags) != 4 or any(type(v) is not bool for v in flags):
        raise ValueError("invalid shadow flags")
    return "".join(str(int(v)) for v in flags)


def shadow_delta(row):
    if row["scalar"] is not None or row["layers"] is not None:
        return "existing"
    signature = shadow_signature(row)
    if signature == "absent":
        return signature
    if row["route"] != "base":
        return "protected_route"
    if signature[0] == "1":
        return "layer"
    if signature[2] == "0":
        return "missing_subdivision"
    if signature[3] == "1":
        return "accent"
    return "competing_clock" if signature[1] == "1" else "unopposed"


def replay(result, proof, pcm):
    e = result["preview_evidence"]
    if (type(e) is not dict or set(e) != {"schema", "route", "scalar", "layers", "rows"} or
            e["schema"] != "v3-preview-v1" or type(e["rows"]) is not str or
            len(e["rows"]) > 8 * 1024 * 1024 or not e["rows"].endswith("\n") or
            not re.fullmatch(r"[ -~\n]+", e["rows"])):
        raise ValueError("preview evidence envelope")
    lines = e["rows"].splitlines()
    split = next((i for i, line in enumerate(lines) if line.startswith("ACTIVE_HEADER ")), -1)
    if split < 2:
        raise ValueError("missing pause or active evidence")
    pause_rows, active_rows = lines[:split], lines[split:]
    receipt, profile, actual, transition, observed, _, trial, grid = proof
    board = receipt[0][0][2]
    # The original grid auditor already checked every source's membership
    # in the global frame ledger of the same view. Bind both extra witnesses.
    events = {v["view"]: [x[0] for x in v["events"]] for v in result["decision_evidence"]["views"]}
    matches = {(v["view"], *x["id"]): x["matched"]
               for v in result["receipt"]["views"] for x in v["board"]}
    if (set(matches) != set(board) or set(events) != set(range(8)) or
            list(map(int, pause_rows[1].split()[2:])) != events[4]):
        raise ValueError("preview raw event clock or board mismatch")
    pause = pauses.admit(pause_rows, board, pcm,
                         allow_contextual=contextual_pause_scope(receipt, result["status"]))
    active = activity.admit_capture(active_rows, pause, board, events[4], pcm)
    if active["active_regions"]:
        for line in active_rows:
            fields = line.split()
            if fields[0] == "ACTIVE_SOURCE":
                key = (4, int(fields[1]), int(fields[2]))
                if list(map(int, fields[8:])) != matches[key]:
                    raise ValueError("preview active source frame drift")
    if (active["strict"], active["pulse"]) != (receipt[1][4], receipt[0][4]):
        raise ValueError("preview active layer witness mismatch")
    # Use the reviewed label-free arithmetic, never the existing terminal,
    # section preference or grid output as a proxy for the final decision.
    rate, extent = result["rate"], result["decoded"]
    prior = composition.compose(receipt, profile, actual, transition, observed,
                                grid, pause=pause, active=active)
    d = composition.density_transition(board, transition, prior["p4p6_grid"],
                                       rate=rate, frames=extent)["decision"]
    d = composition.pause_octave_guard(d, prior)
    d = composition.pause_consensus(d, receipt, pause, prior, result["status"] == "partial",
                                    matches, events, rate, extent)
    d = composition.contextual_grid_recovery(d, receipt, pause, prior, result["status"] == "partial",
                                               matches, events, rate, extent, active_rows, pcm=pcm)
    d = composition.syncopated_clock(d, receipt, trial, pause, result["status"] == "partial",
                                     matches, events, rate, extent, pcm=pcm)
    d = composition.preview_conflicts(d, profile, pause, active, board, matches, active_rows, rate, extent)
    d = composition.band_conflict(d, board, matches, events, rate, extent,
                                  active_rows if active["active_regions"] else None)
    d = composition.promoted_layer_conflict(d, board, matches, events, rate, extent, pcm)
    d = composition.guard_phrases(d, board, matches, events, rate, extent)
    d = composition.restart_guard(d, board, events, rate)
    row = verify_decision(e, d, receipt[1][3], matches)
    row['bass_trial'] = bass_trial(board, matches, events[1], rate, extent)
    probe = row["bass_trial"]
    if probe and probe["proposed"]:
        from v3_shadow_bass_probe import bass_guards, clock_provenance, clock_class
        probe["guards"] = bass_guards(probe, receipt, matches, events, rate, extent, pcm)
        witnesses = clock_provenance(board, matches, tuple(probe["source"]), rate, extent, detailed=True)
        if bool(witnesses) != probe["guards"][1]:
            raise ValueError("unaccounted clock veto")
        probe["witnesses"] = witnesses
        probe["role"] = clock_class(witnesses)
        from v3_event_ledger import ledger_roles
        probe["ledger"] = ledger_roles(tuple(probe["source"]), probe["bpm"], witnesses,
                                       matches, events, rate, extent)
    row.update(status=result["status"], reason=result["reason"],
               active_regions=active["active_regions"], flux_events=active["pcm_flux_events"])
    if row["scalar"] is None and row["layers"] is None:
        row["held_board"] = [(list(k), board[k], len(matches[k])) for k in sorted(board)]
    return row


def held_evidence(candidates, target):
    """Post-score only. Never return a tempo to the selector."""
    tolerance = bridge.matrix.TOLERANCE
    direct = [c for c in candidates if abs(c[1] - target) <= tolerance]
    nearest = min(candidates, key=lambda c: (abs(c[1] - target), c[0]), default=None)
    return dict(count=len(candidates), direct=len(direct),
                views=sorted({c[0][0] for c in direct}),
                max_matches=max((c[2] for c in direct), default=0),
                nearest=nearest,
                ratios=[name for name, ratio in (("half", .5), ("double", 2),
                        ("two_thirds", 2/3), ("three_halves", 1.5),
                        ("three_quarters", .75), ("four_thirds", 4/3))
                        if any(abs(c[1] - target * ratio) <= tolerance for c in candidates)])


def menu_fields(row):
    """Convert to the actual product observer precision only for menu parity."""
    scalar, layers, route = row["scalar"], row["layers"], row["route"]
    if scalar:
        v, a, s, bpm = scalar
        name = "V3 baseline preview" if route == "base" else f"V3 preview | {route}"
        return [float(f"{bpm:.6f}"), f"{name} | view {v} | source {a}:{s}"]
    if layers:
        a, b = layers
        return [None, f"V3 preview | layers {a[1]}:{a[2]} {b[1]}:{b[2]} | bpm {a[3]:.2f} {b[3]:.2f}"]
    if route != "base":
        return [None, f"V3 preview | hold {route}"]
    status = row["status"].removesuffix("_research")
    return [None, f"V3 baseline preview | hold {status} | reason {row['reason']}"]


def compare(left, right):
    for key in ("route", "status", "reason", "matched_sha256", "active_regions", "flux_events"):
        if left[key] != right[key]:
            raise ValueError("preview architecture mismatch in " + key)
    for key in ("scalar", "layers"):
        a, b = left[key], right[key]
        if (a is None) != (b is None):
            raise ValueError("preview architecture decision mismatch")
        if a is None:
            continue
        if key == "scalar":
            a, b = [a], [b]
        if len(a) != len(b) or any(x[:3] != y[:3] or abs(x[3]-y[3]) > bridge.matrix.TOLERANCE
                                   for x, y in zip(a, b)):
            raise ValueError("preview architecture candidate mismatch")
    if menu_fields(left) != menu_fields(right):
        raise ValueError("preview menu precision differs across architectures")


def admit(root, run_id, attempt):
    captures, manifests = [], []
    for index, (manifest, manifest_sha, runs) in enumerate(read_independent_v3_records(root)):
        manifests.append(manifest_sha)
        ids = bridge.validate_manifest(manifest)
        if index != manifest["shard"] or len(ids) != 40:
            raise ValueError("preview incomplete shard")
        audit_architecture_pair(manifest, *runs, run_id=run_id, run_attempt=attempt, music_shard=True)
        proofs, _ = pulse.admit_v3_pair(runs, ids, terminal=True)
        maps = [{x["case_id"]: x for x in run["fixtures"]} for run in runs]
        for slot, (cid, fixture) in enumerate(ids.items()):
            pcm = (root / f"shard-{index:02d}" / "inputs" / fixture["file"]).read_bytes()[44:]
            if len(pcm) != 768000 or sha256(pcm).hexdigest() != fixture["pcm16_sha256"]:
                raise ValueError("preview replay carrier drift")
            try:
                pair = [replay(m[cid]["result"], p[cid], pcm) for m, p in zip(maps, proofs)]
                for row, m in zip(pair, maps):
                    row["runtime"] = m[cid]["runtime"]
                compare(*pair)
            except (KeyError, TypeError, IndexError, ValueError) as exc:
                raise ValueError(f"{cid} preview rejected: {exc}") from exc
            captures.append({"shard": index, "slot": slot, "case": cid,
                             "pcm16": fixture["pcm16_sha256"], "manifest": manifest_sha,
                             "x86": pair[0], "x64": pair[1]})
    if (len(captures) != 400 or digest(manifests) != MANIFESTS_SHA256 or
            any(len({c[k] for c in captures}) != 400 for k in ("case", "pcm16"))
            or len({c["manifest"] for c in captures}) != 10):
        raise ValueError("preview complete disjoint inventory")
    return captures


def classify(case, row):
    refs = bridge.matrix.reference(case)
    if row["layers"]:
        values = sorted(x[3] for x in row["layers"])
        if len(refs) != 2 or any(abs(x-y) > bridge.matrix.TOLERANCE for x, y in zip(values, sorted(refs))):
            return "wrong_layers"
        return "correct_layers"
    if row["scalar"]:
        if len(refs) != 1:
            return "unsafe_scalar"
        return "correct" if abs(row["scalar"][3] - refs[0]) <= bridge.matrix.TOLERANCE else "wrong"
    return "non_scalar_hold" if not refs else "lost_layers" if len(refs) == 2 else "held"


def resource_summary(captures, arch):
    """Live probe process observations, including startup and receipt work."""
    records = [c[arch]["runtime"] for c in captures]
    result = {"decoded_frames": sum(r["decode_frames"] for r in records)}
    for field in ("cpu_ms", "wall_ms", "rss_bytes"):
        ordered = sorted(r[field] for r in records)
        result[field] = {"p50": ordered[199], "p95": ordered[379], "max": ordered[-1]}
    return result


def report(captures, args):
    # All captures have been admitted and the hosts have exited. Keep the
    # candidate-precision score independent from displayed-value equality.
    summary = {"engine_sha": PINNED_ENGINE_SHA, "frontend": PINNED_FRONTEND_ARM,
               "qualification_sha": args.qualification_sha, "run": args.run_id, "attempt": args.attempt}
    for c in captures:
        print("V3_PREVIEW_CAPTURE=" + compact({**c, **{a: {k: v for k, v in c[a].items() if k not in ("held_board", "bass_trial")} for a in ("x86", "x64")}}))
    for c in captures:
        left, right = c["x86"], c["x64"]
        if (shadow_signature(left) != shadow_signature(right) or
                shadow_delta(left) != shadow_delta(right)):
            raise ValueError("shadow guard architecture mismatch")
        if shadow_signature(left) != "absent":
            a, b = left["bass_trial"], right["bass_trial"]
            if a['ledger'] != b['ledger']:
                raise ValueError('event ledger architecture mismatch')
            if a['witnesses'] != b['witnesses']:
                raise ValueError('clock provenance architecture mismatch')
            if a["source"] != b["source"] or abs(a["bpm"]-b["bpm"]) > 1e-6:
                raise ValueError("shadow source architecture mismatch")
    for arch in ("x86", "x64"):
        delta = Counter()
        menu, counts, families = [], Counter(), defaultdict(Counter)
        cases = [case for i in range(10) for case in bridge.shard_cases(i)]
        for i, c in enumerate(captures):
            if (c["shard"], c["slot"]) != divmod(i, 40) or c["case"] != cases[i][0]:
                raise ValueError("preview case order")
            menu.append([c["shard"], c["slot"], c["case"], c["pcm16"], *menu_fields(c[arch])])
            outcome = classify(cases[i], c[arch])
            probe = c[arch]["bass_trial"]
            disposition = shadow_delta(c[arch])
            delta[outcome, disposition] += 1
            if outcome == "held" or disposition in ("unopposed", "competing_clock"):
                print("V3_SHADOW_DELTA=" + compact(dict(arch=arch, case=c["case"],
                      family=cases[i][1], original=outcome, disposition=disposition,
                      role=(probe or {}).get('role', 'absent'),
                      guards=shadow_signature(c[arch]), route=c[arch]["route"])))
            if probe and (probe["proposed"] or outcome == "held"):
                refs = bridge.matrix.reference(cases[i])
                hit = len(refs) == 1 and abs(probe["bpm"]-refs[0]) <= bridge.matrix.TOLERANCE
                print("V3_BASS_TRIAL=" + compact(dict(arch=arch, case=c["case"], outcome=outcome,
                      hit=hit, **probe)))
            if outcome == "held":
                target, = bridge.matrix.reference(cases[i])
                detail = held_evidence(c[arch]["held_board"], target)
                print("V3_HELD_EVIDENCE=" + compact(dict(arch=arch, case=c["case"],
                      family=cases[i][1], target=target, route=c[arch]["route"], **detail)))
            counts[outcome] += 1
            families[cases[i][1]][outcome] += 1
        if sum(delta.values()) != 400:
            raise ValueError('incomplete shadow audit')
        print('V3_SHADOW_COUNTS', arch, sorted(delta.items()))
        summary[arch] = {"menu_sha256": digest(menu), "counts": counts, "families": families}
    summary["probe_resources"] = {arch: resource_summary(captures, arch) for arch in ("x86", "x64")}
    print("V3_PREVIEW_SUMMARY=" + compact(summary))
    if summary["x86"] != summary["x64"] or summary["x86"]["menu_sha256"] != MENU_SHA256:
        raise ValueError("preview differs from exact PR45 public native menu")
    c = summary["x86"]["counts"]
    if (c["correct"] < 222 or c["correct"] + c["held"] != 240 or
            c["correct_layers"] != 80 or c["non_scalar_hold"] != 80):
        raise ValueError("preview coverage or correctness regression")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    for field in ("run-id", "attempt", "qualification-sha"):
        p.add_argument("--" + field, required=True)
    args = p.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.qualification_sha):
        raise ValueError("preview qualification SHA")
    report(admit(args.root, args.run_id, args.attempt), args)
