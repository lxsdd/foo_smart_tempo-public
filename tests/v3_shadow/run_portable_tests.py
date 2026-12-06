#!/usr/bin/env python3
"""Isolated v3 development regressions; not native foobar qualification.

Run from a complete reviewed source checkout. No audio corpus, binary upload,
reference manifest or production component build is involved.
"""
import argparse
import concurrent.futures
import json
from pathlib import Path
import subprocess
import tempfile


PORTABLE = (
    "test_accent_context", "test_board_integrity", "test_capture_integrity", "test_capture_ownership", "test_contract", "test_contract_integrity",
    "test_core_consolidation", "test_digest_receipt", "test_feature_contract", "test_feature_work", "test_features", "test_fft_plan",
    "test_fixture_path_policy", "test_fusion", "test_guarded_fixture",
    "test_hierarchy", "test_metric_observed_flat", "test_multiview",
    "test_native_capture", "test_phase_path", "test_probe_fixture_contract",
    "test_probe_start", "test_quality", "test_relation_time", "test_section",
    "test_section_capture", "test_section_context", "test_shadow",
    "test_shadow_probe_request", "test_slower_metric",
    "test_tempo_stats_work", "test_track_phase_continuity", "test_tracking", "test_tracking_integrity",
    "test_work_checkpoint",
)
NATIVE_ONLY = ("test_windows_fixture_lease",)


def run_command(command, timeout):
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                errors="replace", timeout=timeout, check=False)
        output = result.stdout + result.stderr
        return ("PASS" if result.returncode == 0 else "FAIL", output)
    except subprocess.TimeoutExpired:
        return "TIMEOUT", "command exceeded configured timeout"
    except OSError as error:
        return "ERROR", str(error)


def run_test(name, root, work, options):
    binary = work / (name + ".exe")
    flags = ["-std=c++17", "-Wall", "-Wextra", "-Wpedantic", "-Werror"]
    if options.sanitize:
        flags += ["-O1", "-fsanitize=address,undefined",
                  "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
    else:
        flags += ["-O2"]
    status, output = run_command(
        [options.cxx, *flags, str(root / (name + ".cpp")), "-o", str(binary)],
        options.compile_timeout)
    if status != "PASS":
        return {"test": name, "stage": "compile", "status": status,
                "detail": output[-8000:]}
    status, output = run_command([str(binary)], options.run_timeout)
    return {"test": name, "stage": "run", "status": status,
            "detail": output.strip().splitlines()[-1] if status == "PASS" and output.strip()
            else output[-8000:]}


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
    full = requested == set(PORTABLE)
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
                      "portable_total": len(PORTABLE), "native": "NOT_RUN"}))
    return 0 if passed == len(names) else 1


if __name__ == "__main__":
    raise SystemExit(main())
