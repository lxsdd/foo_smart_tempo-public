#!/usr/bin/env python3
"""Stage only the exact frozen Legacy read-only input/trace seam in disposable CI."""
from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path
import subprocess

FROZEN_LEGACY_SHA = "6b7c5445225707848b1fb42bd0bcb89bc04f4e33"
FROZEN_SRC_TREE = "e858e132a5f29aef8a5b03df4d011625633fd83a"
RECEIVER_SRC_TREE = "494d9ba129fd827abed404f6489231284505674d"
PINS = {
    "src/foo_smart_tempo/modern_bpm_analyzer.cpp": "41f9381c89d24c2d9f78e72f546d5b34fe6066c5",
    "tests/ci_pipeline_trace.h": "02b85cb90b48d5622e36e09a336ee0d939c9b99c",
    "src/foo_smart_tempo/foo_smart_tempo.vcxproj": "0075dbfa4ee301c7adbc19f5632946323cad7451",
}
TRANSFORMS = (
    ("src/foo_smart_tempo/modern_bpm_analyzer.cpp", "#include \"stdafx.h\"\n", "#include \"stdafx.h\"\n#include <winsock2.h>\n#include \"../../tests/v3_qualification/legacy_comparator_input.hpp\"\n"),
    ("src/foo_smart_tempo/modern_bpm_analyzer.cpp", "  input_helper input_file;\n  service_ptr_t<file> file_svc;\n  try {\n    input_file.open(file_svc, track, 0, p_abort, false, false);", "  smart_tempo::legacy_comparator::ReadOnlyInput input_file;\n  try {\n    input_file.open(p_abort);"),
    ("src/foo_smart_tempo/modern_bpm_analyzer.cpp", "  const double trackLength = track->get_length();", "  const double trackLength = input_file.length();"),
    ("src/foo_smart_tempo/modern_bpm_analyzer.cpp", "  return finalBpm;\n}\n\nvoid ModernBpmAnalyzer::reset_runtime_stats()", "  input_file.finish();\n  return finalBpm;\n}\n\nvoid ModernBpmAnalyzer::reset_runtime_stats()"),
    ("tests/ci_pipeline_trace.h", "inline std::wstring permitted_fixture() {\n  if (env(L\"GITHUB_ACTIONS\") != L\"true\") return {};\n  std::wstring root = env(L\"RUNNER_TEMP\");\n  const std::wstring fixture = env(L\"SMART_TEMPO_CI_FIXTURE\");\n  if (root.empty() || root.back() == L'/' || root.back() == L'\\\\' ||\n      fixture.empty()) return {};\n  root += L\"\\\\\";\n  if (fixture.size() <= root.size() ||\n      _wcsnicmp(root.c_str(), fixture.c_str(), root.size()) != 0) return {};\n  if (!smart_tempo::ci_fixture::permitted(fixture, root)) return {};\n  return fixture;\n}\n\n", "inline std::wstring permitted_fixture() {\n  return smart_tempo::legacy_comparator::permitted_fixture();\n}\n\n"),
    ("tests/ci_pipeline_trace.h", "inline bool trace_reject(const std::wstring& fixture, unsigned line) {\n  if (fixture.empty()) return false;\n  const std::wstring output = fixture + L\".pipeline.reject\";\n  HANDLE h = CreateFileW(output.c_str(), GENERIC_WRITE, 0, nullptr,\n                         CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);\n  if (h != INVALID_HANDLE_VALUE) {\n    const std::string marker = \"SMART_TEMPO_CI_TRACE_REJECT_LINE=\" +\n                               std::to_string(line) + \"\\n\";\n    DWORD wrote = 0;\n    (void)WriteFile(h, marker.data(), static_cast<DWORD>(marker.size()),\n                    &wrote, nullptr);\n    CloseHandle(h);\n  }\n  return false;\n}\n\n", "inline bool trace_reject(const std::wstring& fixture, unsigned line) {\n  return smart_tempo::legacy_comparator::reject_trace(fixture,line);\n}\n\n"),
    ("tests/ci_pipeline_trace.h", "  const std::wstring output = fixture + L\".pipeline.jsonl\";\n  HANDLE h = CreateFileW(output.c_str(), GENERIC_WRITE, 0, nullptr,\n                         CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);\n  if (h == INVALID_HANDLE_VALUE) return reject(__LINE__);\n  DWORD wrote = 0;\n  const BOOL ok = WriteFile(h, out.lines.data(),\n                            static_cast<DWORD>(out.lines.size()), &wrote, nullptr);\n  CloseHandle(h);\n  if (!ok || wrote != out.lines.size()) {\n    DeleteFileW(output.c_str());\n    return reject(__LINE__);\n  }\n  return true;", "  return smart_tempo::legacy_comparator::store_trace(fixture,std::move(out.lines));"),
    ("src/foo_smart_tempo/foo_smart_tempo.vcxproj", "  <Target Name=\"ValidateSmartTempoV3SyntheticShadow\"", "  <ItemDefinitionGroup Condition=\"'$(SmartTempoV3LegacyComparator)'=='true'\">\n    <ClCompile>\n      <PreprocessorDefinitions>SMART_TEMPO_CI_ORACLE_PROBE;SMART_TEMPO_V3_SYNTHETIC_SHADOW;SMART_TEMPO_V3_LEGACY_COMPARATOR;%(PreprocessorDefinitions)</PreprocessorDefinitions>\n    </ClCompile>\n  </ItemDefinitionGroup>\n  <Target Name=\"ValidateLegacyComparator\" BeforeTargets=\"PrepareForBuild\" Condition=\"'$(SmartTempoV3LegacyComparator)'=='true'\">\n    <Error Condition=\"'$(SmartTempoV3SyntheticShadow)'!='true' Or '$(SmartTempoCIRuntimeProbe)'=='true'\" Text=\"Legacy comparator requires isolated v3 host probe, never the legacy UI probe.\" />\n  </Target>\n  <Target Name=\"ValidateSmartTempoV3SyntheticShadow\""),
    ("tests/ci_pipeline_trace.h", "  if (actualFullBoardObject)\n    selected_policy_pointer.push_back(policy_ids[policyPointer.index]);\n  else if (actualSupplementalObject)\n    selected_policy_pointer = supplemental_id;", "  if (actualFullBoardObject)\n    selected_policy_pointer.push_back(policy_ids[policyPointer.index]);\n  else if (actualSupplementalObject)\n    selected_policy_pointer = supplemental_id;\n  // Initial FullBoard reference remains in its original independent fields.\n  // Capture the actually selected object index, never derive it by BPM.\n  smart_tempo::legacy_comparator::observe_terminal_policy(\n      actualFullBoardObject ? 1 : actualSupplementalObject ? 2 : 0,\n      actualFullBoardObject ? static_cast<int>(policyPointer.index) :\n          actualSupplementalObject ? 0 : -1,\n      actualFullBoardObject ? fullboard[policyPointer.index].bpm :\n          actualSupplementalObject ? supplemental_bpm : 0.0);"),
)

