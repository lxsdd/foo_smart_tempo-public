#pragma once
#include "rhythm_grid_terminal_trial.hpp"
#include "rhythm_frontend_trial.hpp"
#include "rhythm_pause_trial.hpp"
#include <string_view>
#include <iterator>

// Read-only R01 preview. Consume the same evidence as the independent
// P4/P6 + guarded terminal grid replay. Fusion and writer policy stay intact.
namespace smart_tempo::rhythm_preview {
using namespace rhythm_r5f;
namespace research = rhythm_pulse_research;
namespace terminal = rhythm_grid_terminal_trial;

enum class Route { base, section, metric_phase, strict_pulse, grid_promote,
                   transition_veto, grid_veto, density_veto, pause_veto, sparse_veto, layers_veto,
                   band_layers, alternating, restart_change, pause_consensus, syncopated_clock };

inline const char* name(Route via) {
    switch (via) {
    case Route::pause_consensus: return "pause_consensus";
    case Route::syncopated_clock: return "syncopated_clock";
    case Route::base: return "base";
    case Route::band_layers: return "cross_band_layers";
    case Route::alternating: return "alternating_bands";
    case Route::section: return "section";
    case Route::metric_phase: return "metric_phase";
    case Route::strict_pulse: return "strict_pulse";
    case Route::grid_promote: return "grid_promote";
    case Route::restart_change: return "restart_tempo_change";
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

inline bool compound_ratio(double ratio) {
    for (int n = 3; n <= 5; ++n) for (int d = 2; d < n; ++d)
        if (std::gcd(n, d) == 1 && tempo_log_near(ratio, double(n) / d, .015)) return true;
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
            if (!compound_ratio(ratio)) continue;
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

// Compare the actual matched clocks in non-overlapping spectral bands.
// Only complete direct intervals count as evidence. A long interruption
// contributes no beats and must leave the measured phase intact.
inline bool repeated_intervals(const Pulse& p, Frame end, unsigned rate, WorkPoll& poll,
                               bool allow_phase_reset = false) {
    if (p.matched.size() < 8) return false;
    const auto period = 60. * rate / p.bpm;
    std::size_t direct[2]{};
    for (std::size_t i = 1; i < p.matched.size(); ++i) {
        poll.tick();
        const auto x = p.matched[i - 1], y = p.matched[i];
        const auto cycles = (y - x) / period;
        if (std::abs(cycles - 1.) <= .10) {
            if ((x < end / 2) == (y < end / 2)) ++direct[y >= end / 2];
        } else if (y - x < Frame(rate) * 2 ||
                   (!allow_phase_reset && std::abs(cycles - std::round(cycles)) > .10))
            return false;
    }
    return direct[0] >= 3 && direct[1] >= 3;
}

// Require one unambiguous raw onset per band observation. Never coalesce
// two observations or interpolate a missing event from a grid position.
inline std::vector<Frame> project_frames(const std::vector<Frame>& frames, const std::vector<Event>& events,
                                         Frame tol, WorkPoll& poll) {
    std::vector<Frame> out;
    out.reserve(frames.size());
    std::size_t i = 0;
    for (const auto t : frames) {
        poll.tick();
        while (i < events.size() && events[i].frame < t && t - events[i].frame > tol) {
            ++i;
            poll.tick();
        }
        if (i == events.size()) return {};
        const auto x = events[i].frame;
        if ((x > t && x - t > tol) || (!out.empty() && out.back() == x)) return {};
        if (i + 1 < events.size()) {
            const auto next = events[i + 1].frame;
            if (next <= t || next - t <= tol) return {};
        }
        out.push_back(x);
    }
    return out;
}

inline std::vector<Frame> project_band(const Pulse& p, const std::vector<Event>& events,
                                       Frame tol, WorkPoll& poll) {
    return project_frames(p.matched, events, tol, poll);
}

// On each side of the midpoint require repeated coincidences AND
// independent attacks from both bands. A simple subdivision fails this.
inline bool interlocking(const std::vector<Frame>& x, const std::vector<Frame>& y,
                         Frame end, std::size_t observed, WorkPoll& poll) {
    std::size_t count[2][3]{}, i = 0, j = 0;
    while (i < x.size() || j < y.size()) {
        poll.tick();
        if (j == y.size() || (i < x.size() && x[i] < y[j])) ++count[x[i++] >= end / 2][0];
        else if (i == x.size() || y[j] < x[i]) ++count[y[j++] >= end / 2][1];
        else {
            ++count[x[i++] >= end / 2][2];
            ++j;
        }
    }
    for (const auto& half : count) for (auto n : half) if (n < 3) return false;
    const auto shared = count[0][2] + count[1][2];
    return x.size() - shared + y.size() == observed &&
           x.size() - shared >= .35 * x.size() && y.size() - shared >= .35 * y.size();
}

inline Route band_conflict(const ShadowResult& r, const Pulse& picked, bool active,
                           const Checkpoint& cp = {}) {
    WorkPoll poll(cp);
    poll.check();
    const auto& events = r.views.at(4).global.onsets.at(0);
    const auto& bass = r.views.at(1).global;
    const auto tol = Frame(std::min(.025 * r.rate, .10 * 60. * r.rate / picked.bpm));
    const auto selected_frames = project_band(picked, events, tol, poll);
    if (selected_frames.empty()) return Route::base;
    for (const auto& low : bass.pulses) {
        poll.tick();
        if (low.matched.size() != bass.onsets.at(0).size()) continue;
        measured_source(r, 1, low.id);
        if (!repeated_intervals(low, r.decoded, r.rate, poll)) continue;
        const auto x = project_band(low, events, tol, poll);
        if (x.empty()) continue;
        if (x == selected_frames && tempo_log_near(picked.bpm, low.bpm, .008) &&
            (picked.id.analysis != low.id.analysis || picked.id == low.id)) {
            const auto limit = Frame(std::min(.025 * r.rate, .10 * 60. * r.rate / std::max(picked.bpm, low.bpm)));
            if (matching(picked.matched, low.matched, limit, cp) < .85 * x.size()) continue;
            // Relative band attacks can occupy different frames inside a
            // single observed 45 ms event window. Keep source alignment strict.
            const auto radius = Frame(std::min(.045 * r.rate, .10 * 60. * r.rate / low.bpm));
            for (unsigned view : {2u, 3u}) for (const auto& other : r.views.at(view).global.pulses) {
                poll.tick();
                if (!compound_ratio(low.bpm / other.bpm)) continue;
                measured_source(r, view, other.id);
                if (repeated_intervals(other, r.decoded, r.rate, poll) &&
                    interlocking(x, project_band(other, events, radius, poll), r.decoded, events.size(), poll))
                    return Route::band_layers;
            }
        }
        // The raw half-time candidate can be locked to the weak phase.
        // Require an exact partition, then classify exclusive spectra on
        // opposite halves. Neither phase is authorised to replace the BPM.
        if (!active || selected_frames.size() != events.size() ||
            !tempo_log_near(picked.bpm, 2 * low.bpm, .008) ||
            !repeated_intervals(picked, r.decoded, r.rate, poll)) continue;
        for (const auto& other : r.views.at(4).global.pulses) {
            poll.tick();
            if (!tempo_log_near(other.bpm, low.bpm, .008) ||
                x.size() + other.matched.size() != events.size()) continue;
            measured_source(r, 4, other.id);
            if (!repeated_intervals(other, r.decoded, r.rate, poll) ||
                rhythm_r3::detail::exact_shared(x, other.matched, poll)) continue;
            const auto sep = rhythm_layers::layer_separation(x, other.matched, events, 0, r.decoded, cp);
            if (sep.measured && sep.distinct) return Route::alternating;
        }
    }
    return Route::base;
}

// A promoted raw pulse must not hide a second, spectrally distinct
// recurring clock just because the two sources do not exhaust all onsets.
// Restrict this veto to raw-source promotions; neither ratio nor a weaker
// histogram peak is sufficient. Independent upper-band observed matches
// must project uniquely onto actual raw events and survive both-half
// spectral classification. Never publish the rival as a new scalar.
inline bool promoted_layer_conflict(const ShadowResult& r, const Pulse& picked,
                                    const Checkpoint& cp = {}) {
    WorkPoll poll(cp);
    const auto& events = r.views.at(4).global.onsets.at(0);
    const auto tol = Frame(std::min(.020 * r.rate, .10 * 60. * r.rate / picked.bpm));
    const auto& bass = r.views.at(1).global.onsets.at(0);
    if (bass.size() < 12) return false;
    const auto step = 15. * r.rate / picked.bpm;
    const auto phase_tol = 2. * feature_geometry(r.rate).hop;
    if (phase_tol >= step / 2) return false;
    for (const auto& e : bass) {
        poll.tick();
        if (std::abs(std::remainder(double(e.frame)-bass.front().frame, step)) > phase_tol)
            return false;
    }
    for (unsigned view : {2u, 3u}) for (const auto& rival : r.views.at(view).global.pulses) {
        poll.tick();
        if (!tempo_log_near(picked.bpm / rival.bpm, 2.5, .015) ||
            !repeated_intervals(rival, r.decoded, r.rate, poll)) continue;
        measured_source(r, view, rival.id);
        // An ordinary accent/subdivision of the stable bass grid is not
        // an independent layer, even when the timbres differ. Require
        // recurrent departures on the same side of that grid in each half.
        std::size_t outside[2][2]{};
        for (auto t : rival.matched) {
            poll.tick();
            const auto offset = std::remainder(double(t)-bass.front().frame, step);
            if (std::abs(offset) > phase_tol) ++outside[t>=r.decoded/2][offset>0];
        }
        if (std::min(outside[0][0],outside[1][0])<3 &&
            std::min(outside[0][1],outside[1][1])<3) continue;
        const auto frames = project_band(rival, events, tol, poll);
        if (frames.size() != rival.matched.size()) continue;
        const auto sep = rhythm_layers::layer_separation(
            picked.matched, frames, events, 0, r.decoded, cp);
        if (sep.measured && sep.distinct) return true;
    }
    poll.check();
    return false;
}

// Confirm a partial observation with three measured pulse trains. The low
// band must account for every beat. A second raw pulse must actually mark
// the intervening subdivisions on both sides of each measured silence.
// Never extend either train through a gap or use a computed rate as output.
inline bool subdivided_sections(const std::vector<Event>& raw, const Pulse& beat,
                                const Pulse& fast, const std::vector<Span>& spans,
                                unsigned rate, WorkPoll& poll, bool allow_phase_reset = false) {
    if (spans.size() < 2 || beat.matched.empty() || !rate ||
        !tempo_log_near(fast.bpm, 2 * beat.bpm, .008)) return false;
    const auto period = 60. * rate / beat.bpm;
    const auto tolerance = 2. * feature_geometry(rate).hop;
    std::size_t next = 0, slow = 0, sub = 0;
    for (const auto& region : spans) {
        poll.tick();
        if (next == raw.size() || raw[next].frame < region.begin ||
            raw[next].frame >= region.end || raw[next].frame - region.begin > period)
            return false;
        const auto start = slow;
        // A verified silence may reset phase, not tempo. Anchor each
        // phrase to its own actually matched beat, never an extrapolation.
        if (slow == beat.matched.size() || beat.matched[slow] < region.begin ||
            beat.matched[slow] >= region.end) return false;
        const double origin = double(allow_phase_reset ? beat.matched[slow] : beat.matched.front());
        Frame previous = 0;
        bool first = true, last_beat = false;
        while (next < raw.size() && raw[next].frame < region.end) {
            poll.tick();
            const auto t = raw[next++].frame;
            if (sub == fast.matched.size() || fast.matched[sub++] != t ||
                std::abs(std::remainder(double(t) - origin, period / 2)) > tolerance)
                return false;
            const bool hit = slow < beat.matched.size() && beat.matched[slow] == t;
            if (hit) {
                if (std::abs(std::remainder(double(t) - origin, period)) > tolerance) return false;
                ++slow;
            }
            if (!first && (hit == last_beat || t <= previous ||
                std::abs(double(t - previous) - period / 2) > tolerance)) return false;
            first = false;
            previous = t;
            last_beat = hit;
            // An optional finer subdivision must bisect two real attacks.
            if (next < raw.size() && raw[next].frame < region.end &&
                sub < fast.matched.size() && raw[next].frame != fast.matched[sub]) {
                const auto mid = raw[next++].frame;
                if (fast.matched[sub] >= region.end || mid <= t || mid >= fast.matched[sub] ||
                    std::abs(double(mid - t) - .5 * double(fast.matched[sub] - t)) > tolerance ||
                    std::abs(std::remainder(double(mid) - origin, period / 4)) > tolerance)
                    return false;
            }
        }
        if (slow - start < 8 || region.end - previous > period) return false;
    }
    return next == raw.size() && slow == beat.matched.size() && sub == fast.matched.size();
}

inline bool pause_consensus(const ShadowResult& r, const rhythm_pause_trial::Trial& pause,
                            const Pulse& beat, const Checkpoint& cp = {},
                            bool allow_phase_reset = false) {
    WorkPoll poll(cp);
    poll.check();
    const auto spans = rhythm_pause_trial::active_spans({0, r.decoded}, pause.gaps, r.rate, cp);
    if (spans.empty()) return false;
    const auto& bass = r.views.at(1).global;
    const auto& raw = r.views.at(4).global;
    const auto& low = bass.onsets.at(0);
    if (low.size() != beat.matched.size()) return false;
    const Pulse* anchor = nullptr;
    for (const auto& p : bass.pulses) {
        poll.tick();
        if (p.matched.size() != low.size() || !tempo_log_near(p.bpm, beat.bpm, .008)) continue;
        if (anchor) return false;
        anchor = &measured_source(r, 1, p.id);
    }
    if (!anchor) return false;
    const auto tol = Frame(2 * feature_geometry(r.rate).hop);
    const auto projected = project_band(*anchor, raw.onsets.at(0), tol, poll);
    if (projected.size() != low.size()) return false;
    for (std::size_t i = 0; i < low.size(); ++i) {
        poll.tick();
        if (anchor->matched[i] != low[i].frame || projected[i] != beat.matched[i]) return false;
    }
    const Pulse* fast = nullptr;
    for (const auto& p : raw.pulses) {
        poll.tick();
        if (!tempo_log_near(p.bpm, 2 * beat.bpm, .008)) continue;
        if (fast) return false;
        fast = &measured_source(r, 4, p.id);
    }
    return fast && subdivided_sections(raw.onsets.at(0), beat, *fast, spans, r.rate, poll, allow_phase_reset);
}

// Look for two observed phrases that drift in opposite directions from the
// selected clock. Each must fit its own direct intervals within two hops.
// A phase offset across silence alone cannot change either duration.
template<class TimeAt>
inline bool opposing_drift(double bpm, unsigned rate, std::size_t count, TimeAt at, WorkPoll& poll) {
    const auto period = 60. * rate / bpm;
    const auto tolerance = 2. * feature_geometry(rate).hop;
    bool short_run = false, long_run = false;
    std::size_t start = 0;
    for (std::size_t end = 1; end <= count; ++end) {
        poll.tick();
        if (end < count && at(end) - at(end-1) < std::max(2. * rate, 2. * period)) continue;
        if ((start == 0 && end == count) || end - start < 8) return false;
        const double duration = double(at(end-1) - at(start));
        const double slope = duration / (end - start - 1);
        if (std::abs(slope / period - 1) > .10) return false;
        for (auto i = start + 1; i < end; ++i) {
            poll.tick();
            if (std::abs(double(at(i) - at(start)) - (i - start) * slope) > tolerance) return false;
        }
        const auto error = duration - (end - start - 1) * period;
        short_run |= error < -2 * tolerance;
        long_run |= error > 2 * tolerance;
        start = end;
    }
    return short_run && long_run;
}

// With a steady bass and additional subdivisions the two primary pulse
// trains need not exhaust the raw clock. Require the rival to repeat both
// in the raw signal and an upper band, with independent attacks on each
// side. Mere subdivisions of the bass clock cannot qualify.
inline bool competing_train(const ShadowResult& r, const Pulse& bass, WorkPoll& poll) {
    if (bass.matched.size() != r.views.at(1).global.onsets.at(0).size() ||
        !repeated_intervals(bass, r.decoded, r.rate, poll)) return false;
    const auto half = 30. * r.rate / bass.bpm;
    const auto tol = Frame(std::min(.025 * r.rate, .20 * half));
    // Exclude swing: insist on real midpoint onsets for all direct
    // bass intervals. Use the existing cross-band event radius.
    const auto& raw = r.views.at(4).global.onsets.at(0);
    const auto radius = std::min(.045 * r.rate, .20 * half);
    std::size_t next = 0;
    for (std::size_t i = 1; i < bass.matched.size(); ++i) {
        poll.tick();
        const auto a = bass.matched[i-1], b = bass.matched[i];
        if (b - a >= Frame(2) * r.rate) continue;
        const double mid = a + .5 * double(b - a);
        while (next < raw.size() && raw[next].frame < mid - radius) { ++next; poll.tick(); }
        if (next == raw.size() || raw[next].frame > mid + radius) return false;
    }
    for (const auto& p : r.views.at(4).global.pulses) {
        poll.tick();
        if (!compound_ratio(bass.bpm / p.bpm) || !repeated_intervals(p, r.decoded, r.rate, poll)) continue;
        measured_source(r, 4, p.id);
        std::size_t distinct[2]{};
        for (auto t : p.matched) {
            poll.tick();
            if (std::abs(std::remainder(double(t) - double(bass.matched.front()), half)) > tol)
                ++distinct[t >= r.decoded / 2];
        }
        if (std::min(distinct[0], distinct[1]) < 3) continue;
        for (const auto& q : r.views.at(2).global.pulses) {
            poll.tick();
            if (!tempo_log_near(p.bpm, q.bpm, .008) || q.matched.size() != p.matched.size()) continue;
            measured_source(r, 2, q.id);
            bool same = true;
            for (std::size_t i = 0; i < p.matched.size(); ++i) {
                poll.tick();
                if (std::abs(double(p.matched[i]) - double(q.matched[i])) > tol) { same = false; break; }
            }
            if (same) return true;
        }
    }
    return false;
}

// A noisy quiet region can defeat raw silence detection. If the robust
// full-band train is split exactly into alternating low and high attacks
// across an interruption, neither tempo is safe to report as unique.
inline bool alternating_break(const ShadowResult& r, const Pulse& fast, WorkPoll& poll) {
    const auto& events = r.views.at(0).global.onsets.at(0);
    if (fast.matched.size() != events.size() || !repeated_intervals(fast, r.decoded, r.rate, poll))
        return false;
    bool gap = false;
    for (std::size_t i = 1; i < events.size(); ++i) {
        poll.tick();
        if (events[i].frame - events[i-1].frame >= Frame(2) * r.rate) gap = true;
    }
    if (!gap) return false;
    const auto tol = Frame(std::min(.025 * r.rate, .10 * 60. * r.rate / fast.bpm));
    auto project = [&](unsigned view) -> std::vector<Frame> {
        const auto& board = r.views.at(view).global;
        for (const auto& p : board.pulses) {
            poll.tick();
            if (p.matched.size() != board.onsets.at(0).size() ||
                !tempo_log_near(2 * p.bpm, fast.bpm, .008) ||
                !repeated_intervals(p, r.decoded, r.rate, poll)) continue;
            measured_source(r, view, p.id);
            return project_band(p, events, tol, poll);
        }
        return {};
    };
    const auto low = project(1), high = project(3);
    if (low.empty() || high.empty() || low.size() + high.size() != events.size()) return false;
    std::size_t i = 0, j = 0;
    bool last_low = false;
    Frame last = 0;
    for (const auto& e : events) {
        poll.tick();
        const bool bass = i < low.size() && low[i] == e.frame;
        if (bass == (j < high.size() && high[j] == e.frame)) return false;
        // A new phrase need not start on the same band as the first.
        if (i + j && e.frame - last < Frame(2) * r.rate && bass == last_low) return false;
        if (bass) ++i; else ++j;
        last_low = bass;
        last = e.frame;
    }
    return true;
}

// A recurring displaced bass onset is not necessarily a second clock.
// Require every observed low-band attack to belong to one consecutive
// beat cell, with a repeated quarter-beat displacement pattern and a
// measured raw candidate at the undisplaced attacks. Every raw onset
// must fit a subdivision of that same clock. No interpolated event can
// stand in for an absent beat.
inline bool displaced_beat_motif(const std::vector<Event>& bass,
                                const std::vector<Event>& raw, const Pulse& beat,
                                Frame extent, unsigned rate, WorkPoll& poll) {
    poll.check();
    if (!rate || bass.size() < 24 || raw.size() < bass.size() ||
        beat.matched.size() < 12 || !std::isfinite(beat.bpm) ||
        beat.bpm < 30 || beat.bpm > 360 || bass.back().frame >= extent)
        return false;
    const double period = 60. * rate / beat.bpm;
    const auto tol = Frame(2 * feature_geometry(rate).hop);
    const double origin = double(bass.front().frame);
    if (tol >= period / 8 || origin > period ||
        extent - bass.back().frame > 1.5 * period) return false;
    std::vector<int> phases;
    std::size_t counts[2][2]{};
    int direction = 0;
    for (std::size_t i = 0; i < bass.size(); ++i) {
        poll.tick();
        const auto t = bass[i].frame;
        if (t >= extent || (i && t <= bass[i-1].frame)) return false;
        const double delta = double(t) - origin - i * period;
        int phase = 0;
        if (std::abs(delta) > tol) {
            if (std::abs(std::abs(delta) - period / 4) > tol) return false;
            phase = delta > 0 ? 1 : -1;
            if (direction && direction != phase) return false;
            direction = phase;
        }
        phases.push_back(phase);
        ++counts[t >= extent / 2][phase != 0];
        const auto lo = t > tol ? t - tol : 0;
        const auto first = std::lower_bound(raw.begin(), raw.end(), lo,
            [](const Event& e, Frame f) { return e.frame < f; });
        if (first == raw.end() || std::abs(double(first->frame)-double(t)) > tol)
            return false;
        const auto next = std::next(first);
        if (next != raw.end() && std::abs(double(next->frame)-double(t)) <= tol)
            return false;
        if (!phase && !std::binary_search(beat.matched.begin(), beat.matched.end(), first->frame))
            return false;
    }
    for (const auto& half : counts)
        if (half[0] < 6 || half[1] < 2 || half[0] <= half[1]) return false;
    bool repeats = false;
    for (std::size_t n = 2; n <= 8 && 3*n <= phases.size(); ++n) {
        poll.tick();
        bool same = true;
        for (std::size_t i = n; i < phases.size(); ++i) {
            poll.tick();
            if (phases[i] != phases[i-n]) { same = false; break; }
        }
        if (same) { repeats = true; break; }
    }
    if (!repeats) return false;
    Frame previous = 0;
    bool initial = true;
    for (const auto& e : raw) {
        poll.tick();
        if (e.frame >= extent || (!initial && e.frame <= previous) ||
            std::abs(std::remainder(double(e.frame)-origin, period/4)) > tol)
            return false;
        previous = e.frame; initial = false;
    }
    for (auto t : beat.matched) {
        poll.tick();
        if (std::abs(std::remainder(double(t)-origin, period)) > tol)
            return false;
    }
    poll.check();
    return true;
}

// A genuinely repeated noninteger pulse in any independent upper
// band or in the raw signal is still a conflict, even if its events
// happen to fit a finer common subdivision (e.g. 4:3).
inline bool independent_compound_clock(const ShadowResult& r, const Pulse& beat,
                                       const Checkpoint& cp = {}, bool allow_phase_reset = false) {
    WorkPoll poll(cp);
    for (unsigned view : {2u, 3u, 4u}) for (const auto& p : r.views.at(view).global.pulses) {
        poll.tick();
        if (!std::isfinite(p.bpm) || p.bpm < 30 || p.bpm > 360) continue;
        const auto ratio = std::max(p.bpm,beat.bpm)/std::min(p.bpm,beat.bpm);
        if (compound_ratio(ratio) && repeated_intervals(p,r.decoded,r.rate,poll,allow_phase_reset)) {
            measured_source(r,view,p.id);
            return true;
        }
    }
    poll.check();
    return false;
}

// The displaced motif already proves one common quarter-beat clock.
// Do not waive a repeated rival merely because it lies on that clock:
// require a single integer decimation residue and positive acoustic
// similarity in every represented metrical phase, in both track halves.
inline bool quarter_grid_alias(const std::vector<Event>& raw,const std::vector<Frame>& rival,
                               Frame origin,double bpm,double other,Frame extent,
                               unsigned rate,WorkPoll& poll){
    if(raw.empty()||rival.empty()||!rate||!std::isfinite(bpm)||bpm<30||bpm>360||
       !std::isfinite(other)||other<30||other>360)return false;
    const double ratio=4*bpm/other;
    if(ratio<2.5||ratio>16)return false;
    const auto stride=std::llround(ratio);
    if(!tempo_log_near(ratio,double(stride),.008))return false;
    const double step=15.*rate/bpm,tol=2.*feature_geometry(rate).hop;
    if(tol>=step/2)return false;
    Band sums[2][4][2]{};std::size_t count[2][4][2]{};
    std::optional<long long> residue,previous;std::size_t used=0;
    for(const auto& e:raw){
        poll.tick();if(e.frame>=extent)return false;
        const double offset=double(e.frame)-double(origin);
        const auto slot=std::llround(offset/step);
        if(std::abs(offset-slot*step)>tol||(previous&&slot<=*previous))return false;
        previous=slot;
        const unsigned half=unsigned(e.frame>=extent/2),phase=unsigned((slot%4+4)%4);
        const unsigned lane=unsigned(std::binary_search(rival.begin(),rival.end(),e.frame));
        if(lane){
            const auto mod=(slot%stride+stride)%stride;
            if(residue&&*residue!=mod)return false;
            residue=mod;++used;
        }
        double total=0;for(double v:e.flux){if(!std::isfinite(v)||v<0)return false;total+=v;}
        if(!std::isfinite(total)||total<=1e-12)return false;
        ++count[half][phase][lane];
        for(unsigned j=0;j<bands;++j)sums[half][phase][lane][j]+=e.flux[j]/total;
    }
    if(used!=rival.size())return false;
    unsigned phases=0;
    for(unsigned p=0;p<4;++p){
        if(!count[0][p][1]&&!count[1][p][1])continue;
        ++phases;
        for(unsigned h=0;h<2;++h){
            if(count[h][p][0]<2||count[h][p][1]<2)return false;
            double distance=0;
            for(unsigned j=0;j<bands;++j)
                distance+=std::abs(sums[h][p][0][j]/count[h][p][0]-sums[h][p][1][j]/count[h][p][1]);
            if(.5*distance>.15)return false;
        }
    }
    poll.check();return phases>=2;
}

// A compound candidate can follow a recurring displaced *pair* rather
// than an independent clock. The strict bass motif has already passed.
// Verify its raw halfbeat partner in every complete cell, then test the
// rival's decimation in those observed roles (not in manufactured frames).
// Only delayed pairs are admitted here; sparse, unrelated or whole-band
// clocks remain vetoes. Preserve separate acoustic proof for the moved role.
inline bool displaced_pair_alias(const std::vector<Event>& bass,const std::vector<Event>& raw,
                                 const std::vector<Frame>& rival,double bpm,double other,
                                 Frame extent,unsigned rate,WorkPoll& poll){
    if(bass.empty()||raw.empty()||rival.empty()||!rate||
       !std::isfinite(bpm)||bpm<30||bpm>360||!std::isfinite(other)||other<30||other>360)return false;
    const double ratio=4*bpm/other,step=15.*rate/bpm,tol=2.*feature_geometry(rate).hop;
    if(ratio<2.5||ratio>16||tol>=step/2)return false;
    const auto stride=std::llround(ratio);
    if(!tempo_log_near(ratio,double(stride),.008))return false;
    const double origin=double(bass.front().frame);
    auto slot=[&](Frame t){return std::llround((double(t)-origin)/step);};
    auto fits=[&](Frame t,long long i){return t<extent&&std::abs(double(t)-origin-i*step)<=tol;};
    std::vector<unsigned> shifts,mask(bass.size());
    for(std::size_t i=0;i<bass.size();++i){
        poll.tick();const auto k=slot(bass[i].frame);
        if(!fits(bass[i].frame,k)||k<0||std::size_t(k/4)!=i||k%4>1)return false;
        shifts.push_back(unsigned(k%4));
    }
    Band sums[2][2][2]{},moved[2]{};
    std::size_t counts[2][2][2]{},moved_count[2]{},moved_rival[2]{};
    std::optional<long long> residue,previous;
    std::size_t used=0;
    for(const auto& e:raw){
        poll.tick();const auto k=slot(e.frame);
        if(!fits(e.frame,k)||k<0||std::size_t(k/4)>=bass.size()||(previous&&k<=*previous))return false;
        previous=k;
        const auto i=std::size_t(k/4);const unsigned p=unsigned(k%4),shift=shifts[i];
        mask[i]|=1u<<p;
        const bool selected=std::binary_search(rival.begin(),rival.end(),e.frame);
        if(p!=shift&&p!=shift+2){
            // A non-rival extra quarter attack in an undisplaced cell
            // does not contradict the observed pair; a shifted cell must
            // consist exclusively of its displaced attacks.
            if(selected||shift||p!=1)return false;
            continue;
        }
        const unsigned half=unsigned(e.frame>=extent/2),role=(p-shift)/2,lane=unsigned(selected);
        if(selected){
            const auto mod=(k-shift)%stride;
            if(residue&&*residue!=mod)return false;
            residue=mod;++used;
            if(shift)++moved_rival[half];
        }
        double total=0;for(double v:e.flux){if(!std::isfinite(v)||v<0)return false;total+=v;}
        if(!std::isfinite(total)||total<=1e-12)return false;
        ++counts[half][role][lane];
        for(unsigned j=0;j<bands;++j)sums[half][role][lane][j]+=e.flux[j]/total;
        // The shifted halfbeat has its own timbre check across the track.
        if(shift&&role==1){
            ++moved_count[lane];for(unsigned j=0;j<bands;++j)moved[lane][j]+=e.flux[j]/total;
        }
    }
    if(used!=rival.size()||!moved_rival[0]||!moved_rival[1])return false;
    for(std::size_t i=0;i<mask.size();++i){
        poll.tick();const auto required=5u<<shifts[i];
        if((mask[i]&required)!=required){
            // Only a genuinely truncated trailing halfbeat is allowed.
            if(i+1!=mask.size()||mask[i]!=(1u<<shifts[i])||
               origin+(4.*i+shifts[i]+2)*step<double(extent)-tol)return false;
        }
    }
    auto similar=[](const Band& a,const Band& b,std::size_t na,std::size_t nb){
        if(na<2||nb<2)return false;
        double distance=0;for(unsigned j=0;j<bands;++j)distance+=std::abs(a[j]/na-b[j]/nb);
        return .5*distance<=.15;
    };
    for(unsigned h=0;h<2;++h)for(unsigned p=0;p<2;++p)
        if(!similar(sums[h][p][0],sums[h][p][1],counts[h][p][0],counts[h][p][1]))return false;
    poll.check();return similar(moved[0],moved[1],moved_count[0],moved_count[1]);
}

// Narrow recovery of a delayed recurring bass motif. The observed selected
// beat source determines a stable phase correction; no new BPM or attack.
// Every additional bass attack must be an observed halfbeat of its primary
// attack, never a second independent clock.
inline bool recovered_displaced_motif(const std::vector<Event>& bass,const std::vector<Event>& raw,
                                     const Pulse& beat,Frame extent,unsigned rate,WorkPoll& poll){
    poll.check();
    if(!rate||bass.size()<24||raw.size()<bass.size()||beat.matched.size()<12||
       !std::isfinite(beat.bpm)||beat.bpm<30||beat.bpm>360)return false;
    const double period=60.*rate/beat.bpm,step=period/4;
    const Frame hop=feature_geometry(rate).hop,tol=2*hop;
    if(tol>=step/2||bass.front().frame>period||bass.back().frame>=extent||
       extent-bass.back().frame>1.5*period)return false;
    std::vector<Frame> low,observed;
    for(const auto& e:bass){poll.tick();low.push_back(e.frame);}
    for(const auto& e:raw){poll.tick();observed.push_back(e.frame);}
    auto valid=[&](const std::vector<Frame>& ts){
        for(std::size_t i=0;i<ts.size();++i){
            poll.tick();if(ts[i]>=extent||(i&&ts[i]<=ts[i-1]))return false;
        }
        return true;
    };
    if(!valid(low)||!valid(observed)||!valid(beat.matched)||
       !std::includes(observed.begin(),observed.end(),beat.matched.begin(),beat.matched.end()))return false;
    std::vector<double> errors[2];
    for(auto t:beat.matched){
        poll.tick();const double d=std::remainder(double(t)-double(low.front()),period);
        if(std::abs(d)>tol)return false;
        errors[t>=extent/2].push_back(d);
    }
    double centers[2]{};
    for(unsigned h=0;h<2;++h){
        auto& e=errors[h];if(e.size()<6)return false;
        std::sort(e.begin(),e.end());poll.check();
        const auto n=e.size();centers[h]=(e[(n-1)/2]+e[n/2])/2;
        if(std::abs(centers[h])>hop)return false;
    }
    if(std::abs(centers[0]-centers[1])>hop)return false;
    const double origin=double(low.front())+(centers[0]+centers[1])/2;
    auto slots=[&](const std::vector<Frame>& ts,std::vector<long long>& out){
        for(auto t:ts){
            poll.tick();const double d=double(t)-origin;
            const auto i=std::llround(d/step);
            if(std::abs(d-i*step)>tol||(!out.empty()&&i<=out.back()))return false;
            out.push_back(i);
        }
        return true;
    };
    std::vector<long long> bs,rs,ms;
    if(!slots(low,bs)||!slots(observed,rs)||!slots(beat.matched,ms)||
       bs.front()!=0||rs.front()<0)return false;
    for(auto i:ms){poll.tick();if(i%4)return false;}
    const auto projected=project_frames(low,raw,tol,poll);
    if(projected.size()!=low.size())return false;
    for(std::size_t i=0,j=0;i<projected.size();++i){
        poll.tick();while(j<observed.size()&&observed[j]<projected[i]){++j;poll.tick();}
        if(j==observed.size()||observed[j]!=projected[i]||rs[j]!=bs[i])return false;
    }
    std::vector<int> phases;std::vector<Frame> normal;
    std::size_t count[2][3]{},i=0;
    for(long long index=0;i<bs.size();++index){
        poll.tick();
        if(bs[i]/4!=index)return false;
        const auto phase=int(bs[i]%4);const auto frame=projected[i];
        if(phase<0||phase>1||
           (phase==0)!=std::binary_search(beat.matched.begin(),beat.matched.end(),frame))return false;
        const unsigned half=unsigned(frame>=extent/2);
        ++count[half][phase];phases.push_back(phase);
        if(!phase)normal.push_back(frame);
        ++i;
        if(i<bs.size()&&bs[i]/4==index){
            poll.tick();
            if(bs[i]%4!=phase+2||
               std::binary_search(beat.matched.begin(),beat.matched.end(),projected[i]))return false;
            ++count[half][2];++i;
            if(i<bs.size()&&bs[i]/4==index)return false;
        }
    }
    if(normal!=beat.matched||phases.size()<24)return false;
    for(const auto& h:count)if(h[0]<6||h[1]<2||h[0]<=h[1]||h[2]>=h[1])return false;
    for(std::size_t n=2;n<=8&&3*n<=phases.size();++n){
        bool same=true;
        for(std::size_t j=n;j<phases.size();++j){poll.tick();if(phases[j]!=phases[j-n]){same=false;break;}}
        if(same){poll.check();return true;}
    }
    return false;
}

// A thresholded onset board can miss a real quieter rhythm. Before
// releasing the *new* pair alias, require a quiet residual over all other
// physical feature windows. This conservative admission does not remove
// events or retime either source. Use the existing 10:1 quiet-floor
// contrast, measured independently in both halves against median bass
// attack peaks; reject unsupported or too densely covered captures.
inline bool pair_residual_quiet(const FeatureRun& capture,const std::vector<Event>& bass,
                                const std::vector<Event>& raw,Frame extent,unsigned rate,WorkPoll& poll){
    if(!rate||bass.empty()||raw.empty()||capture.decoded.begin!=0||capture.decoded.end!=extent)return false;
    const auto geo=feature_geometry(rate);
    if(capture.frames.size()!=complete_feature_count(extent,geo))return false;
    const Frame before=rate/40,after=7*Frame(rate)/100;
    std::vector<double> reference[2];
    for(const auto& e:bass){
        poll.tick();if(e.frame>=extent)return false;
        const auto begin=e.frame>before?e.frame-before:0;
        auto it=std::lower_bound(capture.frames.begin(),capture.frames.end(),begin,
            [](const Feature& f,Frame t){return f.center<t;});
        double peak=0;
        for(;it!=capture.frames.end()&&it->center<=e.frame+after;++it){
            poll.tick();if(!std::isfinite(it->rms)||it->rms<0)return false;peak=std::max(peak,it->rms);
        }
        reference[e.frame>=extent/2].push_back(peak);
    }
    double threshold[2]{};
    for(unsigned h=0;h<2;++h){
        auto& r=reference[h];if(r.size()<6)return false;
        std::sort(r.begin(),r.end());poll.check();
        threshold[h]=.1*(r[(r.size()-1)/2]+r[r.size()/2])/2;
        if(!std::isfinite(threshold[h])||threshold[h]<=1e-12)return false;
    }
    std::size_t next=0,quiet[2]{};
    Frame center=geo.fft_size/2;
    for(const auto& f:capture.frames){
        poll.tick();if(f.center!=center||!std::isfinite(f.rms)||f.rms<0)return false;
        center+=geo.hop;
        while(next<raw.size()&&raw[next].frame<f.center){++next;poll.tick();}
        if((next&&f.center-raw[next-1].frame<=after)||
           (next<raw.size()&&raw[next].frame-f.center<=before))continue;
        const unsigned h=unsigned(f.center>=extent/2);
        if(f.rms>threshold[h])return false;
        ++quiet[h];
    }
    poll.check();return quiet[0]>=2*rate/geo.hop&&quiet[1]>=2*rate/geo.hop;
}

inline bool single_displaced_clock(const ShadowResult& r, const Pulse& beat,
                                  const Checkpoint& cp = {},const FeatureRun* capture=nullptr) {
    WorkPoll poll(cp);
    const auto& bass=r.views.at(1).global.onsets.at(0);
    const auto& raw=r.views.at(4).global.onsets.at(0);
    if(!displaced_beat_motif(bass,raw,beat,r.decoded,r.rate,poll)){
        // The extra-bass/phase repair is deliberately not combined with
        // the spectral-alias relaxation. A compound clock still vetoes.
        return recovered_displaced_motif(bass,raw,beat,r.decoded,r.rate,poll)&&
               !independent_compound_clock(r,beat,cp);
    }
    if(!independent_compound_clock(r,beat,cp))return true;
    const Frame tol=2*feature_geometry(r.rate).hop;
    std::optional<bool> quiet;
    for(unsigned view:{2u,3u,4u})for(const auto& p:r.views.at(view).global.pulses){
        poll.tick();
        if(!std::isfinite(p.bpm)||p.bpm<30||p.bpm>360)continue;
        const double ratio=std::max(p.bpm,beat.bpm)/std::min(p.bpm,beat.bpm);
        if(!compound_ratio(ratio)||!repeated_intervals(p,r.decoded,r.rate,poll))continue;
        measured_source(r,view,p.id);
        // Never reinterpret a complete independent band clock.
        if(view!=4&&p.matched.size()==r.views.at(view).global.onsets.at(0).size())return false;
        const auto projected=project_band(p,raw,tol,poll);
        if(projected.size()!=p.matched.size())return false;
        if(quarter_grid_alias(raw,projected,bass.front().frame,beat.bpm,p.bpm,r.decoded,r.rate,poll))continue;
        if(!displaced_pair_alias(bass,raw,projected,beat.bpm,p.bpm,r.decoded,r.rate,poll))return false;
        if(!quiet)quiet=capture&&pair_residual_quiet(*capture,bass,raw,r.decoded,r.rate,poll);
        if(!*quiet)return false;
    }
    return true;
}

// Context-only recovery: prove the entire observed half-beat clock without
// pretending the faster histogram candidate matched every observed attack.
// The selected BPM and all matched source frames remain unchanged.
inline bool observed_halfgrid(const std::vector<Event>& raw, const Pulse& beat,
                              const Pulse& fast, const std::vector<Span>& spans,
                              unsigned rate, WorkPoll& poll) {
    if (spans.size()<2 || !rate || beat.matched.empty() ||
        !tempo_log_near(fast.bpm,2*beat.bpm,.008)) return false;
    const double period=60.*rate/beat.bpm, tol=2.*feature_geometry(rate).hop;
    std::size_t i=0,b=0,f=0;
    for(const auto& region:spans){
        poll.tick();
        if(i==raw.size() || b==beat.matched.size() || raw[i].frame<region.begin ||
           raw[i].frame>=region.end || raw[i].frame-region.begin>period ||
           beat.matched[b]<region.begin || beat.matched[b]>=region.end) return false;
        const auto start=i, bs=b, fs=f;
        const double origin=double(beat.matched[b]);
        Frame prev=0;bool last=false;
        while(i<raw.size() && raw[i].frame<region.end){
            poll.tick();const auto t=raw[i].frame;
            const bool hit=b<beat.matched.size() && beat.matched[b]==t;
            if(std::abs(std::remainder(double(t)-origin,period/2))>tol ||
               (i>start && (hit==last || t<=prev || std::abs(double(t-prev)-period/2)>tol))) return false;
            if(hit){if(std::abs(std::remainder(double(t)-origin,period))>tol)return false;++b;}
            if(f<fast.matched.size()&&fast.matched[f]==t)++f;
            prev=t;last=hit;++i;
        }
        // Every raw slot must be observed; at least four fifths of those
        // actual observations must also be on the existing fast source.
        if(b-bs<8 || region.end-prev>period || double(f-fs)<.8*double(i-start))return false;
    }
    return i==raw.size() && b==beat.matched.size() && f==fast.matched.size();
}

// Strict silence may bound a dense, observed half-grid with additional
// quarter-slot attacks. No missing half-slot may be inferred from its neighbors.
inline bool observed_subdivided_halfgrid(const std::vector<Event>& raw, const Pulse& beat,
    const Pulse& fast, const std::vector<Span>& spans, unsigned rate, WorkPoll& poll,
    std::vector<Event>& core) {
    if(spans.size()<2||!rate||beat.matched.empty()||
       !tempo_log_near(fast.bpm,2*beat.bpm,.008))return false;
    const double period=60.*rate/beat.bpm, step=period/4, tol=2.*feature_geometry(rate).hop;
    if(!std::isfinite(step)||step<=2*tol)return false;
    std::size_t i=0,b=0,f=0,extras=0,jitter=0;
    for(const auto& region:spans){
        poll.tick();
        if(i==raw.size()||b==beat.matched.size()||raw[i].frame<region.begin||
           raw[i].frame>=region.end||raw[i].frame-region.begin>period||
           beat.matched[b]<region.begin||beat.matched[b]>=region.end)return false;
        const auto bs=b,fs=f,cs=core.size();
        const double origin=double(beat.matched[b]);
        long long previous=0;Frame prior=0;bool pending=false;
        std::size_t perturbed=0;
        while(i<raw.size()&&raw[i].frame<region.end){
            poll.tick();const auto& e=raw[i++];const auto t=e.frame;
            const double x=(double(t)-origin)/step;
            const auto slot=std::llround(x);
            if(std::abs(x-slot)*step>tol)return false;
            const bool hit=b<beat.matched.size()&&beat.matched[b]==t;
            const bool sub=f<fast.matched.size()&&fast.matched[f]==t;
            if(slot%2){
                if(core.size()==cs||pending||slot!=previous+1||hit||sub)return false;
                pending=true;++extras;continue;
            }
            if(hit!=(slot%4==0))return false;
            if(core.size()!=cs){
                if(slot!=previous+2||t<=prior)return false;
                const auto residual=std::abs(double(t-prior)-2*step);
                if(residual>1.5*tol)return false;
                if(residual>tol){++perturbed;++jitter;}
                if(perturbed>1)return false;
            }
            previous=slot;prior=t;pending=false;core.push_back(e);
            if(hit)++b;
            if(sub)++f;
        }
        if(pending||b-bs<8||region.end-prior>period||double(f-fs)<.8*double(core.size()-cs))return false;
    }
    return i==raw.size()&&b==beat.matched.size()&&f==fast.matched.size()&&(extras||jitter);
}

// A regular decimation can look like a 3:2 clock even in a single grid.
// Prove similarity within each metrical phase, separately in both halves.
// Insufficient evidence, off-grid projection, or a distinct spectral role
// is a veto. The .15 margin is stricter than the existing .20 separation.
// A slower rival must be an integer decimation of the fully observed
// half-grid, with a single residue per independently measured phrase.
// Only the observed quiet boundaries may reset the residue.
inline bool decimated_slots(const std::vector<Event>& raw,const std::vector<Frame>& rival,
                            const std::vector<Span>& spans,double beat,double other,WorkPoll& poll){
    const double ratio=2*beat/other;
    if(!std::isfinite(ratio)||ratio<2.5||ratio>12)return false;
    const auto stride=std::size_t(std::llround(ratio));
    if(!tempo_log_near(ratio,double(stride),.008))return false;
    std::size_t i=0,k=0;
    for(const auto& region:spans){
        const auto start=i;std::optional<std::size_t> residue;
        while(i<raw.size()&&raw[i].frame<region.end){
            poll.tick();
            if(raw[i].frame<region.begin)return false;
            if(k<rival.size()&&rival[k]==raw[i].frame){
                const auto r=(i-start)%stride;
                if(residue&&*residue!=r)return false;
                residue=r;++k;
            }
            ++i;
        }
        if(!residue)return false;
    }
    return i==raw.size()&&k==rival.size();
}

inline bool same_role_spectra(const std::vector<Event>& raw,const std::vector<Frame>& beat,
                              const std::vector<Frame>& rival,Frame end,WorkPoll& poll){
    if(beat.empty()||rival.empty())return false;
    Band sums[2][2][2]{};std::size_t count[2][2][2]{};
    for(const auto& e:raw){
        poll.tick();
        const unsigned half=unsigned(e.frame>=end/2);
        const unsigned phase=unsigned(std::binary_search(beat.begin(),beat.end(),e.frame));
        const unsigned lane=unsigned(std::binary_search(rival.begin(),rival.end(),e.frame));
        double total=0;for(double v:e.flux){if(!std::isfinite(v)||v<0)return false;total+=v;}
        if(!std::isfinite(total)||total<=1e-12)return false;
        ++count[half][phase][lane];
        for(unsigned j=0;j<bands;++j)sums[half][phase][lane][j]+=e.flux[j]/total;
    }
    for(unsigned h=0;h<2;++h)for(unsigned p=0;p<2;++p){
        if(count[h][p][0]<2||count[h][p][1]<2)return false;
        double distance=0;
        for(unsigned j=0;j<bands;++j)
            distance+=std::abs(sums[h][p][0][j]/count[h][p][0]-sums[h][p][1][j]/count[h][p][1]);
        if(.5*distance>.15)return false;
    }
    poll.check();return true;
}

// A second clock may overlap a real halfbeat instead of creating a
// detectable onset. Require the subdivisions themselves to form a
// consistently energetic role in every independently measured phrase.
// This is a conservative positive gate, not a global BPM veto.
inline bool uniform_subdivision_energy(const FeatureRun& capture,const std::vector<Event>& core,
    const Pulse& beat,const std::vector<Span>& spans,unsigned rate,Frame extent,WorkPoll& poll){
    if(!rate||capture.decoded.begin!=0||capture.decoded.end!=extent||core.empty())return false;
    const auto geo=feature_geometry(rate);
    if(capture.frames.size()!=complete_feature_count(extent,geo))return false;
    const Frame before=rate/50,after=7*Frame(rate)/100;
    std::size_t next=0;
    for(const auto& region:spans){
        std::vector<double> reference;
        while(next<core.size()&&core[next].frame<region.end){
            poll.tick();const auto t=core[next++].frame;
            if(t<region.begin||t<before||t+after>=extent)return false;
            if(std::binary_search(beat.matched.begin(),beat.matched.end(),t))continue;
            auto it=std::lower_bound(capture.frames.begin(),capture.frames.end(),t-before,
               [](const Feature& f,Frame x){return f.center<x;});
            if(it==capture.frames.end()||it->center>t-before+geo.hop)return false;
            double peak=0;Frame last=0;
            for(;it!=capture.frames.end()&&it->center<=t+after;++it){
                poll.tick();last=it->center;
                if(!std::isfinite(it->rms)||it->rms<0)return false;
                peak=std::max(peak,it->rms);
            }
            if(!last||last+geo.hop<=t+after)return false;
            reference.push_back(peak);
        }
        if(reference.size()<6)return false;
        std::sort(reference.begin(),reference.end());poll.check();
        const double median=(reference[(reference.size()-1)/2]+reference[reference.size()/2])/2;
        if(!std::isfinite(median)||median<=1e-12||reference.front()<.75*median||reference.back()>1.25*median)return false;
    }
    return next==core.size();
}

inline bool contextual_grid_recovery(const ShadowResult& r,const rhythm_pause_trial::Trial& pause,
                                     const Pulse& beat,const Checkpoint& cp={}, const FeatureRun* capture=nullptr){
    WorkPoll poll(cp);poll.check();
    if(pause.gaps.empty())return false;
    const bool contextual=std::all_of(pause.gaps.begin(),pause.gaps.end(),[](const auto& g){return g.contextual;});
    const bool strict=std::none_of(pause.gaps.begin(),pause.gaps.end(),[](const auto& g){return g.contextual;});
    if(!contextual&&!strict)return false;
    const auto spans=rhythm_pause_trial::active_spans({0,r.decoded},pause.gaps,r.rate,cp);
    const auto& bass=r.views.at(1).global;
    const auto& raw=r.views.at(4).global;
    const auto& events=raw.onsets.at(0);
    const Frame tol=2*feature_geometry(r.rate).hop;
    const Pulse *anchor=nullptr,*fast=nullptr;
    for(const auto& p:bass.pulses){
        poll.tick();
        if(!tempo_log_near(p.bpm,beat.bpm,.008)||p.matched.size()!=beat.matched.size())continue;
        if(project_band(p,events,tol,poll)!=beat.matched)continue;
        if(anchor)return false;
        anchor=&measured_source(r,1,p.id);
    }
    if(!anchor)return false;
    // Extra bass-band attacks may be real subdivisions. All must have a
    // unique observed raw counterpart; the candidate's beat set is intact.
    std::vector<Frame> low;for(const auto& e:bass.onsets.at(0)){poll.tick();low.push_back(e.frame);}
    const auto projected=project_frames(low,events,tol,poll);
    if(projected.size()!=low.size()||
       !std::includes(projected.begin(),projected.end(),beat.matched.begin(),beat.matched.end()))return false;
    for(const auto& p:raw.pulses){
        poll.tick();if(!tempo_log_near(p.bpm,2*beat.bpm,.008))continue;
        if(fast)return false;
        fast=&measured_source(r,4,p.id);
    }
    if(!fast)return false;
    std::vector<Event> core;
    if(contextual){if(!observed_halfgrid(events,beat,*fast,spans,r.rate,poll))return false;}
    else if(!observed_subdivided_halfgrid(events,beat,*fast,spans,r.rate,poll,core)||
            !capture||!pair_residual_quiet(*capture,bass.onsets.at(0),events,r.decoded,r.rate,poll)||
            !uniform_subdivision_energy(*capture,core,beat,spans,r.rate,r.decoded,poll))return false;
    // Finer slots remain in the full projection board. A competing pulse
    // touching any of these cannot pass the half-grid decimation proof.
    const auto& grid_events=contextual?events:core;
    for(unsigned view:{2u,3u,4u})for(const auto& p:r.views.at(view).global.pulses){
        poll.tick();
        if(!std::isfinite(p.bpm)||p.bpm<30||p.bpm>360)continue;
        const double ratio=std::max(p.bpm,beat.bpm)/std::min(p.bpm,beat.bpm);
        if(!compound_ratio(ratio)||!repeated_intervals(p,r.decoded,r.rate,poll,true))continue;
        measured_source(r,view,p.id);
        // An entire sustained spectral-band clock is not an alias.
        if(view!=4&&p.matched.size()==r.views.at(view).global.onsets.at(0).size())return false;
        const auto rival=project_band(p,events,tol,poll);
        if(rival.size()!=p.matched.size()||!decimated_slots(grid_events,rival,spans,beat.bpm,p.bpm,poll)||
           !same_role_spectra(grid_events,beat.matched,rival,r.decoded,poll))
            return false;
    }
    return true;
}

inline Decision compose(const ShadowResult& r, const research::ResearchEvidence& evidence,
                        const terminal::Decision& grid, const rhythm_pause_trial::Trial& pause,
                        const Checkpoint& cp = {},
                        const rhythm_grid_research::GridEvidence* conflict = nullptr,
                        const FeatureRun* capture = nullptr) {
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
    // A unanimous local role alone can only dispute a global octave.
    // Replace a baseline scalar only with the independent complete
    // three-clock proof, on both sides of actual measured silence.
    if (out.source && pause.source) {
        const auto& q = measured_source(r, 4, *pause.source);
        if (pause.gaps.empty() || !(pause.proposed == pause.source) ||
            std::string_view(pause.reason) != "unique_role")
            throw std::logic_error("preview pause provenance");
        if (octave_rival(q.bpm, out.bpm)) {
            if (!base.source || base.reason != "base_unchanged" || out.route != Route::base || grid.proposed ||
                !pause_consensus(r, pause, q, cp, true) || independent_compound_clock(r, q, cp, true))
                return {Route::pause_veto, 0, std::nullopt, 0, std::nullopt};
            out = {};
            select(Route::pause_consensus, 4, q.id, q.bpm);
        }
    }
    if (grid.proposed) {
        if (out.source || out.layers || !strict.unresolved_layers ||
            measured_source(r, 4, *grid.proposed).bpm != grid.bpm)
            throw std::logic_error("preview unrelated grid");
        if (grid.veto) out.route = Route::grid_veto;
        else select(Route::grid_promote, 4, *grid.proposed, grid.bpm);
    }
    // A partial baseline is eligible only when no selection or veto has
    // fired. The prior pause arm must already have cleared its own local,
    // layer and transition checks. It cannot authorize a value by itself.
    if (!out.source && !out.layers && out.route == Route::base && !grid.proposed &&
        base.status == Track::Status::partial && base.reason == "base_unchanged" &&
        !strict.unresolved_layers && !evidence.pulse.unresolved_layers && pause.source) {
        const auto& q = measured_source(r, 4, *pause.source);
        if (pause.gaps.empty() || !(pause.proposed == pause.source) ||
            std::string_view(pause.reason) != "unique_role")
            throw std::logic_error("preview partial pause provenance");
        // Preserve the independently qualified continuous-phase proof.
        // The extra rival gate is required only for newly admitted resets.
        const bool contextual = std::any_of(pause.gaps.begin(),pause.gaps.end(),
            [](const auto& g){return g.contextual;});
        if ((!contextual && pause_consensus(r, pause, q, cp)) ||
            (pause_consensus(r, pause, q, cp, true) && !independent_compound_clock(r, q, cp, true)) ||
            contextual_grid_recovery(r,pause,q,cp,capture))
            select(Route::pause_consensus, 4, q.id, q.bpm);
    }
    // Do not change the existing grid or layer policy. This is a separate
    // positive temporal proof only for an unresolved, already qualified
    // raw source, with no measured gap or sustained role switch.
    if (!out.source && !out.layers && out.route == Route::base && !grid.proposed &&
        base.status == Track::Status::ambiguous && base.reason == "base_unchanged" &&
        !base.spectral_cover_conflict && strict.unresolved_layers && pause.gaps.empty() &&
        conflict && conflict->trial && conflict->trial->strict &&
        !conflict->trial->edges.empty() && !conflict->grid_roles.empty() &&
        std::none_of(conflict->grid_roles.begin(), conflict->grid_roles.end(),
                     [](const auto& role) { return role.changed; })) {
        const auto& candidate = *conflict->trial->strict;
        const auto& q = measured_source(r,4,candidate.source);
        if (q.bpm != candidate.bpm) throw std::logic_error("displaced clock source");
        if (single_displaced_clock(r,q,cp,capture))
            select(Route::syncopated_clock,4,q.id,q.bpm);
    }
    if (out.source && out.route == Route::base &&
        sparse_octave_conflict(evidence.sections, *out.source, r.rate, cp))
        return {Route::sparse_veto, 0, std::nullopt, 0, std::nullopt};
    if (out.source && simultaneous_roles(r, pause, measured_source(r, out.view, *out.source), cp))
        return {Route::layers_veto, 0, std::nullopt, 0, std::nullopt};
    if (out.source && (out.route == Route::base || out.route == Route::pause_consensus)) {
        const auto veto = band_conflict(r, measured_source(r, out.view, *out.source), !pause.roles.empty(), cp);
        if (veto != Route::base) return {veto, 0, std::nullopt, 0, std::nullopt};
    }
    if (out.source && out.view == 4 &&
        out.route == Route::metric_phase &&
        promoted_layer_conflict(r, measured_source(r, out.view, *out.source), cp))
        return {Route::band_layers, 0, std::nullopt, 0, std::nullopt};
    if (out.source && (out.route == Route::base || out.route == Route::section)) {
        WorkPoll poll(cp);
        const auto& p = measured_source(r, out.view, *out.source);
        const auto& all = r.views.at(0).global.onsets.at(0);
        // A section choice can have missed attacks. Check the uninterrupted
        // full-band observations independently of that candidate's matches.
        if (opposing_drift(p.bpm, r.rate, p.matched.size(),
                           [&](std::size_t i) { return p.matched[i]; }, poll) ||
            opposing_drift(p.bpm, r.rate, all.size(),
                           [&](std::size_t i) { return all[i].frame; }, poll))
            return {Route::restart_change, 0, std::nullopt, 0, std::nullopt};
    }
    if (out.source && out.route == Route::base) {
        WorkPoll poll(cp);
        const auto& p = measured_source(r, out.view, *out.source);
        if (out.view == 1 && competing_train(r, p, poll))
            return {Route::band_layers, 0, std::nullopt, 0, std::nullopt};
        if (out.view == 0 && alternating_break(r, p, poll))
            return {Route::alternating, 0, std::nullopt, 0, std::nullopt};
    }
    if (out.source && out.route == Route::base && out.view == 0) {
        // A shorter section may not have supplied any matches for the
        // selected pulse. Check all measured full-band onsets, not just
        // that pulse's matches. A disagreement can only withhold it.
        WorkPoll poll(cp);
        const auto& events = r.views.at(0).global.onsets.at(0);
        const auto fit = frontend_trial::interrupted_clock(events, 60. * r.rate / out.bpm,
                                                           r.rate, feature_geometry(r.rate).hop, poll);
        if (fit.changed) return {Route::restart_change, 0, std::nullopt, 0, std::nullopt};
    }
    return out;
}

// Synchronous observer. Only value-owned IDs, BPMs and the reason escape.
// No second decode or recomputation of the feature or candidate boards.
inline Decision evaluate(const ShadowResult& r, const FeatureRun& raw,
                         GlobalMeasurements& measured, const Checkpoint& cp) {
    research::AssessmentTrace trace;
    const auto evidence = research::collect_research(r, raw, measured, cp, &trace);
    const auto pause = rhythm_pause_trial::collect(r, raw, measured, evidence, cp, true);
    const auto grid = rhythm_grid_research::collect(r, raw, measured, evidence, std::move(trace), cp);
    return compose(r, evidence, terminal::collect(r, raw, measured, evidence, grid, cp), pause, cp, &grid, &raw);
}
}
