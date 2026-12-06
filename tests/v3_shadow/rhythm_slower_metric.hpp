#pragma once
#include "rhythm_hierarchy.hpp"
namespace smart_tempo::rhythm_r5d {
// Descriptive evidence for a slower measured pulse underneath a stable fast
// incumbent. A metrical subdivision is not necessarily the perceived tactus.
struct SlowerMetric {Identity incumbent,alternative;unsigned ratio;Accent profile;std::size_t shared_grid,shared_accents;bool shorter_pattern;};
inline bool strong_accent(const Accent& a){return !a.observed_flat&&a.cycles>=6&&a.r2>=.70&&a.contrast>=.25;}
inline bool shorter_witness(const SlowerMetric& a,const std::vector<SlowerMetric>& board,Frame tolerance){
 return std::any_of(board.begin(),board.end(),[&](const SlowerMetric& x){return x.ratio>=2&&x.ratio<a.ratio&&a.ratio%x.ratio==0&&matching(a.profile.accents,x.profile.accents,tolerance)>=.85*a.profile.accents.size();});
}
inline std::vector<SlowerMetric> slower_metric(const Fusion& f,const std::vector<View>& vs,const FeatureRun& raw,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 std::vector<SlowerMetric> out;
 if(!f.source||f.status!=Track::Status::stable||!f.conflicts.empty())return out;
 if(!rate||vs.size()!=8||f.view>=8||vs[4].index!=4)throw std::invalid_argument("slower metric clock/view");
 const auto* base=selected(vs[f.view]);if(!base||!(base->id==*f.source)||base->bpm!=f.bpm||!std::isfinite(base->bpm)||base->bpm<=0)throw std::invalid_argument("slower metric incumbent");
 if(base->bpm<30||base->bpm>360)return out;
 const auto& v=vs[4];const auto span=v.global.observations.at(0).decoded;if(span.begin!=raw.decoded.begin||span.end!=raw.decoded.end)throw std::invalid_argument("slower metric extent");
 if(!repeated(*base,span,rate))return out;
 std::optional<std::vector<Accent>> profiles;
 const auto tol=Frame(std::min(.025*rate,.10*60.*rate/base->bpm));
 for(const auto& p:v.global.pulses){poll.check();
  if(!std::isfinite(p.bpm)||p.bpm<=0)throw std::invalid_argument("slower metric candidate clock");
  if(p.bpm<30||p.bpm>360)continue;
  const auto ratio=std::lround(base->bpm/p.bpm);if(ratio<2||ratio>4||!near(base->bpm/p.bpm,double(ratio),.015))continue;
  const auto e=measure(p,v.global.onsets.at(0),span,rate,checkpoint);if(e.occupancy<.75||e.phase_coherence<.8||e.event_fraction<.20||!repeated(p,span,rate))continue;
  const auto grid=matching(p.matched,base->matched,tol);if(grid<.85*p.matched.size())continue;
  if(!profiles)profiles=accent_profiles(base->id,base->bpm,base->matched,raw,rate,false,checkpoint);
  const auto a=std::find_if(profiles->begin(),profiles->end(),[&](const Accent& x){return x.cycle==unsigned(ratio);});if(a==profiles->end()||!strong_accent(*a))continue;
  // Reuse the conservative metric-preference phase matching operating point.
  const auto accent=matching(p.matched,a->accents,tol);if(accent<.85*std::max(p.matched.size(),a->accents.size()))continue;
  // Multiples of an already supported shorter pattern are correlated evidence,
  // not a second independent vote for a slower tempo.
  out.push_back({base->id,p.id,unsigned(ratio),*a,grid,accent,false});
 }
 for(auto& x:out)x.shorter_pattern=shorter_witness(x,out,tol);
 return out;
}
// Source-bound ledger validation. The raw spectrum was already discarded;
// this cannot independently replay R2 or establish completeness of evidence.
inline void validate_slower_metric(const std::vector<SlowerMetric>& board,const Fusion& f,const std::vector<View>& vs,unsigned rate){
 if(board.empty())return;
 if(!f.source||f.status!=Track::Status::stable||!f.conflicts.empty()||!rate||vs.size()!=8||f.view>=8||vs[4].index!=4)throw std::invalid_argument("slower metric gate");
 const auto* base=selected(vs[f.view]);if(!base||!(base->id==*f.source)||base->bpm!=f.bpm||!std::isfinite(base->bpm)||base->bpm<30||base->bpm>360)throw std::invalid_argument("slower metric source");
 const auto& v=vs[4];const auto span=v.global.observations.at(0).decoded;
 const auto tol=Frame(std::min(.025*rate,.10*60.*rate/base->bpm));
 if(!repeated(*base,span,rate))throw std::invalid_argument("slower metric incumbent support");
 std::size_t next=0;
 for(const auto& x:board){
  auto it=std::find_if(v.global.pulses.begin()+next,v.global.pulses.end(),[&](const Pulse& p){return p.id==x.alternative;});
  if(it==v.global.pulses.end()||!(x.incumbent==base->id)||x.ratio<2||x.ratio>4||!near(base->bpm/it->bpm,double(x.ratio),.015))throw std::invalid_argument("slower metric identity/order");
  next=std::size_t(it-v.global.pulses.begin())+1;
  const auto e=measure(*it,v.global.onsets.at(0),span,rate);if(e.occupancy<.75||e.phase_coherence<.8||e.event_fraction<.20||!repeated(*it,span,rate))throw std::invalid_argument("slower metric alternative support");
  const auto& a=x.profile;
  if(!(a.source==base->id)||a.cycle!=x.ratio||a.phase>=a.cycle||!std::isfinite(a.r2)||a.r2>1||!std::isfinite(a.contrast)||!strong_accent(a)||a.accents.size()!=a.cycles||a.cycle_starts.size()!=a.cycles)throw std::invalid_argument("slower metric profile");
  auto cell=[&](Frame t){if(t<base->matched.front()||!std::binary_search(base->matched.begin(),base->matched.end(),t))throw std::invalid_argument("slower metric unobserved frame");double pos=double(t-base->matched.front())/(60.*rate/base->bpm);if(pos>3600000.)throw std::invalid_argument("slower metric cell bound");auto c=std::llround(pos);if(std::abs(pos-c)>.20)throw std::invalid_argument("slower metric cell phase");return c;};
  std::vector<long long> cells;for(auto t:base->matched){auto c=cell(t);if(!cells.empty()&&c<=cells.back())throw std::invalid_argument("slower metric cell order");cells.push_back(c);}
  long long previous=-1;for(std::size_t j=0;j<a.cycles;++j){auto c=cell(a.cycle_starts[j]);if(c<=previous||c%a.cycle||cell(a.accents[j])!=c+a.phase)throw std::invalid_argument("slower metric accent phase");for(unsigned k=0;k<a.cycle;++k)if(!std::binary_search(cells.begin(),cells.end(),c+k))throw std::invalid_argument("slower metric incomplete cycle");previous=c;}
  const auto grid=matching(it->matched,base->matched,tol),accent=matching(it->matched,a.accents,tol);
  if(grid!=x.shared_grid||accent!=x.shared_accents||grid<.85*it->matched.size()||accent<.85*std::max(it->matched.size(),a.accents.size())||x.shorter_pattern!=shorter_witness(x,board,tol))throw std::invalid_argument("slower metric match evidence");
 }
}
} // namespace
