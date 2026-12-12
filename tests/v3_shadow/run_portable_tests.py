#!/usr/bin/env python3
"""Isolated v3 development regressions; not native foobar qualification.

Run from a complete reviewed source checkout. No audio corpus, binary upload,
reference manifest or production component build is involved.
"""
import argparse
import concurrent.futures
import json
from pathlib import Path
import re
import subprocess
import tempfile


PORTABLE = (
    "test_accent_context", "test_board_integrity", "test_capture_integrity", "test_capture_ownership", "test_contract", "test_contract_integrity",
    "test_core_consolidation", "test_digest_receipt", "test_feature_contract", "test_feature_work", "test_features", "test_fft_plan",
    "test_fixture_admission_snapshot", "test_fixture_path_policy", "test_frontend_trial", "test_fusion", "test_guarded_fixture",
    "test_hierarchy", "test_layer_signature", "test_metric_observed_flat", "test_multiview",
    "test_native_capture", "test_pcm_checkpoint", "test_pcm_ring", "test_phase_path", "test_probe_admission_integrity", "test_probe_fixture_contract",
    "test_probe_start", "test_pulse_research", "test_quality", "test_receipt_reentry", "test_relation_time", "test_region_edges", "test_resource_envelope", "test_section",
    "test_section_capture", "test_section_context", "test_shadow",
    "test_shadow_probe_request", "test_single_grid_role", "test_slower_metric", "test_subdivision", "test_subdivision_capture",
    "test_tactus_preference", "test_tempo_regions", "test_tempo_stats_work", "test_track_phase_continuity", "test_tracking", "test_tracking_integrity",
    "test_work_checkpoint",
)
NATIVE_ONLY = ("test_windows_fixture_lease",)


def run_command(command, timeout):
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                errors="replace", timeout=timeout, check=False)
        return ("PASS" if result.returncode == 0 else "FAIL",
                result.stdout, result.stderr)
    except subprocess.TimeoutExpired:
        return "TIMEOUT", "", "command exceeded configured timeout"
    except OSError as error:
        return "ERROR", "", str(error)


# The original suites have six terminal summary spellings. A successful process
# without a positive, unambiguous assertion summary is not a test PASS.
def assertion_count(stdout, stderr):
    lines = stdout.strip().splitlines()
    if stderr.strip() or not lines or any(
            line.lstrip().startswith(("FAIL ", "ERROR ")) for line in lines):
        return None
    summary = lines[-1]
    for pattern, kind in (
        (r"TOTAL ([0-9]+) PASS / ([0-9]+) FAIL", "failures"),
        (r"([0-9]+) PASS ([0-9]+) FAIL", "failures"),
        (r"TOTAL ([0-9]+)/([0-9]+)", "equal"),
        (r"([0-9]+)/([0-9]+) PASS", "equal"),
        (r"TOTAL ([0-9]+)(?: PASS)?", "single"),
        (r"([0-9]+) tests passed", "single"),
    ):
        match = re.fullmatch(pattern, summary)
        if match:
            # Bound conversion even on malformed or hostile process output.
            if any(len(part) > 9 for part in match.groups()):
                return None
            passed = int(match[1])
            if not passed:
                return None
            if kind == "failures" and int(match[2]) != 0:
                return None
            if kind == "equal" and passed != int(match[2]):
                return None
            return passed
    return None


# Only the fixed public synthetic development suite may emit these diagnostics.
# Never infer native resource values, assert timing targets or alter PASS counts.
def resource_observations(stdout):
    names = ("dense_90s", "stereo_24s", "hires_2s")
    keys = ("rate", "channels", "frames", "features", "receipt_bytes", "blocks",
            "capture_us", "receipt_us", "capture_max_gap_us", "receipt_max_gap_us",
            "capture_checks", "receipt_checks")
    rows = [line.split() for line in stdout.splitlines() if line.startswith("RESOURCE ")]
    if len(rows) != len(names):
        raise ValueError("resource observation count")
    result = []
    for name, row in zip(names, rows):
        if len(row) != 2 + len(keys) or row[1] != name or any(
                not re.fullmatch(r"[0-9]{1,15}", v) for v in row[2:]):
            raise ValueError("resource observation shape")
        values = dict(zip(keys, map(int, row[2:])))
        if any(values[k] <= 0 for k in (*keys[:6], *keys[-2:])):
            raise ValueError("resource observation count is not positive")
        if (values["capture_max_gap_us"] > values["capture_us"] or
                values["receipt_max_gap_us"] > values["receipt_us"]):
            raise ValueError("resource observation clock")
        result.append({"case": name, **values})
    return result


