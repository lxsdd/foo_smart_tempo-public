#pragma once
#include "rhythm_pause_trial.hpp"
namespace smart_tempo::rhythm_pause_conflict {
using namespace rhythm_pause_trial;
// Descriptive evidence only. Preserve every original veto and source.
struct Source {Identity id;double bpm;Evidence evidence;std::vector<Frame> matched;};
struct Region {Frame joint=0;bool measured=false,distinct=false;};
struct Edge {Identity a,b;std::optional<Identity> covering;unsigned num,den;std::vector<Region> regions;};
struct Report {bool strict=false,pulse=false,active=false;std::size_t fusion=0;std::vector<Source> sources;std::vector<Edge> edges;};
inline Region inspect(const Pulse& a,const Pulse& b,const std::vector<Event>& events,Span span,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 const auto x=restrict_matches(a,span),y=restrict_matches(b,span);
 Region out;
 for(const auto& w:relation_windows(x,y,span,rate,checkpoint)){
  poll.tick();if(w.supported_a&&w.supported_b)out.joint=checked_add(out.joint,w.span.end-w.span.begin);
 }
 const auto lo=std::lower_bound(events.begin(),events.end(),span.begin,[](const Event& e,Frame t){return e.frame<t;});
 const auto hi=std::lower_bound(lo,events.end(),span.end,[](const Event& e,Frame t){return e.frame<t;});
 const std::vector<Event> scoped(lo,hi);
 const auto spectrum=smart_tempo::rhythm_layers::layer_separation(x.matched,y.matched,scoped,span.begin,span.end,checkpoint);
 out.measured=spectrum.measured;out.distinct=spectrum.distinct;
 poll.check();return out;
}
inline Report collect(const ShadowResult& r,const Trial& pause,GlobalMeasurements& measured,const ResearchEvidence& prior,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!r.complete||!r.rate||r.views.size()!=8||!measured.bound(r.views,r.rate))throw std::invalid_argument("active conflict capture");
 Report out;out.strict=prior.strict.unresolved_layers;out.pulse=prior.pulse.unresolved_layers;out.fusion=r.decision.conflicts.size();
 const auto& v=r.views.at(4);const auto span=v.global.observations.at(0).decoded;
 const auto active=active_spans(span,pause.gaps,r.rate,checkpoint);
 if(active.empty())return out;
 out.active=true;
 auto& board=measured.board(4,checkpoint);
 for(const auto& p:v.global.pulses){poll.tick();out.sources.push_back({p.id,p.bpm,board.get(p,checkpoint),p.matched});}
 // The existing cached topology includes covered and uncovered pairs,
 // including pairs not incident to the proposed scalar.
 for(const auto& t:board.topology(checkpoint)){
  poll.tick();Edge e{t.pair.a,t.pair.b,t.covering_source,t.pair.numerator,t.pair.denominator,{}};
  for(auto s:active){poll.tick();e.regions.push_back(inspect(*t.a,*t.b,v.global.onsets.at(0),s,r.rate,checkpoint));}
  out.edges.push_back(std::move(e));
 }
 poll.check();return out;
}
inline void write(std::ostream& o,const Report& r,const std::vector<Event>& events){
 // Serialize the original six-band evidence once per active capture, not
 // one copy per edge or region. No spectrum or candidate is synthesized.
 o<<"ACTIVE_HEADER "<<r.strict<<' '<<r.pulse<<' '<<r.fusion<<' '<<r.sources.size()<<' '<<r.edges.size()<<' '<<(r.active?events.size():0)<<'\n';
 if(r.active)for(const auto& e:events){
  o<<"ACTIVE_EVENT "<<e.frame;
  for(double x:e.flux)o<<' '<<x;
  o<<'\n';
 }
 for(const auto& s:r.sources){
  o<<"ACTIVE_SOURCE "<<s.id.analysis<<' '<<s.id.serial<<' '<<s.bpm<<' '<<s.evidence.occupancy<<' '<<s.evidence.phase_coherence<<' '<<s.evidence.event_fraction<<' '<<s.matched.size();
  for(auto t:s.matched)o<<' '<<t;
  o<<'\n';
 }
 for(const auto& e:r.edges){
  o<<"ACTIVE_EDGE "<<e.a.analysis<<' '<<e.a.serial<<' '<<e.b.analysis<<' '<<e.b.serial<<' ';
  if(e.covering)o<<e.covering->analysis<<' '<<e.covering->serial;else o<<"0 0";
  o<<' '<<e.num<<' '<<e.den<<' '<<e.regions.size();
  for(const auto& s:e.regions)o<<' '<<s.joint<<' '<<s.measured<<' '<<s.distinct;
  o<<'\n';
 }
}
} // namespace
