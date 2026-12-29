#pragma once
// Explicit terminal-decision experiment, never a production writer or a
// modification of the admitted baseline Fusion. Consume the same PCM capture.
#include "rhythm_grid_research.hpp"
namespace smart_tempo::rhythm_grid_terminal_trial {
using namespace smart_tempo::rhythm_r5f;
namespace research=smart_tempo::rhythm_pulse_research;
namespace grids=smart_tempo::rhythm_grid_research;
struct Decision {
 std::optional<Identity> proposed;
 double bpm=0;
 std::vector<research::SectionCandidate> profile;
 bool veto=false;
};
// Recheck the previously unprofiled proposed source with the established
// full section board. A measured octave rival or a sustained role transition
// is a veto, not authority to substitute another source. No new BPM.
inline bool section_veto(const std::vector<research::SectionCandidate>& profile,
 Identity source,unsigned rate,const Checkpoint& cp={}){
 return bool(research::section_preference(profile,source,rate,cp))||
        bool(research::section_transition(profile,source,source,rate,cp));
}
inline Decision collect(const ShadowResult& r,const FeatureRun& raw,
 GlobalMeasurements& measured,const research::ResearchEvidence& evidence,
 const grids::GridEvidence& grid,const Checkpoint& cp={}){
 WorkPoll poll(cp);poll.check();
 if(!r.complete||!r.rate||r.views.size()!=8||!measured.bound(r.views,r.rate))
  throw std::invalid_argument("terminal grid capture identity");
 Decision out;
 if(!grid.grid_native)return out; // unchanged baseline, including Hold
 const auto& d=r.decision;
 if(d.source||d.bpm!=0||(d.status!=Track::Status::ambiguous&&d.status!=Track::Status::partial)||
    (d.reason!="base_unchanged"&&d.reason!="recovery_conflict")||d.spectral_cover_conflict||
    evidence.strict.preference||evidence.strict.layers||evidence.transition||
    (r.tactus&&r.tactus->preference)||!grid.trial||!grid.trial->strict||
    !(grid.trial->strict->source==*grid.grid_native))
  throw std::invalid_argument("terminal grid ineligible proposal");
 const auto& board=r.views.at(4).global.pulses;
 auto p=std::find_if(board.begin(),board.end(),[&](const Pulse& q){poll.tick();return q.id==*grid.grid_native;});
 if(p==board.end()||p->bpm!=grid.trial->strict->bpm||!std::isfinite(p->bpm))
  throw std::invalid_argument("terminal grid original source");
 out.proposed=p->id;out.bpm=p->bpm;
 out.profile=research::collect_section_board(r,raw,measured,4,cp);
 out.veto=section_veto(out.profile,*out.proposed,r.rate,cp);
 poll.check();return out;
}
inline void write(std::ostream& o,const Decision& d){
 if(!d.proposed){o<<"GRID_TERMINAL BASE\n";return;}
 o<<"GRID_TERMINAL "<<(d.veto?"VETO":"PROMOTE")<<" 4 "<<d.proposed->analysis<<' '<<d.proposed->serial<<' '<<d.bpm<<'\n';
 for(const auto& c:d.profile)for(const auto& b:c.bins)
  o<<"GRID_SECTION 4 "<<c.source.analysis<<' '<<c.source.serial<<' '
   <<b.span.begin<<' '<<b.span.end<<' '<<b.observed<<' '<<b.matched<<' '<<b.weighted_matched<<' '
   <<b.total<<' '<<b.matched_energy<<' '<<b.peak<<' '<<b.first<<' '<<b.last<<'\n';
}
}