def ring_observations(stdout):
    expected = [(case, round_id) for case in ("dense_90s", "stereo_24s", "hires_2s")
                for round_id in range(3)]
    rows = [line.split() for line in stdout.splitlines() if line.startswith("RING ")]
    if len(rows) != len(expected):
        raise ValueError("ring observation count")
    result = []
    for (case, round_id), row in zip(expected, rows):
        if (len(row) != 7 or row[1] != case or row[2] != str(round_id) or
                any(not re.fullmatch(r"[0-9]{1,15}", v) for v in row[3:])):
            raise ValueError("ring observation shape")
        features, checks, old_us, ring_us = map(int, row[3:])
        if min(features, checks, old_us, ring_us) <= 0:
            raise ValueError("ring observation not positive")
        result.append({"case": case, "round": round_id, "features": features,
                       "checks": checks, "r1_us": old_us, "ring_us": ring_us})
    return result


def run_test(name, root, work, options):
    binary = work / (name + ".exe")
    flags = ["-std=c++17", "-Wall", "-Wextra", "-Wpedantic", "-Werror"]
    if options.sanitize:
        flags += ["-O1", "-fsanitize=address,undefined",
                  "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
    else:
        flags += ["-O2"]
    status, stdout, stderr = run_command(
        [options.cxx, *flags, str(root / (name + ".cpp")), "-o", str(binary)],
        options.compile_timeout)
    if status != "PASS":
        return {"test": name, "stage": "compile", "status": status,
                "detail": (stdout + stderr)[-8000:]}
    status, stdout, stderr = run_command([str(binary)], options.run_timeout)
    count = assertion_count(stdout, stderr) if status == "PASS" else None
    if status == "PASS" and count is None:
        status = "FAIL"
        stderr += "\nmissing or invalid assertion summary"
    observations = None
    if status == "PASS" and name in ("test_resource_envelope", "test_pcm_ring"):
        try:
            observations = (resource_observations(stdout) if name == "test_resource_envelope"
                            else ring_observations(stdout))
        except ValueError as error:
            status = "FAIL"
            count = None
            stderr += "\n" + str(error)
    row = {"test": name, "stage": "run", "status": status,
           "assertions": count,
           "detail": stdout.strip().splitlines()[-1] if status == "PASS"
           else (stdout + stderr)[-8000:]}
    if observations is not None:
        if name == "test_resource_envelope":
            row["observation_scope"] = "PORTABLE_SYNTHETIC_DIAGNOSTIC"
            row["resource_observations"] = observations
        else:
            row["observation_scope"] = "PORTABLE_PAIRED_FEATURE_DIAGNOSTIC"
            row["ring_observations"] = observations
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cxx", default="g++", help="GCC or Clang C++ driver")
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--only", nargs="+", choices=PORTABLE,
                        help="explicit partial run; never reported as a full suite")
    parser.add_argument("--jobs", type=int, default=1, choices=range(1, 5))
    parser.add_argument("--compile-timeout", type=int, default=180)
    parser.add_argument("--run-timeout", type=int, default=180)
    options = parser.parse_args()
    if options.compile_timeout <= 0 or options.run_timeout <= 0:
        parser.error("timeouts must be positive")
    root = Path(__file__).resolve().parent
    expected = set(PORTABLE) | set(NATIVE_ONLY)
    found = {path.stem for path in root.glob("test_*.cpp")}
    requested = set(options.only) if options.only else set(PORTABLE)
    full = options.only is None
    missing = (expected if full else requested) - found
    unclassified = found - expected
    if missing or unclassified:
        print(json.dumps({"status": "FAIL", "missing": sorted(missing),
                          "unclassified": sorted(unclassified)}))
        return 1
    names = [name for name in PORTABLE if name in requested]
    with tempfile.TemporaryDirectory(prefix="smart-tempo-v3-tests-") as temp:
        with concurrent.futures.ThreadPoolExecutor(max_workers=options.jobs) as pool:
            results = list(pool.map(lambda name: run_test(name, root, Path(temp), options), names))
    for result in results:
        print(json.dumps(result, ensure_ascii=False))
    passed = sum(result["status"] == "PASS" for result in results)
    print(json.dumps({"scope": "FULL_PORTABLE" if full else "PARTIAL_PORTABLE",
                      "status": "PASS" if passed == len(names) else "FAIL",
                      "compiler": options.cxx, "sanitizers": options.sanitize,
                      "passed": passed, "executed": len(names),
                      "assertions_passed": sum(result.get("assertions") or 0
                                               for result in results if result["status"] == "PASS"),
                      "portable_total": len(PORTABLE), "native": "NOT_RUN"}))
    return 0 if passed == len(names) else 1


if __name__ == "__main__":
    raise SystemExit(main())
