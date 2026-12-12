#!/usr/bin/env python3
"""Audit original Legacy trace and actual SDK PCM verification on frozen v3 fixtures.

The original trace validator remains authoritative. This report is not a
complete scorecard and never substitutes total carrier extent for sampled
or SDK-returned frames. It consumes no reference labels.
"""
from __future__ import annotations
import argparse
import copy
import json
import math
from pathlib import Path
import re
from audit_smart_tempo_ci_pipeline_trace import TraceError, validate
from audit_smart_tempo_v3_scorecard import FROZEN_LEGACY_SHA, validate_inputs, ScorecardError
from audit_smart_tempo_v3_probe_receipts import ReceiptError, _number, validate_runtime

def single(rows, stage):
    found = [row for row in rows if row["stage"] == stage]
    if len(found) != 1:
        raise ReceiptError("missing or duplicate original Legacy stage: " + stage)
    return found[0]

def audit_case(case, inp, frames, rate):
    if set(case) != {"index", "case_id", "source_path", "wav_sha256", "pcm_sha256", "runtime", "result"}:
        raise ReceiptError("invalid Legacy case envelope")
    index = inp["index"]
    if (type(case["index"]) is not int or case["index"] != index or case["case_id"] != inp["case_id"] or
            case["source_path"] != f"fixture-{index:03d}.wav" or
            case["wav_sha256"] != inp["wav_sha256"] or case["pcm_sha256"] != inp["pcm_sha256"]):
        raise ReceiptError("Legacy case/physical carrier identity mismatch")
    result = case["result"]
    if (set(result) != {"schema", "decoded", "seek_count", "carrier_pcm_sha256", "wav_sha256",
                       "write_enabled", "held", "bpm", "confidence", "sdk_windows", "terminal_policy_pointer", "trace"} or
            result["schema"] != "smart_tempo_v3_legacy_probe_receipt_v1" or
            result["write_enabled"] is not False or type(result["held"]) is not bool or
            result["carrier_pcm_sha256"] != inp["pcm_sha256"] or result["wav_sha256"] != inp["wav_sha256"]):
        raise ReceiptError("Legacy capture schema/hash/no-write mismatch")
    decoded = _number(result["decoded"], "actual SDK decoded frames", integer=True)
    seeks = _number(result["seek_count"], "actual SDK seek count", integer=True)
    if not 0 < decoded <= 128*frames or seeks > 128:
        raise ReceiptError("Legacy SDK frame/seek bound")
    runtime = validate_runtime(case["runtime"], "Legacy runtime")
    if runtime["decode_frames"] != decoded:
        raise ReceiptError("Legacy runner/SDK decoded frame count mismatch")
    confidence = _number(result["confidence"], "Legacy measured confidence")
    if confidence > 1:
        raise ReceiptError("Legacy confidence range")
    rows = result["trace"]
    if not isinstance(rows, list) or not 0 < len(rows) <= 16500:
        raise ReceiptError("Legacy native trace inventory")
    if type(result["terminal_policy_pointer"]) is not dict:
        raise ReceiptError("missing native terminal Policy observation")
    proof = validate(rows, require_windows=True, require_seek=True, require_segments=True,
                     require_native_comparator=True, require_policy_filter=True,
                     require_writer_resolution=True, require_cross_stage_fate=True,
                     require_policy_stage_path=True, require_policy_branch=True, require_ingress=True,
                     qualification_policy_pointer=result["terminal_policy_pointer"])
    resource = single(rows, "resource_usage")
    if resource.get("fixture_sha256") != inp["wav_sha256"]:
        raise ReceiptError("original Legacy trace carrier hash mismatch")
    windows = [row["metrics"] for row in rows if row["stage"] == "decode_window"]
    consumed = sum(w["decoded_frames"] for w in windows)
    if (not windows or consumed <= 0 or consumed > decoded or
            sum(w["seek_invoked"] for w in windows) != seeks or
            any(w["source_rate_hz"] != rate or w["analysis_rate_hz"] != rate or
                abs(w["known_length_sec"]-frames/rate)>1/rate or
                w["start_sec"]+w["decoded_frames"]/rate > frames/rate+1/rate for w in windows)):
        raise ReceiptError("Legacy actual consumed/SDK window mismatch")
    sdk_windows = result["sdk_windows"]
    if not isinstance(sdk_windows, list) or len(sdk_windows) != len(windows):
        raise ReceiptError("Legacy SDK window ledger incomplete")
    ledger_total = 0
    for sdk, original in zip(sdk_windows, windows):
        if set(sdk) != {"start_frame", "returned_frames", "blocks"}:
            raise ReceiptError("Legacy SDK window ledger schema")
        start = _number(sdk["start_frame"], "SDK window start", integer=True)
        returned = _number(sdk["returned_frames"], "SDK returned frames", integer=True)
        blocks = _number(sdk["blocks"], "SDK returned blocks", integer=True)
        if (abs(start-original["start_sec"]*rate)>1.0 or not 1<=blocks<=returned or
                returned<original["decoded_frames"] or start+returned>frames):
            raise ReceiptError("Legacy SDK window ledger/consumed extent mismatch")
        ledger_total += returned
    if ledger_total != decoded:
        raise ReceiptError("Legacy actual SDK window frame total mismatch")
    writer, final = single(rows, "writer_resolution"), single(rows, "final_output")
    held = result["held"]
    if held != (final["outcome"] != "selected"):
        raise ReceiptError("Legacy actual terminal hold mismatch")
    source = None
    if held:
        if result["bpm"] is not None or writer["parent_candidate_ids"]:
            raise ReceiptError("Legacy held output fabricated terminal source")
    else:
        bpm = _number(result["bpm"], "Legacy measured BPM")
        if abs(bpm-final["metrics"]["bpm"]) > 0.0000011:
            raise ReceiptError("Legacy returned BPM differs from native final trace")
        # No nearest-BPM reconstruction. The original validator has already
        # reconciled actual Primary/Policy writer pointers and measured witness.
        kind = writer["metrics"]["source_kind"]
        stage = {1:"candidate_transform", 2:"policy_eligibility", 3:"supplemental_candidate"}.get(kind)
        parents = writer["parent_candidate_ids"]
        if stage is None or len(parents)!=1 or proof.get("writer_source_indexed")!=1:
            raise ReceiptError("Legacy accepted result has no indexed native terminal source")
        board = [row for row in rows if row["stage"] == stage]
        matches = [i for i,row in enumerate(board) if row["candidate_id"] == parents[0]]
        if len(matches)!=1:
            raise ReceiptError("Legacy terminal source/index mismatch")
        source = {"source_id": parents[0], "index": matches[0], "stage": stage}
    return {"case_id": inp["case_id"], "held": held, "bpm": result["bpm"], "source": source,
            "sdk_returned_frames": decoded, "analysis_consumed_frames": consumed,
            "seek_count": seeks, "sampled_windows": len(windows),
            "sdk_returned_blocks": sum(w["blocks"] for w in sdk_windows),
            "unique_covered_seconds": proof["unique_covered_seconds"],
            "confidence": confidence, "beat_times": None, "segments": None, "tsi": None,
            "resources": runtime,
            "resource_scope": "isolated_original_host_start_through_receipt_observation_with_comparator_integrity_checks_before_shutdown"}

