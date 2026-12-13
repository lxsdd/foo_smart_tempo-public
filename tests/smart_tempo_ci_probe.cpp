// Test-only in-process host driver. This file is compiled ONLY when the
// ephemeral GitHub Actions source workflow explicitly enables
// SmartTempoCIRuntimeProbe=true. Never link it into personal components.
// The driver calls the real registered context command by GUID; no guessing
// of unsupported foobar command-line options.
#ifndef SMART_TEMPO_CI_ORACLE_PROBE
#error "CI runner must build with the isolated numeric observer enabled"
#endif
#include "../src/foo_smart_tempo/stdafx.h"
#include "../src/foo_smart_tempo/guid.h"
#include "../src/foo_smart_tempo/v3_native_input.h"
#include "../src/foo_smart_tempo/ibpm_analyzer.h"
#include "../src/foo_smart_tempo/mir_candidate_pipeline.h"
#include "ci_pipeline_trace.h"
#include "ci_fixture_allowlist.h"
#include "foobar2000/SDK/foobar2000.h"
#include "foobar2000/SDK/menu_helpers.h"
#include "foobar2000/SDK/playlist_loader.h"

#include <array>
#include <algorithm>
#include <cmath>
#include <span>
#include <cwchar>
#include <cstring>
#include <limits>
#include <string>
#include <string_view>

