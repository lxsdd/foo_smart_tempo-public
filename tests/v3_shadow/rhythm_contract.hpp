#pragma once
// Isolated research contract. No foobar2000 integration, file or tag writes.
#include "rhythm_work.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <optional>
#include <stdexcept>
#include <unordered_set>
#include <vector>

namespace smart_tempo::rhythm_r0 {
using Frame = std::uint64_t;
struct Span { Frame begin, end; }; // half-open, in a single track-relative sample clock
struct Coverage { std::vector<Span> spans; Frame unique_frames = 0; Frame read_frames = 0; };
inline Frame checked_add(Frame a, Frame b) {
    if (b > std::numeric_limits<Frame>::max() - a) throw std::invalid_argument("frame overflow");
    return a + b;
}
inline Coverage coverage(std::vector<Span> actual_reads, Frame track_frames) {
    if (!track_frames) throw std::invalid_argument("unknown track extent");
    Coverage c;
    for (auto s : actual_reads) {
        if (s.begin >= s.end || s.end > track_frames) throw std::invalid_argument("invalid read span");
        c.read_frames = checked_add(c.read_frames, s.end - s.begin);
    }
    std::sort(actual_reads.begin(), actual_reads.end(), [](Span a, Span b) {
        return a.begin < b.begin || (a.begin == b.begin && a.end < b.end);
    });
    for (auto s : actual_reads) {
        if (c.spans.empty() || s.begin > c.spans.back().end) c.spans.push_back(s);
        else c.spans.back().end = std::max(c.spans.back().end, s.end);
    }
    for (auto s : c.spans) c.unique_frames = checked_add(c.unique_frames, s.end - s.begin);
    return c;
}
// A public Coverage aggregate is not itself proof of a read. Reject malformed
// summaries at consumption boundaries; actual read provenance remains external.
inline void validate_coverage(const Coverage& c, const rhythm_r1::Checkpoint& checkpoint={}) {
    rhythm_r1::WorkPoll poll(checkpoint);poll.check();
    Frame total=0, previous=0;
    bool first=true;
    for (auto s:c.spans) {
        poll.tick();
        if (s.begin>=s.end || (!first && s.begin<=previous))
            throw std::invalid_argument("noncanonical coverage spans");
        total=checked_add(total,s.end-s.begin);
        previous=s.end; first=false;
    }
    if (total!=c.unique_frames || c.read_frames<total || (!total && c.read_frames))
        throw std::invalid_argument("coverage counters mismatch");
    poll.check();
}
inline bool covered(const Coverage& c, Frame first, Frame last) {
    return first <= last && std::any_of(c.spans.begin(), c.spans.end(), [=](Span s){return first >= s.begin && last < s.end;});
}
struct Identity {
    std::uint64_t analysis = 0, serial = 0;
    friend bool operator==(Identity a, Identity b) { return a.analysis == b.analysis && a.serial == b.serial; }
};
// One coherent beat track, split into supported contiguous segments. Parallel
// tracks represent simultaneous pulses, not alternative segments of one pulse.
struct BeatSegment { std::vector<Frame> beats; };
struct Hypothesis {
    Identity id;
    std::vector<Identity> observation_ids;
    std::vector<BeatSegment> segments;
};
struct Observation { Identity id; Span decoded; };
struct TempoStats {
    double mean_rate_bpm;  // 60 * interval count / supported duration, NOT a calibrated global BPM decision
    double median_interval_bpm;
    double p90_relative_interval_deviation;
    double covered_interval_fraction;
    Frame supported_frames;
    std::size_t interval_count;
};
namespace detail {
// Internal interpolation for a validated nonempty sorted finite sample.
inline double quantile_sorted(const std::vector<double>& x,double q) {
    double p = q * static_cast<double>(x.size()-1);
    auto i = static_cast<std::size_t>(p);
    const double value=x[i] + (x[std::min(i+1,x.size()-1)]-x[i])*(p-static_cast<double>(i));
    if (!std::isfinite(value)) throw std::invalid_argument("nonfinite quantile result");
    return value;
}
} // namespace detail
inline double quantile(std::vector<double> x, double q) {
    if (x.empty() || !std::isfinite(q) || q < 0 || q > 1) throw std::invalid_argument("invalid quantile");
    if (std::any_of(x.begin(),x.end(),[](double v){return !std::isfinite(v);}))
        throw std::invalid_argument("nonfinite quantile input");
    std::sort(x.begin(), x.end());
    return detail::quantile_sorted(x,q);
}
namespace detail {
// Borrow the already-owned chronological segments; no duplicate beat board.
inline TempoStats tempo_stats_segments(const std::vector<BeatSegment>& segments, const Coverage& c, std::uint32_t rate, const rhythm_r1::Checkpoint& checkpoint) {
    rhythm_r1::WorkPoll poll(checkpoint);poll.check();
    validate_coverage(c,checkpoint);
    if (!rate || !c.unique_frames || segments.empty()) throw std::invalid_argument("no supported tempo");
    std::vector<double> intervals;
    Frame duration=0, previous=0;
    bool first=true;
    auto span=c.spans.begin();
    for (const auto& seg : segments) {
        poll.tick();
        const auto& b = seg.beats;
        if (b.size()<2 || (!first && b.front()<=previous) || b.front()>b.back())
            throw std::invalid_argument("unsupported or overlapping beat segment");
        // Both coverage and accepted segments are chronological. Never bridge a gap.
        while (span!=c.spans.end() && span->end<=b.front()) {poll.tick();++span;}
        if (span==c.spans.end() || b.front()<span->begin || b.back()>=span->end)
            throw std::invalid_argument("unsupported or overlapping beat segment");
        for (std::size_t i=1;i<b.size();++i) {
            poll.tick();
            if (b[i]<=b[i-1]) throw std::invalid_argument("unordered beat times");
            intervals.push_back(static_cast<double>(b[i]-b[i-1]));
        }
        duration=checked_add(duration,b.back()-b.front());
        previous=b.back(); first=false;
    }
    // Strictly positive uint64_t frame differences convert to finite doubles.
    // Their median is positive; all ratios and deviations are finite as well.
    // Reuse the owned sample for dispersion after the median has been obtained.
    auto less=[&](double a,double b){poll.tick();return a<b;};
    poll.check();std::sort(intervals.begin(),intervals.end(),less);
    const double med=detail::quantile_sorted(intervals,0.5);
    poll.check();for (double& d: intervals) {poll.tick();d=std::abs(d/med-1.0);}
    poll.check();std::sort(intervals.begin(),intervals.end(),less);
    poll.check();
    return {60.0*rate*static_cast<double>(intervals.size())/static_cast<double>(duration),
            60.0*rate/med, detail::quantile_sorted(intervals,0.9), static_cast<double>(duration)/static_cast<double>(c.unique_frames), duration, intervals.size()};
}
} // namespace detail
inline TempoStats tempo_stats(const Hypothesis& h, const Coverage& c, std::uint32_t rate, const rhythm_r1::Checkpoint& checkpoint={}) {
    return detail::tempo_stats_segments(h.segments,c,rate,checkpoint);
}
// Deliberately excludes a production threshold, confidence or TSI calibration.
// A structurally valid proposed selection is NOT a write authorization.
enum class Outcome { proposed, ambiguous, insufficient, cancelled, incomplete };
struct Result {
    std::uint64_t analysis_id;
    Frame track_frames;
    std::uint32_t sample_rate;
    std::vector<Observation> observations;
    std::vector<Hypothesis> hypotheses;
    Outcome outcome;
    std::optional<Identity> selected;
    std::optional<Identity> terminal_witness;
};
inline void validate(const Result& r) {
    if (!r.analysis_id || !r.track_frames || !r.sample_rate) throw std::invalid_argument("invalid analysis clock");
    switch (r.outcome) {
        case Outcome::proposed: case Outcome::ambiguous: case Outcome::insufficient:
        case Outcome::cancelled: case Outcome::incomplete: break;
        default: throw std::invalid_argument("unknown analysis outcome");
    }
    std::unordered_set<std::uint64_t> ids;
    auto register_id=[&](Identity id){
        if (id.analysis!=r.analysis_id || !id.serial || !ids.insert(id.serial).second)
            throw std::invalid_argument("foreign or repeated source identity");
    };
    for (const auto& o:r.observations) { register_id(o.id); coverage({o.decoded},r.track_frames); }
    for (const auto& h:r.hypotheses) {
        register_id(h.id);
        std::vector<Span> parent_spans;
        std::unordered_set<std::uint64_t> parents;
        for (auto id:h.observation_ids) {
            auto it=std::find_if(r.observations.begin(),r.observations.end(),[&](const Observation& o){return o.id==id;});
            if (it==r.observations.end() || !parents.insert(id.serial).second) throw std::invalid_argument("missing or repeated observation parent");
            parent_spans.push_back(it->decoded);
        }
        tempo_stats(h,coverage(parent_spans,r.track_frames),r.sample_rate);
    }
    if (r.outcome==Outcome::proposed) {
        if (!r.selected || !r.terminal_witness || !(*r.selected==*r.terminal_witness) ||
            std::none_of(r.hypotheses.begin(),r.hypotheses.end(),[&](const Hypothesis& h){return h.id==*r.selected;}))
            throw std::invalid_argument("selected/terminal source mismatch");
    } else if (r.selected || r.terminal_witness) throw std::invalid_argument("non-selection outcome carries selection");
    if (r.outcome==Outcome::ambiguous && r.hypotheses.size()<2) throw std::invalid_argument("ambiguity requires alternatives");
}
} // namespace smart_tempo::rhythm_r0
