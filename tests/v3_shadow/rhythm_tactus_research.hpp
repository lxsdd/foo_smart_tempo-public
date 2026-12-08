#pragma once
#include "rhythm_shadow.hpp"
#include <map>
namespace smart_tempo::rhythm_tactus_research {
using namespace rhythm_r5f;
// Read-only experimental preference, never a Fusion or writer decision.
// A loud recurrent phase is evidence for a metric layer, not proof of tactus.
struct PhaseEnergy {
 std::vector<Frame> events;
 unsigned phase=0;
 std::size_t pairs[2]{};
 double contrast[2]{},agreement[2]{};
};
inline std::optional<PhaseEnergy> alternating_energy(const Pulse& fast,const FeatureRun& raw,
 unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 validate_feature_run(raw,0,checkpoint);
 if(!rate||!fast.id.analysis||!fast.id.serial||!std::isfinite(fast.bpm)||fast.bpm<30||fast.bpm>360)
  throw std::invalid_argument("metric research source");
 if(fast.matched.size()<24)return std::nullopt;
 const double period=60.*rate/fast.bpm;
 const Frame radius=Frame(std::min(.045*rate,.16*period));
 const Frame mid=raw.decoded.begin+(raw.decoded.end-raw.decoded.begin)/2;
 std::map<long long,std::pair<Frame,double>> cells;
 long long previous=-1;
 for(auto t:fast.matched){poll.tick();
  if(t<fast.matched.front()||t<raw.decoded.begin||t>=raw.decoded.end)throw std::invalid_argument("metric research extent");
  const auto pos=double(t-fast.matched.front())/period;
  if(pos>3600000.)return std::nullopt;
  const auto cell=std::llround(pos);
  if(cell<=previous||std::abs(pos-cell)>.20)return std::nullopt;
  previous=cell;
  const auto begin=t>radius?t-radius:0,end=t+std::min(radius,raw.decoded.end-1-t);
  auto it=std::lower_bound(raw.frames.begin(),raw.frames.end(),begin,[](const Feature& f,Frame p){return f.center<p;});
  if(it==raw.frames.end()||it->center>end)continue;
  double peak=0;
  for(;it!=raw.frames.end()&&it->center<=end;++it){poll.tick();peak=std::max(peak,it->rms);}
  cells.emplace(cell,std::make_pair(t,peak));
 }
 struct Pair {Frame a,b;double x,y;};
 std::vector<Pair> pairs[2];
 for(const auto& row:cells){poll.tick();if(row.first%2)continue;
  auto next=cells.find(row.first+1);if(next==cells.end())continue;
  const auto& a=row.second;const auto& b=next->second;
  if((a.first<mid)!=(b.first<mid)||std::max(a.second,b.second)<=1e-12)continue;
  pairs[a.first>=mid].push_back({a.first,b.first,a.second,b.second});
 }
 PhaseEnergy result;unsigned phase[2]{};
 for(unsigned half=0;half<2;++half){
  poll.check();const auto& rows=pairs[half];if(rows.size()<6)return std::nullopt;
  // Per-pair normalized contrast prevents one loud fill from setting phase.
  // Existing exploratory contrast/agreement operating points are reused;
  // missing observations never become zero-valued beats.
  double sum=0;std::size_t votes[2]{};
  for(auto q:rows){poll.tick();const auto d=(q.x-q.y)/std::max(q.x,q.y);
   sum+=d;if(d>0)++votes[0];else if(d<0)++votes[1];}
  if(sum==0)return std::nullopt;
  phase[half]=unsigned(sum<0);
  result.pairs[half]=rows.size();result.contrast[half]=std::abs(sum)/rows.size();
  result.agreement[half]=double(votes[phase[half]])/rows.size();
  if(result.contrast[half]<.25||result.agreement[half]<.80)return std::nullopt;
 }
 if(phase[0]!=phase[1])return std::nullopt;
 result.phase=phase[0];
 for(const auto& half:pairs)for(auto q:half){poll.tick();result.events.push_back(result.phase?q.b:q.a);}
 poll.check();return result;
}
struct Preference {Identity source;unsigned view;double bpm;Identity rejected;PhaseEnergy evidence;};
inline std::optional<Preference> prefer(const ShadowResult& r,const FeatureRun& raw,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 const auto& d=r.decision;
 if(!r.complete||d.source||d.status!=Track::Status::ambiguous||d.reason!="spectral_cover_grid_conflict"||!d.spectral_cover_conflict)return std::nullopt;
 if(!r.rate||r.views.size()!=8||d.spectral_cover_conflict->proposed_view>=8)throw std::invalid_argument("metric research clock/view");
 const auto& w=*d.spectral_cover_conflict;
 const auto* fast=selected(r.views.at(w.proposed_view));
 if(!fast||!(fast->id==w.proposed_source))throw std::invalid_argument("metric research rejected identity");
 const auto& v=r.views.at(4);const auto span=v.global.observations.at(0).decoded;
 if(span.begin!=raw.decoded.begin||span.end!=raw.decoded.end)throw std::invalid_argument("metric research extent");
 const auto energy=alternating_energy(*fast,raw,r.rate,checkpoint);
 if(!energy)return std::nullopt;
 const auto tol=Frame(std::min(.025*r.rate,.10*60.*r.rate/fast->bpm));
 const Pulse* winner=nullptr;
 for(const auto& p:v.global.pulses){poll.tick();
  if(!tempo_log_near(fast->bpm/p.bpm,2.,.015))continue;
  const auto e=measure(p,v.global.onsets.at(0),span,r.rate,checkpoint);
  if(e.occupancy<.75||e.phase_coherence<.8||e.event_fraction<.20||!repeated(p,span,r.rate))continue;
  // The actual candidate must coincide with the observed phase and faster
  // grid; no division-generated BPM, interpolated beats or nearest-BPM lookup.
  if(matching(p.matched,fast->matched,tol,checkpoint)<.85*p.matched.size()||
     matching(p.matched,energy->events,tol,checkpoint)<.85*std::max(p.matched.size(),energy->events.size()))continue;
  // Require a phase-aligned actual candidate in at least one separate
  // spectral region; this corroboration is not an independent vote.
  bool corroborated=false;
  for(unsigned i=5;i<8&&!corroborated;++i)for(const auto& q:r.views[i].global.pulses){poll.tick();
   if(!aligned(p,q,r.rate,checkpoint))continue;
   const auto eq=measure(q,r.views[i].global.onsets.at(0),span,r.rate,checkpoint);
   if(eq.occupancy>=.75&&eq.phase_coherence>=.8&&eq.event_fraction>=.20&&repeated(q,span,r.rate)){corroborated=true;break;}
  }
  if(!corroborated)continue;
  if(winner)return std::nullopt;
  winner=&p;
 }
 poll.check();
 if(!winner)return std::nullopt;
 return Preference{winner->id,4,winner->bpm,fast->id,*energy};
}
} // namespace
