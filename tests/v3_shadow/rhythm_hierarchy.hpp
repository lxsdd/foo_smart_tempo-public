#pragma once
#include "rhythm_fusion.hpp"
#include "rhythm_accent.hpp"
namespace smart_tempo::rhythm_r5d {
using namespace rhythm_r5c;
// Research-only: use original novelty spectra, not metadata or duplicated view votes.
// A grid cell without an observed onset is missing, never a zero accent or a beat.
struct Nesting { Identity slow,fast; unsigned ratio; double slow_match,fast_match; std::size_t shared; };
struct PhaseLink { Identity before,after; Span overlap; std::size_t before_count,after_count,shared; bool coherent; std::vector<Frame> before_events,after_events; Frame tolerance; };
struct Hierarchy { std::vector<Accent> accents; std::vector<Nesting> nested; std::vector<PhaseLink> links; };
inline std::vector<Accent> accent_profiles(const Member& m,const FeatureRun& raw,unsigned rate){
 return accent_profiles(m.id,m.bpm,m.matched,raw,rate);
}
inline std::vector<PhaseLink> phase_links(const Track& t,unsigned rate){
 if(!rate)throw std::invalid_argument("phase clock");
 std::vector<PhaseLink> out;
 for(std::size_t i=1;i<t.choices.size();++i){auto& a=t.choices[i-1];auto& b=t.choices[i];if(!a.source||!b.source||!near(a.bpm,b.bpm,.04))continue;Span o{std::max(a.support.begin,b.support.begin),std::min(a.support.end,b.support.end)};if(o.begin>=o.end)continue;auto cut=[&](const std::vector<Frame>& v){return std::vector<Frame>(std::lower_bound(v.begin(),v.end(),o.begin),std::lower_bound(v.begin(),v.end(),o.end));};auto x=cut(a.matched),y=cut(b.matched);auto tol=Frame(std::min(.025*rate,.10*60.*rate/std::max(a.bpm,b.bpm)));auto common=matching(x,y,tol);bool ok=x.size()>=2&&y.size()>=2&&common>=.7*std::max(x.size(),y.size());out.push_back({*a.source,*b.source,o,x.size(),y.size(),common,ok,std::move(x),std::move(y),tol});}
 return out;
}
inline Hierarchy hierarchy(const Fusion& f,const std::vector<View>& vs,const FeatureRun& raw,unsigned rate){
 Hierarchy h;for(auto& fam:f.families){
 // Family representative AND exact decision witnesses. A witness may not be
 // the best-scoring representative; never borrow another source's phase fit.
 for(auto& m:fam.members)if(m.id==fam.anchor.id||(f.source&&m.id==*f.source)||std::find(f.decision_witnesses.begin(),f.decision_witnesses.end(),m.id)!=f.decision_witnesses.end()){
 auto a=accent_profiles(m.id,m.bpm,m.matched,raw,rate,true);h.accents.insert(h.accents.end(),a.begin(),a.end());}}
 for(std::size_t i=0;i<f.families.size();++i)for(std::size_t j=i+1;j<f.families.size();++j){auto a=&f.families[i].anchor,b=&f.families[j].anchor;if(a->bpm>b->bpm)std::swap(a,b);auto n=std::lround(b->bpm/a->bpm);if(n<2||n>4||!near(b->bpm/a->bpm,double(n),.015))continue;auto tol=Frame(std::min(.025*rate,.10*60.*rate/b->bpm));auto shared=matching(a->matched,b->matched,tol);double s=double(shared)/a->matched.size(),q=double(shared)/b->matched.size();if(s>=.70)h.nested.push_back({a->id,b->id,unsigned(n),s,q,shared});}
 // Local phase continuity of the actual selected view; no beat interpolation.
 h.links=phase_links(vs.at(f.view).track,rate);return h;
}
// A distinct research preference, not the terminal fusion result or writer.
// Evidence of a repeated metrical unit is not an objective proof of tactus.
struct MetricPreference { std::optional<Identity> source; double bpm=0; std::string reason="no_metric_preference"; std::vector<Identity> witnesses; };
inline bool metric_eligible(const Fusion& f,unsigned rate){
 return rate&&!f.source&&f.status==Track::Status::ambiguous&&f.reason=="unresolved_metric_hierarchy"&&f.conflicts.empty()&&f.decision_witnesses.size()==3;
}
inline const Member* metric_member(const Fusion& f,Identity id){
 const Member* result=nullptr;
 for(const auto& family:f.families)for(const auto& m:family.members)if(m.id==id){if(result)throw std::invalid_argument("duplicate metric witness");result=&m;}
 return result;
}
inline MetricPreference metric_preference(const Fusion& f,const Hierarchy& h,unsigned rate){
 MetricPreference result;
 if(!metric_eligible(f,rate))return result;
 const auto slow=f.decision_witnesses[0],mid=f.decision_witnesses[1],fast=f.decision_witnesses[2];
 auto a=metric_member(f,slow),b=metric_member(f,mid),c=metric_member(f,fast);if(!a||!b||!c)return result;
 // Check the actual source objects; do not substitute a different phase by BPM.
 if(!near(b->bpm/a->bpm,2.,.015)||!near(c->bpm/b->bpm,2.,.015))return result;
 auto tol=Frame(std::min(.025*rate,.10*60.*rate/c->bpm));
 if(matching(a->matched,b->matched,tol)<.85*a->matched.size()||matching(b->matched,c->matched,tol)<.85*b->matched.size())return result;
 auto profile=[&](Identity id,unsigned cycle)->const Accent*{for(auto& x:h.accents)if(x.source==id&&x.cycle==cycle)return &x;return nullptr;};
 auto m2=profile(mid,2),f2=profile(fast,2),f4=profile(fast,4),s2=profile(slow,2);
 if(!m2||!f2||!f4||!s2)return result;
 for(auto x:{m2,f2,f4,s2})if(!std::isfinite(x->r2)||!std::isfinite(x->contrast)||x->cycles<6)return result;
 if(m2->observed_flat||f4->observed_flat||m2->accents.empty()||f4->accents.empty())return result;
 // Frozen exploratory operating point (derived from development examples).
 // The two models must agree on repeated accents, not merely on a score.
 if(m2->r2<.70||f4->r2<.70||f2->r2>.20||s2->r2>.20||m2->contrast<.25||f4->contrast<.25)return result;
 if(matching(m2->accents,f4->accents,tol)<.85*std::max(m2->accents.size(),f4->accents.size()))return result;
 if(matching(a->matched,m2->accents,tol)<.85*std::max(a->matched.size(),m2->accents.size()))return result;
 result.source=mid;result.bpm=b->bpm;result.reason="nested_repeated_accent_preference";result.witnesses={slow,mid,fast};return result;
}
// Evaluate only the original three decision witnesses, while the actual raw
// feature run is still available. No full-family cost or new terminal selector.
struct MetricAssessment {std::vector<Identity> witnesses;std::vector<Accent> profiles;MetricPreference preference;};
inline bool metric_cycle(unsigned witness,unsigned cycle){return cycle==2||(witness==2&&cycle==4);}
inline std::optional<MetricAssessment> assess_metric(const Fusion& f,const FeatureRun& raw,unsigned rate){
 if(!metric_eligible(f,rate))return std::nullopt;
 MetricAssessment result;result.witnesses=f.decision_witnesses;
 for(unsigned i=0;i<3;++i){auto id=result.witnesses[i];if(!id.analysis||!id.serial||std::find(result.witnesses.begin(),result.witnesses.begin()+i,id)!=result.witnesses.begin()+i)throw std::invalid_argument("invalid metric witnesses");
  auto m=metric_member(f,id);if(!m)continue;
  for(auto a:accent_profiles(m->id,m->bpm,m->matched,raw,rate,true))if(metric_cycle(i,a.cycle))result.profiles.push_back(std::move(a));
 }
 Hierarchy h;h.accents=result.profiles;result.preference=metric_preference(f,h,rate);return result;
}
// Check the diagnostic ledger against the original candidate identities and
// replay the preference. Raw spectral scores cannot be independently replayed
// here after the raw feature run has been discarded.
inline void validate_metric_assessment(const std::optional<MetricAssessment>& value,const Fusion& f,unsigned rate){
 if(bool(value)!=metric_eligible(f,rate))throw std::invalid_argument("metric assessment gate mismatch");
 if(!value)return;
 const auto& a=*value;if(a.witnesses!=f.decision_witnesses||a.profiles.size()>4)throw std::invalid_argument("metric witness ledger");
 for(unsigned i=0;i<3;++i)if(!a.witnesses[i].analysis||!a.witnesses[i].serial||std::find(a.witnesses.begin(),a.witnesses.begin()+i,a.witnesses[i])!=a.witnesses.begin()+i)throw std::invalid_argument("invalid metric witnesses");
 for(std::size_t i=0;i<a.profiles.size();++i){const auto& p=a.profiles[i];auto w=std::find(a.witnesses.begin(),a.witnesses.end(),p.source);auto m=metric_member(f,p.source);
  if(w==a.witnesses.end()||!m||!metric_cycle(unsigned(w-a.witnesses.begin()),p.cycle)||p.phase>=p.cycle||p.cycles<6||p.cycle_starts.size()!=p.cycles||!std::isfinite(p.r2)||p.r2>1||!std::isfinite(p.contrast)||p.contrast<0||std::any_of(a.profiles.begin(),a.profiles.begin()+i,[&](const Accent& q){return q.source==p.source&&q.cycle==p.cycle;}))throw std::invalid_argument("metric profile shape");
  if(!std::isfinite(m->bpm)||m->bpm<30||m->bpm>360||m->matched.empty()||!std::is_sorted(m->matched.begin(),m->matched.end())||std::adjacent_find(m->matched.begin(),m->matched.end())!=m->matched.end())throw std::invalid_argument("metric candidate clock");
  auto observed_cell=[&](Frame t){if(t<m->matched.front()||!std::binary_search(m->matched.begin(),m->matched.end(),t))throw std::invalid_argument("metric frame outside source");double pos=double(t-m->matched.front())/(60.*rate/m->bpm);if(pos>3600000.)throw std::invalid_argument("metric cell limit");auto cell=std::llround(pos);if(std::abs(pos-cell)>.20)throw std::invalid_argument("metric cell residual");return cell;};
  std::vector<long long> cells;cells.reserve(m->matched.size());for(auto t:m->matched){auto cell=observed_cell(t);if(!cells.empty()&&cell<=cells.back())throw std::invalid_argument("metric grid order");cells.push_back(cell);}
  if(p.observed_flat){if(p.phase||p.r2||p.contrast||!p.accents.empty()||p.cycles!=std::size_t((observed_cell(m->matched.back())+1)/p.cycle))throw std::invalid_argument("flat metric shape");}
  else if(p.accents.size()!=p.cycles)throw std::invalid_argument("metric accent count");
  long long previous=-1;
  for(std::size_t j=0;j<p.cycles;++j){auto cell=observed_cell(p.cycle_starts[j]);if(cell%p.cycle||cell<=previous||(p.observed_flat&&cell!=static_cast<long long>(j)*p.cycle))throw std::invalid_argument("metric cycle start");for(unsigned k=0;k<p.cycle;++k)if(!std::binary_search(cells.begin(),cells.end(),cell+k))throw std::invalid_argument("metric incomplete source cycle");if(!p.observed_flat&&observed_cell(p.accents[j])!=cell+p.phase)throw std::invalid_argument("metric accent phase");previous=cell;}
 }
 Hierarchy h;h.accents=a.profiles;auto expected=metric_preference(f,h,rate);const auto& p=a.preference;
 if(!(p.source==expected.source)||p.bpm!=expected.bpm||p.reason!=expected.reason||p.witnesses!=expected.witnesses)throw std::invalid_argument("metric preference replay mismatch");
}
} // namespace