def audit(manifest, run, run_id, attempt, architecture, *, music_shard=False):
    if music_shard:
        from music_matrix_native import validate_manifest
        inputs=validate_manifest(manifest)
    else:
        inputs=validate_inputs(manifest)
    if (architecture not in ("x86","x64") or
            re.fullmatch(r"[1-9][0-9]*",run_id) is None or re.fullmatch(r"[1-9][0-9]*",attempt) is None):
        raise ReceiptError("invalid expected Legacy run identity")
    if (set(run)!={"schema","run_id","engine_sha","architecture","variant","fixtures"} or
            run["schema"]!="smart_tempo_v3_legacy_probe_run_v1" or run["variant"]!="legacy" or
            run["architecture"]!=architecture or run["engine_sha"]!=FROZEN_LEGACY_SHA or
            run["run_id"]!=f"gha-{run_id}-{attempt}-{architecture}-legacy"):
        raise ReceiptError("Legacy exact run/engine identity mismatch")
    if not isinstance(run["fixtures"],list) or len(run["fixtures"])!=len(inputs):
        raise ReceiptError("Legacy fixture matrix incomplete")
    by_id={row["case_id"]:row for row in run["fixtures"]}
    if len(by_id)!=len(inputs) or set(by_id)!=set(inputs):
        raise ReceiptError("Legacy duplicate/foreign case")
    cases = []
    for cid, inp in inputs.items():
        try:
            cases.append(audit_case(by_id[cid],inp,manifest["frames"],manifest["sample_rate"]))
        except (ValueError, TypeError, KeyError) as exc:
            raise ReceiptError(f"fixture index {inp['index']}: {exc}") from exc
    return {"schema":"smart_tempo_v3_legacy_observation_audit_v1","engine_sha":FROZEN_LEGACY_SHA,
            "architecture":architecture,"run_id":run["run_id"],"cases":cases,
            "comparison":"NOT_SCORED","performance_comparison":"NOT_MEASURED"}

