#pragma once
#include "rhythm_fusion.hpp"
#include <map>
namespace smart_tempo::rhythm_r5d {
using namespace rhythm_r5c;
// Research-only: use original novelty spectra, not metadata or duplicated view votes.
// A grid cell without an observed onset is missing, never a zero accent or a beat.
struct Accent { Identity source; unsigned cycle,phase; std::size_t cycles; double r2,contrast; std::vector<Frame> accents; };
struct Nesting { Identity slow,fast; unsigned ratio; double slow_match,fast_match; std::size_t shared; };
struct PhaseLink { Identity before,after; Span overlap; std::size_t before_count,after_count,shared; bool coherent; std::vector<Frame> before_events,after_events; Frame tolerance; };
struct Hierarchy { std::vector<Accent> accents; std::vector<Nesting> nested; std::vector<PhaseLink> links; };
inline std::vector<Accent> accent_profiles(const Member& m,const FeatureRun& raw,unsigned rate){
 if(!rate||!std::isfinite(m.bpm)||m.bpm<30||m.bpm>360||!m.id.analysis||!m.id.serial||!std::is_sorted(m.matched.begin(),m.matched.end())||std::adjacent_find(m.matched.begin(),m.matched.end())!=m.matched.end())throw std::invalid_argument("accent source");
 if(m.matched.size()<8)return {};
 const double period=60.*rate/m.bpm; const Frame radius=Frame(std::min(.045*rate,.16*period));
 Band maxband{};for(auto& x:raw.frames)for(std::size_t b=0;b<bands;++b){if(!std::isfinite(x.flux[b])||x.flux[b]<0)throw std::invalid_argument("invalid accent flux");maxband[b]=std::max(maxband[b],x.flux[b]);}
 std::map<long long,std::pair<Frame,Band>> cells;
 for(auto t:m.matched){if(t<raw.decoded.begin||t>=raw.decoded.end)throw std::invalid_argument("accent outside observation");double pos=double(t-m.matched.front())/period;auto cell=std::llround(pos);if(std::abs(pos-cell)>.20)return {};Band vec{};auto begin=t>radius?t-radius:0;auto end=checked_add(t,radius);auto it=std::lower_bound(raw.frames.begin(),raw.frames.end(),begin,[](const Feature& a,Frame b){return a.center<b;});for(;it!=raw.frames.end()&&it->center<=end;++it)for(std::size_t b=0;b<bands;++b)if(maxband[b]>1e-5)vec[b]=std::max(vec[b],it->flux[b]/maxband[b]);if(!cells.emplace(cell,std::make_pair(t,vec)).second)return {};}
 std::vector<Accent> out;
 if(cells.empty()||cells.rbegin()->first>3600000)return out;
 for(unsigned k=2;k<=7;++k){std::vector<std::vector<std::pair<Frame,Band>>> cycles;for(long long j=0;j+k-1<=cells.rbegin()->first;j+=k){std::vector<std::pair<Frame,Band>> cycle;for(unsigned p=0;p<k;++p){auto it=cells.find(j+p);if(it!=cells.end())cycle.push_back(it->second);}if(cycle.size()==k)cycles.push_back(std::move(cycle));}if(cycles.size()<6)continue;
 // Averages per phase and band, trained on alternating complete cycles. Compare
 // to training-only constant model. No fill-in of missing beat cells.
 double sse=0,base=0;std::array<Band,7> full{};
 for(auto& c:cycles)for(unsigned p=0;p<k;++p)for(std::size_t b=0;b<bands;++b)full[p][b]+=c[p].second[b]/cycles.size();
 for(unsigned fold=0;fold<2;++fold){std::array<Band,7> fit{};Band mean{};unsigned n=0;for(std::size_t j=fold;j<cycles.size();j+=2){++n;for(unsigned p=0;p<k;++p)for(std::size_t b=0;b<bands;++b)fit[p][b]+=cycles[j][p].second[b];}for(unsigned p=0;p<k;++p)for(std::size_t b=0;b<bands;++b){fit[p][b]/=n;mean[b]+=fit[p][b]/k;}for(std::size_t j=1-fold;j<cycles.size();j+=2)for(unsigned p=0;p<k;++p)for(std::size_t b=0;b<bands;++b){double a=cycles[j][p].second[b]-fit[p][b],z=cycles[j][p].second[b]-mean[b];sse+=a*a;base+=z*z;}}
 std::vector<double> strength;for(unsigned p=0;p<k;++p)strength.push_back(std::accumulate(full[p].begin(),full[p].end(),0.));double mean=std::accumulate(strength.begin(),strength.end(),0.)/k;auto hi=std::max_element(strength.begin(),strength.end());auto lo=std::min_element(strength.begin(),strength.end());if(base<1e-10||mean<1e-8)continue;unsigned phase=unsigned(hi-strength.begin());Accent a{m.id,k,phase,cycles.size(),1-sse/base,(*hi-*lo)/mean,{}};for(auto& c:cycles)a.accents.push_back(c[phase].first);out.push_back(std::move(a));}
 return out;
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
 auto a=accent_profiles(m,raw,rate);h.accents.insert(h.accents.end(),a.begin(),a.end());}}
 for(std::size_t i=0;i<f.families.size();++i)for(std::size_t j=i+1;j<f.families.size();++j){auto a=&f.families[i].anchor,b=&f.families[j].anchor;if(a->bpm>b->bpm)std::swap(a,b);auto n=std::lround(b->bpm/a->bpm);if(n<2||n>4||!near(b->bpm/a->bpm,double(n),.015))continue;auto tol=Frame(std::min(.025*rate,.10*60.*rate/b->bpm));auto shared=matching(a->matched,b->matched,tol);double s=double(shared)/a->matched.size(),q=double(shared)/b->matched.size();if(s>=.70)h.nested.push_back({a->id,b->id,unsigned(n),s,q,shared});}
 // Local phase continuity of the actual selected view; no beat interpolation.
 h.links=phase_links(vs.at(f.view).track,rate);return h;
}
// A distinct research preference, not the terminal fusion result or writer.
// Evidence of a repeated metrical unit is not an objective proof of tactus.
struct MetricPreference { std::optional<Identity> source; double bpm=0; std::string reason="no_metric_preference"; std::vector<Identity> witnesses; };
inline MetricPreference metric_preference(const Fusion& f,const Hierarchy& h,unsigned rate){
 MetricPreference result;
 if(!rate||f.source||f.status!=Track::Status::ambiguous||f.reason!="unresolved_metric_hierarchy"||!f.conflicts.empty()||f.decision_witnesses.size()!=3)return result;
 const auto slow=f.decision_witnesses[0],mid=f.decision_witnesses[1],fast=f.decision_witnesses[2];
 auto get=[&](Identity x)->const Member*{for(auto& fam:f.families)for(auto& m:fam.members)if(m.id==x)return &m;return nullptr;};
 auto a=get(slow),b=get(mid),c=get(fast);if(!a||!b||!c)return result;
 // Check the actual source objects; do not substitute a different phase by BPM.
 if(!near(b->bpm/a->bpm,2.,.015)||!near(c->bpm/b->bpm,2.,.015))return result;
 auto tol=Frame(std::min(.025*rate,.10*60.*rate/c->bpm));
 if(matching(a->matched,b->matched,tol)<.85*a->matched.size()||matching(b->matched,c->matched,tol)<.85*b->matched.size())return result;
 auto profile=[&](Identity id,unsigned cycle)->const Accent*{for(auto& x:h.accents)if(x.source==id&&x.cycle==cycle)return &x;return nullptr;};
 auto m2=profile(mid,2),f2=profile(fast,2),f4=profile(fast,4),s2=profile(slow,2);
 if(!m2||!f2||!f4||!s2)return result;
 for(auto x:{m2,f2,f4,s2})if(!std::isfinite(x->r2)||!std::isfinite(x->contrast)||x->cycles<6)return result;
 if(m2->accents.empty()||f4->accents.empty())return result;
 // Frozen exploratory operating point (derived from development examples).
 // The two models must agree on repeated accents, not merely on a score.
 if(m2->r2<.70||f4->r2<.70||f2->r2>.20||s2->r2>.20||m2->contrast<.25||f4->contrast<.25)return result;
 if(matching(m2->accents,f4->accents,tol)<.85*std::max(m2->accents.size(),f4->accents.size()))return result;
 if(matching(a->matched,m2->accents,tol)<.85*std::max(a->matched.size(),m2->accents.size()))return result;
 result.source=mid;result.bpm=b->bpm;result.reason="nested_repeated_accent_preference";result.witnesses={slow,mid,fast};return result;
}
} // namespace
