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
// R03 nonterminal role comparison; retain the exact B1b result as input.
struct ScopedConflict {std::size_t region;Identity a,b;};
struct RivalRole {unsigned view;Identity source;std::vector<Identity> locals;std::vector<Frame> events,matches;};
struct RoleGuard {std::vector<ScopedConflict> conflicts;std::vector<RivalRole> rivals;};
// A temporary measurement board only: scope the existing source identities,
// never replace the actual physical extent or generate another pulse.
inline ResearchResult scoped_board(const ResearchResult& full,Span span,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(full.observations.size()!=1||full.onsets.size()!=1)throw std::invalid_argument("role scope board");
 validate_research_board(full,rate,{},checkpoint);
 const auto& parent=full.observations.front();
 if(span.begin<parent.decoded.begin||span.end>parent.decoded.end||span.begin>=span.end)
  throw std::invalid_argument("role scope extent");
 ResearchResult out;out.observations.push_back({parent.id,span});
 const auto& ev=full.onsets.front();
 auto first=std::lower_bound(ev.begin(),ev.end(),span.begin,[](const Event& e,Frame t){return e.frame<t;});
 auto last=std::lower_bound(first,ev.end(),span.end,[](const Event& e,Frame t){return e.frame<t;});
 out.onsets.emplace_back(first,last);
 for(const auto& p:full.pulses){poll.tick();if(!(p.observation==parent.id))throw std::invalid_argument("role scope parent");
  out.pulses.push_back(restrict_matches(p,span));}
 validate_research_board(out,rate,{},checkpoint);poll.check();return out;
}
inline std::vector<ScopedConflict> scoped_conflicts(const ResearchResult& full,const std::vector<Span>& active,
 unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();std::vector<ScopedConflict> out;
 for(std::size_t i=0;i<active.size();++i){
  poll.check();const auto span=active[i];
  const auto local=scoped_board(full,span,rate,checkpoint);
  // Reuse the original topology on active support, not the prefiltered
  // whole-track graph. Unknown spectral distinction is not absence.
  for(const auto& rel:relation_evidence(local,0,rate,checkpoint)){
   poll.tick();if(rel.covering_source)continue;
   Frame joint=0;
   for(const auto& w:rel.windows){poll.tick();if(w.supported_a&&w.supported_b)joint=checked_add(joint,w.span.end-w.span.begin);}
   if(joint>=.65*(span.end-span.begin))out.push_back({i,rel.pair.a,rel.pair.b});
  }
 }
 poll.check();return out;
}
inline RoleGuard compare_roles(const ShadowResult& r,const Trial& pause,const ResearchEvidence& prior,
 const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();RoleGuard out;
 if(!pause.source)return out;
 if(!r.complete||!r.rate||r.views.size()!=8)throw std::invalid_argument("role comparison capture");
 const auto& raw=r.views.at(4);const auto extent=raw.global.observations.at(0).decoded;
 const auto active=active_spans(extent,pause.gaps,r.rate,checkpoint);
 if(active.empty())throw std::invalid_argument("role comparison active extent");
 auto p=std::find_if(raw.global.pulses.begin(),raw.global.pulses.end(),[&](const Pulse& q){return q.id==*pause.source;});
 if(p==raw.global.pulses.end())throw std::invalid_argument("role comparison proposal source");
 out.conflicts=scoped_conflicts(raw.global,active,r.rate,checkpoint);
 // Compare stable view roles and actual explicit incumbents on identical
 // support. A different rate alone cannot veto, nor can a mere Hold.
 for(unsigned i=0;i<8;++i){
  const auto& v=r.views.at(i);
  for(const auto& q:v.global.pulses){
   poll.tick();if(q.id==p->id||tempo_log_near(q.bpm,p->bpm,.008))continue;
   const bool incumbent=(v.track.stable_source&&*v.track.stable_source==q.id)||
    (r.decision.source&&r.decision.view==i&&*r.decision.source==q.id)||
    (prior.section_choice&&r.decision.view==i&&*prior.section_choice==q.id)||
    (i==4&&prior.strict.preference&&prior.strict.preference->source==q.id)||
    (r.tactus&&r.tactus->preference&&r.tactus->preference->view==i&&r.tactus->preference->source==q.id);
   if(!incumbent)continue;
   RivalRole rival{i,q.id,{},{},q.matched};const auto& events=v.global.onsets.at(0);
   bool supported=true;
   for(auto span:active){
    poll.tick();auto part=restrict_matches(q,span);Identity local{};
    if(!qualified(measure(part,events,span,r.rate,checkpoint))||
       !sustained_bins(part,span,r.rate,checkpoint)||
       !region_local(q,v,span,r.rate,checkpoint,&local)){supported=false;break;}
    rival.locals.push_back(local);
   }
   if(supported){for(const auto& e:events){poll.tick();rival.events.push_back(e.frame);}out.rivals.push_back(std::move(rival));}
  }
 }
 poll.check();return out;
}
inline void write_roles(std::ostream& o,const RoleGuard& g){
 o<<"ROLE_HEADER "<<g.conflicts.size()<<' '<<g.rivals.size()<<'\n';
 for(const auto& c:g.conflicts)o<<"ROLE_REGION "<<c.region<<' '<<c.a.analysis<<' '<<c.a.serial<<' '<<c.b.analysis<<' '<<c.b.serial<<'\n';
 for(const auto& r:g.rivals){
  o<<"ROLE_RIVAL "<<r.view<<' '<<r.source.analysis<<' '<<r.source.serial<<' '<<r.locals.size()<<' '<<r.events.size()<<' '<<r.matches.size();
  for(auto id:r.locals)o<<' '<<id.analysis<<' '<<id.serial;
  for(auto t:r.events)o<<' '<<t;
  for(auto t:r.matches)o<<' '<<t;
  o<<'\n';
 }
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