def blob_id(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def prepare(originals):
    if set(originals) != set(PINS):
        raise ValueError("exact comparator source inventory required")
    staged = {}
    for path, data in originals.items():
        if blob_id(data) != PINS[path]:
            raise ValueError("frozen comparator blob drift: " + path)
        staged[path] = data.decode("utf-8")
    for path, before, after in TRANSFORMS:
        if staged[path].count(before) != 1:
            raise ValueError("nonunique comparator seam: " + path)
        staged[path] = staged[path].replace(before, after, 1)
    reverse = dict(staged)
    for path, before, after in reversed(TRANSFORMS):
        if reverse[path].count(after) != 1:
            raise ValueError("non-reversible comparator seam: " + path)
        reverse[path] = reverse[path].replace(after, before, 1)
    if any(reverse[path].encode("utf-8") != data for path, data in originals.items()):
        raise ValueError("comparator algorithm inverse differs from frozen source")
    return {path: value.encode("utf-8") for path, value in staged.items()}

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])

def read_originals(root):
    if git(root, "rev-parse", "HEAD:src").decode().strip() != RECEIVER_SRC_TREE:
        raise ValueError("receiver production source tree differs from frozen Legacy except known project overlay")
    return {path: git(root, "show", "HEAD:" + path) for path in PINS}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    originals = read_originals(root)
    staged = prepare(originals)
    if args.apply:
        if os.environ.get("GITHUB_ACTIONS") != "true" or not os.environ.get("RUNNER_TEMP"):
            raise ValueError("disposable CI required for comparator overlay")
        if Path(os.environ["GITHUB_WORKSPACE"]).resolve() != root:
            raise ValueError("exact CI checkout required")
        if git(root, "rev-parse", "HEAD").decode().strip() != os.environ["GITHUB_SHA"]:
            raise ValueError("CI source SHA mismatch")
        if git(root, "diff", "--name-only", "HEAD", "--", *PINS):
            raise ValueError("comparator source must be pristine before staging")
        for path, data in staged.items():
            (root / path).write_bytes(data)
            if (root / path).read_bytes() != data:
                raise ValueError("comparator overlay readback mismatch")
            print("SMART_TEMPO_LEGACY_OVERLAY_SHA256=" + hashlib.sha256(data).hexdigest())
    print("SMART_TEMPO_LEGACY_FROZEN_SEAM=PASS")

if __name__ == "__main__":
    main()
