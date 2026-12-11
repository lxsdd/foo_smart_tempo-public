#!/usr/bin/env python3
"""Independent post-host scorecard. Never imported or called by the engine."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from statistics import median

METRICS_VERSION = "smart_tempo_v3_frozen_metrics_2026_12_05_v1"
PINNED_ENGINE_SHA = "28c9561683f74f6dfeae3a687db984c9f919477e"
FROZEN_LEGACY_SHA = "6b7c5445225707848b1fb42bd0bcb89bc04f4e33"
EXACT_BPM_TOLERANCE = 0.20
BEAT_TOLERANCE_SECONDS = 0.070
SEGMENT_BOUNDARY_TOLERANCE_SECONDS = 0.250
ARCHITECTURES = ("x86", "x64")
VARIANTS = ("legacy", "v3")


class ScorecardError(ValueError):
    pass


def _finite(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ScorecardError(f"{label}: expected finite number")
    return float(value)


def _source(value, label):
    if not isinstance(value, dict) or set(value) != {"source_id", "index"}:
        raise ScorecardError(f"{label}: source ID/index required")
    sid, ix = value["source_id"], value["index"]
    if not isinstance(sid, str) or not sid or len(sid) > 96:
        raise ScorecardError(f"{label}: invalid source ID")
    if isinstance(ix, bool) or not isinstance(ix, int) or ix < 0:
        raise ScorecardError(f"{label}: invalid source index")
    return sid, ix


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ScorecardError(f"cannot read JSON: {Path(path).name}") from exc


def validate_inputs(inputs):
    if inputs.get("schema") != "smart_tempo_v3_native_inputs_v1":
        raise ScorecardError("unexpected input manifest schema")
    expected_top = {"schema", "seed", "sample_rate", "channels", "bits_per_sample",
                    "frames", "fixture_count", "fixtures"}
    if set(inputs) != expected_top:
        raise ScorecardError("input manifest contains non-input/oracle fields")
    if (inputs["sample_rate"], inputs["channels"], inputs["bits_per_sample"], inputs["frames"]) != (16000, 1, 16, 384000):
        raise ScorecardError("corpus PCM format/extent differs from frozen protocol")
    rows = inputs.get("fixtures")
    if (not isinstance(rows, list) or len(rows) != 12 or
            inputs.get("fixture_count") != 12 or len(rows) != inputs.get("fixture_count")):
        raise ScorecardError("fixture inventory incomplete")
    by_id, by_sha = {}, {}
    files = set()
    for expected_index, row in enumerate(rows):
        if set(row) != {"index", "case_id", "cohort", "file", "wav_sha256", "pcm_sha256"}:
            raise ScorecardError("fixture entry contains non-input/oracle fields")
        cid = row.get("case_id")
        sha = row.get("pcm_sha256")
        wav_sha = row.get("wav_sha256")
        if (row.get("index") != expected_index or isinstance(row.get("index"), bool) or
                not isinstance(cid, str) or not isinstance(sha, str) or
                not isinstance(wav_sha, str) or
                any(len(value) != 64 or value != value.lower() or
                    any(c not in "0123456789abcdef" for c in value)
                    for value in (sha, wav_sha))):
            raise ScorecardError("invalid fixture identity/hash")
        filename = row.get("file")
        if (not isinstance(filename, str) or not filename or
                filename in (".", "..") or Path(filename).name != filename or
                "/" in filename or "\\" in filename):
            raise ScorecardError("fixture file must be a basename")
        if cid in by_id or sha in by_sha or filename in files:
            raise ScorecardError("duplicate fixture identity or PCM hash")
        expected_cohort = "development" if expected_index < 6 else "prospective"
        if row.get("cohort") != expected_cohort:
            raise ScorecardError("invalid cohort")
        by_id[cid] = row
        by_sha[sha] = row
        files.add(filename)
    return by_id


def validate_references(refs, input_ids):
    if (not isinstance(refs, dict) or set(refs) != {"schema", "seed", "cases"} or
            refs.get("schema") != "smart_tempo_v3_post_run_references_v1" or
            type(refs.get("seed")) is not int):
        raise ScorecardError("unexpected reference schema or seed")
    rows = refs.get("cases")
    if (not isinstance(rows, list) or len(rows) != len(input_ids) or
            any(not isinstance(r, dict) or not isinstance(r.get("case_id"), str) for r in rows) or
            {r["case_id"] for r in rows} != set(input_ids)):
        raise ScorecardError("reference/input case mismatch")
    by_id = {r["case_id"]: r for r in rows}
    class_fields = {
        "fixed": {"bpm"},
        "fixed_meter_5": {"bpm", "beats_per_bar"},
        "polyrhythm_3_2": {"bpm", "secondary_bpm"},
        "structural": {"bpm", "change_seconds"},
        "piecewise": {"segments"},
        "ambiguous_octave": {"acceptable_bpm"},
        "no_tempo": set(),
    }

    def tempo(value, label):
        value = _finite(value, label)
        if not 20.0 <= value <= 300.0:
            raise ScorecardError(f"{label}: reference out of range")
        return value

    for cid, row in by_id.items():
        kind = row.get("class")
        if not isinstance(kind, str) or kind not in class_fields:
            raise ScorecardError(f"{cid}: unknown reference class")
        expected = {"case_id", "class"} | class_fields[kind]
        if kind != "no_tempo":
            expected.add("beat_grids")
        if set(row) != expected:
            raise ScorecardError(f"{cid}: reference class fields mismatch")
        if "bpm" in row:
            bpm = tempo(row["bpm"], f"{cid}.bpm")
        if kind == "fixed_meter_5":
            if type(row["beats_per_bar"]) is not int or row["beats_per_bar"] != 5:
                raise ScorecardError(f"{cid}: invalid five-beat reference meter")
        elif kind == "polyrhythm_3_2":
            secondary = tempo(row["secondary_bpm"], f"{cid}.secondary_bpm")
            if secondary == bpm:
                raise ScorecardError(f"{cid}: duplicate polyrhythm reference tempo")
        elif kind == "structural":
            if not 0 < _finite(row["change_seconds"], f"{cid}.change_seconds") < 24:
                raise ScorecardError(f"{cid}: invalid structural reference boundary")
        elif kind == "piecewise":
            segments = row["segments"]
            if not isinstance(segments, list) or len(segments) < 2:
                raise ScorecardError(f"{cid}: piecewise reference missing segments")
            previous_end = 0.0
            for seg in segments:
                if not isinstance(seg, list) or len(seg) != 3:
                    raise ScorecardError(f"{cid}: invalid reference segment")
                a = _finite(seg[0], f"{cid}.segment start")
                b = _finite(seg[1], f"{cid}.segment end")
                tempo(seg[2], f"{cid}.segment bpm")
                if a != previous_end or b <= a or b > 24:
                    raise ScorecardError(f"{cid}: invalid reference segment coverage")
                previous_end = b
            if previous_end != 24:
                raise ScorecardError(f"{cid}: incomplete reference segment coverage")
        elif kind == "ambiguous_octave":
            acceptable = row["acceptable_bpm"]
            if not isinstance(acceptable, list) or len(acceptable) < 2:
                raise ScorecardError(f"{cid}: ambiguity set required")
            values = [tempo(value, f"{cid}.acceptable_bpm") for value in acceptable]
            if len(set(values)) != len(values):
                raise ScorecardError(f"{cid}: duplicate ambiguity reference tempo")
        grids = row.get("beat_grids", [])
        expected_count = (0 if kind == "no_tempo" else
                          2 if kind in ("polyrhythm_3_2", "ambiguous_octave") else 1)
        if not isinstance(grids, list) or len(grids) != expected_count:
            raise ScorecardError(f"{cid}: invalid reference beat grid count")
        for grid in grids:
            if not isinstance(grid, list) or not grid:
                raise ScorecardError(f"{cid}: invalid beat grid")
            values = [_finite(t, f"{cid}.beat") for t in grid]
            if (any(t < 0 or t > 24 for t in values) or
                    values != sorted(set(values))):
                raise ScorecardError(f"{cid}: invalid beat grid")
        if len({tuple(grid) for grid in grids}) != len(grids):
            raise ScorecardError(f"{cid}: duplicate reference beat grids")
    return by_id


def _beat_f1(predicted, grids):
    if not grids:
        return None
    best = None
    for expected in grids:
        # Both inputs are ordered. Pair the earliest compatible beat so a
        # locally-nearest choice cannot consume a target needed by a later
        # prediction and undercount a valid one-to-one alignment.
        pred_ix = 0
        expected_ix = 0
        tp = 0
        while pred_ix < len(predicted) and expected_ix < len(expected):
            p = _finite(predicted[pred_ix], "predicted beat")
            if p < 0 or p > 24.0:
                raise ScorecardError("predicted beat outside fixture duration")
            target = expected[expected_ix]
            if p < target - BEAT_TOLERANCE_SECONDS:
                pred_ix += 1
            elif target < p - BEAT_TOLERANCE_SECONDS:
                expected_ix += 1
            else:
                tp += 1
                pred_ix += 1
                expected_ix += 1
        for p in predicted[pred_ix:]:
            p = _finite(p, "predicted beat")
            if p < 0 or p > 24.0:
                raise ScorecardError("predicted beat outside fixture duration")
        fp = len(predicted) - tp
        fn = len(expected) - tp
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        best = f1 if best is None else max(best, f1)
    return best


def _validate_receipt_case(row, cid, input_row, *, expected_decode_frames=384000):
    if row.get("case_id") != cid or row.get("input_pcm_sha256") != input_row["pcm_sha256"]:
        raise ScorecardError(f"{cid}: receipt does not match exact input PCM")
    bpm = row.get("bpm")
    held = row.get("held")
    if not isinstance(held, bool):
        raise ScorecardError(f"{cid}: held must be boolean")
    # A true Hold has no terminal source; do not force a fabricated witness.
    # Retain compatibility with a genuine decoded candidate on a held row.
    if held and "decoded_source" in row and row["decoded_source"] is None:
        decoded = None
    else:
        decoded = _source(row.get("decoded_source"), f"{cid}.decoded_source")
    if held:
        if bpm is not None or row.get("selected_source") is not None:
            raise ScorecardError(f"{cid}: held result contains a selected source/BPM")
    else:
        bpm = _finite(bpm, f"{cid}.bpm")
        if not 20 <= bpm <= 300:
            raise ScorecardError(f"{cid}: BPM out of range")
        selected = _source(row.get("selected_source"), f"{cid}.selected_source")
        if selected != decoded:
            # BPM equality is deliberately irrelevant: terminal selection must
            # preserve the actual decoded Source-ID AND index.
            raise ScorecardError(f"{cid}: terminal source identity/index differs from decoded source")
    expected_keys = {"case_id", "input_pcm_sha256", "decoded_source", "held", "bpm",
                     "selected_source", "beat_times", "confidence", "tsi", "resources"}
    if "segments" in row:
        expected_keys.add("segments")
    if set(row) != expected_keys:
        raise ScorecardError(f"{cid}: receipt contains missing or unrecognized fields")
    beats = row.get("beat_times")
    # Explicit null means unavailable measurement, not an observed empty list.
    if beats is not None:
        if not isinstance(beats, list):
            raise ScorecardError(f"{cid}: invalid beat list")
        beats = [_finite(x, f"{cid}.beat") for x in beats]
        if any(x < 0 or x > 24 for x in beats) or beats != sorted(set(beats)):
            raise ScorecardError(f"{cid}: beat list must be ordered, unique and in range")
    confidence = row.get("confidence")
    if confidence is not None and not 0 <= _finite(confidence, f"{cid}.confidence") <= 1:
        raise ScorecardError(f"{cid}: confidence out of range")
    tsi = row.get("tsi")
    if tsi is not None and not 0 <= _finite(tsi, f"{cid}.tsi") <= 1:
        raise ScorecardError(f"{cid}: TSI out of range")
    resources = row.get("resources")
    if not isinstance(resources, dict) or set(resources) != {"cpu_ms", "wall_ms", "rss_bytes", "decode_frames"}:
        raise ScorecardError(f"{cid}: complete resource record required")
    numeric_resources = {}
    for key in ("cpu_ms", "wall_ms", "rss_bytes", "decode_frames"):
        value = _finite(resources[key], f"{cid}.{key}")
        if value < 0:
            raise ScorecardError(f"{cid}: negative resource measurement")
        if key in ("rss_bytes", "decode_frames") and not value.is_integer():
            raise ScorecardError(f"{cid}: {key} must be an integer measurement")
        numeric_resources[key] = value
    if numeric_resources["rss_bytes"] <= 0 or numeric_resources["wall_ms"] <= 0:
        raise ScorecardError(f"{cid}: positive live-host RSS and wall time required")
    if numeric_resources["decode_frames"] != expected_decode_frames:
        raise ScorecardError(f"{cid}: decoded frame count differs from frozen input")
    return bpm, held, beats, decoded, resources


def _score_run(run, inputs, references, *, audited_legacy_frames=None):
    if set(run) != {"run_id", "architecture", "variant", "engine_sha", "cases"}:
        raise ScorecardError("run contains missing or unrecognized fields")
    if run.get("architecture") not in ARCHITECTURES or run.get("variant") not in VARIANTS:
        raise ScorecardError("unknown architecture or variant")
    expected_engine = PINNED_ENGINE_SHA if run["variant"] == "v3" else FROZEN_LEGACY_SHA
    if run.get("engine_sha") != expected_engine:
        raise ScorecardError("run engine SHA differs from frozen source pin")
    rows = run.get("cases")
    if not isinstance(rows, list) or len(rows) != len(inputs):
        raise ScorecardError("run has incomplete case inventory")
    by_id = {row.get("case_id"): row for row in rows}
    if len(by_id) != len(rows) or set(by_id) != set(inputs):
        raise ScorecardError("run has duplicate or unexpected case IDs")
    correct, eligible, accepted, false_accepts, ambig_ok, ambig_n = 0, 0, 0, 0, 0, 0
    tempo_family_ok, tempo_family_n, octave_errors = 0, 0, 0
    beat_scores, segment_errors = [], []
    resources = {k: [] for k in ("cpu_ms", "wall_ms", "rss_bytes", "decode_frames")}
    row_scores = {}
    by_class = {}
    expected_segments = observed_segments = 0
    segment_measurement_unavailable = beat_measurement_unavailable = beat_f1_eligible = 0
    segment_boundary_ok = segment_tempo_ok = segment_joint_ok = 0
    for cid, inp in inputs.items():
        row = by_id[cid]
        expected_frames = 384000
        if audited_legacy_frames is not None and run['variant'] == 'legacy':
            expected_frames = audited_legacy_frames[(run['architecture'], cid)]
        bpm, held, beats, decoded, cost = _validate_receipt_case(row, cid, inp, expected_decode_frames=expected_frames)
        ref = references[cid]
        classification = ref["class"]
        class_score = by_class.setdefault(classification, {
            "fixtures": 0, "accepted": 0, "held": 0,
            "exact_bpm_eligible": 0, "exact_bpm_correct": 0,
            "tempo_family_eligible": 0, "tempo_family_correct": 0,
            "false_accepts": 0, "confidence_observed": 0, "tsi_observed": 0,
            "confidence_values": [], "tsi_values": [],
        })
        class_score["fixtures"] += 1
        class_score["accepted"] += int(not held)
        class_score["held"] += int(held)
        class_score["confidence_observed"] += int(row.get("confidence") is not None)
        class_score["tsi_observed"] += int(row.get("tsi") is not None)
        if row.get("confidence") is not None:
            class_score["confidence_values"].append(row["confidence"])
        if row.get("tsi") is not None:
            class_score["tsi_values"].append(row["tsi"])
        if classification != "piecewise" and row.get("segments") is not None:
            raise ScorecardError(f"{cid}: unexpected segment report for non-piecewise fixture")
        if classification in ("fixed", "fixed_meter_5", "polyrhythm_3_2", "structural"):
            eligible += 1
            class_score["exact_bpm_eligible"] += 1
            ok = not held and abs(bpm - ref["bpm"]) <= EXACT_BPM_TOLERANCE
            correct += int(ok)
            class_score["exact_bpm_correct"] += int(ok)
            class_score["false_accepts"] += int(not held and not ok)
        if classification in ("fixed", "fixed_meter_5", "polyrhythm_3_2", "structural"):
            allowed = [ref["bpm"]]
            if classification == "polyrhythm_3_2":
                allowed.append(ref["secondary_bpm"])
            tempo_family_n += 1
            tempo_family_ok += int(not held and any(abs(bpm - x) <= EXACT_BPM_TOLERANCE for x in allowed))
            class_score["tempo_family_eligible"] += 1
            class_score["tempo_family_correct"] += int(not held and any(abs(bpm - x) <= EXACT_BPM_TOLERANCE for x in allowed))
            octave_errors += int(not held and any(min(abs(bpm / x - 2.0), abs(bpm / x - 0.5)) < 0.02
                                                  for x in [ref["bpm"]]))
        elif classification == "ambiguous_octave":
            ambig_n += 1
            in_family = not held and any(abs(bpm - x) <= EXACT_BPM_TOLERANCE for x in ref["acceptable_bpm"])
            ambig_ok += int(in_family)
            tempo_family_n += 1
            tempo_family_ok += int(in_family)
            class_score["tempo_family_eligible"] += 1
            class_score["tempo_family_correct"] += int(in_family)
        elif classification == "no_tempo":
            false_accepts += int(not held)
            class_score["false_accepts"] += int(not held)
        if not held:
            accepted += 1
        grids = ref.get("beat_grids", [])
        beat_f1_eligible += int(bool(grids))
        beat_measurement_unavailable += int(bool(grids) and beats is None)
        f1 = None if beats is None else _beat_f1(beats, grids)
        if f1 is not None:
            beat_scores.append(f1)
        if classification == "piecewise":
            found = row.get("segments")
            expected = ref["segments"]
            expected_segments += len(expected)
            if held:
                if found is not None:
                    raise ScorecardError(f"{cid}: held piecewise result must not contain segments")
                found = []
            elif found is None and "segments" in row:
                # Explicit unavailable interval/tempo measurement earns zero
                # coverage; do not turn a scalar BPM into a tempo segment.
                segment_measurement_unavailable += 1
                found = []
            elif not isinstance(found, list) or len(found) != len(expected):
                raise ScorecardError(f"{cid}: accepted piecewise run lacks matching segment count")
            previous_end = 0.0
            for got, want in zip(found, expected):
                if not isinstance(got, dict) or set(got) != {"start_seconds", "end_seconds", "bpm"}:
                    raise ScorecardError(f"{cid}: invalid observed segment")
                start = _finite(got.get("start_seconds"), "segment start")
                end = _finite(got.get("end_seconds"), "segment end")
                tempo = _finite(got.get("bpm"), "segment bpm")
                if start < previous_end or end <= start or end > 24 or not 20 <= tempo <= 300:
                    raise ScorecardError(f"{cid}: invalid observed segment bounds or tempo")
                start_error, end_error = abs(start-want[0]), abs(end-want[1])
                bpm_error = abs(tempo-want[2])
                boundary_ok = start_error <= SEGMENT_BOUNDARY_TOLERANCE_SECONDS and end_error <= SEGMENT_BOUNDARY_TOLERANCE_SECONDS
                tempo_ok = bpm_error <= EXACT_BPM_TOLERANCE
                observed_segments += 1
                segment_boundary_ok += int(boundary_ok)
                segment_tempo_ok += int(tempo_ok)
                segment_joint_ok += int(boundary_ok and tempo_ok)
                segment_errors.append({"case_id": cid, "start_error_seconds": start_error,
                                       "end_error_seconds": end_error, "bpm_error": bpm_error,
                                       "within_boundary_tolerance": boundary_ok,
                                       "within_bpm_tolerance": tempo_ok,
                                       "within_both_tolerances": boundary_ok and tempo_ok})
                previous_end = end
        for key in resources:
            resources[key].append(cost[key])
        row_scores[cid] = {"held": held, "bpm": bpm, "decoded_source": decoded,
                           "beat_f1": f1, "confidence": row.get("confidence"), "tsi": row.get("tsi"),
                           "resources": {key: float(value) for key, value in cost.items()}}
    return {"architecture": run["architecture"], "variant": run["variant"],
            "exact_bpm": {"eligible": eligible, "correct": correct,
                          "accuracy": correct / eligible if eligible else None,
                          "coverage": accepted / len(inputs),
                          "wrong_automatic_selections": sum(
                              value["false_accepts"] for key, value in by_class.items()
                              if key != "no_tempo"),
                          "held_eligible": eligible - correct - sum(
                              value["false_accepts"] for key, value in by_class.items()
                              if key != "no_tempo")},
            "tempo_family": {"eligible": tempo_family_n, "in_family": tempo_family_ok,
                             "accuracy": tempo_family_ok / tempo_family_n if tempo_family_n else None,
                             "octave_error_count": octave_errors},
            "ambiguous_allowed_family": {"eligible": ambig_n, "accepted_in_family": ambig_ok},
            "no_tempo_false_accepts": false_accepts,
            "case_classes": by_class,
            "beat_f1_mean": sum(beat_scores) / len(beat_scores) if beat_scores else None,
            "beat_measurement_coverage": {"eligible": beat_f1_eligible, "observed": len(beat_scores),
                                          "unavailable": beat_measurement_unavailable},
            "piecewise_segment_errors": segment_errors,
            "piecewise_segment_metrics": {
                "expected_segments": expected_segments,
                "observed_segments": observed_segments,
                "accepted_cases_without_segment_measurement": segment_measurement_unavailable,
                "within_boundary_tolerance": segment_boundary_ok,
                "within_bpm_tolerance": segment_tempo_ok,
                "within_both_tolerances": segment_joint_ok,
                "boundary_tolerance_seconds": SEGMENT_BOUNDARY_TOLERANCE_SECONDS,
                "bpm_tolerance": EXACT_BPM_TOLERANCE,
            },
            "resources_median": {key: median(vals) for key, vals in resources.items()},
            "rows": row_scores}


def audit_v3_only(inputs, references, receipts):
    """Apply the unchanged frozen metrics to exactly the independent V3 pair.

    Native raw-host admission and exact projection equality are required by
    the current-run assembler, not inferred from these scorecard rows.
    """
    input_ids = validate_inputs(inputs)
    refs = validate_references(references, input_ids)
    if type(inputs.get("seed")) is not int or references["seed"] != inputs["seed"]:
        raise ScorecardError("reference/input seed mismatch")
    if set(receipts) != {"schema", "runs"} or receipts["schema"] != "smart_tempo_v3_independent_receipts_v1":
        raise ScorecardError("independent receipt schema")
    runs = receipts["runs"]
    if (not isinstance(runs, list) or len(runs) != 2 or
            [(r.get("architecture"), r.get("variant")) for r in runs] != [(a,"v3") for a in ARCHITECTURES]):
        raise ScorecardError("exact independent x86/x64 V3 matrix required")
    ids = [r.get("run_id") for r in runs]
    if any(not isinstance(x,str) or not x for x in ids) or len(set(ids)) != 2:
        raise ScorecardError("run IDs must be unique and present")
    scores = [_score_run(r, input_ids, refs) for r in runs]
    a,b = (r["rows"] for r in scores)
    for cid in input_ids:
        left,right = a[cid],b[cid]
        if (left["held"] != right["held"] or left["decoded_source"] != right["decoded_source"] or
                (left["bpm"] is None) != (right["bpm"] is None) or
                (left["bpm"] is not None and abs(left["bpm"]-right["bpm"]) > EXACT_BPM_TOLERANCE)):
            raise ScorecardError("independent V3 per-case terminal parity")
    return {"report_schema": "smart_tempo_v3_independent_scorecard_v1",
            "metrics_version": METRICS_VERSION, "scores": scores,
            "architecture_parity": {"v3": {"decision_parity": len(input_ids), "cases": len(input_ids)}},
            "original_release_comparison": "NOT_RUN",
            "qualification_limit": "Synthetic V3 scorecard only; no superiority or release acceptance."}


def audit(inputs, references, receipts, *, audited_legacy_frames=None):
    input_ids = validate_inputs(inputs)
    refs = validate_references(references, input_ids)
    if type(inputs.get("seed")) is not int or references["seed"] != inputs["seed"]:
        raise ScorecardError("reference/input seed mismatch")
    if (set(receipts) != {"schema", "runs"} or
            receipts.get("schema") != "smart_tempo_v3_native_receipts_v1"):
        raise ScorecardError("unexpected receipt schema")
    runs = receipts.get("runs")
    if not isinstance(runs, list) or len(runs) != 4:
        raise ScorecardError("exact x86/x64 × legacy/v3 run matrix required")
    run_ids = [r.get("run_id") for r in runs]
    if any(not isinstance(x, str) or not x for x in run_ids) or len(set(run_ids)) != len(run_ids):
        raise ScorecardError("run IDs must be unique and present")
    axes = {(r.get("architecture"), r.get("variant")) for r in runs}
    expected = {(a, v) for a in ARCHITECTURES for v in VARIANTS}
    if axes != expected:
        raise ScorecardError("architecture/variant matrix incomplete or duplicated")
    # Only the native raw-receipt assembler supplies independently verified
    # SDK-returned frame totals. Default contract remains exact full decode.
    if audited_legacy_frames is not None:
        if (type(audited_legacy_frames) is not dict or
                set(audited_legacy_frames) != {(a, cid) for a in ARCHITECTURES for cid in input_ids} or
                any(type(n) is not int or not 0 < n <= 128*inputs['frames']
                    for n in audited_legacy_frames.values())):
            raise ScorecardError('incomplete or invalid audited Legacy decode ledger')
    scores = [_score_run(r, input_ids, refs, audited_legacy_frames=audited_legacy_frames) for r in runs]
    by_axis = {(s["architecture"], s["variant"]): s for s in scores}
    paired = {}
    paired_summary = {}
    paired_numeric = {}
    paired_segments = {}
    exact_classes = {"fixed", "fixed_meter_5", "polyrhythm_3_2", "structural"}
    family_classes = exact_classes | {"ambiguous_octave"}

    def paired_counts(legacy, v3, case_ids, metric):
        counts = {"eligible": 0, "both_correct": 0, "v3_only_correct": 0,
                  "legacy_only_correct": 0, "neither_correct": 0,
                  "both_accepted": 0, "v3_only_accepted": 0,
                  "legacy_only_accepted": 0, "both_held": 0,
                  "both_false_accepts": 0, "v3_only_false_accept": 0,
                  "legacy_only_false_accept": 0, "neither_false_accept": 0}
        for cid in case_ids:
            ref = refs[cid]
            kind = ref["class"]
            a, b = legacy[cid], v3[cid]
            if metric == "coverage":
                a_ok, b_ok = not a["held"], not b["held"]
            elif metric == "no_tempo_false_accept":
                if kind != "no_tempo":
                    continue
                a_ok, b_ok = not a["held"], not b["held"]
            elif metric == "exact_bpm":
                if kind not in exact_classes:
                    continue
                a_ok = not a["held"] and abs(a["bpm"] - ref["bpm"]) <= EXACT_BPM_TOLERANCE
                b_ok = not b["held"] and abs(b["bpm"] - ref["bpm"]) <= EXACT_BPM_TOLERANCE
            elif metric == "tempo_family":
                if kind not in family_classes:
                    continue
                allowed = ref["acceptable_bpm"] if kind == "ambiguous_octave" else [ref["bpm"]]
                if kind == "polyrhythm_3_2":
                    allowed = [*allowed, ref["secondary_bpm"]]
                a_ok = not a["held"] and any(abs(a["bpm"] - value) <= EXACT_BPM_TOLERANCE
                                              for value in allowed)
                b_ok = not b["held"] and any(abs(b["bpm"] - value) <= EXACT_BPM_TOLERANCE
                                              for value in allowed)
            else:
                raise ScorecardError("unknown paired metric")
            counts["eligible"] += 1
            if metric in ("exact_bpm", "tempo_family"):
                if a_ok and b_ok:
                    counts["both_correct"] += 1
                elif b_ok:
                    counts["v3_only_correct"] += 1
                elif a_ok:
                    counts["legacy_only_correct"] += 1
                else:
                    counts["neither_correct"] += 1
            elif metric == "coverage":
                if a_ok and b_ok:
                    counts["both_accepted"] += 1
                elif b_ok:
                    counts["v3_only_accepted"] += 1
                elif a_ok:
                    counts["legacy_only_accepted"] += 1
                else:
                    counts["both_held"] += 1
            else:
                if a_ok and b_ok:
                    counts["both_false_accepts"] += 1
                elif b_ok:
                    counts["v3_only_false_accept"] += 1
                elif a_ok:
                    counts["legacy_only_false_accept"] += 1
                else:
                    counts["neither_false_accept"] += 1
        return counts

    def paired_groups(legacy, v3, metric):
        all_ids = list(input_ids)
        cohorts = sorted({row["cohort"] for row in input_ids.values()})
        classes = sorted({row["class"] for row in refs.values()})
        return {
            "all": paired_counts(legacy, v3, all_ids, metric),
            "by_cohort": {cohort: paired_counts(
                legacy, v3, [cid for cid in all_ids if input_ids[cid]["cohort"] == cohort], metric)
                for cohort in cohorts},
            "by_case_class": {kind: paired_counts(
                legacy, v3, [cid for cid in all_ids if refs[cid]["class"] == kind], metric)
                for kind in classes},
        }

    def numeric_counts(legacy, v3, case_ids, metric):
        left, right, deltas = [], [], []
        legacy_only = v3_only = both_missing = 0
        for cid in case_ids:
            a, b = legacy[cid], v3[cid]
            if metric in ("cpu_ms", "wall_ms", "rss_bytes"):
                av, bv = a["resources"][metric], b["resources"][metric]
            else:
                av, bv = a[metric], b[metric]
            if av is not None:
                left.append(float(av))
            if bv is not None:
                right.append(float(bv))
            if av is not None and bv is not None:
                deltas.append(float(bv) - float(av))
            elif av is not None:
                legacy_only += 1
            elif bv is not None:
                v3_only += 1
            else:
                both_missing += 1
        directional = "lower_is_better" if metric in ("cpu_ms", "wall_ms", "rss_bytes") else (
            "higher_is_better" if metric == "beat_f1" else "none")
        result = {
            "cases": len(case_ids), "legacy_observed": len(left), "v3_observed": len(right),
            "paired_observed": len(deltas), "legacy_only_observed": legacy_only,
            "v3_only_observed": v3_only, "both_missing": both_missing,
            "legacy_median": median(left) if left else None,
            "v3_median": median(right) if right else None,
            "median_v3_minus_legacy": median(deltas) if deltas else None,
            "directional_interpretation": directional,
        }
        if directional == "higher_is_better":
            result.update({"v3_higher": sum(x > 0 for x in deltas),
                           "equal": sum(x == 0 for x in deltas),
                           "legacy_higher": sum(x < 0 for x in deltas)})
        elif directional == "lower_is_better":
            result.update({"v3_lower": sum(x < 0 for x in deltas),
                           "equal": sum(x == 0 for x in deltas),
                           "legacy_lower": sum(x > 0 for x in deltas)})
        return result

    def numeric_groups(legacy, v3, metric):
        all_ids = list(input_ids)
        cohorts = sorted({row["cohort"] for row in input_ids.values()})
        classes = sorted({row["class"] for row in refs.values()})
        return {
            "all": numeric_counts(legacy, v3, all_ids, metric),
            "by_cohort": {cohort: numeric_counts(
                legacy, v3, [cid for cid in all_ids if input_ids[cid]["cohort"] == cohort], metric)
                for cohort in cohorts},
            "by_case_class": {kind: numeric_counts(
                legacy, v3, [cid for cid in all_ids if refs[cid]["class"] == kind], metric)
                for kind in classes},
        }

    def segment_rows(legacy_errors, v3_errors, cid, expected_count):
        a = [row for row in legacy_errors if row["case_id"] == cid]
        b = [row for row in v3_errors if row["case_id"] == cid]
        out = []
        for index in range(expected_count):
            left = a[index] if index < len(a) else None
            right = b[index] if index < len(b) else None
            out.append({"case_id": cid, "segment_index": index,
                        "legacy": left, "v3": right,
                        "start_error_delta_seconds": None if left is None or right is None else right["start_error_seconds"]-left["start_error_seconds"],
                        "end_error_delta_seconds": None if left is None or right is None else right["end_error_seconds"]-left["end_error_seconds"],
                        "bpm_error_delta": None if left is None or right is None else right["bpm_error"]-left["bpm_error"]})
        return out

    def segment_counts(rows):
        counts = {metric: {"eligible": 0, "both_within": 0, "v3_only_within": 0,
                           "legacy_only_within": 0, "neither_within": 0}
                  for metric in ("boundary", "tempo", "joint")}
        paired_error_deltas = {"start_error_seconds": [], "end_error_seconds": [], "bpm_error": []}
        expected = len(rows)
        legacy_observed = v3_observed = paired_observed = 0
        for row in rows:
            a, b = row["legacy"], row["v3"]
            legacy_observed += int(a is not None)
            v3_observed += int(b is not None)
            paired_observed += int(a is not None and b is not None)
            if a is not None and b is not None:
                paired_error_deltas["start_error_seconds"].append(row["start_error_delta_seconds"])
                paired_error_deltas["end_error_seconds"].append(row["end_error_delta_seconds"])
                paired_error_deltas["bpm_error"].append(row["bpm_error_delta"])
            for name, keys in (("boundary", ("within_boundary_tolerance",)),
                               ("tempo", ("within_bpm_tolerance",)),
                               ("joint", ("within_both_tolerances",))):
                bucket = counts[name]
                bucket["eligible"] += 1
                left = bool(a and all(a[key] for key in keys))
                right = bool(b and all(b[key] for key in keys))
                if left and right: bucket["both_within"] += 1
                elif right: bucket["v3_only_within"] += 1
                elif left: bucket["legacy_only_within"] += 1
                else: bucket["neither_within"] += 1
        return {"expected_segments": expected, "legacy_observed": legacy_observed,
                "v3_observed": v3_observed, "paired_observed": paired_observed,
                "outcomes": counts,
                "median_v3_minus_legacy_error": {key: median(values) if values else None
                                                   for key, values in paired_error_deltas.items()}}

    def segment_groups(rows):
        cohorts = sorted({row["cohort"] for row in input_ids.values()})
        classes = sorted({row["class"] for row in refs.values()})
        def summarize(selected): return segment_counts([r for r in rows if r["case_id"] in selected])
        return {"all": summarize(set(input_ids)),
                "by_cohort": {cohort: summarize({cid for cid, row in input_ids.items() if row["cohort"] == cohort})
                              for cohort in cohorts},
                "by_case_class": {kind: summarize({cid for cid, row in refs.items() if row["class"] == kind})
                                  for kind in classes}}

    for arch in ARCHITECTURES:
        legacy = by_axis[(arch, "legacy")]["rows"]
        v3 = by_axis[(arch, "v3")]["rows"]
        pairs = []
        for cid in input_ids:
            a, b = legacy[cid], v3[cid]
            pairs.append({"case_id": cid,
                          "same_input_pcm": input_ids[cid]["pcm_sha256"],
                          "legacy_held": a["held"], "v3_held": b["held"],
                          "legacy_bpm": a["bpm"], "v3_bpm": b["bpm"],
                          "beat_f1_delta": None if a["beat_f1"] is None or b["beat_f1"] is None else b["beat_f1"]-a["beat_f1"]})
        paired[arch] = pairs
        paired_summary[arch] = {
            metric: paired_groups(legacy, v3, metric)
            for metric in ("exact_bpm", "tempo_family", "coverage", "no_tempo_false_accept")
        }
        paired_numeric[arch] = {
            metric: numeric_groups(legacy, v3, metric)
            for metric in ("beat_f1", "confidence", "tsi", "cpu_ms", "wall_ms", "rss_bytes")
        }
        expected_piecewise = {cid: len(ref["segments"]) for cid, ref in refs.items()
                              if ref["class"] == "piecewise"}
        segment_comparisons = []
        legacy_errors = by_axis[(arch, "legacy")]["piecewise_segment_errors"]
        v3_errors = by_axis[(arch, "v3")]["piecewise_segment_errors"]
        for cid, expected_count in expected_piecewise.items():
            segment_comparisons.extend(segment_rows(legacy_errors, v3_errors, cid, expected_count))
        paired_segments[arch] = {"cases": segment_comparisons,
                                 "summary": segment_groups(segment_comparisons)}
    parity = {}
    for variant in VARIANTS:
        x86 = by_axis[("x86", variant)]["rows"]
        x64 = by_axis[("x64", variant)]["rows"]
        parity[variant] = {"decision_parity": sum(x86[c]["held"] == x64[c]["held"] and
                                                        ((x86[c]["bpm"] is None and x64[c]["bpm"] is None) or
                                                         (x86[c]["bpm"] is not None and x64[c]["bpm"] is not None and abs(x86[c]["bpm"]-x64[c]["bpm"]) <= EXACT_BPM_TOLERANCE))
                                                        for c in input_ids), "cases": len(input_ids)}
    return {"report_schema": "smart_tempo_v3_scorecard_report_v3",
            "metrics_version": METRICS_VERSION, "scores": scores,
            "paired_same_pcm": paired, "paired_summary": paired_summary,
            "paired_numeric": paired_numeric, "paired_segments": paired_segments,
            "architecture_parity": parity,
            "qualification_limit": "Synthetic scorecard only; not independent musical acceptance, production readiness, license clearance, or release approval."}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("input_manifest", type=Path)
    p.add_argument("references", type=Path, help="post-run reference labels; never passed to engine")
    p.add_argument("receipts", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    result = audit(load_json(a.input_manifest), load_json(a.references), load_json(a.receipts))
    a.output.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"metrics_version": METRICS_VERSION, "run_count": 4,
                      "scorecard_sha256": __import__("hashlib").sha256(a.output.read_bytes()).hexdigest()}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ScorecardError as exc:
        raise SystemExit(f"SCORECARD_REJECTED: {exc}")