namespace {
UINT_PTR g_ci_timer = 0;
std::wstring g_ci_fixture;
bool g_ci_preview=false;

// Diagnostic markers contain only fixed CI status labels, are written solely
// in validated RUNNER_TEMP, and never mean that a native contract passed.
void write_ci_status(const wchar_t* suffix, const char* message) {
    if (g_ci_fixture.empty()) return;
    const std::wstring path = g_ci_fixture + suffix;
    const HANDLE file = ::CreateFileW(path.c_str(), GENERIC_WRITE, 0,
        nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return;
    DWORD written = 0;
    ::WriteFile(file, message, static_cast<DWORD>(std::strlen(message)), &written, nullptr);
    ::CloseHandle(file);
}

bool read_env(const wchar_t* key, std::wstring& out) {
    wchar_t value[32768] = {};
    DWORD len = ::GetEnvironmentVariableW(key, value, 32768);
    if (len == 0 || len >= 32768) return false;
    out.assign(value, len);
    return true;
}

// Run the genuine production selector directly on a fabricated public,
// transient MirCandidateBoard. This is NOT decoded-audio qualification, a BPM
// oracle, or a productive selector/writer change. It proves the positive
// native five-field continuous-center comparator on both host architectures.
bool native_continuous_selector_contract(double center,
                                          double expectedBpm,
                                          std::size_t expectedWins,
                                          std::size_t expectedLosses) {
    using namespace smart_tempo;
    using namespace smart_tempo::mir_pipeline;
    MirCandidateBoard board{};
    board.segment_count = 10;
    for (const double bpm : {60.0, 96.0, 99.0}) {
        MirRawCandidate candidate{};
        candidate.bpm = bpm;
        candidate.alias_bit = static_cast<uint16_t>(MirAlias::direct);
        candidate.alias_class = "direct";
        candidate.synthetic_support = bpm == 60.0 ? .65 : .40;
        candidate.synthetic_winner_support = .20;
        candidate.score_sum = .8;
        candidate.rows = 1;
        candidate.pulse_score = bpm == 60.0 ? .70 : .05;
        candidate.pulse_section_support = bpm == 60.0 ? .65 : .10;
        candidate.continuous_score_ratio = bpm == 60.0 ? 0.0 : 2.0;
        candidate.continuous_section_support = bpm == 60.0 ? 0.0 : .90;
        candidate.continuous_section_stability = bpm == 60.0 ? 0.0 : .80;
        candidate.continuous_score = bpm == 60.0 ? 0.0 : .50;
        board.raw_candidates.push_back(candidate);
    }
    MirRoutingContext routing{};
    routing.source_genres = "Chill";
    routing.matched_token = "Chill";
    routing.route_matched = true;
    const HodgkinsonTatumProbeResult mir{};
    const HodgkinsonMaterialRiskEvidence risk{};
    const auto selection = compute_mir_primary_selection(
        board, mir, risk, &routing, center - 6.0, center + 6.0, true);
    if (std::string_view(selection.lane) != "low_pulse_context" ||
        std::string_view(selection.lane_variant) !=
            "low_pulse_continuous_center_rescue_v1" ||
        !mir_ci_primary_selector_trace_complete())
        return false;
    std::size_t wins = 0, losses = 0, laneTerminals = 0;
    std::size_t branchWinners = 0, branchVetoes = 0, branchRankedOut = 0;
    for (const auto& row : mir_ci_primary_selector_events()) {
        if (std::strcmp(row.reason, "low_continuous_compare_won") == 0 ||
            std::strcmp(row.reason, "low_continuous_compare_lost") == 0) {
            if (row.raw || !row.has_tie_metrics ||
                !row.has_tie_metric_4 ||
                row.tie_metrics[0] != 2.0 ||
                row.tie_metrics[1] != .90 ||
                row.tie_metrics[2] != .80 ||
                row.tie_metrics[3] != .50 ||
                row.tie_metric_4 != -std::abs(row.bpm - center))
                return false;
            if (std::strcmp(row.reason, "low_continuous_compare_won") == 0)
                ++wins;
            else
                ++losses;
        } else if (std::strcmp(row.reason, "low_continuous_branch_winner") == 0) {
            if (row.raw || !row.included || row.bpm != expectedBpm)
                return false;
            ++branchWinners;
        } else if (std::strcmp(row.reason, "low_continuous_branch_veto") == 0) {
            if (row.raw || row.included || row.bpm != 60.0)
                return false;
            ++branchVetoes;
        } else if (std::strcmp(row.reason, "low_continuous_branch_ranked_out") == 0) {
            if (row.raw || row.included || row.bpm == expectedBpm ||
                (row.bpm != 96.0 && row.bpm != 99.0))
                return false;
            ++branchRankedOut;
        } else if (std::strcmp(row.reason, "terminal_lane_choice") == 0) {
            if (row.raw || row.bpm != expectedBpm)
                return false;
            ++laneTerminals;
        }
    }
    if (wins != expectedWins || losses != expectedLosses ||
        laneTerminals != 1 || branchWinners != 1 ||
        branchVetoes != 1 || branchRankedOut != 1)
        return false;

    const auto& collapsed = mir_ci_primary_selector_pool();
    const auto nativeEvents = mir_ci_primary_selector_events();
    std::size_t finalSource = collapsed.size();
    std::size_t vetoSource = collapsed.size();
    for (const auto& event : nativeEvents) {
        if (event.raw) continue;
        if (std::strcmp(event.reason, "terminal_final_choice") == 0)
            finalSource = event.source_index;
        if (std::strcmp(event.reason, "low_continuous_branch_veto") == 0)
            vetoSource = event.source_index;
    }
    if (collapsed.size() != 3 || finalSource >= collapsed.size() ||
        vetoSource >= collapsed.size())
        return false;
    std::vector<std::string> clusterIds;
    clusterIds.reserve(collapsed.size());
    for (std::size_t i = 0; i < collapsed.size(); ++i)
        clusterIds.push_back("c" + std::to_string(i));

    using smart_tempo::ci_pipeline_trace::EventWriter;
    EventWriter written("abcdef0123456789");
    if (!smart_tempo::ci_pipeline_trace::append_primary_veto_resolution(
            written, clusterIds, collapsed, nativeEvents, finalSource))
        return false;
    const std::string expectedLine =
        "\"stage\":\"primary_veto_resolution\",\"outcome\":\"excluded\","
        "\"reason_code\":\"low_continuous_branch_veto\",\"candidate_id\":\"c" +
        std::to_string(vetoSource) + "\"";
    if (written.lines.find(expectedLine) == std::string::npos)
        return false;

    auto forgedEvents = std::vector<MirCiSelectorEvent>(
        nativeEvents.begin(), nativeEvents.end());
    auto forgedVeto = std::find_if(forgedEvents.begin(), forgedEvents.end(),
        [](const MirCiSelectorEvent& event) {
            return !event.raw && event.reason &&
                std::strcmp(event.reason, "low_continuous_branch_veto") == 0;
        });
    if (forgedVeto == forgedEvents.end()) return false;
    auto sameBpmSources = collapsed;
    if (std::abs(sameBpmSources[finalSource].continuous_score_ratio -
                 forgedVeto->score) < 0.001)
        return false;
    sameBpmSources[finalSource].bpm = sameBpmSources[vetoSource].bpm;
    forgedVeto->source_index = finalSource;
    EventWriter rejectedSameBpm("abcdef0123456789");
    if (smart_tempo::ci_pipeline_trace::append_primary_veto_resolution(
            rejectedSameBpm, clusterIds, sameBpmSources, forgedEvents,
            finalSource))
        return false;

    auto wrongBpmSources = collapsed;
    EventWriter rejectedWrongBpm("abcdef0123456789");
    return !smart_tempo::ci_pipeline_trace::append_primary_veto_resolution(
        rejectedWrongBpm, clusterIds, wrongBpmSources, forgedEvents,
        finalSource);
}


/*
 * Phase-B native supplemental source-object + measured-writer invariant
 * control. All candidates are fabricated public values in disposable CI.
 * This executes the ORIGINAL policy release selector and writer invariant,
 * but does not claim that decoded WAV audio selected this path.
 */
bool native_supplemental_policy_contract() {
    using namespace smart_tempo;
    using namespace smart_tempo::mir_pipeline;
    std::array<HodgkinsonPartialBarTopKExactCandidate, 2> rows{};
    for (auto& row : rows) {
        row.family_rank = 2;
        row.coarse_bpm = 144.0;
        row.local_exact_bpm = 144.0;
        row.local_exact_score = .45;
        row.score_sum = 2.0;
        row.score_ratio_to_top = .80;
        row.segment_count = 5;
        row.total_segment_count = 5;
        row.top5_hits = 5;
        row.fullboard_bpm = 96.0;
    }
    // Same BPM, distinct objects: the higher-evidence SECOND source must
    // win; numeric BPM coincidence cannot stand in for pointer identity.
    rows[1].family_rank = 1;
    rows[1].local_exact_score = .95;
    rows[1].score_ratio_to_top = .98;
    const auto candidates = std::span<const HodgkinsonPartialBarTopKExactCandidate>(
        rows.data(), rows.size());
    MirPolicyDecision decision{};
    decision.enabled = true;
    decision.family_conflict_review_hold_candidate = true;
    decision.current_bpm = 96.0;
    if (!try_apply_mir_policy_partial_bar_topk_exact_release(
            decision, candidates, 144.0, 8.0, true, false, true))
        return false;
    const auto selected = mir_ci_policy_pointer_source();
    if (!selected.observed || selected.in_fullboard ||
        selected.kind != MirCiSupplementalKind::partial_bar_topk ||
        selected.object != &rows[1] || selected.bpm != 144.0 ||
        !decision.output_would_write || decision.output_would_review_hold ||
        !decision.writer_override_candidate || decision.output_bpm != 144.0)
        return false;

    // Carry the actual Policy-selected TopK object ID through the same
    // production output-BPM helper used by the analyzer writer. Both TopK
    // objects have identical BPM, so only the native pointer can distinguish
    // the selected source from the equal-BPM nonwinner.
    const auto sourceId = [&](const void* object) {
        for (std::size_t i = 0; i < rows.size(); ++i)
            if (object == &rows[i]) return std::string("topk_") +
                std::to_string(i);
        return std::string{};
    };
    const std::string policySourceId = sourceId(selected.object);
    const double finalWriterBpm = effective_mir_policy_output_bpm(decision);
    if (policySourceId != "topk_1" || finalWriterBpm != selected.bpm ||
        rows[0].local_exact_bpm != rows[1].local_exact_bpm ||
        sourceId(&rows[0]) == policySourceId)
        return false;

    // Exercise the actual same-run measured-candidate writer guard with no
    // FullBoard, Primary, material-risk or aggregate fallback witnesses.
    const MirPrimarySelection primary{};
    const std::span<const MirPolicyMeasuredCandidate> noFullboard{};
    if (!mir_output_has_measured_candidate_witness(
            144.0, noFullboard, primary, nullptr, nullptr, candidates) ||
        !enforce_mir_measured_candidate_invariant(
            decision, noFullboard, primary, nullptr, nullptr, candidates))
        return false;

    // Read the native CI pointer witness again at the post-guard writer
    // boundary. Never derive the writer ID from final BPM or reuse the local
    // selection variable: an equal-BPM object swap must be rejected.
    const auto finalPolicyPointer = mir_ci_policy_pointer_source();
    const std::string finalWriterSourceId =
        !decision.output_would_review_hold && decision.output_would_write &&
        decision.writer_override_candidate && finalPolicyPointer.observed
            ? sourceId(finalPolicyPointer.object) : "";
    const auto sameSourceObject = [](const void* policyObject,
                                     const void* writerObject) {
        return policyObject != nullptr && writerObject != nullptr &&
               policyObject == writerObject;
    };
    const void* swappedEqualBpmObject = &rows[0];
    if (!sameSourceObject(selected.object, finalPolicyPointer.object) ||
        finalWriterSourceId != policySourceId ||
        rows[0].local_exact_bpm != rows[1].local_exact_bpm ||
        sameSourceObject(selected.object, swappedEqualBpmObject) ||
        sourceId(swappedEqualBpmObject) == finalWriterSourceId)
        return false;

    // Adversarial output substitution must fail closed to ReviewHold, not
    // be accepted by the selected source object's score or nearby BPM.
    auto forged = decision;
    forged.output_bpm = 145.0;
    if (enforce_mir_measured_candidate_invariant(
            forged, noFullboard, primary, nullptr, nullptr, candidates) ||
        forged.output_would_write || !forged.output_would_review_hold ||
        forged.writer_override_candidate || forged.output_bpm != 0.0)
        return false;
    if (mir_output_has_measured_candidate_witness(
            144.002, noFullboard, primary, nullptr, nullptr, candidates))
        return false;

    // Negative Policy eligibility and source quality, on the same values.
    auto reject = [&](bool route, bool generic, bool enabled,
                      bool conflict, std::span<const HodgkinsonPartialBarTopKExactCandidate> input) {
        MirPolicyDecision denied{};
        denied.enabled = true;
        denied.family_conflict_review_hold_candidate = conflict;
        denied.current_bpm = 96.0;
        return !try_apply_mir_policy_partial_bar_topk_exact_release(
            denied, input, 144.0, 8.0, route, generic, enabled) &&
            !denied.output_would_write;
    };
    auto weak = rows[0];
    weak.local_exact_score = .01;
    const std::span<const HodgkinsonPartialBarTopKExactCandidate> badScore(&weak, 1);
    if (!reject(false, false, true, true, candidates) ||
        !reject(true, true, true, true, candidates) ||
        !reject(true, false, false, true, candidates) ||
        !reject(true, false, true, false, candidates) ||
        !reject(true, false, true, true, badScore))
        return false;
    return true;
}

bool write_native_supplemental_marker() {
    if (!native_supplemental_policy_contract()) return false;
    const std::wstring output = g_ci_fixture + L".native-supplemental";
    const HANDLE handle = ::CreateFileW(
        output.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
        FILE_ATTRIBUTE_NORMAL, nullptr);
    if (handle == INVALID_HANDLE_VALUE) return false;
    constexpr char kPass[] =
        "SMART_TEMPO_CI_NATIVE_SUPPLEMENTAL=PASS\n"
        "SMART_TEMPO_CI_NATIVE_SUPPLEMENTAL_SOURCE_WRITER=PASS\n";
    DWORD written = 0;
    const bool ok = ::WriteFile(handle, kPass,
        static_cast<DWORD>(sizeof(kPass) - 1), &written, nullptr) &&
        written == sizeof(kPass) - 1;
    ::CloseHandle(handle);
    return ok;
}


// Phase-B actual native low-pulse NESTED rescue, executed inside original
// Win32/x64 foobar with a disposable fabricated three-source board.
// Both runs differ in ONE alias bit only. This is NOT decoded WAV accuracy,
// a metadata selector override, or a modified productive comparator.
bool native_low_nested_rescue_contract(bool twoThirdsAlias,
                                       double expectedBpm,
                                       std::size_t expectedEpochs) {
    using namespace smart_tempo;
    using namespace smart_tempo::mir_pipeline;
    // Preserve every original comparator and negative control; record only
    // a constant CI-only diagnostic label on failure, not a fake PASS.
    const auto reject = [&](const char* positive, const char* negative) {
        write_ci_status(L".native-probe-failed",
                        twoThirdsAlias ? positive : negative);
        return false;
    };
    MirCandidateBoard board{};
    board.segment_count = 10;
    for (double bpm : {60.0, 80.0, 71.0}) {
        MirRawCandidate candidate{};
        candidate.bpm = bpm;
        candidate.alias_bit = bpm == 60.0
            ? static_cast<uint16_t>(MirAlias::direct)
            : bpm == 80.0
                ? static_cast<uint16_t>(twoThirdsAlias
                    ? MirAlias::two_thirds : MirAlias::direct)
                : static_cast<uint16_t>(MirAlias::half) |
                    static_cast<uint16_t>(MirAlias::three_quarters);
        // Keep the CI-fabricated class witness consistent with the alias
        // bitmask. Production rejects invalid bit/class pairs by design.
        candidate.alias_class = bpm == 60.0 ? "direct"
            : bpm == 80.0 ? (twoThirdsAlias ? "two_thirds" : "direct")
            : "half"; // 71 BPM has half | three_quarters, both valid.
        candidate.synthetic_support = bpm == 60.0 ? .65 : bpm == 80.0 ? .95 : .70;
        candidate.synthetic_winner_support = .20;
        candidate.best_combined_score = .20;
        candidate.score_sum = 1.0;
        candidate.rows = 1;
        candidate.pulse_score = bpm == 60.0 ? 4.0 : .04;
        candidate.pulse_section_support = bpm == 60.0 ? 1.0 : .05;
        board.raw_candidates.push_back(candidate);
    }
    MirRoutingContext route{};
    route.source_genres = "Chill";
    route.matched_token = "Chill";
    route.route_matched = true;
    const HodgkinsonTatumProbeResult mir{};
    const HodgkinsonMaterialRiskEvidence risk{};
    const auto result = compute_mir_primary_selection(
        board, mir, risk, &route, 50.0, 88.0, true);
    if (std::string_view(result.lane) != "low_pulse_context" ||
        std::string_view(result.lane_variant) != "low_pulse_targeted_rescue_v4" ||
        result.selected_bpm != expectedBpm ||
        !mir_ci_primary_selector_trace_complete()) return reject("LOW_POS_OUTCOME", "LOW_NEG_OUTCOME");

    // Adjacent source-indexed rank/compare witnesses for every *actual*
    // invocation of bestBy. Each new pool must reset its incumbent.
    const auto events = mir_ci_primary_selector_events();
    std::array<std::size_t, 4> ranks{}, comparisons{}, wins{}, losses{};
    const double expectedWinners[4] = {0.0, 60.0, 80.0, 71.0};
    bool pendingRank = false;
    std::size_t rankIndex = 0, maxEpoch = 0, finalTerminals = 0;
    for (const auto& event : events) {
        if (std::strcmp(event.reason, "low_rank_scored") == 0) {
            if (pendingRank || !event.has_low_pool_epoch ||
                event.low_pool_epoch < 1 || event.low_pool_epoch > expectedEpochs ||
                event.raw || event.source_index >= 3) return reject("LOW_POS_RANK", "LOW_NEG_RANK");
            pendingRank = true;
            rankIndex = event.source_index;
            ++ranks[event.low_pool_epoch];
            if (event.low_pool_epoch > maxEpoch + 1) return reject("LOW_POS_EPOCH", "LOW_NEG_EPOCH");
            maxEpoch = (std::max)(maxEpoch, event.low_pool_epoch);
        } else if (std::strcmp(event.reason, "low_compare_won") == 0 ||
                   std::strcmp(event.reason, "low_compare_lost") == 0) {
            if (!pendingRank || event.raw || !event.has_low_pool_epoch ||
                event.low_pool_epoch < 1 || event.low_pool_epoch > maxEpoch ||
                event.source_index != rankIndex || event.source_index >= 3)
                return reject("LOW_POS_COMPARE", "LOW_NEG_COMPARE");
            pendingRank = false;
            const std::size_t ep = event.low_pool_epoch;
            ++comparisons[ep];
            if (std::strcmp(event.reason, "low_compare_won") == 0) {
                ++wins[ep];
                if (event.bpm != expectedWinners[ep]) return reject("LOW_POS_WIN", "LOW_NEG_WIN");
            } else {
                ++losses[ep];
            }
        } else if (std::strcmp(event.reason, "terminal_lane_choice") == 0) {
            if (event.raw || event.bpm != expectedBpm ||
                event.source_index != (twoThirdsAlias ? 2u : 1u))
                return reject("LOW_POS_TERM", "LOW_NEG_TERM");
            ++finalTerminals;
        }
    }
    if (pendingRank || maxEpoch != expectedEpochs || finalTerminals != 1 ||
        ranks[1] != 3 || ranks[2] != 2 ||
        wins[1] != 1 || wins[2] != 1 ||
        losses[1] != 2 || losses[2] != 1)
        return reject("LOW_POS_COUNTS", "LOW_NEG_COUNTS");
    if (twoThirdsAlias) {
        if (!(expectedEpochs == 3 && ranks[3] == 1 &&
              comparisons[3] == 1 && wins[3] == 1 && losses[3] == 0))
            return reject("LOW_POS_FINAL", "LOW_NEG_FINAL");
        return true;
    }
    if (!(expectedEpochs == 2 && ranks[3] == 0 &&
          comparisons[1] == 3 && comparisons[2] == 2))
        return reject("LOW_POS_FINAL", "LOW_NEG_FINAL");
    return true;
}

bool write_native_low_nested_marker() {
    // Positive 3-episode rescue: 60 -> 80 -> 71.
    // Negative one-bit control: same evidence except missing 80 two-thirds
    // alias; the *third* rescue must never execute, leaving final 80.
    if (!native_low_nested_rescue_contract(true, 71.0, 3) ||
        !native_low_nested_rescue_contract(false, 80.0, 2))
        return false;
    const std::wstring output = g_ci_fixture + L".native-low-nested";
    const HANDLE handle = ::CreateFileW(
        output.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
        FILE_ATTRIBUTE_NORMAL, nullptr);
    if (handle == INVALID_HANDLE_VALUE) return false;
    constexpr char kPass[] = "SMART_TEMPO_CI_NATIVE_LOW_NESTED=PASS\n";
    DWORD written = 0;
    const bool ok = ::WriteFile(handle, kPass,
        static_cast<DWORD>(sizeof(kPass) - 1), &written, nullptr) &&
        written == sizeof(kPass) - 1;
    ::CloseHandle(handle);
    return ok;
}


/*
 * Actual original selector raw alias / support fallback. All three cases
 * execute native C++ on CI-FABRICATED same input objects; the ONLY changes:
 * raw alias on second candidate and its support.
 * 0: all aliases rejected, all support rejected -> both FALLBACKs
 * 1: second is direct/high support -> NO fallback; first never ranked
 * 2: all aliases rejected, only second supported -> alias fallback ONLY
 * This never modifies metadata, DSP, the production selector or writer.
 */
bool native_raw_fallback_contract(int variant) {
    using namespace smart_tempo;
    using namespace smart_tempo::mir_pipeline;
    if (variant < 0 || variant > 5) return false;
    MirCandidateBoard board{};
    board.segment_count = 10;
    for (int index = 0; index < 2; ++index) {
        MirRawCandidate raw{};
        raw.bpm = index == 0 ? 103.0 : 129.0;
        raw.alias_bit = index == 0
            ? static_cast<uint16_t>(
                variant == 5 ? MirAlias::direct : MirAlias::one_third)
            : static_cast<uint16_t>(
                variant == 1 || variant >= 3 ? MirAlias::direct : MirAlias::quarter);
        raw.alias_class = index == 0
            ? (variant == 5 ? "direct" : "one_third")
            : (variant == 1 || variant >= 3 ? "direct" : "quarter");
        raw.synthetic_support = index == 0 ? .01 :
                                variant == 0 ? .02 :
                                variant == 3 ? .08 :
                                variant == 4 ? .079999 : .80;
        raw.synthetic_winner_support = 0.01;
        raw.score_sum = index == 0 ? .10 : 3.0;
        raw.best_combined_score = index == 0 ? .10 : .90;
        raw.rows = 1;
        board.raw_candidates.push_back(raw);
    }
    MirRoutingContext route{};
    route.source_genres = "Acapella";
    route.matched_token = "Acapella";
    route.route_matched = true;
    const HodgkinsonTatumProbeResult mir{};
    const HodgkinsonMaterialRiskEvidence risk{};
    const auto result = compute_mir_primary_selection(
        board, mir, risk, &route, 111.0, 157.0, true);
    if (std::string_view(result.lane) != "sparse_or_acapella" ||
        std::string_view(result.lane_variant) != "conservative" ||
        result.selected_bpm != 129.0 ||
        !mir_ci_primary_selector_trace_complete())
        return false;

    struct Expected {
        const char* reason;
        std::size_t source;
        bool raw;
        bool included;
    };
    using E = Expected;
    const std::array<E, 17> fallbackBoth{{
        E{"raw_alias_provisional_exclusion", 0, true, false},
        E{"raw_alias_provisional_exclusion", 1, true, false},
        E{"raw_alias_fallback_readmitted", 0, true, true},
        E{"raw_alias_fallback_readmitted", 1, true, true},
        E{"raw_support_provisional_exclusion", 0, true, false},
        E{"raw_support_provisional_exclusion", 1, true, false},
        E{"raw_support_fallback_readmitted", 0, true, true},
        E{"raw_support_fallback_readmitted", 1, true, true},
        E{"raw_rank_scored", 0, true, true},
        E{"raw_compare_won", 0, true, true},
        E{"raw_rank_scored", 1, true, true},
        E{"raw_compare_won", 1, true, true},
        E{"raw_terminal_selected", 1, true, true},
        E{"raw_cluster_resolved", 1, false, true},
        E{"terminal_lane_choice", 1, false, true},
        E{"terminal_residual_choice", 1, false, true},
        E{"terminal_final_choice", 1, false, true},
    }};
    const std::array<E, 11> directOnly{{
        E{"raw_alias_provisional_exclusion", 0, true, false},
        E{"raw_alias_allowed", 1, true, true},
        E{"raw_alias_decisive_veto", 0, true, false},
        E{"raw_support_allowed", 1, true, true},
        E{"raw_rank_scored", 1, true, true},
        E{"raw_compare_won", 1, true, true},
        E{"raw_terminal_selected", 1, true, true},
        E{"raw_cluster_resolved", 1, false, true},
        E{"terminal_lane_choice", 1, false, true},
        E{"terminal_residual_choice", 1, false, true},
        E{"terminal_final_choice", 1, false, true},
    }};
    const std::array<E, 14> aliasOnly{{
        E{"raw_alias_provisional_exclusion", 0, true, false},
        E{"raw_alias_provisional_exclusion", 1, true, false},
        E{"raw_alias_fallback_readmitted", 0, true, true},
        E{"raw_alias_fallback_readmitted", 1, true, true},
        E{"raw_support_provisional_exclusion", 0, true, false},
        E{"raw_support_allowed", 1, true, true},
        E{"raw_support_decisive_veto", 0, true, false},
        E{"raw_rank_scored", 1, true, true},
        E{"raw_compare_won", 1, true, true},
        E{"raw_terminal_selected", 1, true, true},
        E{"raw_cluster_resolved", 1, false, true},
        E{"terminal_lane_choice", 1, false, true},
        E{"terminal_residual_choice", 1, false, true},
        E{"terminal_final_choice", 1, false, true},
    }};
    // Three independent sparse floor/source-ID controls, all exercising
    // the unchanged native productive path within isolated foobar CI.
    const std::array<E, 11> supportAtFloor{{
        E{"raw_alias_provisional_exclusion", 0, true, false},
        E{"raw_alias_allowed", 1, true, true},
        E{"raw_alias_decisive_veto", 0, true, false},
        E{"raw_support_allowed", 1, true, true},
        E{"raw_rank_scored", 1, true, true},
        E{"raw_compare_won", 1, true, true},
        E{"raw_terminal_selected", 1, true, true},
        E{"raw_cluster_resolved", 1, false, true},
        E{"terminal_lane_choice", 1, false, true},
        E{"terminal_residual_choice", 1, false, true},
        E{"terminal_final_choice", 1, false, true},
    }};
    const std::array<E, 12> supportBelowFloor{{
        E{"raw_alias_provisional_exclusion", 0, true, false},
        E{"raw_alias_allowed", 1, true, true},
        E{"raw_alias_decisive_veto", 0, true, false},
        E{"raw_support_provisional_exclusion", 1, true, false},
        E{"raw_support_fallback_readmitted", 1, true, true},
        E{"raw_rank_scored", 1, true, true},
        E{"raw_compare_won", 1, true, true},
        E{"raw_terminal_selected", 1, true, true},
        E{"raw_cluster_resolved", 1, false, true},
        E{"terminal_lane_choice", 1, false, true},
        E{"terminal_residual_choice", 1, false, true},
        E{"terminal_final_choice", 1, false, true},
    }};
    const std::array<E, 12> supportVetoOnly{{
        E{"raw_alias_allowed", 0, true, true},
        E{"raw_alias_allowed", 1, true, true},
        E{"raw_support_provisional_exclusion", 0, true, false},
        E{"raw_support_allowed", 1, true, true},
        E{"raw_support_decisive_veto", 0, true, false},
        E{"raw_rank_scored", 1, true, true},
        E{"raw_compare_won", 1, true, true},
        E{"raw_terminal_selected", 1, true, true},
        E{"raw_cluster_resolved", 1, false, true},
        E{"terminal_lane_choice", 1, false, true},
        E{"terminal_residual_choice", 1, false, true},
        E{"terminal_final_choice", 1, false, true},
    }};
    const auto eventMatches = [](const MirCiSelectorEvent& event,
                                 const E& expected) {
        return std::strcmp(event.reason, expected.reason) == 0 &&
               event.source_index == expected.source &&
               event.raw == expected.raw &&
               event.included == expected.included &&
               event.bpm == (expected.source == 0 ? 103.0 : 129.0);
    };
    const auto allEvents = mir_ci_primary_selector_events();
    // The productive RAW-ingress observer now precedes the existing selector
    // chronology. Verify BOTH measured source objects, then keep the original
    // exact expected reason/order/source-index checks for every fallback case.
    const auto ingressMatches = [&](const MirCiSelectorEvent& event,
                                    std::size_t index) {
        if (index >= board.raw_candidates.size() ||
            event.reason == nullptr ||
            std::strcmp(event.reason, "raw_ingest_measured_witness") != 0 ||
            !event.raw || !event.included || !event.has_tie_metrics ||
            event.source_index != index)
            return false;
        const auto& measured = board.raw_candidates[index];
        return event.bpm == measured.bpm &&
               event.score == measured.synthetic_support &&
               event.tie_metrics == std::array<double, 4>{
                   measured.synthetic_winner_support,
                   measured.score_sum, measured.best_combined_score,
                   static_cast<double>(measured.rows)};
    };
    const auto ingressCount = board.raw_candidates.size();
    if (ingressCount != 2 || allEvents.size() < ingressCount) return false;
    for (std::size_t i = 0; i < ingressCount; ++i)
        if (!ingressMatches(allEvents[i], i)) return false;
    // Corrupt the observed original-host event: unknown reason, swapped
    // source, forged support/tuple and exclusion must all fail closed.
    auto corrupted = allEvents[0];
    corrupted.reason = "raw_unrecognized_ingress";
    if (ingressMatches(corrupted, 0)) return false;
    corrupted = allEvents[0];
    corrupted.source_index = 1;
    if (ingressMatches(corrupted, 0)) return false;
    corrupted = allEvents[0];
    corrupted.included = false;
    if (ingressMatches(corrupted, 0)) return false;
    corrupted = allEvents[0];
    corrupted.score += 1.0;
    if (ingressMatches(corrupted, 0)) return false;
    corrupted = allEvents[0];
    corrupted.tie_metrics[0] += 1.0;
    if (ingressMatches(corrupted, 0)) return false;
    // Keep the legacy strict selector chronology and its positive/negative
    // Python source contract literally intact on the post-ingress subspan.
    const auto events = allEvents.subspan(ingressCount);
    const auto check = [&](const auto& expected) {
        if (events.size() != expected.size()) return false;
        for (std::size_t i = 0; i < expected.size(); ++i) {
            if (!eventMatches(events[i], expected[i]))
                return false;
        }
        return true;
    };
    if (variant == 0 && !check(fallbackBoth)) return false;
    if (variant == 1 && !check(directOnly)) return false;
    if (variant == 2 && !check(aliasOnly)) return false;
    if (variant == 3 && !check(supportAtFloor)) return false;
    if (variant == 4 && !check(supportBelowFloor)) return false;
    if (variant == 5 && !check(supportVetoOnly)) return false;
    // Exact native source-index terminal and at least one genuine raw
    // comparator; first alias exclusion must NOT be called a final veto.
    return true;
}


/* CI-only original productive general/harmonic rail boundaries.
 * 0 = General with two decisive out-of-rail excludes;
 * 1 = Harmonic with two decisive excludes and NO fallback;
 * 2 = General with zero in-rail sources, mandatory source-indexed readmission.
 * These are disposable FABRICATED MIR boards, not naturally decoded audio. */
bool native_rail_contract(int variant) {
    using namespace smart_tempo;
    using namespace smart_tempo::mir_pipeline;
    if (variant < 0 || variant > 2) return false;
    MirCandidateBoard board{};
    board.segment_count = 10;
    const int count = variant == 2 ? 2 : 3;
    for (int i=0; i<count; ++i) {
        MirRawCandidate candidate{};
        candidate.bpm = i==0 ? 30.0 : i==1 && count==3 ? 128.0 : 230.0;
        candidate.alias_bit = static_cast<uint16_t>(MirAlias::direct);
        candidate.alias_class = "direct";
        candidate.synthetic_support =
            variant == 1 ? (i < 2 ? .90 : .20) :
            (i == 0 ? .25 : i == 1 ? .35 : .20);
        candidate.synthetic_winner_support=.05;
        candidate.score_sum=.25;
        candidate.best_combined_score=.10;
        candidate.rows=1;
        board.raw_candidates.push_back(candidate);
    }
    const HodgkinsonTatumProbeResult mir{};
    const HodgkinsonMaterialRiskEvidence risk{};
    const auto result = compute_mir_primary_selection(
        board,mir,risk,nullptr,100.,160.,true);
    if (std::string_view(result.lane) !=
            (variant==1 ? "harmonic_conflict" : "general") ||
        !mir_ci_primary_selector_trace_complete())
        return false;
    const char* expected = variant==1 ? "harmonic_rail_decisive_veto"
                                    : "general_rail_decisive_veto";
    const char* fallback = "general_rail_fallback_readmitted";
    std::size_t excluded=0,readmitted=0,firstGate=0;
    std::size_t rank=0,compare=0,terminal=0;
    // New RAW ingress/selector telemetry is independent of the collapsed
    // general/harmonic rail decisions. Validate its original source identity
    // and reason rather than suppressing every RAW record unconditionally.
    std::array<bool, 3> rawIngressSeen{};
    const auto rawEvidence = [&](const MirCiSelectorEvent& event,
                                 std::array<bool, 3>& seen) {
        if (!event.raw || event.reason == nullptr ||
            event.source_index >= static_cast<std::size_t>(count) ||
            event.bpm != board.raw_candidates[event.source_index].bpm)
            return false;
        const std::string_view reason{event.reason};
        const auto& source = board.raw_candidates[event.source_index];
        if (reason == "raw_ingest_measured_witness") {
            if (seen[event.source_index] || !event.included ||
                !event.has_tie_metrics ||
                event.score != source.synthetic_support ||
                event.tie_metrics != std::array<double, 4>{
                    source.synthetic_winner_support, source.score_sum,
                    source.best_combined_score,
                    static_cast<double>(source.rows)})
                return false;
            seen[event.source_index] = true;
            return true;
        }
        if (reason == "raw_compare_won" || reason == "raw_compare_lost")
            return event.has_tie_metrics &&
                   event.included == (reason == "raw_compare_won");
        if (reason == "raw_alias_allowed" ||
            reason == "raw_alias_fallback_readmitted" ||
            reason == "raw_support_allowed" ||
            reason == "raw_support_fallback_readmitted" ||
            reason == "raw_rank_scored" ||
            reason == "raw_terminal_selected")
            return event.included;
        if (reason == "raw_alias_provisional_exclusion" ||
            reason == "raw_alias_decisive_veto" ||
            reason == "raw_support_provisional_exclusion" ||
            reason == "raw_support_decisive_veto" ||
            reason == "raw_rank_nonfinite_veto")
            return !event.included;
        return false; // Unknown RAW event must never be silently ignored.
    };
    bool checkedCorruption = false;
    for (const auto& row : mir_ci_primary_selector_events()) {
        if (row.raw) {
            if (!rawEvidence(row, rawIngressSeen)) return false;
            // Negative regressions run in the ORIGINAL host, on a genuine
            // observed RAW event rather than a separate mock trace.
            if (!checkedCorruption &&
                std::strcmp(row.reason, "raw_ingest_measured_witness") == 0) {
                auto corrupted = row;
                std::array<bool, 3> empty{};
                corrupted.reason = "raw_unrecognized_telemetry";
                if (rawEvidence(corrupted, empty)) return false;
                corrupted = row;
                corrupted.source_index = static_cast<std::size_t>(count);
                if (rawEvidence(corrupted, empty)) return false;
                corrupted = row;
                corrupted.included = !row.included;
                if (rawEvidence(corrupted, empty)) return false;
                corrupted = row;
                corrupted.tie_metrics[0] += 1.0;
                if (rawEvidence(corrupted, empty)) return false;
                checkedCorruption = true;
            }
            continue; // RAW observations do not increment rail counters.
        }
        if (std::strcmp(row.reason,expected)==0) {
            if (row.included || row.source_index==1 && variant!=2)
                return false;
            ++excluded;
        }
        if (std::strcmp(row.reason,fallback)==0) {
            if (!row.included || variant!=2) return false;
            ++readmitted;
        }
        if (std::strcmp(row.reason,variant==1 ? "harmonic_in_rail" :
                        "general_in_rail")==0 ||
            std::strcmp(row.reason,variant==1 ? "harmonic_out_of_rail" :
                        "general_out_of_rail_provisional")==0)
            ++firstGate;
        if (std::strcmp(row.reason,variant==1 ? "harmonic_rank_scored" :
                        "general_baseline_rank_scored")==0) ++rank;
        if (std::strcmp(row.reason,variant==1 ? "harmonic_compare_won" :
                        "general_baseline_compare_won")==0 ||
            std::strcmp(row.reason,variant==1 ? "harmonic_compare_lost" :
                        "general_baseline_compare_lost")==0) ++compare;
        if (std::strcmp(row.reason,"terminal_lane_choice")==0) ++terminal;
    }
    if (!checkedCorruption) return false;
    for (int i=0; i<count; ++i)
        if (!rawIngressSeen[static_cast<std::size_t>(i)]) return false;
    if (firstGate!=static_cast<std::size_t>(count)) return false;
    if (variant == 2)
        return excluded==0 && readmitted==2 && rank==2 &&
               compare==2 && terminal==1;
    return excluded==2 && readmitted==0 && rank==1 &&
           compare==1 && terminal==1 && result.selected_bpm==128.0;
}
// Actual low-pulse upper branch versus the same board with upper evidence
// removed. This is CI-only, fabricated and cannot establish music accuracy.
bool native_low_upper_contract(bool upperEnabled) {
    using namespace smart_tempo;
    using namespace smart_tempo::mir_pipeline;
    MirCandidateBoard board{};
    board.segment_count = 10;
    for (double bpm : {60.0, 110.0, 150.0}) {
        MirRawCandidate candidate{};
        candidate.bpm = bpm;
        candidate.alias_bit = static_cast<uint16_t>(MirAlias::direct);
        candidate.alias_class = "direct";
        candidate.synthetic_support = bpm == 110.0 ? .90 : .20;
        candidate.synthetic_winner_support = .10;
        candidate.score_sum = .50;
        candidate.best_combined_score = .30;
        candidate.rows = 1;
        candidate.pulse_score = bpm == 110.0 && upperEnabled ? .85 : .05;
        candidate.pulse_section_support =
            bpm == 110.0 && upperEnabled ? .85 : .05;
        board.raw_candidates.push_back(candidate);
    }
    MirRoutingContext route{};
    route.source_genres = "Chill";
    route.matched_token = "Chill";
    route.route_matched = true;
    const HodgkinsonTatumProbeResult mir{};
    const HodgkinsonMaterialRiskEvidence risk{};
    const auto selection = compute_mir_primary_selection(
        board, mir, risk, &route, 50.0, 88.0, true);
    if (std::string_view(selection.lane) != "low_pulse_context" ||
        !mir_ci_primary_selector_trace_complete()) return false;
    std::size_t upperGates = 0, branchVetoes = 0, upperRanks = 0;
    std::size_t upperCompares = 0, thresholdGates = 0;
    for (const auto& row : mir_ci_primary_selector_events()) {
        if (std::strcmp(row.reason, "low_upper_gate_allowed") == 0 ||
            std::strcmp(row.reason, "low_upper_gate_provisional_exclusion") == 0) {
            if (row.raw || row.source_index >= 3 ||
                row.included != (upperEnabled && row.source_index == 1))
                return false;
            ++upperGates;
        } else if (std::strcmp(row.reason, "low_upper_branch_veto") == 0) {
            if (row.raw || row.included || row.source_index == 1 ||
                !upperEnabled) return false;
            ++branchVetoes;
        } else if (std::strcmp(row.reason, "low_rank_scored") == 0) {
            if (upperEnabled && row.source_index != 1) return false;
            ++upperRanks;
        } else if (std::strcmp(row.reason, "low_compare_won") == 0 ||
                   std::strcmp(row.reason, "low_compare_lost") == 0) {
            if (upperEnabled && (row.source_index != 1 ||
                std::strcmp(row.reason, "low_compare_won") != 0))
                return false;
            ++upperCompares;
        } else if (std::strcmp(row.reason, "low_threshold_allowed") == 0 ||
                   std::strcmp(row.reason, "low_threshold_provisional_exclusion") == 0) {
            ++thresholdGates;
        }
    }
    if (upperGates != 3) return false;
    return upperEnabled
        ? branchVetoes == 2 && upperRanks == 1 &&
          upperCompares == 1 && thresholdGates == 0
        : branchVetoes == 0 && thresholdGates == 3 &&
          upperRanks >= 1 && upperCompares >= 1;
}

bool write_native_low_upper_marker() {
    if (!native_low_upper_contract(true) ||
        !native_low_upper_contract(false)) return false;
    const std::wstring output = g_ci_fixture + L".native-low-upper";
    const HANDLE handle = ::CreateFileW(
        output.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
        FILE_ATTRIBUTE_NORMAL, nullptr);
    if (handle == INVALID_HANDLE_VALUE) return false;
    constexpr char proof[] = "SMART_TEMPO_CI_NATIVE_LOW_UPPER=PASS\n";
    DWORD written = 0;
    const bool ok = ::WriteFile(handle, proof,
        static_cast<DWORD>(sizeof(proof)-1), &written, nullptr) &&
        written == sizeof(proof)-1;
    ::CloseHandle(handle);
    return ok;
}

bool write_native_rail_marker() {
    if (!native_rail_contract(0) || !native_rail_contract(1) ||
        !native_rail_contract(2)) return false;
    const std::wstring path=g_ci_fixture+L".native-cluster-rail";
    HANDLE handle=::CreateFileW(path.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,
                                FILE_ATTRIBUTE_NORMAL,nullptr);
    if (handle==INVALID_HANDLE_VALUE) return false;
    constexpr char proof[]="SMART_TEMPO_CI_NATIVE_RAIL=PASS\n";
    DWORD written=0;
    const bool ok=::WriteFile(handle,proof,
        static_cast<DWORD>(sizeof(proof)-1),&written,nullptr) &&
        written==sizeof(proof)-1;
    ::CloseHandle(handle);
    return ok;
}

// Two equal-BPM aliases collapse into one cluster. In the positive case the
// winning RAW object must first survive both native fallbacks and displace the
// incumbent. The control reaches the same BPM through the direct-alias path.
bool native_raw_duplicate_identity_contract(bool requireReadmission) {
    using namespace smart_tempo;
    using namespace smart_tempo::mir_pipeline;
    MirCandidateBoard board{};
    board.segment_count = 10;
    for (int i = 0; i < 2; ++i) {
        MirRawCandidate raw{};
        raw.bpm = 129.0;
        raw.alias_bit = static_cast<uint16_t>(
            i == 0 ? MirAlias::quarter :
            requireReadmission ? MirAlias::one_third : MirAlias::direct);
        raw.alias_class = i == 0 ? "quarter" : requireReadmission ? "one_third" : "direct";
        raw.synthetic_support = i == 0 ? .01 : requireReadmission ? .02 : .80;
        raw.synthetic_winner_support = .01;
        raw.score_sum = i == 0 ? .10 : 3.0;
        raw.best_combined_score = i == 0 ? .10 : .90;
        raw.rows = 1;
        board.raw_candidates.push_back(raw);
    }
    MirRoutingContext route{};
    route.source_genres = "Acapella";
    route.matched_token = "Acapella";
    route.route_matched = true;
    const HodgkinsonTatumProbeResult mir{};
    const HodgkinsonMaterialRiskEvidence risk{};
    const auto result = compute_mir_primary_selection(
        board, mir, risk, &route, 111.0, 157.0, true);
    if (std::string_view(result.lane) != "sparse_or_acapella" ||
        result.selected_bpm != 129.0 || result.candidate_count != 1 ||
        !mir_ci_primary_selector_trace_complete()) return false;
    const auto& collapsed = mir_ci_primary_selector_pool();
    if (collapsed.size() != 1) return false;
    const auto events = mir_ci_primary_selector_events();
    struct ExpectedEvent {
        const char* reason;
        std::size_t source;
        bool raw;
        bool included;
    };
    using E = ExpectedEvent;
    constexpr std::array positive{
        E{"raw_alias_provisional_exclusion", 0, true, false},
        E{"raw_alias_provisional_exclusion", 1, true, false},
        E{"raw_alias_fallback_readmitted", 0, true, true},
        E{"raw_alias_fallback_readmitted", 1, true, true},
        E{"raw_support_provisional_exclusion", 0, true, false},
        E{"raw_support_provisional_exclusion", 1, true, false},
        E{"raw_support_fallback_readmitted", 0, true, true},
        E{"raw_support_fallback_readmitted", 1, true, true},
        E{"raw_rank_scored", 0, true, true},
        E{"raw_compare_won", 0, true, true},
        E{"raw_rank_scored", 1, true, true},
        E{"raw_compare_won", 1, true, true},
    };
    constexpr std::array control{
        E{"raw_alias_provisional_exclusion", 0, true, false},
        E{"raw_alias_allowed", 1, true, true},
        E{"raw_alias_decisive_veto", 0, true, false},
        E{"raw_support_allowed", 1, true, true},
        E{"raw_rank_scored", 1, true, true},
        E{"raw_compare_won", 1, true, true},
    };
    constexpr std::array terminal{
        E{"raw_terminal_selected", 1, true, true},
        E{"raw_cluster_resolved", 0, false, true},
        E{"terminal_lane_choice", 0, false, true},
        E{"terminal_residual_choice", 0, false, true},
        E{"terminal_final_choice", 0, false, true},
    };
    const auto matches = [](const MirCiSelectorEvent& event, const E& expected) {
        return event.reason != nullptr && std::strcmp(event.reason, expected.reason) == 0 &&
            event.source_index == expected.source && event.raw == expected.raw &&
            event.included == expected.included && event.bpm == 129.0;
    };
    const std::span<const E> gates = requireReadmission
        ? std::span<const E>{positive} : std::span<const E>{control};
    constexpr std::size_t ingressCount = 2;
    const std::size_t rawPos = ingressCount + gates.size();
    const std::size_t clusterPos = rawPos + 1;
    if (events.size() != rawPos + terminal.size()) return false;
    for (std::size_t i = 0; i < ingressCount; ++i)
        if (!matches(events[i], E{"raw_ingest_measured_witness", i, true, true}))
            return false;
    for (std::size_t i = 0; i < gates.size(); ++i)
        if (!matches(events[ingressCount + i], gates[i])) return false;
    for (std::size_t i = 0; i < terminal.size(); ++i)
        if (!matches(events[rawPos + i], terminal[i])) return false;

    if (requireReadmission) {
        // Swap only the winning source index, preserving the BPM and all
        // metrics. Both the second readmission and its comparator must bind
        // the same source as the terminal RAW pointer.
        for (std::size_t i : {std::size_t{3}, std::size_t{7}, gates.size() - 1}) {
            auto forged = events[ingressCount + i];
            forged.source_index = 0;
            if (matches(forged, gates[i])) return false;
        }
    }
    const auto rawBridgeMatches = [&](const MirCiSelectorEvent& event) {
        const auto& source = board.raw_candidates[1];
        return event.raw && event.included && event.source_index == 1 &&
            event.reason != nullptr &&
            std::strcmp(event.reason, "raw_terminal_selected") == 0 &&
            event.bpm == source.bpm &&
            event.score == source.synthetic_support && event.has_tie_metrics &&
            event.tie_metrics == std::array<double, 4>{
                source.synthetic_winner_support, source.score_sum,
                source.best_combined_score, static_cast<double>(source.rows)};
    };
    const auto clusterBridgeMatches = [&](const MirCiSelectorEvent& event) {
        const auto& source = collapsed[0];
        return !event.raw && event.included && event.source_index == 0 &&
            event.reason != nullptr &&
            std::strcmp(event.reason, "raw_cluster_resolved") == 0 &&
            event.bpm == source.bpm && event.score == source.support &&
            event.has_tie_metrics &&
            event.tie_metrics == std::array<double, 4>{
                source.winner_support, source.score_sum,
                source.best_combined_score, static_cast<double>(source.rows)};
    };
    if (!rawBridgeMatches(events[rawPos]) ||
        !clusterBridgeMatches(events[clusterPos])) return false;
    // Corruption checks on original-host events sharing the same BPM.
    auto corrupt = events[rawPos];
    corrupt.source_index = 0;
    if (rawBridgeMatches(corrupt)) return false;
    corrupt = events[rawPos];
    corrupt.score += 1.0;
    if (rawBridgeMatches(corrupt)) return false;
    corrupt = events[rawPos];
    corrupt.tie_metrics[1] += 1.0;
    if (rawBridgeMatches(corrupt)) return false;
    corrupt = events[clusterPos];
    corrupt.raw = true;
    if (clusterBridgeMatches(corrupt)) return false;
    corrupt = events[clusterPos];
    corrupt.score += 1.0;
    if (clusterBridgeMatches(corrupt)) return false;
    corrupt = events[clusterPos];
    corrupt.tie_metrics[0] += 1.0;
    if (clusterBridgeMatches(corrupt)) return false;
    return true;
}

// Exercises the actual production RAW eligibility fence in the original
// foobar host. These are disposable numeric boards, NOT private BPM references
// or evidence of decoded-audio RAW-lane reachability.
bool native_raw_audio_evidence_gate_contract() {
    using namespace smart_tempo;
    using namespace smart_tempo::mir_pipeline;
    const auto makeMeasured = [] {
        MirRawCandidate raw{};
        raw.bpm = 129.0;
        raw.alias_bit = static_cast<uint16_t>(MirAlias::direct);
        raw.alias_class = "direct";
        raw.rows = 1;
        raw.score_sum = 2.0;
        raw.best_combined_score = .40;
        raw.synthetic_support = .60;
        return raw;
    };
    MirRoutingContext route{};
    route.source_genres = "Acapella 220 BPM";
    route.matched_token = "Acapella 220 BPM";
    route.route_matched = true;
    const HodgkinsonTatumProbeResult mir{};
    const HodgkinsonMaterialRiskEvidence risk{};
    const auto run = [&](const MirCandidateBoard& board) {
        return compute_mir_primary_selection(
            board, mir, risk, &route, 111.0, 157.0, true);
    };
    const auto checkSingle = [&](const MirRawCandidate& raw, bool allowed) {
        MirCandidateBoard board{};
        board.segment_count = 10;
        board.raw_candidates.push_back(raw);
        const auto result = run(board);
        // Native original-host ingress witness, including rejected measured
        // objects; compare the exact source index and unmodified metrics.
        std::size_t ingressCount = 0;
        for (const auto& event : mir_ci_primary_selector_events()) {
            if (std::strcmp(event.reason, "raw_ingest_measured_witness") != 0)
                continue;
            if (++ingressCount != 1 || !event.raw ||
                event.source_index != 0 || event.bpm != raw.bpm ||
                event.included != allowed || !event.has_tie_metrics ||
                (std::isnan(raw.synthetic_support)
                    ? !std::isnan(event.score)
                    : event.score != raw.synthetic_support) ||
                event.tie_metrics[0] != raw.synthetic_winner_support ||
                event.tie_metrics[1] != raw.score_sum ||
                event.tie_metrics[2] != raw.best_combined_score ||
                event.tie_metrics[3] != static_cast<double>(raw.rows))
                return false;
        }
        if (ingressCount != 1 || !mir_ci_primary_selector_trace_complete())
            return false;
        return allowed
            ? result.candidate_count == 1 && result.candidate &&
              result.selected_bpm == 129.0 && result.review_hold &&
              !result.auto_candidate
            : result.candidate_count == 0 && !result.candidate &&
              !result.auto_candidate && result.decision_class != nullptr &&
              std::string_view(result.decision_class) == "no_candidate";
    };
    const auto measured = makeMeasured();
    if (!checkSingle(measured, true)) return false;
    // Inclusive upper bound is valid; finite fractions above one are not.
    auto boundedSupport = measured;
    boundedSupport.synthetic_support = 1.0;
    if (!checkSingle(boundedSupport, true)) return false;
    auto boundedWinner = measured;
    boundedWinner.synthetic_winner_support = 1.0;
    if (!checkSingle(boundedWinner, true)) return false;
    auto excessiveSupport = measured;
    excessiveSupport.synthetic_support = 1.01;
    if (!checkSingle(excessiveSupport, false)) return false;
    auto excessiveWinner = measured;
    excessiveWinner.synthetic_winner_support = 1.01;
    if (!checkSingle(excessiveWinner, false)) return false;
    auto pulse = measured;
    pulse.rows = 0;
    pulse.score_sum = 0.0;
    pulse.best_combined_score = 0.0;
    pulse.pulse_score = .25;
    if (!checkSingle(pulse, true)) return false;
    auto continuous = measured;
    continuous.rows = 0;
    continuous.score_sum = 0.0;
    continuous.best_combined_score = 0.0;
    continuous.continuous_score = .30;
    if (!checkSingle(continuous, true)) return false;
    auto noAudio = measured;
    noAudio.rows = 0;
    noAudio.score_sum = 0.0;
    noAudio.best_combined_score = 0.0;
    noAudio.synthetic_support = 1.0; // forged support is not an audio measurement
    if (!checkSingle(noAudio, false)) return false;
    auto badAlias = measured;
    badAlias.alias_class = "unknown";
    if (!checkSingle(badAlias, false)) return false;
    auto mismatchedAlias = measured;
    mismatchedAlias.alias_bit = static_cast<uint16_t>(MirAlias::half);
    if (!checkSingle(mismatchedAlias, false)) return false;
    auto compatibleAliasUnion = measured;
    compatibleAliasUnion.alias_bit |= static_cast<uint16_t>(MirAlias::half);
    if (!checkSingle(compatibleAliasUnion, true)) return false;
    auto badRail = measured;
    badRail.bpm = -1.0; // invalid numeric BPM; positive out-of-rail is a later policy decision
    if (!checkSingle(badRail, false)) return false;
    auto badNan = measured;
    badNan.synthetic_support = std::numeric_limits<double>::quiet_NaN();
    if (!checkSingle(badNan, false)) return false;
    auto badNegative = measured;
    badNegative.score_sum = -1.0;
    if (!checkSingle(badNegative, false)) return false;

    // Poison with apparent high direct support must not steer the lane,
    // survive RAW fallback or cause an automatic writer candidate.
    MirCandidateBoard mixed{};
    mixed.segment_count = 10;
    noAudio.bpm = 180.0;
    mixed.raw_candidates.push_back(noAudio);
    mixed.raw_candidates.push_back(measured);
    const auto result = run(mixed);
    if (result.candidate_count != 1 || result.selected_bpm != 129.0 ||
        result.lane_best_support != .60 ||
        result.lane_high_direct_support != 0.0 ||
        !result.review_hold || result.auto_candidate ||
        !mir_ci_primary_selector_trace_complete()) return false;
    bool veto = false, validRank = false;
    for (const auto& event : mir_ci_primary_selector_events()) {
        if (std::strcmp(event.reason, "raw_audio_evidence_veto") == 0) {
            if (veto || event.source_index != 0 || !event.raw ||
                event.included) return false;
            veto = true;
        }
        if (std::strcmp(event.reason, "raw_rank_scored") == 0) {
            if (event.source_index != 1 || !event.raw) return false;
            validRank = true;
        }
    }
    return veto && validRank;
}


 // A finite raw measurement can still overflow a weighted ranking score.
 // This test uses the original native selector with two numeric audio
 // witnesses: the overflowed rank must not replace the healthy one.
 bool native_raw_nonfinite_rank_veto_contract() {
     using namespace smart_tempo;
     using namespace smart_tempo::mir_pipeline;
     MirCandidateBoard board{};
     board.segment_count = 10;
     MirRawCandidate healthy{};
     healthy.bpm = 129.0;
     healthy.alias_bit = static_cast<uint16_t>(MirAlias::direct);
     healthy.alias_class = "direct";
     healthy.rows = 1;
     healthy.score_sum = 2.0;
     healthy.best_combined_score = .40;
     healthy.synthetic_support = .60;
     board.raw_candidates.push_back(healthy);
     auto overflow = healthy;
     overflow.bpm = 130.0;
     overflow.best_combined_score = std::numeric_limits<double>::max();
     board.raw_candidates.push_back(overflow);
     MirRoutingContext route{};
     route.source_genres = "Acapella 220 BPM";
     route.matched_token = "Acapella 220 BPM";
     route.route_matched = true;
     const HodgkinsonTatumProbeResult mir{};
     const HodgkinsonMaterialRiskEvidence risk{};
     const auto result = compute_mir_primary_selection(
         board, mir, risk, &route, 111.0, 157.0, true);
     if (!result.candidate || !mir_ci_primary_selector_trace_complete())
         return false;
     bool rejectedOverflow = false;
     bool finiteWinner = false;
     for (const auto& event : mir_ci_primary_selector_events()) {
         if (std::strcmp(event.reason, "raw_rank_nonfinite_veto") == 0) {
             if (rejectedOverflow || !event.raw || event.source_index != 1 ||
                 event.included || event.score != 0.0)
                 return false;
             rejectedOverflow = true;
         }
         if (std::strcmp(event.reason, "raw_terminal_selected") == 0) {
             if (finiteWinner || !event.raw || event.source_index != 0 ||
                 !event.included)
                 return false;
             finiteWinner = true;
         }
         if (std::strcmp(event.reason, "raw_rank_scored") == 0 &&
             (!std::isfinite(event.score) || event.source_index != 0))
             return false;
     }
     return rejectedOverflow && finiteWinner;
 }

// Ingestion is a production entry point: a malformed audio witness must
// neither create an eligible RAW object nor poison an existing valid one.
// All data below are disposable numeric synthetic values, not owner BPMs.
bool native_raw_ingest_sanitization_contract() {
    using namespace smart_tempo;
    using namespace smart_tempo::mir_pipeline;
    MirCandidateBoard board{};
    initialize_mir_candidate_board(board, 2);
    HodgkinsonFullMirSegmentCandidate top{};
    top.candidate_bpm = 129.0;
    top.segment_index = 0;
    top.combined_score = .80;
    top.quantization_score = .40;
    top.meter_score = .30;
    add_mir_topk_candidate(board, top);
    const auto findDirect = [&]() -> const MirRawCandidate* {
        for (const auto& row : board.raw_candidates)
            if (row.bpm == 129.0 && row.alias_class != nullptr &&
                std::strcmp(row.alias_class, "direct") == 0)
                return &row;
        return nullptr;
    };
    const auto* direct = findDirect();
    if (direct == nullptr || direct->rows != 1 ||
        direct->score_sum != .80 || direct->quant_sum != .40 ||
        direct->meter_sum != .30) return false;
    const auto topCount = board.raw_candidates.size();
    const auto stableTop = [&] {
        const auto* row = findDirect();
        return board.raw_candidates.size() == topCount && row != nullptr &&
            row->rows == 1 && row->score_sum == .80 &&
            row->quant_sum == .40 && row->meter_sum == .30;
    };
    auto badTop = top;
    badTop.combined_score = std::numeric_limits<double>::quiet_NaN();
    add_mir_topk_candidate(board, badTop);
    badTop = top;
    badTop.quantization_score = std::numeric_limits<double>::infinity();
    add_mir_topk_candidate(board, badTop);
    badTop = top;
    badTop.meter_score = -.1;
    add_mir_topk_candidate(board, badTop);
    badTop = top;
    badTop.combined_score = badTop.quantization_score = badTop.meter_score = 0.0;
    add_mir_topk_candidate(board, badTop);
    if (!stableTop()) return false;

    HodgkinsonAliasPulseEvidence pulse{};
    pulse.alias_bpm = 129.0;
    pulse.alias_class = "direct";
    pulse.route_valid = true;
    pulse.pulse_score = .25;
    pulse.section_support = .45;
    pulse.phase_vs = .20;
    pulse.axial_phase_vs = .15;
    add_mir_alias_pulse_evidence(board, pulse);
    if (findDirect() == nullptr || findDirect()->pulse_score != .25) return false;
    auto badPulse = pulse;
    badPulse.pulse_score = std::numeric_limits<double>::quiet_NaN();
    add_mir_alias_pulse_evidence(board, badPulse);
    badPulse = pulse;
    badPulse.section_support = std::numeric_limits<double>::infinity();
    add_mir_alias_pulse_evidence(board, badPulse);
    badPulse = pulse;
    badPulse.phase_vs = -.2;
    add_mir_alias_pulse_evidence(board, badPulse);
    badPulse = pulse;
    badPulse.alias_class = nullptr;
    add_mir_alias_pulse_evidence(board, badPulse);
    badPulse = pulse;
    badPulse.alias_class = "unknown";
    add_mir_alias_pulse_evidence(board, badPulse);
    badPulse = pulse;
    badPulse.route_valid = false;
    add_mir_alias_pulse_evidence(board, badPulse);
    badPulse = pulse;
    badPulse.pulse_score = 1.01;
    add_mir_alias_pulse_evidence(board, badPulse);
    badPulse = pulse;
    badPulse.section_support = 1.01;
    add_mir_alias_pulse_evidence(board, badPulse);
    badPulse = pulse;
    badPulse.phase_vs = 1.01;
    add_mir_alias_pulse_evidence(board, badPulse);
    badPulse = pulse;
    badPulse.axial_phase_vs = 1.01;
    add_mir_alias_pulse_evidence(board, badPulse);
    if (!stableTop() || findDirect()->pulse_score != .25 ||
        findDirect()->pulse_section_support != .45) return false;

    HodgkinsonContinuousRefinementEvidence continuous{};
    continuous.best_bpm = 129.0;
    continuous.alias_class = "direct";
    continuous.route_valid = true;
    continuous.best_score = .50;
    continuous.score_ratio = 1.25;
    continuous.section_support = .50;
    continuous.section_stability = .60;
    add_mir_continuous_refinement_evidence(board, continuous);
    if (findDirect() == nullptr || findDirect()->continuous_score != .50 ||
        findDirect()->rows != 2) return false;
    const auto validScore = findDirect()->score_sum;
    auto badContinuous = continuous;
    badContinuous.best_score = std::numeric_limits<double>::quiet_NaN();
    add_mir_continuous_refinement_evidence(board, badContinuous);
    badContinuous = continuous;
    badContinuous.score_ratio = std::numeric_limits<double>::infinity();
    add_mir_continuous_refinement_evidence(board, badContinuous);
    badContinuous = continuous;
    badContinuous.section_stability = -.2;
    add_mir_continuous_refinement_evidence(board, badContinuous);
    badContinuous = continuous;
    badContinuous.alias_class = nullptr;
    add_mir_continuous_refinement_evidence(board, badContinuous);
    badContinuous = continuous;
    badContinuous.alias_class = "unknown";
    add_mir_continuous_refinement_evidence(board, badContinuous);
    badContinuous = continuous;
    badContinuous.route_valid = false;
    add_mir_continuous_refinement_evidence(board, badContinuous);
    badContinuous = continuous;
    badContinuous.section_support = 1.01;
    add_mir_continuous_refinement_evidence(board, badContinuous);
    badContinuous = continuous;
    badContinuous.section_stability = 1.01;
    add_mir_continuous_refinement_evidence(board, badContinuous);
    if (board.raw_candidates.size() != topCount ||
        findDirect()->continuous_score != .50 ||
        findDirect()->score_sum != validScore ||
        findDirect()->rows != 2 ||
        findDirect()->pulse_score != .25) return false;

    // Poison first, valid second: malformed evidence cannot seed an
    // empty board, and the subsequent real measurement remains eligible.
    MirCandidateBoard clean{};
    initialize_mir_candidate_board(clean, 2);
    add_mir_topk_candidate(clean, badTop);
    add_mir_alias_pulse_evidence(clean, badPulse);
    add_mir_continuous_refinement_evidence(clean, badContinuous);
    if (!clean.raw_candidates.empty()) return false;
    add_mir_topk_candidate(clean, top);
    return !clean.raw_candidates.empty() &&
           clean.raw_candidates.size() == topCount;
}

// Audio evidence aliases may arrive in temporary caller-owned buffers. RAW
// identity must remain stable after those buffers change; zero decoded
// segments must never create a pulse/continuous-only measured candidate.
bool native_raw_alias_lifetime_and_empty_board_contract() {
    using namespace smart_tempo;
    using namespace smart_tempo::mir_pipeline;
    MirCandidateBoard empty{};
    initialize_mir_candidate_board(empty, 0);
    HodgkinsonAliasPulseEvidence pulse{};
    pulse.alias_bpm = 129.0;
    char pulseAlias[] = "direct";
    pulse.alias_class = pulseAlias;
    pulse.route_valid = true;
    pulse.pulse_score = .25;
    pulse.section_support = .45;
    pulse.phase_vs = .20;
    pulse.axial_phase_vs = .15;
    HodgkinsonContinuousRefinementEvidence continuous{};
    continuous.best_bpm = 130.0;
    char continuousAlias[] = "direct";
    continuous.alias_class = continuousAlias;
    continuous.route_valid = true;
    continuous.best_score = .50;
    continuous.score_ratio = 1.25;
    continuous.section_support = .50;
    continuous.section_stability = .60;
    add_mir_alias_pulse_evidence(empty, pulse);
    add_mir_continuous_refinement_evidence(empty, continuous);
    if (!empty.raw_candidates.empty()) return false;

    MirCandidateBoard board{};
    initialize_mir_candidate_board(board, 2);
    add_mir_alias_pulse_evidence(board, pulse);
    add_mir_continuous_refinement_evidence(board, continuous);
    if (board.raw_candidates.size() != 2) return false;
    pulseAlias[0] = 'x';
    continuousAlias[0] = 'x';
    for (const auto& raw : board.raw_candidates) {
        if (raw.alias_class == nullptr ||
            std::strcmp(raw.alias_class, "direct") != 0 ||
            raw.alias_bit != static_cast<uint16_t>(MirAlias::direct))
            return false;
    }
    const auto collapsed = collapse_mir_candidates(board);
    if (collapsed.size() != 2) return false;
    bool sawPulse = false, sawContinuous = false;
    for (const auto& raw : board.raw_candidates) {
        sawPulse |= raw.bpm == 129.0 && raw.pulse_score == .25;
        sawContinuous |= raw.bpm == 130.0 && raw.continuous_score == .50;
    }
    return sawPulse && sawContinuous;
}

// A finite decoded-audio score may still overflow when added to a prior
// witness. TopK must reject the ENTIRE multi-alias row, not partially update
// healthy siblings. Continuous refinement has the same source boundary.
bool native_raw_accumulator_overflow_contract() {
    using namespace smart_tempo;
    using namespace smart_tempo::mir_pipeline;
    MirCandidateBoard board{};
    initialize_mir_candidate_board(board, 2);
    HodgkinsonFullMirSegmentCandidate top{};
    top.candidate_bpm = 129.0;
    top.segment_index = 0;
    top.combined_score = .80;
    top.quantization_score = .40;
    top.meter_score = .30;
    add_mir_topk_candidate(board, top);
    if (board.raw_candidates.size() < 2) return false;
    MirRawCandidate* direct = nullptr;
    for (auto& raw : board.raw_candidates)
        if (raw.bpm == 129.0 && raw.alias_class != nullptr &&
            std::strcmp(raw.alias_class, "direct") == 0) direct = &raw;
    if (direct == nullptr) return false;
    direct->score_sum = std::numeric_limits<double>::max() * .75;
    const auto baseline = board.raw_candidates;
    const auto unchanged = [&] {
        if (board.raw_candidates.size() != baseline.size()) return false;
        for (std::size_t i = 0; i < baseline.size(); ++i) {
            const auto& before = baseline[i];
            const auto& after = board.raw_candidates[i];
            if (before.bpm != after.bpm ||
                before.score_sum != after.score_sum ||
                before.quant_sum != after.quant_sum ||
                before.meter_sum != after.meter_sum ||
                before.rows != after.rows ||
                before.winner_rows != after.winner_rows ||
                before.segment_hits != after.segment_hits ||
                before.winner_segment_hits != after.winner_segment_hits ||
                before.segments != after.segments ||
                before.winner_segments != after.winner_segments ||
                before.continuous_score != after.continuous_score)
                return false;
        }
        return true;
    };
    auto large = top;
    large.segment_index = 1;
    large.combined_score = std::numeric_limits<double>::max() * .75;
    add_mir_topk_candidate(board, large);
    if (!unchanged()) return false;
    HodgkinsonContinuousRefinementEvidence continuous{};
    continuous.best_bpm = 129.0;
    continuous.alias_class = "direct";
    continuous.best_score = large.combined_score;
    continuous.route_valid = true;
    continuous.score_ratio = 1.25;
    continuous.section_support = .5;
    continuous.section_stability = .5;
    add_mir_continuous_refinement_evidence(board, continuous);
    if (!unchanged()) return false;
    // A valid later measurement must still pass without resetting the board.
    top.segment_index = 1;
    add_mir_topk_candidate(board, top);
    if (board.raw_candidates.size() != baseline.size()) return false;
    for (const auto& raw : board.raw_candidates)
        if (raw.rows != 2 || raw.segment_hits != 2 ||
            raw.segments.size() != 2 || raw.segments[1] != 1 ||
            !std::isfinite(raw.score_sum)) return false;
    return true;
}

bool write_native_raw_fallback_marker() {
    if (!native_raw_alias_lifetime_and_empty_board_contract() ||
        !native_raw_nonfinite_rank_veto_contract() ||
        !native_raw_accumulator_overflow_contract() ||
        !native_raw_ingest_sanitization_contract() ||
        !native_raw_audio_evidence_gate_contract() ||
        !native_raw_fallback_contract(0) ||
        !native_raw_fallback_contract(1) ||
        !native_raw_fallback_contract(2) ||
        !native_raw_fallback_contract(3) ||
        !native_raw_fallback_contract(4) ||
        !native_raw_fallback_contract(5) ||
        !native_raw_duplicate_identity_contract(true) ||
        !native_raw_duplicate_identity_contract(false))
        return false;
    const std::wstring output = g_ci_fixture + L".native-raw-fallback";
    const HANDLE handle = ::CreateFileW(
        output.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
        FILE_ATTRIBUTE_NORMAL, nullptr);
    if (handle == INVALID_HANDLE_VALUE) return false;
    constexpr char kPass[] = "SMART_TEMPO_CI_NATIVE_RAW_FALLBACK=PASS\n";
    DWORD written = 0;
    const bool ok = ::WriteFile(handle, kPass,
        static_cast<DWORD>(sizeof(kPass) - 1), &written, nullptr) &&
        written == sizeof(kPass) - 1;
    ::CloseHandle(handle);
    return ok;
}

bool write_native_continuous_marker() {
    // Run both centers on exactly the SAME fabricated sources. Reversing
    // only the route-center distance must reverse the measured incumbent
    // verdict. Fail closed if native C++ silently diverges from Python replay.
    if (!native_continuous_selector_contract(99., 99., 2, 0) ||
        !native_continuous_selector_contract(96., 96., 1, 1))
        return false;
    const std::wstring output = g_ci_fixture + L".native-continuous";
    const HANDLE handle = ::CreateFileW(
        output.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
        FILE_ATTRIBUTE_NORMAL, nullptr);
    if (handle == INVALID_HANDLE_VALUE) return false;
    constexpr char kPass[] = "SMART_TEMPO_CI_NATIVE_CONTINUOUS=PASS\n";
    DWORD written = 0;
    const bool ok = ::WriteFile(handle, kPass,
        static_cast<DWORD>(sizeof(kPass) - 1), &written, nullptr) &&
        written == sizeof(kPass) - 1;
    ::CloseHandle(handle);
    return ok;
}

// One original C++ General-144 selector on four independent fabricated
// boards: evidence promotion, evidence rejection, absent challenger and
// non-144 bypass. The BPM label is never a ground-truth input.
bool native_general_alt_contract(int variant) {
    using namespace smart_tempo;
    using namespace smart_tempo::mir_pipeline;
    if (variant < 0 || variant > 3) return false;
    MirCandidateBoard board{};
    board.segment_count = 10;
    for (int index = 0; index < 2; ++index) {
        MirRawCandidate raw{};
        raw.bpm = index == 0 ? 144.0 : variant == 2 ? 125.5 : 130.0;
        raw.alias_bit = static_cast<uint16_t>(
            index == 0 && variant != 3 ? MirAlias::three_halves : MirAlias::direct);
        raw.alias_class = index == 0 && variant != 3 ? "three_halves" : "direct";
        raw.synthetic_support = index == 0 ? .90 : .60;
        raw.synthetic_winner_support = index == 0 ? .50 : .20;
        raw.best_combined_score = index == 0 ? .50 :
            variant == 1 ? .55 : .75;
        raw.score_sum = index == 0 ? 12.0 : 1.0;
        raw.rows = 1;
        raw.pulse_score = .20;
        raw.pulse_section_support = .50;
        board.raw_candidates.push_back(raw);
    }
    const HodgkinsonTatumProbeResult mir{};
    const HodgkinsonMaterialRiskEvidence risk{};
    const auto result = compute_mir_primary_selection(
        board, mir, risk, nullptr, 98.0, 130.0, true);
    const double expected = variant == 0 ? 130.0 : 144.0;
    if (std::string_view(result.lane) != "general" ||
        std::string_view(result.lane_variant) != "general_144_soft" ||
        result.selected_bpm != expected ||
        !mir_ci_primary_selector_trace_complete()) return false;
    const auto events = mir_ci_primary_selector_events();
    const char* expectedReason = variant == 0
        ? "general_alt_challenger_promoted" : variant == 1
        ? "general_alt_challenger_rejected" : variant == 2
        ? "general_alt_no_challenger" : "general_alt_bypass_non144";
    std::size_t baseline = 0, resolutions = 0, baseEvidence = 0;
    std::size_t challengerEvidence = 0, altRank = 0, altCompare = 0;
    std::size_t laneTerminal = 0;
    for (const auto& event : events) {
        if (std::strcmp(event.reason, "general_alt_baseline_source") == 0) {
            if (event.raw || event.source_index != 0 ||
                event.bpm != 144.0) return false;
            ++baseline;
        } else if (std::strcmp(event.reason, expectedReason) == 0) {
            if (event.raw || event.source_index !=
                    (variant < 2 ? 1u : 0u) ||
                event.included != (variant != 1)) return false;
            ++resolutions;
        } else if (std::strcmp(event.reason, "general_alt_baseline_evidence") == 0) {
            if (event.source_index != 0 || std::abs(event.score - .56) > 1e-8)
                return false;
            ++baseEvidence;
        } else if (std::strcmp(event.reason, "general_alt_challenger_evidence") == 0) {
            if (event.source_index != 1 ||
                std::abs(event.score - (variant == 1 ? .61 : .81)) > 1e-8)
                return false;
            ++challengerEvidence;
        } else if (std::strcmp(event.reason, "general_alt_rank_scored") == 0) {
            if (event.source_index != 1) return false;
            ++altRank;
        } else if (std::strcmp(event.reason, "general_alt_compare_won") == 0) {
            if (event.source_index != 1 || !event.included) return false;
            ++altCompare;
        } else if (std::strcmp(event.reason, "terminal_lane_choice") == 0) {
            if (event.source_index != (variant == 0 ? 1u : 0u) ||
                event.bpm != expected) return false;
            ++laneTerminal;
        }
    }
    const bool compared = variant <= 1;
    return baseline == 1 && resolutions == 1 && laneTerminal == 1 &&
           baseEvidence == (compared ? 1u : 0u) &&
           challengerEvidence == (compared ? 1u : 0u) &&
           altRank == (compared ? 1u : 0u) &&
           altCompare == (compared ? 1u : 0u);
}

bool write_native_general_alt_marker() {
    for (int variant = 0; variant < 4; ++variant)
        if (!native_general_alt_contract(variant)) return false;
    const std::wstring path = g_ci_fixture + L".native-general-alt";
    const HANDLE handle = ::CreateFileW(path.c_str(), GENERIC_WRITE, 0,
        nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (handle == INVALID_HANDLE_VALUE) return false;
    constexpr char proof[] = "SMART_TEMPO_CI_NATIVE_GENERAL_ALT=PASS\n";
    DWORD written = 0;
    const bool ok = ::WriteFile(handle, proof,
        static_cast<DWORD>(sizeof(proof) - 1), &written, nullptr) &&
        written == sizeof(proof) - 1;
    ::CloseHandle(handle);
    return ok;
}

void CALLBACK run_ci_probe(HWND, UINT, UINT_PTR timer, DWORD) {
    // Complete foobar's one-time appearance wizard before invoking any menu.
    if (::FindWindowW(nullptr, L"Quick Appearance Setup") != nullptr) return;
    const std::wstring readyMarker = g_ci_fixture + L".ready";
    if (::GetFileAttributesW(readyMarker.c_str()) == INVALID_FILE_ATTRIBUTES) return;
    write_ci_status(L".native-probe-fired", "FIRED");
    ::KillTimer(nullptr, timer);
    g_ci_timer = 0;

    try {
        if (g_ci_preview) {
            // These inputs must be rejected before any external I/O.
            for (const char* disallowed : {"relative.wav", "https://invalid.invalid/track.wav",
                     "unpack://invalid", "file://C:relative.wav", "file://C:\\test.wav:stream",
                     R"(file://\\server\share\audio.wav)"}) {
                smart_tempo::v3::NativeInput negative;
                const auto* refusal = negative.admit(disallowed, fb2k::noAbort);
                if (!refusal || (std::strcmp(refusal, "NOT_NATIVE") &&
                                 std::strcmp(refusal, "NOT_LOCAL_DRIVE"))) {
                    write_ci_status(L".native-probe-failed", "PREVIEW_NEGATIVE"); return;
                }
            }
            const bool host_selection = g_ci_fixture.ends_with(L"\\preview-input.wav");
            const bool batch = smart_tempo::ci_fixture::balanced_first(g_ci_fixture);
            metadb_handle_list tracks;
            for (unsigned slot = 0; slot < (batch ? 40u : 1u); ++slot) {
                const auto carrier = batch ? smart_tempo::ci_fixture::balanced_slot(g_ci_fixture, slot) : g_ci_fixture;
                // Enumerate the actual decoder, including both CUE subsongs. The
                // simple playlist callback submits metadb hints even before dispatch.
                const pfc::stringcvt::string_utf8_from_wide path(carrier.c_str());
                smart_tempo::v3::NativeInput fixture;
                if (const auto* failure = fixture.admit(path.get_ptr(), fb2k::noAbort)) {
                    write_ci_status(L".native-probe-failed", failure); return;
                }
                if (!fixture.matches(carrier.c_str())) {
                    write_ci_status(L".native-probe-failed", "FIXTURE_IDENTITY"); return;
                }
                // Check the host's canonical spelling separately. The original
                // fixtures use the direct SDK URI. The music controls exercise
                // a handle made from the host spelling of the same physical file.
                pfc::string8 global, resolved;
                filesystem::g_get_canonical_path(path.get_ptr(), global);
                const auto* mapping = "NO_NATIVE";
                if (!global.is_empty() && filesystem::g_get_native_path(global.get_ptr(), resolved, fb2k::noAbort)
                        && !resolved.is_empty()) {
                    const pfc::stringcvt::string_wide_from_utf8 wide(resolved.get_ptr());
                    if (std::wcscmp(wide.get_ptr(), carrier.c_str()) == 0) {
                        mapping = filesystem::getLocalFS()->is_our_path(global.get_ptr()) ?
                            "LOCAL" : "OTHER_PROVIDER";
                    } else {
                        mapping = "DIFFERENT_PATH";
                    }
                }
                if (!slot) write_ci_status(L".v3-global-mapping", mapping);
                const char* selection = fixture.canonical.get_ptr();
                if (host_selection) {
                    smart_tempo::v3::NativeInput verified;
                    if (const auto* failure = verified.admit(global.get_ptr(), fb2k::noAbort)) {
                        const auto marker = std::string("HOST_") + failure;
                        write_ci_status(L".native-probe-failed", marker.c_str()); return;
                    }
                    if (!verified.matches(carrier.c_str()) ||
                        metadb::path_compare(verified.canonical.get_ptr(), selection)) {
                        write_ci_status(L".native-probe-failed", "HOST_IDENTITY"); return;
                    }
                    selection = global.get_ptr();
                }
                auto decoder = fixture.open_decoder(fb2k::noAbort);
                const bool cue = carrier.size() >= 4 &&
                    _wcsicmp(carrier.c_str()+carrier.size()-4, L".cue") == 0;
                const unsigned count = cue ? 2u : 1u;
                if (!decoder.is_valid() || decoder->get_subsong_count() != count) {
                    write_ci_status(L".native-probe-failed", "PREVIEW_DECODER_COUNT"); return;
                }
                for (unsigned i = 0; i < count; ++i) {
                    const auto id = decoder->get_subsong(i);
                    if ((!cue && id != 0) || (i && id == tracks[0]->get_subsong_index())) {
                        write_ci_status(L".native-probe-failed", "PREVIEW_DECODER_ID"); return;
                    }
                    auto track = metadb::get()->handle_create(selection, id);
                    if (!track.is_valid() || track->get_subsong_index() != id) {
                        write_ci_status(L".native-probe-failed", "PREVIEW_HANDLE_ID"); return;
                    }
                    smart_tempo::v3::NativeInput selected;
                    if (const auto* failure = selected.admit(track->get_path(), fb2k::noAbort)) {
                        const auto marker = std::string("TRACK_") + failure;
                        write_ci_status(L".native-probe-failed", marker.c_str()); return;
                    }
                    if (!selected.matches(carrier.c_str()) ||
                        metadb::path_compare(selected.canonical.get_ptr(), fixture.canonical.get_ptr())) {
                        write_ci_status(L".native-probe-failed", "PREVIEW_NATIVE_IDENTITY"); return;
                    }
                    tracks.add_item(track);
                }
                decoder.release();
            }
            if (batch && tracks.get_count() != 40) {
                write_ci_status(L".native-probe-failed", "PREVIEW_BATCH_EXTENT"); return;
            }
            write_ci_status(L".v3-preview-selection", host_selection ? "HOST" : "LOCAL_URI");
            write_ci_status(L".v3-preview-native-identity", "PASS");
            if (!menu_helpers::run_command_context(guid_v3_preview_bpm,pfc::guid_null,tracks))
                write_ci_status(L".native-probe-failed","PREVIEW_MENU_DISPATCH");
            return;
        }
        if (!write_native_supplemental_marker()) {
            write_ci_status(L".native-probe-failed", "SUPPLEMENTAL");
            FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_SUPPLEMENTAL=FAIL";
            return;
        }
        FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_SUPPLEMENTAL=PASS";
        if (!write_native_low_nested_marker()) {
            write_ci_status(L".native-probe-failed", "LOW_NESTED");
            FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_LOW_NESTED=FAIL";
            return;
        }
        FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_LOW_NESTED=PASS";
        if (!write_native_low_upper_marker()) {
            write_ci_status(L".native-probe-failed", "LOW_UPPER");
            FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_LOW_UPPER=FAIL";
            return;
        }
        FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_LOW_UPPER=PASS";
        if (!write_native_rail_marker()) {
            write_ci_status(L".native-probe-failed", "RAIL");
            FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_RAIL=FAIL";
            return;
        }
        FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_RAIL=PASS";
        if (!write_native_raw_fallback_marker()) {
            write_ci_status(L".native-probe-failed", "RAW_FALLBACK");
            FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_RAW_FALLBACK=FAIL";
            return;
        }
        FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_RAW_FALLBACK=PASS";
        if (!write_native_general_alt_marker()) {
            write_ci_status(L".native-probe-failed", "GENERAL_ALT");
            FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_GENERAL_ALT=FAIL";
            return;
        }
        FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_GENERAL_ALT=PASS";
        if (!write_native_continuous_marker()) {
            write_ci_status(L".native-probe-failed", "CONTINUOUS");
            FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_CONTINUOUS=FAIL";
            return;
        }
        FB2K_console_formatter() << "SMART_TEMPO_CI_NATIVE_CONTINUOUS=PASS";
        const pfc::stringcvt::string_utf8_from_wide path(g_ci_fixture.c_str());
        metadb_handle_list tracks;
        playlist_loader::g_path_to_handles_simple(path.get_ptr(), tracks, fb2k::noAbort);
        FB2K_console_formatter() << "SMART_TEMPO_CI_PROBE_HANDLES=" << static_cast<uint64_t>(tracks.get_count());
        if (tracks.get_count() == 0) {
            write_ci_status(L".native-probe-failed", "NO_HANDLES");
            FB2K_console_formatter() << "SMART_TEMPO_CI_PROBE=FAIL_NO_HANDLES";
            return;
        }
        const auto state = metadb_io::get()->load_info_multi(
            tracks, metadb_io::load_info_force, core_api::get_main_window(), false);
        if (state != metadb_io::load_info_success) {
            write_ci_status(L".native-probe-failed", "METADATA_READ");
            FB2K_console_formatter() << "SMART_TEMPO_CI_PROBE=FAIL_METADATA_READ";
            return;
        }
        const bool dispatched = menu_helpers::run_command_context(
            guid_batch_dry_run_bpm, pfc::guid_null, tracks);
        if (!dispatched) write_ci_status(L".native-probe-failed", "MENU_DISPATCH");
        FB2K_console_formatter()
            << (dispatched ? "SMART_TEMPO_CI_PROBE=DISPATCHED"
                           : "SMART_TEMPO_CI_PROBE=FAIL_MENU_DISPATCH");
    } catch (const std::exception& e) {
        write_ci_status(L".native-probe-failed", "EXCEPTION");
        FB2K_console_formatter() << "SMART_TEMPO_CI_PROBE=FAIL_EXCEPTION " << e.what();
    } catch (...) {
        write_ci_status(L".native-probe-failed", "UNKNOWN");
        FB2K_console_formatter() << "SMART_TEMPO_CI_PROBE=FAIL_UNKNOWN";
    }
}

class smart_tempo_ci_probe : public initquit {
public:
    void on_init() override {
        std::wstring githubActions, tempRoot, fixture;
        if (!read_env(L"GITHUB_ACTIONS", githubActions) ||
            githubActions != L"true" ||
            !read_env(L"RUNNER_TEMP", tempRoot) ||
            !read_env(L"SMART_TEMPO_CI_FIXTURE", fixture)) return;

        // Never touch a path outside the temporary GitHub runner tree.
        if (tempRoot.empty() || tempRoot.back() != L'\\') tempRoot += L'\\';
        if (_wcsnicmp(fixture.c_str(), tempRoot.c_str(), tempRoot.size()) != 0)
            return;

        std::wstring preview;
        if (read_env(L"SMART_TEMPO_CI_PREVIEW",preview)) {
            if (preview!=L"1" || !smart_tempo::ci_fixture::permitted(fixture,tempRoot)) return;
            g_ci_preview=true;
        }
        g_ci_fixture = std::move(fixture);
        g_ci_timer = ::SetTimer(nullptr, 0, 750, &run_ci_probe);
        if (g_ci_timer == 0) {
            write_ci_status(L".native-probe-failed", "TIMER");
            FB2K_console_formatter() << "SMART_TEMPO_CI_PROBE=FAIL_TIMER";
        } else {
            write_ci_status(L".native-probe-armed", "ARMED");
            FB2K_console_formatter() << "SMART_TEMPO_CI_PROBE=ARMED";
        }
    }

    void on_quit() override {
        if (g_ci_timer != 0) {
            ::KillTimer(nullptr, g_ci_timer);
            g_ci_timer = 0;
        }
        g_ci_fixture.clear();
    }
};
static initquit_factory_t<smart_tempo_ci_probe> g_smart_tempo_ci_probe;
} // namespace
