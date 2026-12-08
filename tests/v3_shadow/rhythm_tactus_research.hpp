#pragma once
#include "rhythm_fusion.hpp"
#include <map>
namespace smart_tempo::rhythm_tactus_research {
using namespace rhythm_r5c;
// Read-only experimental preference, never a Fusion or writer decision.
// A loud recurrent phase is evidence for a metric layer, not proof of tactus.
struct PhaseEnergy {
 std::vector<Frame> events;
 unsigned phase=0;
 std::size_t pairs[2]{};
 double contrast[2]{},agreement[2]{};
};
struct EnergyPair {Frame a,b;double x,y;};
inline std::vector<EnergyPair> collect_energy_pairs(const Pulse& fast,const FeatureRun& raw,
 unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 validate_feature_run(raw,0,checkpoint);
 if(!rate||!fast.id.analysis||!fast.id.serial||!std::isfinite(fast.bpm)||fast.bpm<30||fast.bpm>360)
  throw std::invalid_argument("metric research source");
 if(fast.matched.size()<24)return {};
 const double period=60.*rate/fast.bpm;
 const Frame radius=Frame(std::min(.045*rate,.16*period));
 const Frame mid=raw.decoded.begin+(raw.decoded.end-raw.decoded.begin)/2;
 std::map<long long,std::pair<Frame,double>> cells;
 long long previous=-1;
 for(auto t:fast.matched){poll.tick();
  if(t<fast.matched.front()||t<raw.decoded.begin||t>=raw.decoded.end)throw std::invalid_argument("metric research extent");
  const auto pos=double(t-fast.matched.front())/period;
  if(pos>3600000.)return {};
  const auto cell=std::llround(pos);
  if(cell<=previous||std::abs(pos-cell)>.20)return {};
  previous=cell;
  const auto begin=t>radius?t-radius:0,end=t+std::min(radius,raw.decoded.end-1-t);
  auto it=std::lower_bound(raw.frames.begin(),raw.frames.end(),begin,[](const Feature& f,Frame p){return f.center<p;});
  if(it==raw.frames.end()||it->center>end)continue;
  double peak=0;
  for(;it!=raw.frames.end()&&it->center<=end;++it){poll.tick();peak=std::max(peak,it->rms);}
  cells.emplace(cell,std::make_pair(t,peak));
 }
 std::vector<EnergyPair> pairs;
 for(const auto& row:cells){poll.tick();if(row.first%2)continue;
  auto next=cells.find(row.first+1);if(next==cells.end())continue;
  const auto& a=row.second;const auto& b=next->second;
  if((a.first<mid)!=(b.first<mid)||std::max(a.second,b.second)<=1e-12)continue;
  pairs.push_back({a.first,b.first,a.second,b.second});
 }
 poll.check();return pairs;
}
// Replay the metric phase from exact observed pair identities and energies.
// The retained evidence is not an independent measurement of the PCM.
inline std::optional<PhaseEnergy> replay_energy(const Pulse& fast,Span span,unsigned rate,
 const std::vector<EnergyPair>& observed,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||span.begin>=span.end||!fast.id.analysis||!fast.id.serial||!std::isfinite(fast.bpm)||fast.bpm<30||fast.bpm>360)
  throw std::invalid_argument("metric pair clock");
 if(observed.size()>fast.matched.size()/2)throw std::invalid_argument("metric pair budget");
 if(observed.empty())return std::nullopt;
 if(fast.matched.size()<24)throw std::invalid_argument("metric pair source support");
 const auto mid=span.begin+(span.end-span.begin)/2;
 const double period=60.*rate/fast.bpm;
 std::vector<EnergyPair> pairs[2];Frame previous=0;bool first=true;
 for(const auto& q:observed){poll.tick();
  if(q.a<span.begin||q.b>=span.end||q.a>=q.b||(!first&&q.a<=previous)||
     (q.a<mid)!=(q.b<mid)||!std::isfinite(q.x)||!std::isfinite(q.y)||q.x<0||q.y<0||std::max(q.x,q.y)<=1e-12||
     q.a<fast.matched.front()||!std::binary_search(fast.matched.begin(),fast.matched.end(),q.a)||
     !std::binary_search(fast.matched.begin(),fast.matched.end(),q.b))
   throw std::invalid_argument("metric pair source/extent");
  const auto a=double(q.a-fast.matched.front())/period,b=double(q.b-fast.matched.front())/period;
  if(a>3600000.||b>3600000.)throw std::invalid_argument("metric pair cell budget");
  const auto ca=std::llround(a),cb=std::llround(b);
  if(ca%2||cb!=ca+1||std::abs(a-ca)>.20||std::abs(b-cb)>.20)
   throw std::invalid_argument("metric pair adjacency");
  pairs[q.a>=mid].push_back(q);previous=q.b;first=false;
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
inline std::optional<PhaseEnergy> alternating_energy(const Pulse& fast,const FeatureRun& raw,unsigned rate,const Checkpoint& checkpoint={}){
 return replay_energy(fast,raw.decoded,rate,collect_energy_pairs(fast,raw,rate,checkpoint),checkpoint);
}
struct Preference {Identity source;unsigned view;double bpm;Identity rejected;PhaseEnergy evidence;};
inline bool eligible(const Fusion& d){
 return !d.source&&d.status==Track::Status::ambiguous&&d.reason=="spectral_cover_grid_conflict"&&bool(d.spectral_cover_conflict);
}
inline const Pulse& rejected_pulse(const Fusion& d,const std::vector<View>& views,unsigned rate){
 if(!eligible(d)||!rate||views.size()!=8||d.spectral_cover_conflict->proposed_view>=8)throw std::invalid_argument("metric research clock/view");
 const auto& w=*d.spectral_cover_conflict;
 const auto* fast=selected(views.at(w.proposed_view));
 if(!fast||!(fast->id==w.proposed_source))throw std::invalid_argument("metric research rejected identity");
 return *fast;
}
inline std::optional<Preference> prefer_energy(const Fusion& d,const std::vector<View>& views,unsigned rate,
 const std::optional<PhaseEnergy>& energy,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!eligible(d))return std::nullopt;
 const auto* fast=&rejected_pulse(d,views,rate);
 const auto& v=views.at(4);const auto span=v.global.observations.at(0).decoded;
 if(!energy)return std::nullopt;
 const auto tol=Frame(std::min(.025*rate,.10*60.*rate/fast->bpm));
 const Pulse* winner=nullptr;
 for(const auto& p:v.global.pulses){poll.tick();
  if(!tempo_log_near(fast->bpm/p.bpm,2.,.015))continue;
  const auto e=measure(p,v.global.onsets.at(0),span,rate,checkpoint);
  if(e.occupancy<.75||e.phase_coherence<.8||e.event_fraction<.20||!repeated(p,span,rate))continue;
  // The actual candidate must coincide with the observed phase and faster
  // grid; no division-generated BPM, interpolated beats or nearest-BPM lookup.
  if(matching(p.matched,fast->matched,tol,checkpoint)<.85*p.matched.size()||
     matching(p.matched,energy->events,tol,checkpoint)<.85*std::max(p.matched.size(),energy->events.size()))continue;
  // Require a phase-aligned actual candidate in at least one separate
  // spectral region; this corroboration is not an independent vote.
  bool corroborated=false;
  for(unsigned i=5;i<8&&!corroborated;++i)for(const auto& q:views[i].global.pulses){poll.tick();
   if(!aligned(p,q,rate,checkpoint))continue;
   const auto eq=measure(q,views[i].global.onsets.at(0),span,rate,checkpoint);
   if(eq.occupancy>=.75&&eq.phase_coherence>=.8&&eq.event_fraction>=.20&&repeated(q,span,rate)){corroborated=true;break;}
  }
  if(!corroborated)continue;
  if(winner)return std::nullopt;
  winner=&p;
 }
 poll.check();
 if(!winner)return std::nullopt;
 return Preference{winner->id,4,winner->bpm,fast->id,*energy};
}
struct Assessment {
 unsigned rejected_view;Identity rejected;
 std::vector<EnergyPair> pairs;
 std::optional<Preference> preference;
};
// Capture the complete available pair ledger in the original extraction.
inline std::optional<Assessment> assess(const Fusion& d,const std::vector<View>& views,unsigned rate,
 const FeatureRun& raw,const Checkpoint& checkpoint={}){
 if(!eligible(d))return std::nullopt;
 const auto& fast=rejected_pulse(d,views,rate);
 const auto span=views.at(4).global.observations.at(0).decoded;
 if(span.begin!=raw.decoded.begin||span.end!=raw.decoded.end)throw std::invalid_argument("metric research extent");
 auto pairs=collect_energy_pairs(fast,raw,rate,checkpoint);
 auto preference=prefer_energy(d,views,rate,replay_energy(fast,span,rate,pairs,checkpoint),checkpoint);
 return Assessment{d.spectral_cover_conflict->proposed_view,fast.id,std::move(pairs),std::move(preference)};
}
inline void validate_assessment(const std::optional<Assessment>& value,const Fusion& d,
 const std::vector<View>& views,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(bool(value)!=eligible(d))throw std::invalid_argument("metric phase assessment gate");
 if(!value)return;
 const auto& a=*value;const auto& fast=rejected_pulse(d,views,rate);
 if(a.rejected_view!=d.spectral_cover_conflict->proposed_view||!(a.rejected==fast.id))
  throw std::invalid_argument("metric phase rejected source");
 const auto span=views.at(4).global.observations.at(0).decoded;
 const auto expected=prefer_energy(d,views,rate,replay_energy(fast,span,rate,a.pairs,checkpoint),checkpoint);
 if(bool(expected)!=bool(a.preference))throw std::invalid_argument("metric phase preference presence");
 if(expected){
  const auto& p=*a.preference;const auto& e=*expected;
  if(!(p.source==e.source)||p.view!=e.view||p.bpm!=e.bpm||!(p.rejected==e.rejected)||
     p.evidence.phase!=e.evidence.phase||p.evidence.events!=e.evidence.events)
   throw std::invalid_argument("metric phase preference replay");
  for(unsigned i=0;i<2;++i)if(p.evidence.pairs[i]!=e.evidence.pairs[i]||
     p.evidence.contrast[i]!=e.evidence.contrast[i]||p.evidence.agreement[i]!=e.evidence.agreement[i])
   throw std::invalid_argument("metric phase score replay");
 }
 poll.check();
}
} // namespace
