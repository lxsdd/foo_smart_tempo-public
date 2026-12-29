#pragma once
#ifndef SMART_TEMPO_CI_ORACLE_PROBE
#error "CI-only Smart Tempo pipeline observer must not be included in production"
#endif

// Public, disposable, synthetic-host tracing ONLY. No file names, audio,
// genres, tags, aliases as free text, or owner data are serialized.
// This is an observational pool-lineage trace, NOT a claim that every
// collapsed candidate passed every selector's internal eligibility gate.
#include <Windows.h>
#include "ci_fixture_allowlist.h"
#include <Psapi.h>
#include <wincrypt.h>
#pragma comment(lib, "Advapi32.lib")
#pragma comment(lib, "Psapi.lib")
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cwchar>
#include <cstdio>
#include <cstring>
#include <span>
#include <string>
#include <utility>
#include <vector>

namespace smart_tempo::ci_pipeline_trace {
inline std::wstring env(const wchar_t* name) {
  wchar_t buffer[32768] = {};
  const DWORD n = GetEnvironmentVariableW(name, buffer, 32768);
  return n > 0 && n < 32768 ? std::wstring(buffer, n) : L"";
}

inline std::wstring permitted_fixture() {
  if (env(L"GITHUB_ACTIONS") != L"true") return {};
  std::wstring root = env(L"RUNNER_TEMP");
  const std::wstring fixture = env(L"SMART_TEMPO_CI_FIXTURE");
  if (root.empty() || root.back() == L'/' || root.back() == L'\\' ||
      fixture.empty()) return {};
  root += L"\\";
  if (fixture.size() <= root.size() ||
      _wcsnicmp(root.c_str(), fixture.c_str(), root.size()) != 0) return {};
  if (!smart_tempo::ci_fixture::permitted(fixture, root)) return {};
  return fixture;
}

// Alias expansion can legitimately produce BPM outside the production rail.
// Only final accepted BPM is constrained by the 40..220 production decision.
inline bool finite_bpm(double bpm) { return std::isfinite(bpm) && bpm >= 0.0 && bpm <= 2000.0; }
inline std::string safe_num(double value) {
  // Callers must validate all numeric evidence, never silently map NaN to 0.
  return std::to_string(value);
}
inline std::string ci_run_id() {
  const auto run = env(L"GITHUB_RUN_ID");
  if (run.empty() || run.size() > 32) return {};
  uint64_t hash = UINT64_C(14695981039346656037);
  for (wchar_t c : run) {
    if (c < L'0' || c > L'9') return {};
    hash = (hash ^ static_cast<uint64_t>(c)) * UINT64_C(1099511628211);
  }
  hash = (hash ^ GetCurrentProcessId()) * UINT64_C(1099511628211);
  hash = (hash ^ GetCurrentThreadId()) * UINT64_C(1099511628211);
  char digits[17] = {};
  std::snprintf(digits, sizeof(digits), "%016llx",
                static_cast<unsigned long long>(hash));
  return std::string(digits);
}

// Only actual decoded source/analysis frames, never audio samples or paths.
// Captured in the CI-only analyzer loop after resampler flush.
struct WindowObservation {
  std::size_t pass_index = 0;
  std::size_t pass_total = 0;
  double start_sec = 0.0;
  std::size_t requested_frames = 0;
  std::size_t decoded_frames = 0;
  std::size_t analysis_frames = 0;
  unsigned source_rate_hz = 0;
  unsigned analysis_rate_hz = 0;
  // CI-only numeric planned pass and actual seek-call receipt.
  double known_length_sec = 0.0;
  double planned_window_sec = 0.0;
  double offset_pct = 0.0;
  double seek_target_sec = 0.0;
  unsigned can_seek = 0;
  unsigned seek_invoked = 0;
  unsigned seek_returned = 0;
};

// The native MIR evaluator's own first-return reason per actually executed
// segment. No waveform, metadata, filename or reference BPM is retained.
struct MirSegmentObservation {
  std::size_t segment_index = 0;
  std::size_t odf_peak_count = 0;
  std::size_t top_k_count = 0;
  double bpm = 0.0;
  double score = 0.0;
  bool candidate = false;
  bool aggregated = false;
  const char* reason = "not_evaluated";
};
inline bool permitted_mir_segment_reason(const char* reason) noexcept {
  if (!reason) return false;
  constexpr const char* known[] = {
      "invalid_input", "insufficient_odf", "insufficient_onsets",
      "single_event", "no_loop_hypotheses", "ambiguous_tatum_fit",
      "missing_bar_division", "audacity_mir_full",
      "audacity_mir_full_below_threshold"};
  for (const auto* item : known)
    if (std::strcmp(item, reason) == 0) return true;
  return false;
}
// Real native MIR source-supply, numeric and CI-only.
struct MirSourceSupplyObservation {
  std::vector<MirSegmentObservation> segments;
  std::size_t segments_evaluated = 0;
  std::size_t segment_results = 0;
  std::size_t topk_rows_seen = 0;
  std::size_t topk_add_calls = 0;
  std::size_t topk_new_raw = 0;
  std::size_t family_rank_rows = 0;
  std::size_t alias_add_calls = 0;
  std::size_t alias_new_raw = 0;
  std::size_t continuous_add_calls = 0;
  std::size_t continuous_new_raw = 0;
};

// Process-scoped measurements, not attributed per-thread CPU/RSS.
struct ProcessResourceObservation {
  bool valid = false;
  double wall_seconds = 0.0;
  double process_cpu_seconds = 0.0;
  std::size_t process_peak_rss_before = 0;
  std::size_t process_peak_rss_after = 0;
  std::size_t process_working_set_after = 0;
};
struct ProcessResourceStart {
  std::chrono::steady_clock::time_point started{};
  uint64_t process_cpu_ticks = 0;
  std::size_t peak_rss_bytes = 0;
  bool valid = false;
};
inline uint64_t process_cpu_filetime(const FILETIME& a, const FILETIME& b) noexcept {
  ULARGE_INTEGER x{}, y{};
  x.LowPart = a.dwLowDateTime; x.HighPart = a.dwHighDateTime;
  y.LowPart = b.dwLowDateTime; y.HighPart = b.dwHighDateTime;
  return x.QuadPart + y.QuadPart;
}
inline ProcessResourceStart begin_process_resource_observation() noexcept {
  ProcessResourceStart out;
  out.started = std::chrono::steady_clock::now();
  FILETIME created{}, exited{}, kernel{}, user{};
  PROCESS_MEMORY_COUNTERS counters{};
  counters.cb = sizeof(counters);
  if (!GetProcessTimes(GetCurrentProcess(), &created, &exited, &kernel, &user) ||
      !GetProcessMemoryInfo(GetCurrentProcess(), &counters, sizeof(counters)))
    return out;
  out.process_cpu_ticks = process_cpu_filetime(kernel, user);
  out.peak_rss_bytes = counters.PeakWorkingSetSize;
  out.valid = true;
  return out;
}
inline ProcessResourceObservation end_process_resource_observation(
    const ProcessResourceStart& start) noexcept {
  ProcessResourceObservation out;
  if (!start.valid) return out;
  const auto ended = std::chrono::steady_clock::now();
  FILETIME created{}, exited{}, kernel{}, user{};
  PROCESS_MEMORY_COUNTERS counters{};
  counters.cb = sizeof(counters);
  if (!GetProcessTimes(GetCurrentProcess(), &created, &exited, &kernel, &user) ||
      !GetProcessMemoryInfo(GetCurrentProcess(), &counters, sizeof(counters)))
    return out;
  const uint64_t ticks = process_cpu_filetime(kernel, user);
  if (ticks < start.process_cpu_ticks ||
      counters.PeakWorkingSetSize < start.peak_rss_bytes ||
      counters.PeakWorkingSetSize < counters.WorkingSetSize)
    return out;
  out.wall_seconds = std::chrono::duration<double>(ended-start.started).count();
  out.process_cpu_seconds =
      static_cast<double>(ticks-start.process_cpu_ticks) / 10000000.0;
  out.process_peak_rss_before = start.peak_rss_bytes;
  out.process_peak_rss_after = counters.PeakWorkingSetSize;
  out.process_working_set_after = counters.WorkingSetSize;
  out.valid = std::isfinite(out.wall_seconds) && out.wall_seconds > 0.0 &&
              std::isfinite(out.process_cpu_seconds) &&
              out.process_cpu_seconds >= 0.0;
  return out;
}

inline std::string fixture_sha256(const std::wstring& path) {
  HANDLE file = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr,
                            OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
  if (file == INVALID_HANDLE_VALUE) return {};
  HCRYPTPROV provider = 0;
  HCRYPTHASH hash = 0;
  bool ok = CryptAcquireContextW(&provider, nullptr, nullptr, PROV_RSA_AES,
                                 CRYPT_VERIFYCONTEXT) != 0;
  if (ok) ok = CryptCreateHash(provider, CALG_SHA_256, 0, 0, &hash) != 0;
  std::array<BYTE, 65536> buffer{};
  while (ok) {
    DWORD count = 0;
    if (!ReadFile(file, buffer.data(), static_cast<DWORD>(buffer.size()),
                  &count, nullptr)) { ok = false; break; }
    if (!count) break;
    if (!CryptHashData(hash, buffer.data(), count, 0)) { ok = false; break; }
  }
  std::array<BYTE, 32> digest{};
  DWORD size = static_cast<DWORD>(digest.size());
  if (ok) ok = CryptGetHashParam(hash, HP_HASHVAL, digest.data(), &size, 0) != 0 &&
               size == digest.size();
  if (hash) CryptDestroyHash(hash);
  if (provider) CryptReleaseContext(provider, 0);
  CloseHandle(file);
  if (!ok) return {};
  constexpr char digits[] = "0123456789abcdef";
  std::string result;
  result.reserve(64);
  for (BYTE byte : digest) {
    result.push_back(digits[byte >> 4]);
    result.push_back(digits[byte & 15]);
  }
  return result;
}

struct EventWriter {
  std::string run_id;
  explicit EventWriter(std::string id) : run_id(std::move(id)) {}
  std::string lines;
  std::size_t sequence = 0;
  std::size_t next_id = 0;
  std::string create_id() { return "c" + std::to_string(next_id++); }
  void push(const char* stage, const char* outcome, const char* reason,
            const std::string& id, const std::vector<std::string>& parents,
            double bpm, double score, double support) {
    lines += "{\"schema\":\"smart_tempo_source_decision_trace_v1\",";
    lines += "\"analysis_id\":\"" + run_id + "\",\"sequence\":" + std::to_string(sequence++);
    lines += ",\"stage\":\"" + std::string(stage) + "\",\"outcome\":\"" +
             std::string(outcome) + "\",\"reason_code\":\"" + std::string(reason) + "\"";
    lines += ",\"candidate_id\":" + (id.empty() ? "null" : "\"" + id + "\"");
    lines += ",\"parent_candidate_ids\":[";
    for (std::size_t i = 0; i < parents.size(); ++i) {
      if (i) lines += ",";
      lines += "\"" + parents[i] + "\"";
    }
    lines += "],\"metrics\":{\"bpm\":" + safe_num(bpm);
    lines += ",\"score\":" + safe_num(score);
    lines += ",\"support\":" + safe_num(support) + "}}\n";
  }
  void push_supplemental_gate(
      const char* reason, const std::string& id, double bpm, double score,
      double support, const std::vector<std::string>& parents,
      const std::vector<std::pair<const char*, double>>& evidence) {
    push("supplemental_diagnostic", "observed", reason, id, parents,
         bpm, score, support);
    for (const auto& [key, value] : evidence)
      lines.insert(lines.size() - 3,
                   ",\"" + std::string(key) + "\":" + safe_num(value));
  }
  void push_resource(const ProcessResourceObservation& r, const std::string& fixture_hash) {
    push("resource_usage", "observed", "process_resource_snapshot",
         "", {}, 0.0, 0.0, 0.0);
    lines.insert(lines.size() - 3,
        ",\"wall_seconds\":" + safe_num(r.wall_seconds) +
        ",\"process_cpu_seconds\":" + safe_num(r.process_cpu_seconds) +
        ",\"process_peak_rss_before_bytes\":" + std::to_string(r.process_peak_rss_before) +
        ",\"process_peak_rss_after_bytes\":" + std::to_string(r.process_peak_rss_after) +
        ",\"process_working_set_after_bytes\":" + std::to_string(r.process_working_set_after));
    lines.insert(lines.size() - 2, ",\"fixture_sha256\":\"" + fixture_hash + "\"");
  }
  void push_window(const WindowObservation& w) {
    push("decode_window", "observed", "actual_decoded_extent",
         "", {}, 0.0, 0.0, 0.0);
    // Extend the just-emitted numeric-only metrics object, before its two
    // closing braces and newline. The writer never serializes identifiers.
    lines.insert(lines.size() - 3,
        ",\"pass_index\":" + std::to_string(w.pass_index) +
        ",\"pass_total\":" + std::to_string(w.pass_total) +
        ",\"start_sec\":" + safe_num(w.start_sec) +
        ",\"requested_frames\":" + std::to_string(w.requested_frames) +
        ",\"decoded_frames\":" + std::to_string(w.decoded_frames) +
        ",\"analysis_frames\":" + std::to_string(w.analysis_frames) +
        ",\"source_rate_hz\":" + std::to_string(w.source_rate_hz) +
        ",\"analysis_rate_hz\":" + std::to_string(w.analysis_rate_hz) +
        ",\"known_length_sec\":" + safe_num(w.known_length_sec) +
        ",\"planned_window_sec\":" + safe_num(w.planned_window_sec) +
        ",\"offset_pct\":" + safe_num(w.offset_pct) +
        ",\"seek_target_sec\":" + safe_num(w.seek_target_sec) +
        ",\"can_seek\":" + std::to_string(w.can_seek) +
        ",\"seek_invoked\":" + std::to_string(w.seek_invoked) +
        ",\"seek_returned\":" + std::to_string(w.seek_returned));
  }
};

#include "ci_manual_export_trace.h"

inline bool append_primary_veto_resolution(
    EventWriter& out,
    const std::vector<std::string>& cluster_ids,
    const std::vector<mir_pipeline::MirCandidate>& collapsed,
    std::span<const mir_pipeline::MirCiSelectorEvent> selectorEvents,
    std::size_t final_source_index) {
  if (cluster_ids.size() != collapsed.size() ||
      final_source_index > collapsed.size())
    return false;
  const auto is_branch_veto = [](const char* reason) noexcept {
    return reason &&
        (std::strcmp(reason, "low_upper_branch_veto") == 0 ||
         std::strcmp(reason, "low_continuous_branch_veto") == 0 ||
         std::strcmp(reason, "harmonic_rail_decisive_veto") == 0 ||
         std::strcmp(reason, "general_rail_decisive_veto") == 0);
  };
  for (const auto& event : selectorEvents) {
    if (!is_branch_veto(event.reason)) continue;
    if (event.raw || event.included || event.source_index >= collapsed.size() ||
        !std::isfinite(event.bpm) || !std::isfinite(event.score) ||
        std::abs(event.bpm - collapsed[event.source_index].bpm) >= 0.001)
      return false;
    if (std::strcmp(event.reason, "low_continuous_branch_veto") == 0 &&
        std::abs(event.score -
                 collapsed[event.source_index].continuous_score_ratio) >= 0.001)
      return false;
  }
  for (std::size_t i = 0; i < collapsed.size(); ++i) {
    const mir_pipeline::MirCiSelectorEvent* firstVeto = nullptr;
    std::size_t vetoPosition = 0;
    for (std::size_t j = 0; j < selectorEvents.size(); ++j) {
      const auto& event = selectorEvents[j];
      if (event.raw || event.included || event.source_index != i ||
          !is_branch_veto(event.reason))
        continue;
      if (firstVeto == nullptr) {
        firstVeto = &event;
        vetoPosition = j + 1;
      }
    }
    const bool finallySelected = i == final_source_index;
    out.push("primary_veto_resolution",
             finallySelected ? "selected" :
                 firstVeto != nullptr ? "excluded" : "observed",
             firstVeto != nullptr ? firstVeto->reason :
                 finallySelected ? "selected_without_native_decisive_veto" :
                                   "no_native_decisive_veto_observed",
             cluster_ids[i], {}, collapsed[i].bpm,
             firstVeto != nullptr ? firstVeto->score : 0.0,
             static_cast<double>(vetoPosition));
  }
  return true;
}

// CI-only failure witness: a bounded numeric source-line code, never media,
// paths, BPM values or raw diagnostic text. CREATE_NEW prevents stale masking.
inline bool trace_reject(const std::wstring& fixture, unsigned line) {
  if (fixture.empty()) return false;
  const std::wstring output = fixture + L".pipeline.reject";
  HANDLE h = CreateFileW(output.c_str(), GENERIC_WRITE, 0, nullptr,
                         CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
  if (h != INVALID_HANDLE_VALUE) {
    const std::string marker = "SMART_TEMPO_CI_TRACE_REJECT_LINE=" +
                               std::to_string(line) + "\n";
    DWORD wrote = 0;
    (void)WriteFile(h, marker.data(), static_cast<DWORD>(marker.size()),
                    &wrote, nullptr);
    CloseHandle(h);
  }
  return false;
}

inline bool record(
    const mir_pipeline::MirCandidateBoard& board,
    const std::vector<WindowObservation>& windows,
    const std::vector<mir_pipeline::MirCandidate>& collapsed,
    const std::vector<mir_pipeline::MirPolicyMeasuredCandidate>& fullboard,
    std::span<const mir_pipeline::MirCiSelectorEvent> selectorEvents,
    mir_pipeline::MirCiPolicyPointerSource policyPointer,
    const MirPrimarySelection& primary,
    const MirPolicyDecision& policy,
    double final_bpm, bool withheld, bool same_run_measured_witness,
    const char* applied_writer_reason, bool policy_runtime_enabled,
    std::span<const IBpmAnalyzer::MeasuredBpmCandidate> manual,
    bool manual_requested,
    const ProcessResourceObservation& resource,
    const MirSourceSupplyObservation& supply,
    const smart_tempo::HodgkinsonMaterialRiskLocalExactProbe* risk,
    const smart_tempo::HodgkinsonPartialBarAggregateShadow* partial,
    std::span<const smart_tempo::HodgkinsonPartialBarTopKExactCandidate> topK) {
  const std::wstring fixture = permitted_fixture();
  const auto run_id = ci_run_id();
  const auto reject = [&](unsigned line) { return trace_reject(fixture, line); };
  if (fixture.empty() || run_id.empty() || !resource.valid ||
      !std::isfinite(resource.wall_seconds) || resource.wall_seconds <= 0.0 ||
      resource.wall_seconds > 7200.0 ||
      !std::isfinite(resource.process_cpu_seconds) || resource.process_cpu_seconds < 0.0 ||
      resource.process_cpu_seconds > resource.wall_seconds * 256.0 + 1.0 ||
      resource.process_peak_rss_before == 0 ||
      resource.process_peak_rss_after < resource.process_peak_rss_before ||
      resource.process_peak_rss_after < resource.process_working_set_after ||
      !finite_bpm(final_bpm) || final_bpm > 220.0 ||
      (!withheld && final_bpm > 0.0 && !same_run_measured_witness))
    return reject(__LINE__);
  if (windows.empty() || windows.size() > 128 ||
      board.raw_candidates.size() > 4096 || collapsed.size() > 4096 ||
      selectorEvents.size() > 4096 || fullboard.size() > 4096 ||
      !mir_pipeline::mir_ci_policy_rail_trace_complete() ||
      mir_pipeline::mir_ci_policy_rail_events().size() != collapsed.size() ||
      collapsed.size() != primary.candidate_count)
    return reject(__LINE__);
  if (supply.segments_evaluated > windows.size() ||
      supply.segments.size() != supply.segments_evaluated ||
      supply.segment_results > supply.segments_evaluated ||
      supply.topk_add_calls > supply.topk_rows_seen ||
      supply.topk_new_raw > supply.topk_add_calls * 16 ||
      supply.alias_new_raw > supply.alias_add_calls ||
      supply.continuous_new_raw > supply.continuous_add_calls ||
      supply.family_rank_rows > 128 ||
      supply.topk_new_raw + supply.alias_new_raw + supply.continuous_new_raw !=
          board.raw_candidates.size() ||
      (supply.family_rank_rows == 0 &&
       (supply.alias_add_calls || supply.continuous_add_calls)))
    return reject(__LINE__);
  // The final diagnostic reason is read only AFTER the production writer
  // invariant. Never serialize arbitrary diagnostics or metadata.
  if (!applied_writer_reason) return reject(__LINE__);
  constexpr const char* allowed_writer_reasons[] = {
      "mir_primary", "mir_review_hold", "mir_no_candidate",
      "mir_writer_override", "mir_review_hold_release",
      "mir_local_exact_upgrade", "mir_writer_invariant_hold"};
  bool writer_reason_known = false;
  for (const auto* known : allowed_writer_reasons)
    writer_reason_known |= std::strcmp(applied_writer_reason, known) == 0;
  if (!writer_reason_known) return reject(__LINE__);
  EventWriter out(run_id);
  const auto initialFullboard =
      mir_pipeline::mir_ci_policy_initial_fullboard_source();
  const bool initialFullboardValid = initialFullboard.observed &&
      initialFullboard.in_fullboard && initialFullboard.index < fullboard.size() &&
      finite_bpm(initialFullboard.bpm) &&
      std::abs(initialFullboard.bpm - fullboard[initialFullboard.index].bpm) < 0.001;
  const double initialFullboardBpm =
      initialFullboardValid ? initialFullboard.bpm : 0.0;
  const double initialFullboardIndex =
      initialFullboardValid ? static_cast<double>(initialFullboard.index) : -1.0;
  std::vector<std::string> raw_ids, cluster_ids, policy_ids;
  raw_ids.reserve(board.raw_candidates.size());
  cluster_ids.reserve(collapsed.size());
  policy_ids.reserve(fullboard.size());
  // Fail closed on missing, reordered or physically impossible decoder extents.
  // Actual decoded frames may be shorter than requested at end-of-file.
  const std::size_t declaredPasses = windows.front().pass_total;
  const auto& firstWindow = windows.front();
  for (std::size_t i = 0; i < windows.size(); ++i) {
    const auto& w = windows[i];
    if (w.pass_index != i || w.pass_total != declaredPasses ||
        declaredPasses == 0 || declaredPasses > 128 ||
        !std::isfinite(w.start_sec) || w.start_sec < 0.0 ||
        w.start_sec > 86400.0 ||
        w.source_rate_hz < 8000 || w.source_rate_hz > 384000 ||
        w.analysis_rate_hz < 8000 || w.analysis_rate_hz > 48000 ||
        w.analysis_rate_hz > w.source_rate_hz ||
        w.source_rate_hz != firstWindow.source_rate_hz ||
        w.analysis_rate_hz != firstWindow.analysis_rate_hz ||
        w.requested_frames != firstWindow.requested_frames ||
        !std::isfinite(w.known_length_sec) || w.known_length_sec < 0.0 ||
        w.known_length_sec > 86400.0 ||
        !std::isfinite(w.planned_window_sec) || w.planned_window_sec <= 0.0 ||
        w.planned_window_sec > 600.0 ||
        !std::isfinite(w.offset_pct) || w.offset_pct < 0.0 ||
        w.offset_pct > 80.0 ||
        !std::isfinite(w.seek_target_sec) || w.seek_target_sec < 0.0 ||
        w.seek_target_sec > 86400.0 ||
        w.can_seek > 1 || w.seek_invoked > 1 || w.seek_returned > 1 ||
        w.seek_invoked != w.can_seek || w.seek_returned != w.seek_invoked ||
        (w.can_seek == 0 && declaredPasses != 1) ||
        std::abs(w.seek_target_sec -
                 (w.seek_invoked ? w.start_sec : 0.0)) > 0.000001 ||
        std::abs(w.planned_window_sec -
                 firstWindow.planned_window_sec) > 0.000001 ||
        std::abs(w.known_length_sec -
                 firstWindow.known_length_sec) > 0.000001 ||
        w.analysis_rate_hz != (std::min)(w.source_rate_hz, 48000u) ||
        w.requested_frames == 0 ||
        w.requested_frames > static_cast<std::size_t>(w.source_rate_hz) * 600 ||
        w.decoded_frames == 0 || w.decoded_frames > w.requested_frames ||
        w.analysis_frames == 0 ||
        (w.analysis_rate_hz == w.source_rate_hz &&
         w.analysis_frames != w.decoded_frames) ||
        (w.analysis_rate_hz < w.source_rate_hz &&
         std::abs(static_cast<double>(w.analysis_frames) / w.analysis_rate_hz -
                  static_cast<double>(w.decoded_frames) / w.source_rate_hz) > 0.25) ||
        static_cast<double>(w.analysis_frames) / w.analysis_rate_hz >
            static_cast<double>(w.decoded_frames) / w.source_rate_hz + 0.10 ||
        (i > 0 && w.start_sec < windows[i - 1].start_sec))
      return reject(__LINE__);
    out.push_window(w);
  }
  std::size_t segmentTopK = 0, segmentResults = 0;
  std::size_t previousSegment = 0;
  for (std::size_t i = 0; i < supply.segments.size(); ++i) {
    const auto& s = supply.segments[i];
    const bool late = std::strcmp(s.reason ? s.reason : "", "audacity_mir_full") == 0 ||
        std::strcmp(s.reason ? s.reason : "", "audacity_mir_full_below_threshold") == 0;
    if (!permitted_mir_segment_reason(s.reason) ||
        s.segment_index >= windows.size() ||
        (i && s.segment_index <= previousSegment) ||
        !finite_bpm(s.bpm) || !std::isfinite(s.score) ||
        s.score < 0.0 || s.score > 1.0 ||
        s.odf_peak_count > 10000000 || s.top_k_count > 5 ||
        (!late && (s.bpm != 0.0 || s.score != 0.0 ||
                   s.top_k_count != 0 || s.candidate || s.aggregated)) ||
        (late && (s.odf_peak_count < 3 ||
                  s.candidate != (std::strcmp(s.reason, "audacity_mir_full") == 0) ||
                  s.aggregated != (s.bpm > 0.0 || s.score > 0.0))) ||
        (std::strcmp(s.reason, "insufficient_onsets") == 0 &&
         s.odf_peak_count >= 3))
      return reject(__LINE__);
    previousSegment = s.segment_index;
    segmentTopK += s.top_k_count;
    segmentResults += s.aggregated ? 1 : 0;
    out.push("mir_segment", "observed", s.reason, "", {},
             s.bpm, s.score, 0.0);
    out.lines.insert(out.lines.size() - 3,
        ",\"segment_index\":" + std::to_string(s.segment_index) +
        ",\"odf_peak_count\":" + std::to_string(s.odf_peak_count) +
        ",\"top_k_count\":" + std::to_string(s.top_k_count) +
        ",\"candidate\":" + std::to_string(s.candidate ? 1 : 0) +
        ",\"aggregated\":" + std::to_string(s.aggregated ? 1 : 0));
  }
  if (segmentTopK != supply.topk_rows_seen ||
      segmentResults != supply.segment_results) return reject(__LINE__);
  for (const auto& raw : board.raw_candidates) {
    if (!finite_bpm(raw.bpm) || raw.bpm == 0.0 ||
        !std::isfinite(raw.score_sum) || !std::isfinite(raw.synthetic_support) ||
        !std::isfinite(raw.synthetic_winner_support) ||
        !std::isfinite(raw.best_combined_score))
      return reject(__LINE__);
    const auto id = out.create_id();
    raw_ids.push_back(id);
    const char* source = nullptr;
    switch (raw.ci_source_mask) {
      case 1: source = "raw_topk"; break;
      case 2: source = "raw_pulse_alias"; break;
      case 3: source = "raw_topk_pulse_alias"; break;
      case 4: source = "raw_continuous"; break;
      case 5: source = "raw_topk_continuous"; break;
      case 6: source = "raw_pulse_alias_continuous"; break;
      case 7: source = "raw_all_sources"; break;
      default: return reject(__LINE__);
    }
    out.push("candidate_create", "observed", source, id, {},
             raw.bpm, raw.score_sum, raw.synthetic_support);
    // Preserve the original measured source object, rather than attempting
    // to reconstruct the winning bridge tuple from coincident BPM values.
    out.lines.insert(out.lines.size() - 3,
        ",\"winner_support\":" + safe_num(raw.synthetic_winner_support) +
        ",\"best_combined_score\":" + safe_num(raw.best_combined_score) +
        ",\"rows\":" + std::to_string(raw.rows));
  }
  // Reproduce the ACTUAL first-match collapse partition, not a many-to-many
  // near-BPM join. A raw BPM can lie within 0.001 of TWO cluster centers,
  // but collapse_mir_candidates assigns it only to the first matching one.
  std::vector<std::vector<std::size_t>> raw_cluster_sources(collapsed.size());
  for (std::size_t raw_index = 0; raw_index < board.raw_candidates.size();
       ++raw_index) {
    std::size_t assigned = collapsed.size();
    for (std::size_t cluster_index = 0; cluster_index < collapsed.size();
         ++cluster_index) {
      if (std::abs(board.raw_candidates[raw_index].bpm -
                   collapsed[cluster_index].bpm) < 0.001) {
        assigned = cluster_index;
        break;
      }
    }
    if (assigned == collapsed.size()) return reject(__LINE__);
    raw_cluster_sources[assigned].push_back(raw_index);
  }
  for (std::size_t cluster_index = 0; cluster_index < collapsed.size();
       ++cluster_index) {
    const auto& cluster = collapsed[cluster_index];
    if (!finite_bpm(cluster.bpm) || cluster.bpm == 0.0 ||
        !std::isfinite(cluster.score_sum) || !std::isfinite(cluster.support) ||
        !std::isfinite(cluster.winner_support) ||
        !std::isfinite(cluster.best_combined_score))
      return reject(__LINE__);
    const auto& sources = raw_cluster_sources[cluster_index];
    if (sources.empty() || sources.size() > 128 ||
        board.raw_candidates[sources.front()].bpm != cluster.bpm)
      return reject(__LINE__);
    std::vector<std::string> parents;
    parents.reserve(sources.size());
    for (const auto raw_index : sources)
      parents.push_back(raw_ids[raw_index]);
    const auto id = out.create_id();
    cluster_ids.push_back(id);
    out.push("candidate_transform", "observed", "cluster_from_raw", id,
             parents, cluster.bpm, cluster.score_sum, cluster.support);
    out.lines.insert(out.lines.size() - 3,
        ",\"winner_support\":" + safe_num(cluster.winner_support) +
        ",\"best_combined_score\":" + safe_num(cluster.best_combined_score) +
        ",\"rows\":" + std::to_string(cluster.rows));
    out.push("primary_eligibility", "observed", "pool_only_gate_unresolved",
             id, {}, cluster.bpm, cluster.best_combined_score, cluster.support);
  }
  // Original CI-only Policy FullBoard rail verdict for every collapsed source.
  // Source-index order is authoritative; numerical BPM-nearest joins are not.
  const auto railEvents = mir_pipeline::mir_ci_policy_rail_events();
  for (std::size_t i = 0; i < collapsed.size(); ++i) {
    const auto& gate = railEvents[i];
    if (gate.source_index != i ||
        !finite_bpm(gate.source_bpm) || !finite_bpm(gate.resolved_bpm) ||
        std::abs(gate.source_bpm - collapsed[i].bpm) >= 0.001 ||
        gate.included != (gate.resolved_bpm >= 40.0 && gate.resolved_bpm <= 220.0))
      return reject(__LINE__);
    out.push("policy_filter", gate.included ? "included" : "excluded",
             gate.included ? "policy_rail_allowed" : "policy_rail_decisive_veto",
             cluster_ids[i], {}, gate.source_bpm, gate.resolved_bpm, 0.0);
  }
  // FullBoard is a filtered/reordered exact-BPM transform of collapsed
  // candidates. Each surviving source must occur at most once, even when
  // multiple transformed BPMs are numerically equal.
  std::vector<uint8_t> fullboard_source_seen(collapsed.size(), 0);
  std::vector<std::size_t> fullboard_cluster_index;
  fullboard_cluster_index.reserve(fullboard.size());
  for (const auto& candidate : fullboard) {
    if (!finite_bpm(candidate.bpm) || candidate.bpm == 0.0 ||
        !std::isfinite(candidate.local_exact_score) ||
        !std::isfinite(candidate.candidate.support))
      return reject(__LINE__);
    std::vector<std::string> parents;
    std::size_t cluster_source_index = collapsed.size();
    for (std::size_t i = 0; i < collapsed.size(); ++i) {
      if (std::abs(collapsed[i].bpm - candidate.cluster_bpm) < 0.001) {
        cluster_source_index = i;
        if (fullboard_source_seen[i] != 0) return reject(__LINE__);
        fullboard_source_seen[i] = 1;
        parents.push_back(cluster_ids[i]);
      }
    }
    if (parents.size() != 1 || cluster_source_index == collapsed.size()) return reject(__LINE__);
    fullboard_cluster_index.push_back(cluster_source_index);
    const auto id = out.create_id();
    policy_ids.push_back(id);
    out.push("policy_eligibility", "included",
             parents.empty() ? "full_board_origin_unknown" : "full_board_member",
             id, parents, candidate.bpm,
             candidate.local_exact_score, candidate.candidate.support);
  }
  // Exact selected supplemental object from the analysis-owned input objects.
  std::vector<std::string> supplemental_id;
  double supplemental_bpm = 0.0;
  double supplemental_score = 0.0;
  double supplemental_support = 0.0;
  const void* selected_supplemental_object = nullptr;
  const char* selected_supplemental_source = nullptr;
  if (policyPointer.kind != mir_pipeline::MirCiSupplementalKind::none) {
    if (!policyPointer.observed || policyPointer.in_fullboard ||
        policyPointer.object == nullptr) return reject(__LINE__);
    if (policyPointer.kind == mir_pipeline::MirCiSupplementalKind::material_risk &&
        risk != nullptr && policyPointer.object == risk) {
      selected_supplemental_source = "material_risk_source";
      supplemental_bpm = risk->best_bpm;
      supplemental_score = risk->best_score;
    } else if (policyPointer.kind ==
                   mir_pipeline::MirCiSupplementalKind::partial_bar_aggregate &&
               partial != nullptr && policyPointer.object == partial) {
      selected_supplemental_source = "partial_bar_aggregate_source";
      supplemental_bpm = partial->local_exact_bpm;
      supplemental_score = partial->score_sum;
    } else if (policyPointer.kind ==
                   mir_pipeline::MirCiSupplementalKind::partial_bar_topk) {
      for (const auto& candidate : topK) {
        if (policyPointer.object != &candidate) continue;
        selected_supplemental_source = "partial_bar_topk_source";
        supplemental_bpm = candidate.local_exact_bpm;
        supplemental_score = candidate.local_exact_score;
        supplemental_support = candidate.score_ratio_to_top;
        break;
      }
    }
    if (!selected_supplemental_source || !finite_bpm(supplemental_bpm) ||
        supplemental_bpm <= 0.0 || !std::isfinite(supplemental_score) ||
        !std::isfinite(supplemental_support) ||
        std::abs(supplemental_bpm - policyPointer.bpm) > 0.001)
      return reject(__LINE__);
    selected_supplemental_object = policyPointer.object;
  } else if (policyPointer.object != nullptr) return reject(__LINE__);
  // Observe every real analyzer-owned supplemental object, including objects
  // rejected before pointer selection. The decision remains untouched.
  std::vector<std::pair<const void*, std::string>> supplemental_diagnostics;
  const auto emit_partial_diagnostic = [&](
      const char* reason, const void* object, double coarseBpm,
      double localBpm, double localScore, double support,
      double rank1Support, double top5Support, double segmentSupport,
      std::size_t top5Hits, std::size_t totalSegments,
      double runnerRatio, double fullboardBpm, double familyRatio,
      double familyScoreRatio) {
    if (!finite_bpm(localBpm) || localBpm <= 0.0 ||
        !std::isfinite(localScore) || !std::isfinite(support)) return;
    const auto id = out.create_id();
    const double centerZ = policy.prior_spread_bpm > 0.0
        ? std::abs(localBpm - policy.prior_center_bpm) /
              policy.prior_spread_bpm
        : 0.0;
    std::vector<std::pair<const char*, double>> metrics = {
        {"coarse_bpm", coarseBpm}, {"current_bpm", policy.current_bpm},
        {"prior_center_bpm", policy.prior_center_bpm},
        {"prior_spread_bpm", policy.prior_spread_bpm},
        {"center_z", centerZ}, {"route_matched", policy.route_matched ? 1.0 : 0.0},
        {"generic_route", policy.generic_route ? 1.0 : 0.0},
        {"policy_fullboard_bpm", initialFullboardBpm},
        {"policy_fullboard_source_index", initialFullboardIndex},
        {"rank1_support", rank1Support}, {"top5_support", top5Support},
        {"segment_support", segmentSupport}, {"runner_up_ratio", runnerRatio},
        {"fullboard_bpm", fullboardBpm}, {"family_ratio", familyRatio},
        {"family_score_ratio", familyScoreRatio},
        {"comparison_gain", localScore - policy.current_local_exact_score},
        {"exact_coarse_delta", std::abs(localBpm - coarseBpm)},
        {"family_exact_coarse_delta_threshold",
         mir_pipeline::kMirPolicyPartialBarMaxExactCoarseDelta},
        {"family_runner_threshold", mir_pipeline::kMirPolicyPartialBarMaxRunnerRatio},
        {"family_center_z_threshold", mir_pipeline::kMirPolicyPartialBarMaxCenterZ},
        {"family_score_threshold", mir_pipeline::kMirPolicyPartialBarMinLocalExactScore},
        {"rank1_threshold", mir_pipeline::kMirPolicyPartialBarMinRank1Support},
        {"top5_threshold", mir_pipeline::kMirPolicyPartialBarMinTop5Support},
        {"segment_threshold", mir_pipeline::kMirPolicyPartialBarMinSegmentSupport},
        {"topk_relation_threshold", mir_pipeline::kMirPolicyPartialBarTopKRelationTolerance},
        {"topk_center_threshold", mir_pipeline::kMirPolicyPartialBarTopKRationalMaxCenterZ},
        {"topk_exact_score_threshold", mir_pipeline::kMirPolicyPartialBarTopKRationalMinExactScore},
        {"topk_score_ratio_threshold", mir_pipeline::kMirPolicyPartialBarTopKRationalMinScoreRatio},
        {"topk_exact_to_max_threshold", mir_pipeline::kMirPolicyPartialBarTopKRationalMinExactToMax},
        {"topk_candidate", std::strcmp(reason, "partial_bar_topk_source") == 0 ? 1.0 : 0.0},
        {"topk_relation_error",
         std::strcmp(reason, "partial_bar_topk_source") == 0 ? familyRatio : 0.0},
        {"topk_top5_hits", static_cast<double>(top5Hits)},
        {"topk_min_top5_hits_threshold",
         static_cast<double>(mir_pipeline::kMirPolicyPartialBarTopKMinTop5Hits)},
        {"topk_segment_threshold", mir_pipeline::kMirPolicyPartialBarTopKMinSegmentSupport},
        {"topk_center_path_center_threshold", mir_pipeline::kMirPolicyPartialBarTopKCenterMaxCenterZ},
        {"topk_center_path_exact_score_threshold", mir_pipeline::kMirPolicyPartialBarTopKCenterMinExactScore},
        {"topk_center_path_score_ratio_threshold", mir_pipeline::kMirPolicyPartialBarTopKCenterMinScoreRatio},
        {"topk_center_path_exact_to_max_threshold", mir_pipeline::kMirPolicyPartialBarTopKCenterMinExactToMax},
        {"topk_rational_gate", (std::strcmp(reason, "partial_bar_topk_source") == 0 &&
          policy.route_matched && !policy.generic_route &&
          policy.prior_center_bpm > 0.0 && policy.prior_spread_bpm > 0.0 &&
          totalSegments > 0 &&
          top5Hits >= mir_pipeline::kMirPolicyPartialBarTopKMinTop5Hits &&
          segmentSupport >= mir_pipeline::kMirPolicyPartialBarTopKMinSegmentSupport &&
          (std::strcmp(reason, "partial_bar_topk_source") == 0 ? familyRatio : 0.0) <= mir_pipeline::kMirPolicyPartialBarTopKRelationTolerance &&
          centerZ <= mir_pipeline::kMirPolicyPartialBarTopKRationalMaxCenterZ &&
          localScore >= mir_pipeline::kMirPolicyPartialBarTopKRationalMinExactScore &&
          support >= mir_pipeline::kMirPolicyPartialBarTopKRationalMinScoreRatio &&
          familyScoreRatio >= mir_pipeline::kMirPolicyPartialBarTopKRationalMinExactToMax)
              ? 1.0 : 0.0},
        {"topk_center_gate", (std::strcmp(reason, "partial_bar_topk_source") == 0 &&
          policy.route_matched && !policy.generic_route &&
          policy.prior_center_bpm > 0.0 && policy.prior_spread_bpm > 0.0 &&
          totalSegments > 0 &&
          top5Hits >= mir_pipeline::kMirPolicyPartialBarTopKMinTop5Hits &&
          segmentSupport >= mir_pipeline::kMirPolicyPartialBarTopKMinSegmentSupport &&
          centerZ <= mir_pipeline::kMirPolicyPartialBarTopKCenterMaxCenterZ &&
          localScore >= mir_pipeline::kMirPolicyPartialBarTopKCenterMinExactScore &&
          support >= mir_pipeline::kMirPolicyPartialBarTopKCenterMinScoreRatio &&
          familyScoreRatio >= mir_pipeline::kMirPolicyPartialBarTopKCenterMinExactToMax)
              ? 1.0 : 0.0},
        {"topk_gate", (std::strcmp(reason, "partial_bar_topk_source") == 0 &&
          ((policy.route_matched && !policy.generic_route &&
            policy.prior_center_bpm > 0.0 && policy.prior_spread_bpm > 0.0 &&
            totalSegments > 0 &&
            top5Hits >= mir_pipeline::kMirPolicyPartialBarTopKMinTop5Hits &&
            segmentSupport >= mir_pipeline::kMirPolicyPartialBarTopKMinSegmentSupport &&
            familyRatio <= mir_pipeline::kMirPolicyPartialBarTopKRelationTolerance &&
            centerZ <= mir_pipeline::kMirPolicyPartialBarTopKRationalMaxCenterZ &&
            localScore >= mir_pipeline::kMirPolicyPartialBarTopKRationalMinExactScore &&
            support >= mir_pipeline::kMirPolicyPartialBarTopKRationalMinScoreRatio &&
            familyScoreRatio >= mir_pipeline::kMirPolicyPartialBarTopKRationalMinExactToMax) ||
           (policy.route_matched && !policy.generic_route &&
            policy.prior_center_bpm > 0.0 && policy.prior_spread_bpm > 0.0 &&
            totalSegments > 0 &&
            top5Hits >= mir_pipeline::kMirPolicyPartialBarTopKMinTop5Hits &&
            segmentSupport >= mir_pipeline::kMirPolicyPartialBarTopKMinSegmentSupport &&
            centerZ <= mir_pipeline::kMirPolicyPartialBarTopKCenterMaxCenterZ &&
            localScore >= mir_pipeline::kMirPolicyPartialBarTopKCenterMinExactScore &&
            support >= mir_pipeline::kMirPolicyPartialBarTopKCenterMinScoreRatio &&
            familyScoreRatio >= mir_pipeline::kMirPolicyPartialBarTopKCenterMinExactToMax)))
              ? 1.0 : 0.0},
        {"exact_half_current_threshold", mir_pipeline::kMirPolicyPartialBarExactHalfMinCurrentBpm},
        {"exact_half_runner_threshold", mir_pipeline::kMirPolicyPartialBarExactHalfMaxRunnerRatio},
        {"exact_half_score_threshold", mir_pipeline::kMirPolicyPartialBarExactHalfMinLocalExactScore},
        {"exact_half_relation_delta_threshold",
         (std::max)(0.75, policy.current_bpm * 0.01)},
        {"family_gate", (policy.route_matched && !policy.generic_route &&
          policy.prior_center_bpm > 0.0 && policy.prior_spread_bpm > 0.0 &&
          segmentSupport > 0.0 &&
          std::abs(localBpm - coarseBpm) <=
              mir_pipeline::kMirPolicyPartialBarMaxExactCoarseDelta &&
          rank1Support >= mir_pipeline::kMirPolicyPartialBarMinRank1Support &&
          top5Support >= mir_pipeline::kMirPolicyPartialBarMinTop5Support &&
          segmentSupport >= mir_pipeline::kMirPolicyPartialBarMinSegmentSupport &&
          centerZ <= mir_pipeline::kMirPolicyPartialBarMaxCenterZ &&
          runnerRatio <= mir_pipeline::kMirPolicyPartialBarMaxRunnerRatio &&
          localScore >= mir_pipeline::kMirPolicyPartialBarMinLocalExactScore)
              ? 1.0 : 0.0},
        {"exact_half_current_gate", policy.current_bpm >=
              mir_pipeline::kMirPolicyPartialBarExactHalfMinCurrentBpm ? 1.0 : 0.0},
        {"exact_half_delta", std::abs(localBpm - policy.current_bpm * 0.5)},
        {"exact_half_relation_gate",
          std::abs(localBpm - policy.current_bpm * 0.5) <=
              (std::max)(0.75, policy.current_bpm * 0.01) ? 1.0 : 0.0},
        {"exact_half_rank1_gate", rank1Support >=
              mir_pipeline::kMirPolicyPartialBarMinRank1Support ? 1.0 : 0.0},
        {"exact_half_top5_gate", top5Support >=
              mir_pipeline::kMirPolicyPartialBarMinTop5Support ? 1.0 : 0.0},
        {"exact_half_segment_gate", segmentSupport >=
              mir_pipeline::kMirPolicyPartialBarMinSegmentSupport ? 1.0 : 0.0},
        {"exact_half_runner_gate", runnerRatio <=
              mir_pipeline::kMirPolicyPartialBarExactHalfMaxRunnerRatio ? 1.0 : 0.0},
        {"exact_half_score_gate", localScore >=
              mir_pipeline::kMirPolicyPartialBarExactHalfMinLocalExactScore ? 1.0 : 0.0}};
    out.push_supplemental_gate(reason, id, localBpm, localScore, support, {}, metrics);
    supplemental_diagnostics.emplace_back(object, id);
  };
  if (partial != nullptr && partial->candidate && partial->total_segment_count > 0 &&
      finite_bpm(partial->local_exact_bpm) && partial->local_exact_bpm > 0.0) {
    const double total = static_cast<double>(partial->total_segment_count);
    const double segment = static_cast<double>(partial->segment_count) / total;
    emit_partial_diagnostic("partial_bar_aggregate_source", partial,
        partial->coarse_bpm, partial->local_exact_bpm,
        partial->local_exact_score,
        static_cast<double>(partial->rank1_hits) / total,
        static_cast<double>(partial->rank1_hits) / total,
        static_cast<double>(partial->top5_hits) / total, segment,
        partial->top5_hits, partial->total_segment_count,
        partial->runner_up_score_ratio, 0.0,
        partial->runner_up_score_ratio,
        partial->local_exact_score / (std::max)(partial->score_sum, 1e-12));
  }
  for (const auto& candidate : topK) {
    if (candidate.total_segment_count == 0 ||
        !finite_bpm(candidate.local_exact_bpm) || candidate.local_exact_bpm <= 0.0)
      continue;
    const double total = static_cast<double>(candidate.total_segment_count);
    const double maximum = [&]() {
      double value = 0.0;
      for (const auto& row : topK) value = (std::max)(value, row.local_exact_score);
      return value;
    }();
    double relationError = 0.0;
    if (candidate.local_exact_bpm > 0.0 && candidate.fullboard_bpm > 0.0) {
      const double low = (std::min)(candidate.local_exact_bpm,
                                    candidate.fullboard_bpm);
      const double high = (std::max)(candidate.local_exact_bpm,
                                     candidate.fullboard_bpm);
      const double ratio = high / low;
      relationError = (std::min)({
          std::abs(ratio / (4.0 / 3.0) - 1.0),
          std::abs(ratio / 1.5 - 1.0), std::abs(ratio / 2.0 - 1.0)});
    }
    emit_partial_diagnostic("partial_bar_topk_source", &candidate,
        candidate.coarse_bpm, candidate.local_exact_bpm,
        candidate.local_exact_score, candidate.score_ratio_to_top,
        static_cast<double>(candidate.rank1_hits) / total,
        static_cast<double>(candidate.top5_hits) / total,
        static_cast<double>(candidate.segment_count) / total,
        candidate.top5_hits, candidate.total_segment_count,
        candidate.score_ratio_to_top, candidate.fullboard_bpm,
        relationError,
        maximum > 0.0 ? candidate.local_exact_score / maximum : 0.0);
  }
  if (selected_supplemental_object != nullptr) {
    const auto found = std::find_if(supplemental_diagnostics.begin(),
        supplemental_diagnostics.end(), [&](const auto& item) {
          return item.first == selected_supplemental_object;
        });
    if (found == supplemental_diagnostics.end()) return reject(__LINE__);
    const auto id = out.create_id();
    out.push("supplemental_candidate", "observed", selected_supplemental_source,
             id, {found->second}, supplemental_bpm, supplemental_score,
             supplemental_support);
    supplemental_id.push_back(id);
  }
  // Exactly one measured ingress per original RAW source, before all gates.
  std::size_t ingressCount = 0;
  bool selectorGateStarted = false;
  // Executed selector checks, not a fabricated ranking over the merged
  // manual-review pool. Provisional exclusions may be rescued by fallback.
  for (const auto& item : selectorEvents) {
    if (!finite_bpm(item.bpm) || item.bpm <= 0.0 ||
        !std::isfinite(item.score)) return reject(__LINE__);
    const std::size_t count = item.raw ? board.raw_candidates.size() : collapsed.size();
    const auto& ids = item.raw ? raw_ids : cluster_ids;
    if (item.source_index >= count) return reject(__LINE__);
    const double actualBpm = item.raw
        ? board.raw_candidates[item.source_index].bpm
        : collapsed[item.source_index].bpm;
    if (std::abs(actualBpm - item.bpm) >= 0.001) return reject(__LINE__);
    if (item.reason == nullptr) return reject(__LINE__);
    const bool ingressWitness =
        std::strcmp(item.reason, "raw_ingest_measured_witness") == 0;
    if (ingressWitness) {
      if (selectorGateStarted || !item.raw ||
          item.source_index != ingressCount ||
          ingressCount >= board.raw_candidates.size())
        return reject(__LINE__);
      const auto& rawSource = board.raw_candidates[ingressCount];
      if (item.score != rawSource.synthetic_support ||
          item.tie_metrics != std::array<double, 4>{
              rawSource.synthetic_winner_support, rawSource.score_sum,
              rawSource.best_combined_score,
              static_cast<double>(rawSource.rows)})
        return reject(__LINE__);
      ++ingressCount;
    } else {
      selectorGateStarted = true;
      if (ingressCount != board.raw_candidates.size())
        return reject(__LINE__);
    }
    // Compare each bridge event with the exact native source object.
    const bool bridgeRaw =
        std::strcmp(item.reason, "raw_terminal_selected") == 0;
    const bool bridgeCluster =
        std::strcmp(item.reason, "raw_cluster_resolved") == 0;
    if (bridgeRaw) {
      if (!item.raw) return reject(__LINE__);
      const auto& source = board.raw_candidates[item.source_index];
      if (item.score != source.synthetic_support ||
          item.tie_metrics != std::array<double, 4>{
              source.synthetic_winner_support, source.score_sum,
              source.best_combined_score, static_cast<double>(source.rows)})
        return reject(__LINE__);
    } else if (bridgeCluster) {
      if (item.raw) return reject(__LINE__);
      const auto& source = collapsed[item.source_index];
      if (item.score != source.support ||
          item.tie_metrics != std::array<double, 4>{
              source.winner_support, source.score_sum,
              source.best_combined_score, static_cast<double>(source.rows)})
        return reject(__LINE__);
    }
    // Source index is preserved from the ACTUAL executed selector vector:
    // same-BPM alias rows no longer collapse onto the first matching raw ID.
    const bool ranking = std::strcmp(item.reason, "raw_rank_scored") == 0 ||
                         std::strcmp(item.reason, "harmonic_rank_scored") == 0 ||
                         std::strcmp(item.reason, "low_rank_scored") == 0 ||
                         std::strcmp(item.reason, "low_continuous_rank_scored") == 0 ||
                         std::strcmp(item.reason, "general_baseline_rank_scored") == 0 ||
                         std::strcmp(item.reason, "general_alt_rank_scored") == 0 ||
                         std::strcmp(item.reason, "residual_high_rank_scored") == 0 ||
                         std::strcmp(item.reason, "residual_harmonic_rank_scored") == 0 ||
                         std::strcmp(item.reason, "harmonic_direct_rank_scored") == 0;
    const bool terminal = std::strncmp(item.reason, "terminal_", 9) == 0;
    const bool comparison = std::strstr(item.reason, "_compare_") != nullptr;
    out.push(terminal ? "primary_terminal" :
             ranking ? "primary_rank" :
             comparison ? "primary_compare" : "candidate_filter",
             terminal ? "selected" :
                 item.included ? "included" : "excluded",
             item.reason, ids[item.source_index], {}, item.bpm, item.score, 0.0);
    // Only the two native tie-based comparator families carry four ordered
    // tie fields. All fields are numeric and generated from executed C++.
    const bool lowEpisodeExpected =
        std::strcmp(item.reason, "low_rank_scored") == 0 ||
        std::strcmp(item.reason, "low_compare_won") == 0 ||
        std::strcmp(item.reason, "low_compare_lost") == 0;
    if (item.has_low_pool_epoch != lowEpisodeExpected ||
        (lowEpisodeExpected && (item.low_pool_epoch == 0 ||
                                item.low_pool_epoch > 128)) ||
        (!lowEpisodeExpected && item.low_pool_epoch != 0))
      return reject(__LINE__);
    if (lowEpisodeExpected)
      out.lines.insert(out.lines.size() - 3,
          ",\"low_pool_epoch\":" + std::to_string(item.low_pool_epoch));
    const bool continuousTieExpected = comparison &&
        std::strncmp(item.reason, "low_continuous_compare_",
                     sizeof("low_continuous_compare_") - 1) == 0;
    if (item.has_tie_metric_4 != continuousTieExpected ||
        (!continuousTieExpected && item.tie_metric_4 != 0.0))
      return reject(__LINE__);
    // Ingress has exactly four native measurements but is not a comparator.
    const bool tieExpected = ingressWitness || bridgeRaw || bridgeCluster ||
        (comparison &&
        (std::strncmp(item.reason, "raw_compare_", 12) == 0 ||
         std::strncmp(item.reason, "general_baseline_compare_", 25) == 0 ||
         std::strncmp(item.reason, "residual_harmonic_compare_",
                      sizeof("residual_harmonic_compare_") - 1) == 0 ||
         std::strncmp(item.reason, "harmonic_direct_compare_",
                      sizeof("harmonic_direct_compare_") - 1) == 0 ||
         continuousTieExpected));
    if (item.has_tie_metrics != tieExpected) return reject(__LINE__);
    if (tieExpected) {
      for (const double value : item.tie_metrics)
        if (!std::isfinite(value)) return reject(__LINE__);
      out.lines.insert(out.lines.size() - 3,
          ",\"tie_0\":" + safe_num(item.tie_metrics[0]) +
          ",\"tie_1\":" + safe_num(item.tie_metrics[1]) +
          ",\"tie_2\":" + safe_num(item.tie_metrics[2]) +
          ",\"tie_3\":" + safe_num(item.tie_metrics[3]));
      if (continuousTieExpected) {
        if (!std::isfinite(item.tie_metric_4)) return reject(__LINE__);
        out.lines.insert(out.lines.size() - 3,
            ",\"tie_4\":" + safe_num(item.tie_metric_4));
      }
    }
  }
  if (ingressCount != board.raw_candidates.size())
    return reject(__LINE__);
  // Exact original raw-winning pointer to first-match collapsed object.
  const mir_pipeline::MirCiSelectorEvent* rawBridge = nullptr;
  const mir_pipeline::MirCiSelectorEvent* clusterBridge = nullptr;
  std::size_t rawBridgePos = 0, clusterBridgePos = 0;
  for (std::size_t j = 0; j < selectorEvents.size(); ++j) {
    const auto& event = selectorEvents[j];
    if (std::strcmp(event.reason, "raw_terminal_selected") == 0) {
      if (rawBridge != nullptr) return reject(__LINE__);
      rawBridge = &event;
      rawBridgePos = j;
    } else if (std::strcmp(event.reason, "raw_cluster_resolved") == 0) {
      if (clusterBridge != nullptr) return reject(__LINE__);
      clusterBridge = &event;
      clusterBridgePos = j;
    }
  }
  if ((rawBridge == nullptr) != (clusterBridge == nullptr))
    return reject(__LINE__);
  if (rawBridge != nullptr) {
    if (!rawBridge->raw || clusterBridge->raw ||
        !rawBridge->included || !clusterBridge->included ||
        rawBridgePos + 1 != clusterBridgePos ||
        rawBridge->source_index >= board.raw_candidates.size() ||
        clusterBridge->source_index >= collapsed.size() ||
        std::abs(rawBridge->bpm - clusterBridge->bpm) >= 0.001)
      return reject(__LINE__);
    const auto& parents = raw_cluster_sources[clusterBridge->source_index];
    if (std::find(parents.begin(), parents.end(), rawBridge->source_index) ==
        parents.end()) return reject(__LINE__);
    bool laneTerminalMatches = false;
    for (std::size_t j = clusterBridgePos + 1; j < selectorEvents.size(); ++j)
      if (std::strcmp(selectorEvents[j].reason, "terminal_lane_choice") == 0) {
        if (laneTerminalMatches ||
            selectorEvents[j].source_index != clusterBridge->source_index)
          return reject(__LINE__);
        laneTerminalMatches = true;
      }
    if (!laneTerminalMatches) return reject(__LINE__);
  }
  // Every collapsed candidate receives a purely observational disposition.
  // A temporary filter veto may be reversed later: never label it terminal.
  std::vector<uint8_t> primary_observation(collapsed.size(), 0);
  std::size_t final_source_index = collapsed.size();
  for (const auto& item : selectorEvents) {
    if (item.raw || item.source_index >= collapsed.size()) continue;
    if (std::strcmp(item.reason, "terminal_final_choice") == 0) {
      if (final_source_index != collapsed.size()) return reject(__LINE__);
      final_source_index = item.source_index;
    } else if (std::strstr(item.reason, "_rank_scored") != nullptr) {
      primary_observation[item.source_index] = 2;
    } else if (primary_observation[item.source_index] < 1) {
      primary_observation[item.source_index] = 1;
    }
  }
  for (std::size_t i = 0; i < collapsed.size(); ++i) {
    const char* reason = i == final_source_index
        ? "selected_final_object"
        : primary_observation[i] == 2 ? "ranked_not_final"
        : primary_observation[i] == 1 ? "observed_not_ranked"
        : "no_cluster_observation";
    out.push("primary_disposition", "observed", reason, cluster_ids[i],
             {}, collapsed[i].bpm, 0.0, 0.0);
  }
  // CI-only actual first EXCLUSION for each collapsed source object.
  // This is intentionally not called a decisive veto: a later fallback,
  // comparator or terminal selection can still admit the same source.
  // The one-based selector-event index binds the emitted summary to the
  // executed native event chronology (including raw-lane events).
  for (std::size_t i = 0; i < collapsed.size(); ++i) {
    const mir_pipeline::MirCiSelectorEvent* first = nullptr;
    std::size_t first_position = 0;
    for (std::size_t j = 0; j < selectorEvents.size(); ++j) {
      const auto& event = selectorEvents[j];
      const bool filter = std::strncmp(event.reason, "terminal_", 9) != 0 &&
                          std::strstr(event.reason, "_rank_scored") == nullptr &&
                          std::strstr(event.reason, "_compare_") == nullptr;
      if (!event.raw && event.source_index == i && filter && !event.included) {
        first = &event;
        first_position = j + 1;
        break;
      }
    }
    out.push("primary_first_exclusion",
             first != nullptr ? "excluded" : "observed",
             first != nullptr ? first->reason : "no_native_exclusion_observed",
             cluster_ids[i], {}, collapsed[i].bpm,
             first != nullptr ? first->score : 0.0,
             static_cast<double>(first_position));
  }
  // Per-cluster reconciliation of native BRANCH-LOCAL decisive gates with
  // the final selected source. Residual rescue can still select a vetoed
  // branch source; this is not global candidate eligibility.
  if (!append_primary_veto_resolution(out, cluster_ids, collapsed,
                                      selectorEvents, final_source_index))
    return reject(__LINE__);
  // Complete event-indexed native veto ledger across all executed branches.
  // Vetoes are BRANCH-LOCAL; a later rescue can still select this source.
  std::size_t vetoLedgerCount = 0;
  for (std::size_t j = 0; j < selectorEvents.size(); ++j) {
    const auto& event = selectorEvents[j];
    if (event.included) continue;
    const bool veto =
        std::strcmp(event.reason, "raw_alias_decisive_veto") == 0 ||
        std::strcmp(event.reason, "raw_support_decisive_veto") == 0 ||
        std::strcmp(event.reason, "low_upper_branch_veto") == 0 ||
        std::strcmp(event.reason, "low_continuous_branch_veto") == 0 ||
        std::strcmp(event.reason, "harmonic_rail_decisive_veto") == 0 ||
        std::strcmp(event.reason, "general_rail_decisive_veto") == 0;
    if (!veto) continue;
    const auto& ids = event.raw ? raw_ids : cluster_ids;
    if (event.source_index >= ids.size()) return reject(__LINE__);
    out.push("primary_veto_ledger", "excluded", event.reason,
             ids[event.source_index], {}, event.bpm, event.score,
             static_cast<double>(j + 1));
    ++vetoLedgerCount;
  }
  if (!std::isfinite(primary.selected_local_exact_score) ||
      !std::isfinite(primary.support) ||
      !std::isfinite(policy.candidate_local_exact_score) ||
      !std::isfinite(policy.candidate_support))
    return reject(__LINE__);
  // Exact executed final-selector event, not a set of numerically equal BPMs.
  std::vector<std::string> primary_parent;
  for (const auto& item : selectorEvents) {
    if (std::strcmp(item.reason, "terminal_final_choice") == 0) {
      if (item.raw || item.source_index >= cluster_ids.size() ||
          !std::isfinite(item.bpm) || item.bpm <= 0.0)
        return reject(__LINE__);
      if (!primary_parent.empty()) return reject(__LINE__);
      // Native terminal event identifies the selected CLUSTER object.
      // The production local-exact step may subsequently refine its BPM
      // by <=0.80 without changing that source identity.
      const double clusterBpm = collapsed[item.source_index].bpm;
      const bool sameCluster = std::abs(clusterBpm - item.bpm) < 0.001 &&
          std::abs(primary.selected_cluster_bpm - clusterBpm) < 0.001;
      const bool unchanged = std::abs(primary.selected_bpm - clusterBpm) < 0.001;
      const bool exactRefinement =
          std::isfinite(primary.selected_local_exact_bpm) &&
          std::isfinite(primary.selected_local_exact_delta) &&
          std::abs(primary.selected_local_exact_delta) <= 0.80 &&
          std::abs(primary.selected_local_exact_bpm - clusterBpm -
                   primary.selected_local_exact_delta) < 0.001 &&
          std::abs(primary.selected_bpm - primary.selected_local_exact_bpm) < 0.001;
      if (!sameCluster || !(unchanged || exactRefinement))
        return reject(__LINE__);
      primary_parent.push_back(cluster_ids[item.source_index]);
    }
  }
  if (primary.selected_bpm > 0.0 && primary_parent.size() != 1)
    return reject(__LINE__);
  out.push("primary_select",
           primary.review_hold ? "review_hold" :
           primary.auto_candidate ? "selected" : "no_candidate",
           primary.review_hold ? "primary_review_hold" :
           primary.auto_candidate ? "primary_auto" : "primary_no_candidate",
           "", primary_parent, primary.selected_bpm,
           primary.selected_local_exact_score, primary.support);
  // The terminal's cluster BPM and the post-selector locally measured BPM
  // are separate, source-linked native values; never infer one from oracle.
  out.lines.insert(out.lines.size() - 3,
      ",\"cluster_bpm\":" + safe_num(primary.selected_cluster_bpm) +
      ",\"local_exact_bpm\":" + safe_num(primary.selected_local_exact_bpm) +
      ",\"local_exact_delta\":" + safe_num(primary.selected_local_exact_delta));
  // Native Primary hold causes: actual flags and prioritized original reason.
  // This is CI-only observation, not a Policy or manual-review inference.
  constexpr const char* allowed_primary_reasons[] = {
      "disabled", "empty_mir_primary_candidate_board",
      "selector_returned_no_candidate", "material_risk_review_hold",
      "high_family_conflict_review_hold", "soft_center_conflict_review_hold",
      "sparse_or_acapella_review_hold", "measured_candidate_primary",
      "invalid_primary_candidate"};
  bool primary_reason_known = false;
  for (const auto* known : allowed_primary_reasons)
    primary_reason_known |= std::strcmp(primary.reason, known) == 0;
  if (!primary_reason_known) return reject(__LINE__);
  out.push("primary_hold",
           primary.review_hold ? "review_hold" :
           primary.auto_candidate ? "selected" : "no_candidate",
           primary.reason, "", primary_parent, primary.selected_bpm,
           primary.support, primary.winner_support);
  out.lines.insert(out.lines.size() - 3,
      ",\"enabled\":" + std::to_string(static_cast<int>(primary.enabled)) +
      ",\"candidate\":" + std::to_string(static_cast<int>(primary.candidate)) +
      ",\"auto_candidate\":" + std::to_string(static_cast<int>(primary.auto_candidate)) +
      ",\"review_hold\":" + std::to_string(static_cast<int>(primary.review_hold)) +
      ",\"route_valid\":" + std::to_string(static_cast<int>(primary.route_valid)) +
      ",\"sparse_hold\":" + std::to_string(static_cast<int>(primary.sparse_acapella_review_hold)) +
      ",\"material_hold\":" + std::to_string(static_cast<int>(primary.material_risk_review_hold)) +
      ",\"high_family_hold\":" + std::to_string(static_cast<int>(primary.high_family_conflict_review_hold)) +
      ",\"soft_center_hold\":" + std::to_string(static_cast<int>(primary.soft_center_conflict_review_hold)));
  // Actual first-return chronology from the original ordered Policy helper.
  // This records stage entry/exit, not hidden nested predicate eligibility.
  const auto policyStages = mir_pipeline::mir_ci_policy_stage_path();
  if (!mir_pipeline::mir_ci_policy_stage_path_complete() ||
      policyStages.empty() || policyStages.size() > 4) return reject(__LINE__);
  constexpr const char* kPolicyStageTokens[] = {
      "qualification_terminal", "qualification_ready",
      "current_release_terminal", "current_release_continue",
      "hold_resolution_terminal", "hold_resolution_continue",
      "default_resolution_terminal"};
  for (const char* token : policyStages) {
    bool allowed = false;
    if (!token) return reject(__LINE__);
    for (const char* known : kPolicyStageTokens)
      allowed |= std::strcmp(token, known) == 0;
    if (!allowed) return reject(__LINE__);
    out.push("policy_stage_path", "observed", token, "", {},
             0.0, 0.0, 0.0);
  }
  // Exact nested first-return branch, distinct from stage chronology.
  const char* policyBranch = mir_pipeline::mir_ci_policy_branch_token();
  if (policyBranch == nullptr) return reject(__LINE__);
  out.push("policy_branch", "observed", policyBranch, "", {}, 0.0, 0.0, 0.0);
  // BPM proximity to a FullBoard row is not native chosen-object identity.
  // Report matching BPM multiplicity as a falsifiable *comparison*, not an
  // assertion that Policy selected that candidate pointer.
  std::vector<std::string> exact_policy_matches;
  if (policy.output_bpm > 0.0) {
    for (std::size_t i = 0; i < fullboard.size(); ++i) {
      if (std::abs(fullboard[i].bpm - policy.output_bpm) <= 0.001)
        exact_policy_matches.push_back(policy_ids[i]);
    }
  }
  const char* policySource = policy.output_bpm <= 0.0 ? "policy_no_output" :
      exact_policy_matches.size() == 1 ? "policy_one_same_bpm" :
      exact_policy_matches.empty() ? "policy_no_fullboard_match" :
                                     "policy_multiple_same_bpm";
  if (exact_policy_matches.size() > 128) return reject(__LINE__);
  out.push("policy_resolution", "observed", policySource, "",
           exact_policy_matches.size() == 1 ? exact_policy_matches :
                                             std::vector<std::string>{},
           policy.output_bpm,
           static_cast<double>(policy.writer_override_candidate),
           static_cast<double>(policy.review_hold_promotion_candidate));
  // Capture ACTUAL selected candidate reference when the native Policy
  // selector passed a FullBoard object, retaining explicit uncertainty for
  // supplemental TopK/partial-bar/micro-upgrade output changes.
  std::vector<std::string> selected_policy_pointer;
  const bool actualFullBoardObject =
      policyPointer.observed && policyPointer.in_fullboard &&
      policyPointer.index < fullboard.size() &&
      std::isfinite(policyPointer.bpm) && policy.output_bpm > 0.0 &&
      std::abs(policyPointer.bpm - policy.output_bpm) <= 0.001 &&
      std::abs(fullboard[policyPointer.index].bpm - policyPointer.bpm) <= 0.001;
  const bool actualSupplementalObject =
      !supplemental_id.empty() && !actualFullBoardObject &&
      policy.output_bpm > 0.0 &&
      std::abs(policy.output_bpm - supplemental_bpm) <= 0.001;
  if (actualFullBoardObject)
    selected_policy_pointer.push_back(policy_ids[policyPointer.index]);
  else if (actualSupplementalObject)
    selected_policy_pointer = supplemental_id;
  const char* pointerReason = policy.output_bpm <= 0.0
                                 ? "pointer_no_output"
                                 : actualFullBoardObject
                                       ? "pointer_native_fullboard_consistent"
                                       : actualSupplementalObject
                                             ? "pointer_native_supplemental_consistent"
                                       : policyPointer.observed
                                             ? "pointer_supplemental_or_changed"
                                             : "pointer_not_observed";
  out.push("policy_pointer", "observed", pointerReason, "",
           selected_policy_pointer, policy.output_bpm,
           static_cast<double>(policyPointer.observed),
           static_cast<double>(policyPointer.in_fullboard));
  out.lines.insert(out.lines.size() - 3,
      ",\"initial_fullboard_source_index\":" + safe_num(initialFullboardIndex) +
      ",\"initial_fullboard_bpm\":" + safe_num(initialFullboardBpm));
  // Final native Policy reason/action AFTER measured invariant and partial-bar
  // postprocessing. Only fixed reason tokens and numeric flags are emitted.
  constexpr const char* kPolicyActions[] = {
      "none", "keep_current", "keep_review_hold", "writer_override",
      "review_hold_promotion", "family_conflict_review_hold",
      "broad_route_conflict_review_hold", "invariant_review_hold"};
  int policyActionCode = -1;
  if (policy.action == nullptr || policy.reason == nullptr) return reject(__LINE__);
  for (std::size_t i = 0; i < sizeof(kPolicyActions) / sizeof(kPolicyActions[0]); ++i)
    if (std::strcmp(policy.action, kPolicyActions[i]) == 0)
      policyActionCode = static_cast<int>(i);
  const std::size_t policyReasonLength = std::strlen(policy.reason);
  if (policyActionCode < 0 || policyReasonLength == 0 ||
      policyReasonLength > 96) return reject(__LINE__);
  for (std::size_t i = 0; i < policyReasonLength; ++i) {
    const char c = policy.reason[i];
    if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ||
          c == '_')) return reject(__LINE__);
  }
  out.push("policy_terminal",
           policy.output_would_write ? "selected" :
           policy.output_would_review_hold ? "review_hold" : "rejected",
           policy.reason, "", selected_policy_pointer, policy.output_bpm,
           static_cast<double>(policy.writer_override_candidate),
           static_cast<double>(policy.review_hold_promotion_candidate));
  out.lines.insert(out.lines.size() - 3,
      ",\"action_code\":" + std::to_string(policyActionCode));
  out.push("policy_change",
           policy.output_would_write ? "selected" :
           policy.output_would_review_hold ? "review_hold" : "rejected",
           policy.writer_override_candidate ? "writer_override" :
           policy.review_hold_promotion_candidate ? "hold_release" :
           policy.output_would_write ? "keep_primary" : "no_policy_write",
           "", selected_policy_pointer, policy.output_bpm,
           policy.candidate_local_exact_score, policy.candidate_support);
  // This is the ACTUAL applied analyzer writer branch, not the Policy
  // helper's provisional output. Primary and selected Policy pointers are
  // linked only when their exact native object and final BPM agree.
  const bool applied_primary =
      std::strcmp(applied_writer_reason, "mir_primary") == 0;
  const bool applied_policy =
      std::strcmp(applied_writer_reason, "mir_writer_override") == 0 ||
      std::strcmp(applied_writer_reason, "mir_review_hold_release") == 0 ||
      std::strcmp(applied_writer_reason, "mir_local_exact_upgrade") == 0;
  std::vector<std::string> applied_writer_source;
  if (!withheld && final_bpm > 0.0) {
    if (applied_primary && primary_parent.size() == 1 &&
        std::abs(primary.selected_bpm - final_bpm) <= 0.001)
      applied_writer_source = primary_parent;
    else if (applied_policy && selected_policy_pointer.size() == 1 &&
             std::abs(policy.output_bpm - final_bpm) <= 0.001)
      applied_writer_source = selected_policy_pointer;
  }
  // CI-only source BPM of the actual writer-linked native object.
  // Equal BPM from a different source never establishes object identity.
  unsigned writerSourceKind = 0; // 0: unindexed, 1: Primary, 2: FullBoard, 3: supplemental
  double writerSourceBpm = 0.0;
  if (applied_writer_source.size() == 1) {
    if (applied_primary && final_source_index < collapsed.size()) {
      writerSourceKind = 1;
      writerSourceBpm = collapsed[final_source_index].bpm;
    } else if (applied_policy && actualFullBoardObject) {
      writerSourceKind = 2;
      writerSourceBpm = fullboard[policyPointer.index].bpm;
    } else if (applied_policy && actualSupplementalObject) {
      writerSourceKind = 3;
      writerSourceBpm = supplemental_bpm;
    } else {
      return reject(__LINE__);
    }
  }
  if ((writerSourceKind != 0 &&
       (!finite_bpm(writerSourceBpm) || writerSourceBpm <= 0.0)) ||
      (writerSourceKind == 0 && !applied_writer_source.empty()))
    return reject(__LINE__);
  const double writerSourceDelta =
      writerSourceKind ? final_bpm - writerSourceBpm : 0.0;
  if (!std::isfinite(writerSourceDelta)) return reject(__LINE__);
  out.push("writer_resolution",
           withheld || final_bpm <= 0.0 ? "review_hold" : "selected",
           applied_writer_reason, "", applied_writer_source, final_bpm,
           static_cast<double>(policy_runtime_enabled),
           static_cast<double>(policy.output_would_write));
  out.lines.insert(out.lines.size() - 3,
      ",\"source_kind\":" + std::to_string(writerSourceKind) +
      ",\"source_bpm\":" + safe_num(writerSourceBpm) +
      ",\"source_delta\":" + safe_num(writerSourceDelta));
  std::size_t manual_source_count = 0;
  if (!record_manual_export(out, fullboard, policy_ids, primary,
                            primary_parent, risk, partial, topK, manual,
                            manual_requested, manual_source_count))
    return reject(__LINE__);
  // Exact cross-stage OBSERVATION, not global eligibility or a writer change.
  const std::size_t policy_source_index = actualFullBoardObject
      ? fullboard_cluster_index[policyPointer.index] : collapsed.size();
  for (std::size_t i = 0; i < collapsed.size(); ++i) {
    std::size_t raw_vetos = 0, cluster_vetos = 0, first_veto_index = 0;
    std::size_t raw_selector_events = 0, cluster_selector_events = 0;
    std::size_t first_selector_index = 0, last_selector_index = 0;
    std::size_t last_veto_index = 0, final_terminal_index = 0;
    unsigned first_veto_kind = 0, last_veto_kind = 0;
    // Stable CI-only branch identity: raw alias/support (1/2),
    // low upper/continuous (3/4), harmonic/general (5/6).
    const auto vetoKind = [](const char* reason) -> unsigned {
      if (std::strcmp(reason, "raw_alias_decisive_veto") == 0) return 1;
      if (std::strcmp(reason, "raw_support_decisive_veto") == 0) return 2;
      if (std::strcmp(reason, "low_upper_branch_veto") == 0) return 3;
      if (std::strcmp(reason, "low_continuous_branch_veto") == 0) return 4;
      if (std::strcmp(reason, "harmonic_rail_decisive_veto") == 0) return 5;
      if (std::strcmp(reason, "general_rail_decisive_veto") == 0) return 6;
      return 0;
    };
    for (std::size_t j = 0; j < selectorEvents.size(); ++j) {
      const auto& event = selectorEvents[j];
      const bool source_raw = event.raw &&
          std::find(raw_cluster_sources[i].begin(), raw_cluster_sources[i].end(),
                    event.source_index) != raw_cluster_sources[i].end();
      const bool source_cluster = !event.raw && event.source_index == i;
      if (!source_raw && !source_cluster) continue;
      if (source_raw) ++raw_selector_events;
      if (source_cluster) ++cluster_selector_events;
      if (source_cluster &&
          std::strcmp(event.reason, "terminal_final_choice") == 0) {
        if (final_terminal_index) return reject(__LINE__);
        final_terminal_index = j + 1;
      }
      if (!first_selector_index) first_selector_index = j + 1;
      last_selector_index = j + 1;
      if (event.included) continue;
      const bool raw_veto =
          std::strcmp(event.reason, "raw_alias_decisive_veto") == 0 ||
          std::strcmp(event.reason, "raw_support_decisive_veto") == 0;
      const bool cluster_veto =
          std::strcmp(event.reason, "low_upper_branch_veto") == 0 ||
          std::strcmp(event.reason, "low_continuous_branch_veto") == 0 ||
          std::strcmp(event.reason, "harmonic_rail_decisive_veto") == 0 ||
          std::strcmp(event.reason, "general_rail_decisive_veto") == 0;
      const bool matched_raw = source_raw && raw_veto;
      const bool matched_cluster = source_cluster && cluster_veto;
      if (!matched_raw && !matched_cluster) continue;
      if (matched_raw) ++raw_vetos;
      if (matched_cluster) ++cluster_vetos;
      const unsigned kind = vetoKind(event.reason);
      if (!kind) return reject(__LINE__);
      if (!first_veto_index) {
        first_veto_index = j + 1;
        first_veto_kind = kind;
      }
      last_veto_index = j + 1;
      last_veto_kind = kind;
    }
    if (raw_vetos + cluster_vetos > 4096 || first_veto_index > 4096 ||
        raw_selector_events + cluster_selector_events > 4096 ||
        last_selector_index > 4096 || last_veto_index > 4096 ||
        final_terminal_index > 4096)
      return reject(__LINE__);
    // A branch-local veto is not global ineligibility: observe whether
    // the SAME Primary source was subsequently selected, never infer.
    const std::size_t post_veto_terminal_index =
        last_veto_index && final_terminal_index > last_veto_index
            ? final_terminal_index : 0;
    unsigned flags = 0;
    if (i == final_source_index) flags |= 1;
    if (railEvents[i].included) flags |= 2;
    if (fullboard_source_seen[i]) flags |= 4;
    if (actualFullBoardObject && i == policy_source_index) flags |= 8;
    if (applied_primary && applied_writer_source.size() == 1 &&
        i == final_source_index) flags |= 16;
    if (applied_policy && actualFullBoardObject &&
        applied_writer_source.size() == 1 &&
        i == policy_source_index) flags |= 32;
    if (primary_observation[i] == 2) flags |= 64;
    if (primary_observation[i] >= 1) flags |= 128;
    if (cluster_vetos) flags |= 256;
    if (raw_vetos) flags |= 512;
    out.push("candidate_fate", "observed",
             "cross_stage_observation_not_global_eligibility",
             cluster_ids[i], {}, collapsed[i].bpm,
             static_cast<double>(flags),
             static_cast<double>(raw_vetos + cluster_vetos));
    out.lines.insert(out.lines.size() - 3,
        ",\"raw_veto_count\":" + std::to_string(raw_vetos) +
        ",\"cluster_veto_count\":" + std::to_string(cluster_vetos) +
        ",\"first_veto_event_index\":" + std::to_string(first_veto_index) +
        ",\"last_veto_event_index\":" + std::to_string(last_veto_index) +
        ",\"raw_selector_event_count\":" + std::to_string(raw_selector_events) +
        ",\"cluster_selector_event_count\":" + std::to_string(cluster_selector_events) +
        ",\"first_selector_event_index\":" + std::to_string(first_selector_index) +
        ",\"last_selector_event_index\":" + std::to_string(last_selector_index) +
        ",\"first_veto_kind\":" + std::to_string(first_veto_kind) +
        ",\"last_veto_kind\":" + std::to_string(last_veto_kind) +
        ",\"post_veto_terminal_index\":" + std::to_string(post_veto_terminal_index));
  }
  out.push("final_output",
           withheld || final_bpm <= 0.0 ? "review_hold" : "selected",
           withheld || final_bpm <= 0.0 ? "final_abstained" : "final_numeric",
           "", {}, final_bpm, 0.0, 0.0);
  // Existing MIR writer invariant is the executable same-run witness.
  // Ordinary matches use measured final BPM; a locally refined Primary
  // winner is separately linked by its exact native selected cluster ID,
  // NEVER by choosing the closest equal-BPM neighbour.
  std::vector<std::string> witness_ids;
  bool refinedPrimaryWitness = false;
  if (!withheld && final_bpm > 0.0 && same_run_measured_witness) {
    for (std::size_t i = 0; i < fullboard.size(); ++i) {
      if (std::abs(fullboard[i].bpm - final_bpm) <= 0.001)
        witness_ids.push_back(policy_ids[i]);
    }
    for (std::size_t i = 0; i < collapsed.size(); ++i) {
      if (std::abs(collapsed[i].bpm - final_bpm) <= 0.001)
        witness_ids.push_back(cluster_ids[i]);
    }
    // A selected Policy supplemental source is independently observed by
    // exact native object address. An equal-BPM value alone is insufficient.
    if (actualSupplementalObject &&
        std::abs(supplemental_bpm - final_bpm) <= 0.001 &&
        supplemental_id.size() == 1)
      witness_ids.push_back(supplemental_id.front());
    // The measured local-exact refinement can change the final BPM by up
    // to 0.80 while retaining the original Primary source object.
    // A BPM-nearest-match attribution would lose that source identity.
    refinedPrimaryWitness =
        applied_primary && writerSourceKind == 1 &&
        applied_writer_source.size() == 1 &&
        std::abs(writerSourceDelta) > 0.001 &&
        std::abs(writerSourceDelta) <= 0.800002 &&
        std::isfinite(primary.selected_local_exact_delta) &&
        std::abs(primary.selected_local_exact_delta - writerSourceDelta) <= 0.001 &&
        std::abs(primary.selected_local_exact_bpm - final_bpm) <= 0.001;
    if (refinedPrimaryWitness &&
        std::find(witness_ids.begin(), witness_ids.end(),
                  applied_writer_source.front()) == witness_ids.end())
      witness_ids.push_back(applied_writer_source.front());
    if (witness_ids.size() > 128) return reject(__LINE__);
  }
  out.push("measured_witness",
           same_run_measured_witness && !withheld && final_bpm > 0.0
               ? "included" : "rejected",
           withheld || final_bpm <= 0.0 ? "not_accepted" :
               refinedPrimaryWitness ? "indexed_native_refined_witness" :
               !witness_ids.empty() ? "indexed_native_witness" :
                                      "supplemental_witness_unindexed",
           "", witness_ids, final_bpm, 0.0, 0.0);
  const std::string input_hash = fixture_sha256(fixture);
  if (input_hash.size() != 64) return reject(__LINE__);
  out.push_resource(resource, input_hash);
  out.push("write_guard", "write_blocked", "ci_dry_run",
           "", {}, 0.0, 0.0, 0.0);
  // Native input cardinalities bound to the JSONL: a truncated but
  // internally consistent candidate trace must fail independent auditing.
  out.push("source_inventory", "observed", "native_count_conservation",
           "", {}, 0.0, 0.0, 0.0);
  out.lines.insert(out.lines.size() - 3,
      ",\"raw_count\":" + std::to_string(board.raw_candidates.size()) +
      ",\"collapsed_count\":" + std::to_string(collapsed.size()) +
      ",\"policy_board_count\":" + std::to_string(fullboard.size()) +
      ",\"selector_event_count\":" + std::to_string(selectorEvents.size()) +
      ",\"decode_window_count\":" + std::to_string(windows.size()) +
      ",\"supplemental_count\":" + std::to_string(supplemental_id.size()) +
      ",\"mir_segments_evaluated\":" + std::to_string(supply.segments_evaluated) +
      ",\"mir_segment_results\":" + std::to_string(supply.segment_results) +
      ",\"mir_topk_rows_seen\":" + std::to_string(supply.topk_rows_seen) +
      ",\"mir_topk_add_calls\":" + std::to_string(supply.topk_add_calls) +
      ",\"mir_topk_new_raw\":" + std::to_string(supply.topk_new_raw) +
      ",\"mir_family_rank_rows\":" + std::to_string(supply.family_rank_rows) +
      ",\"mir_alias_add_calls\":" + std::to_string(supply.alias_add_calls) +
      ",\"mir_alias_new_raw\":" + std::to_string(supply.alias_new_raw) +
      ",\"mir_continuous_add_calls\":" + std::to_string(supply.continuous_add_calls) +
      ",\"mir_continuous_new_raw\":" + std::to_string(supply.continuous_new_raw));
  if (out.sequence != windows.size() + supply.segments.size() +
                      board.raw_candidates.size() + 5 * collapsed.size() +
                      fullboard.size() + selectorEvents.size() +
                      supplemental_diagnostics.size() + supplemental_id.size() +
                      2 * collapsed.size() + vetoLedgerCount + 13 +
                       manual_source_count + manual.size() + policyStages.size() + 1 ||
      out.lines.size() > 2 * 1024 * 1024) return reject(__LINE__);
  const std::wstring output = fixture + L".pipeline.jsonl";
  HANDLE h = CreateFileW(output.c_str(), GENERIC_WRITE, 0, nullptr,
                         CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
  if (h == INVALID_HANDLE_VALUE) return reject(__LINE__);
  DWORD wrote = 0;
  const BOOL ok = WriteFile(h, out.lines.data(),
                            static_cast<DWORD>(out.lines.size()), &wrote, nullptr);
  CloseHandle(h);
  if (!ok || wrote != out.lines.size()) {
    DeleteFileW(output.c_str());
    return reject(__LINE__);
  }
  return true;
}
}  // namespace smart_tempo::ci_pipeline_trace