def reject_actual_mutations(manifest, run, report):
    """Negative controls use an actual admitted original-host trace, not fake evidence."""
    inputs = validate_inputs(manifest)
    tested = []
    first = run["fixtures"][0]
    def reject(name, case, mutate):
        bad = copy.deepcopy(case)
        mutate(bad)
        try:
            audit_case(bad, inputs[case["case_id"]], manifest["frames"], manifest["sample_rate"])
        except (ValueError, TypeError, KeyError):
            tested.append(name)
        else:
            raise ReceiptError("actual Legacy receipt mutation accepted: " + name)
    reject("foreign_pcm", first, lambda x: x["result"].update(carrier_pcm_sha256="0"*64))
    reject("runner_count_drift", first, lambda x: x["runtime"].update(decode_frames=x["runtime"]["decode_frames"]+1))
    reject("invalid_zero_live_rss", first, lambda x: x["runtime"].update(rss_bytes=0))
    reject("invalid_zero_live_wall", first, lambda x: x["runtime"].update(wall_ms=0))
    reject("sdk_window_missing", first, lambda x: x["result"]["sdk_windows"].pop())
    reject("sdk_block_count_zero", first, lambda x: x["result"]["sdk_windows"][0].update(blocks=0))
    def forged_total(x):
        x["result"]["decoded"] += 1
        x["runtime"]["decode_frames"] += 1
    reject("sdk_total_forgery", first, forged_total)
    reject("terminal_policy_observation_missing", first, lambda x: x["result"].update(terminal_policy_pointer=None))
    reject("terminal_policy_index_forgery", first, lambda x: x["result"]["terminal_policy_pointer"].update(index=999999))
    reject("trace_carrier_swap", first, lambda x: single(x["result"]["trace"], "resource_usage").update(fixture_sha256="0"*64))
    selected = next((case for case in run["fixtures"] if not case["result"]["held"]), None)
    if selected is not None:
        reject("same_bpm_wrong_terminal_source", selected,
               lambda x: single(x["result"]["trace"], "writer_resolution").update(parent_candidate_ids=["c999999"]))
    held = next((case for case in run["fixtures"] if case["result"]["held"]), None)
    if held is not None:
        reject("held_numeric_forgery", held, lambda x: x["result"].update(bpm=120.0))
    report["actual_mutations_rejected"] = tested
    report["selected_source_mutation"] = "REJECTED" if selected is not None else "NOT_OBSERVED"
    report["hold_numeric_mutation"] = "REJECTED" if held is not None else "NOT_OBSERVED"
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("manifest","run"):
        p.add_argument("--"+name,required=True,type=Path)
    p.add_argument("--ci-run-id",required=True)
    p.add_argument("--ci-run-attempt",required=True)
    p.add_argument("--architecture",required=True,choices=("x86","x64"))
    a=p.parse_args()
    try:
        manifest=json.loads(a.manifest.read_text(encoding="utf-8"))
        run=json.loads(a.run.read_text(encoding="utf-8"))
        report=audit(manifest,run,a.ci_run_id,a.ci_run_attempt,a.architecture)
        reject_actual_mutations(manifest,run,report)
    except (OSError,ValueError,TypeError,KeyError) as exc:
        raise SystemExit("Legacy original-host observation rejected: "+str(exc)) from exc
    print(json.dumps(report,indent=2,sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
