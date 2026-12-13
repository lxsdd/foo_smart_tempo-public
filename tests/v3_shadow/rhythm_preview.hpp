#pragma once
#include "rhythm_grid_terminal_trial.hpp"
#include "rhythm_pause_trial.hpp"
#include <string_view>

// Read-only R01 preview. Consume the same evidence as the independent
// P4/P6 + guarded terminal grid replay. Fusion and writer policy stay intact.
namespace smart_tempo::rhythm_preview {
using namespace rhythm_r5f;
namespace research = rhythm_pulse_research;
namespace terminal = rhythm_grid_terminal_trial;

enum class Route { base, section, metric_phase, strict_pulse, grid_promote,
                   transition_veto, grid_veto, density_veto, pause_veto, sparse_veto, layers_veto };

inline const char* name(Route via) {
    switch (via) {
    case Route::base: return "base";
    case Route::section: return "section";
    case Route::metric_phase: return "metric_phase";
    case Route::strict_pulse: return "strict_pulse";
    case Route::grid_promote: return "grid_promote";
    case Route::transition_veto: return "transition_veto";
    case Route::grid_veto: return "grid_veto";
    case Route::sparse_veto: return "sparse_octave_conflict";
    case Route::layers_veto: return "simultaneous_roles";
    case Route::pause_veto: return "pause_octave_conflict";
    case Route::density_veto: return "density_transition_veto";
    }
    throw std::logic_error("unknown preview route");
}

struct Decision {
    Route route = Route::base;
    unsigned view = 0;
    std::optional<Identity> source;
    double bpm = 0;
    std::optional<research::LayerPair> layers;
};

inline const Pulse& measured_source(const ShadowResult& r, unsigned view, Identity id) {
    const auto& v = r.views.at(view);
    const auto& board = v.global;
    if (v.index != view || id.analysis != 1 + 8192ULL * view || !id.serial ||
        board.observations.size() != 1 || board.observations.front().decoded.begin != 0 ||
        board.observations.front().decoded.end != r.decoded)
        throw std::logic_error("preview source view or extent");
    const auto found = std::find_if(board.pulses.begin(), board.pulses.end(),
        [&](const Pulse& p) { return p.id == id; });
    if (found == board.pulses.end() || !(found->observation == board.observations.front().id) ||
        found->matched.empty() || !std::isfinite(found->bpm) || found->bpm < 30 || found->bpm > 360)
        throw std::logic_error("preview source missing from capture");
    return *found;
}

inline bool octave_rival(double a, double b) {
    return tempo_log_near(a, b * 2, .008) || tempo_log_near(a * 2, b, .008);
}

// A stable pulse can conceal a sustained doubling or halving of actual
// onset density. Reuse the four-bin hold-only test from the independent
// replay at every consecutive section boundary, without creating a BPM.
inline bool density_switch(const std::vector<research::SectionCandidate>& profile,
                           Identity source, double bpm, unsigned rate, const Checkpoint& cp = {}) {
    WorkPoll poll(cp);
    poll.check();
    const research::SectionCandidate* selected = nullptr;
    bool rival = false;
    for (const auto& candidate : profile) {
        poll.tick();
        if (candidate.source == source) {
            if (selected || candidate.bpm != bpm)
                throw std::logic_error("preview section binding");
            selected = &candidate;
        } else {
            if (octave_rival(candidate.bpm, bpm)) rival = true;
        }
    }
    if (!selected || !rate) throw std::logic_error("missing preview section");
    if (!rival || selected->bins.size() < 4) return false;
    unsigned run = 0;
    bool previous_high = false, preceded_by_stable = false;
    Frame begin = 0;
    for (const auto& b : selected->bins) {
        poll.tick();
        if (b.span.begin != begin || b.span.end <= begin ||
            b.weighted_matched > std::min(b.matched, b.observed))
            throw std::logic_error("preview density geometry");
        const double expected = double(b.span.end - begin) * bpm / (60. * rate);
        begin = b.span.end;
        const auto low = [&](std::size_t n) { return n >= .8 * expected && n <= 1.2 * expected; };
        const bool high = b.observed >= 1.8 * expected && b.observed <= 2.2 * expected;
        if (b.weighted_matched < 3 || !low(b.weighted_matched) || (!low(b.observed) && !high)) {
            run = 0;
            preceded_by_stable = false;
            continue;
        }
        // Require two consecutive bins on each side of the change.
        if (run && high != previous_high) {
            preceded_by_stable = run >= 2;
            run = 0;
        }
        previous_high = high;
        if (++run >= 2 && preceded_by_stable) return true;
    }
    return false;
}

// If the measured grid spans every onset, a long interval between two
// adjacent bins can be observed without assuming that missing beats exist.
// A sparse rival bin cannot win section_preference. It can only prevent
// acceptance if the same rival dominates on both sides and throughout.
inline bool sparse_octave_conflict(const std::vector<research::SectionCandidate>& profile,
                                   Identity selected_id, unsigned rate, const Checkpoint& cp = {}) {
    WorkPoll poll(cp);
    poll.check();
    auto current = std::find_if(profile.begin(), profile.end(),
        [&](const auto& c) { return c.source == selected_id; });
    if (current == profile.end() || !rate) throw std::logic_error("preview missing section source");
    const auto& bins = current->bins;
    if (bins.size() < 3) return false;
    for (const auto& rival : profile) {
        poll.tick();
        if (!octave_rival(current->bpm, rival.bpm)) continue;
        if (rival.bins.size() != bins.size()) throw std::logic_error("preview rival extent");
        if (rival.bins.front().weighted_matched < 3 || rival.bins.back().weighted_matched < 3)
            continue;
        bool interrupted = false, consistent = true;
        for (std::size_t i = 0; i < bins.size(); ++i) {
            poll.tick();
            const auto& a = bins[i];
            const auto& b = rival.bins[i];
            if (a.observed < 3 || a.observed != a.weighted_matched || !b.weighted_matched ||
                a.total <= 0 || a.peak <= 0) { consistent = false; break; }
            const auto score = [&](const auto& bin, double bpm) {
                return research::energy_cell_score(bin.total, bin.matched_energy, bin.peak,
                                                    bin.span.end - bin.span.begin, bpm, rate);
            };
            if (!(score(a, current->bpm) < .92 * score(b, rival.bpm))) { consistent = false; break; }
            if (i && a.first > bins[i-1].last && a.first - bins[i-1].last >= 2 * Frame(rate) &&
                std::min(b.weighted_matched, rival.bins[i-1].weighted_matched) < 3)
                interrupted = true;
        }
        if (consistent && interrupted) return true;
    }
    return false;
}

// Only roles locally corroborated in every active region qualify. A
// subdivision of one regular grid leaves unrelated offbeats unexplained.
// Require complete coverage of the raw onset clock and distinguishable
// exclusive spectra in opposite halves. No pulse is promoted by this check.
inline bool simultaneous_roles(const ShadowResult& r, const rhythm_pause_trial::Trial& pause,
                               const Pulse& picked, const Checkpoint& cp = {}) {
    if (pause.gaps.empty() || pause.roles.size() < 2) return false;
    WorkPoll poll(cp);
    poll.check();
    const auto& events = r.views.at(4).global.onsets.at(0);
    const auto local = [](const auto& role) {
        return role.local && std::string_view(role.gate) == "eligible";
    };
    for (const auto& left : pause.roles) {
        poll.tick();
        if (!local(left) || !tempo_log_near(left.bpm, picked.bpm, .008)) continue;
        const auto& a = measured_source(r, 4, left.source);
        if (a.id.analysis == picked.id.analysis && !(a.id == picked.id)) continue;
        const auto tol = Frame(std::min(.025 * r.rate, .10 * 60. * r.rate / std::max(a.bpm, picked.bpm)));
        if (matching(picked.matched, a.matched, tol, cp) < .85 * std::max(a.matched.size(), picked.matched.size()))
            continue;
        for (const auto& right : pause.roles) {
            poll.tick();
            if (!local(right) || right.source == a.id) continue;
            const auto& b = measured_source(r, 4, right.source);
            const double ratio = std::max(a.bpm, b.bpm) / std::min(a.bpm, b.bpm);
            bool related = false;
            for (int n = 3; n <= 5; ++n) for (int d = 2; d < n; ++d)
                if (std::gcd(n, d) == 1 && tempo_log_near(ratio, double(n) / d, .015)) related = true;
            if (!related) continue;
            const auto shared = rhythm_r3::detail::exact_shared(a.matched, b.matched, poll);
            if (a.matched.size() - shared + b.matched.size() != events.size() ||
                a.matched.size() - shared < .35 * a.matched.size() ||
                b.matched.size() - shared < .35 * b.matched.size()) continue;
            const auto separation = rhythm_layers::layer_separation(
                a.matched, b.matched, events, 0, r.decoded, cp);
            if (separation.measured && separation.distinct) return true;
        }
    }
    return false;
}

inline Decision compose(const ShadowResult& r, const research::ResearchEvidence& evidence,
                        const terminal::Decision& grid, const rhythm_pause_trial::Trial& pause,
                        const Checkpoint& cp = {}) {
    if (!r.complete || !r.rate || !r.decoded || r.decoded != r.expected || r.views.size() != 8)
        throw std::logic_error("preview incomplete capture");
    const auto& base = r.decision;
    const auto& strict = evidence.strict;
    const auto* metric = r.tactus && r.tactus->preference ? &*r.tactus->preference : nullptr;
    Decision out;
    auto select = [&](Route route, unsigned view, Identity id, double bpm) {
        const auto& p = measured_source(r, view, id);
        if (p.bpm != bpm || out.source || out.layers)
            throw std::logic_error("preview competing or mismatched source");
        out = {route, view, p.id, p.bpm, std::nullopt};
    };
    if (strict.layers) {
        const auto& pair = *strict.layers;
        if (!strict.unresolved_layers || pair.a == pair.b ||
            measured_source(r, 4, pair.a).bpm != pair.bpm_a ||
            measured_source(r, 4, pair.b).bpm != pair.bpm_b)
            throw std::logic_error("preview layer provenance");
        out.layers = pair;
    }
    if (base.source) {
        const auto* incumbent = selected(r.views.at(base.view));
        if (base.status != Track::Status::stable || !incumbent ||
            !(incumbent->id == *base.source) || incumbent->bpm != base.bpm ||
            strict.preference || strict.unresolved_layers || metric)
            throw std::logic_error("preview fusion provenance");
        if (evidence.section_choice) {
            const auto& q = measured_source(r, base.view, *evidence.section_choice);
            select(Route::section, base.view, q.id, q.bpm);
        } else {
            select(Route::base, base.view, *base.source, base.bpm);
        }
    } else {
        if (base.bpm != 0 || base.status == Track::Status::stable || evidence.section_choice)
            throw std::logic_error("preview held scalar");
        if (strict.preference || metric) {
            if (strict.unresolved_layers || (strict.preference && metric))
                throw std::logic_error("preview conflicting evidence");
            if (metric) {
                if (!rhythm_tactus_research::eligible(base) || metric->view != 4)
                    throw std::logic_error("preview unrelated metric preference");
                select(Route::metric_phase, metric->view, metric->source, metric->bpm);
            } else {
                if ((base.status != Track::Status::ambiguous && base.status != Track::Status::partial) ||
                    (base.reason != "base_unchanged" && base.reason != "recovery_conflict"))
                    throw std::logic_error("preview unrelated pulse preference");
                select(Route::strict_pulse, 4, strict.preference->source, strict.preference->bpm);
            }
        }
    }
    if (evidence.transition) {
        const auto& change = *evidence.transition;
        if (!out.source || grid.proposed || evidence.transition_view != out.view ||
            (!(*out.source == change.early) && !(*out.source == change.late)) ||
            change.early == change.late || !change.boundary || change.boundary >= r.decoded)
            throw std::logic_error("preview unrelated transition");
        return {Route::transition_veto, 0, std::nullopt, 0, std::nullopt};
    }
    if (out.source && density_switch(base.source ? evidence.sections : evidence.research_sections,
                                     *out.source, out.bpm, r.rate, cp))
        return {Route::density_veto, 0, std::nullopt, 0, std::nullopt};
    // Only a corroborated, unanimous local role across a measured gap
    // can dispute a global octave. It never replaces a BPM or lifts a hold.
    if (out.source && pause.source) {
        const auto& q = measured_source(r, 4, *pause.source);
        if (pause.gaps.empty() || !(pause.proposed == pause.source) ||
            std::string_view(pause.reason) != "unique_role")
            throw std::logic_error("preview pause provenance");
        if (octave_rival(q.bpm, out.bpm))
            return {Route::pause_veto, 0, std::nullopt, 0, std::nullopt};
    }
    if (grid.proposed) {
        if (out.source || out.layers || !strict.unresolved_layers ||
            measured_source(r, 4, *grid.proposed).bpm != grid.bpm)
            throw std::logic_error("preview unrelated grid");
        if (grid.veto) out.route = Route::grid_veto;
        else select(Route::grid_promote, 4, *grid.proposed, grid.bpm);
    }
    if (out.source && out.route == Route::base &&
        sparse_octave_conflict(evidence.sections, *out.source, r.rate, cp))
        return {Route::sparse_veto, 0, std::nullopt, 0, std::nullopt};
    if (out.source && simultaneous_roles(r, pause, measured_source(r, out.view, *out.source), cp))
        return {Route::layers_veto, 0, std::nullopt, 0, std::nullopt};
    return out;
}

// Synchronous observer. Only value-owned IDs, BPMs and the reason escape.
// No second decode or recomputation of the feature or candidate boards.
inline Decision evaluate(const ShadowResult& r, const FeatureRun& raw,
                         GlobalMeasurements& measured, const Checkpoint& cp) {
    research::AssessmentTrace trace;
    const auto evidence = research::collect_research(r, raw, measured, cp, &trace);
    const auto pause = rhythm_pause_trial::collect(r, raw, measured, evidence, cp);
    const auto grid = rhythm_grid_research::collect(r, raw, measured, evidence, std::move(trace), cp);
    return compose(r, evidence, terminal::collect(r, raw, measured, evidence, grid, cp), pause, cp);
}
}
