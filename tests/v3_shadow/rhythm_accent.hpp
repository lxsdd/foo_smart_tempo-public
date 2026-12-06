#pragma once
#include "rhythm_tracking.hpp"
#include <map>
namespace smart_tempo::rhythm_r5d {
using namespace rhythm_r3;
struct Accent { Identity source; unsigned cycle,phase; std::size_t cycles; double r2,contrast; std::vector<Frame> accents; bool observed_flat=false; std::vector<Frame> cycle_starts{}; };
// A missing feature context is not a measured zero accent.
inline std::vector<Accent> accent_profiles(Identity id,double bpm,const std::vector<Frame>& matched,const FeatureRun& raw,unsigned rate,bool include_flat=false){
 if(!rate||!std::isfinite(bpm)||bpm<30||bpm>360||!id.analysis||!id.serial||!std::is_sorted(matched.begin(),matched.end())||std::adjacent_find(matched.begin(),matched.end())!=matched.end())throw std::invalid_argument("accent source");
 if(raw.decoded.begin>=raw.decoded.end)throw std::invalid_argument("accent observation extent");
 for(auto t:matched)if(t<raw.decoded.begin||t>=raw.decoded.end)throw std::invalid_argument("accent outside observation");
 Frame previous=0;bool first=true;
 for(const auto& x:raw.frames){if(x.center<raw.decoded.begin||x.center>=raw.decoded.end||(!first&&x.center<=previous))throw std::invalid_argument("accent feature clock");previous=x.center;first=false;for(auto v:x.flux)if(!std::isfinite(v)||v<0)throw std::invalid_argument("invalid accent flux");}
 if(matched.size()<8)return {};
 const double period=60.*rate/bpm; const Frame radius=Frame(std::min(.045*rate,.16*period));
 Band maxband{};for(auto& x:raw.frames)for(std::size_t b=0;b<bands;++b)maxband[b]=std::max(maxband[b],x.flux[b]);
 std::map<long long,std::pair<Frame,Band>> cells;long long previous_cell=-1;
 for(auto t:matched){double pos=double(t-matched.front())/period;if(pos>3600000.)return {};auto cell=std::llround(pos);if(std::abs(pos-cell)>.20||cell<=previous_cell)return {};previous_cell=cell;Band vec{};auto begin=t>radius?t-radius:0;auto end=t+std::min(radius,raw.decoded.end-1-t);auto it=std::lower_bound(raw.frames.begin(),raw.frames.end(),begin,[](const Feature& a,Frame b){return a.center<b;});if(it==raw.frames.end()||it->center>end)continue;for(;it!=raw.frames.end()&&it->center<=end;++it)for(std::size_t b=0;b<bands;++b)if(maxband[b]>1e-5)vec[b]=std::max(vec[b],it->flux[b]/maxband[b]);if(!cells.emplace(cell,std::make_pair(t,vec)).second)return {};}
 std::vector<Accent> out;
 if(cells.empty())return out;
 for(unsigned k=2;k<=7;++k){std::vector<std::vector<std::pair<Frame,Band>>> cycles;for(const auto& entry:cells){auto j=entry.first;if(j%k)continue;std::vector<std::pair<Frame,Band>> cycle;for(unsigned p=0;p<k;++p){auto it=cells.find(j+p);if(it!=cells.end())cycle.push_back(it->second);}if(cycle.size()==k)cycles.push_back(std::move(cycle));}if(cycles.size()<6)continue;
 // Averages per phase and band, trained on alternating complete cycles. Compare
 // to training-only constant model. No fill-in of missing beat cells.
 double sse=0,base=0;std::array<Band,7> full{};
 for(auto& c:cycles)for(unsigned p=0;p<k;++p)for(std::size_t b=0;b<bands;++b)full[p][b]+=c[p].second[b]/cycles.size();
 for(unsigned fold=0;fold<2;++fold){std::array<Band,7> fit{};Band mean{};unsigned n=0;for(std::size_t j=fold;j<cycles.size();j+=2){++n;for(unsigned p=0;p<k;++p)for(std::size_t b=0;b<bands;++b)fit[p][b]+=cycles[j][p].second[b];}for(unsigned p=0;p<k;++p)for(std::size_t b=0;b<bands;++b){fit[p][b]/=n;mean[b]+=fit[p][b]/k;}for(std::size_t j=1-fold;j<cycles.size();j+=2)for(unsigned p=0;p<k;++p)for(std::size_t b=0;b<bands;++b){double a=cycles[j][p].second[b]-fit[p][b],z=cycles[j][p].second[b]-mean[b];sse+=a*a;base+=z*z;}}
 std::vector<double> strength;for(unsigned p=0;p<k;++p)strength.push_back(std::accumulate(full[p].begin(),full[p].end(),0.));double mean=std::accumulate(strength.begin(),strength.end(),0.)/k;auto hi=std::max_element(strength.begin(),strength.end());auto lo=std::min_element(strength.begin(),strength.end());if(mean<1e-8)continue;
 // A nonzero, flat observation has no defined predictive R2 or accent phase.
 // Retain it only on request, and only if every complete grid cycle is
 // observed. A missing cycle or silence is not evidence against a meter.
 if(base<1e-10){if(include_flat&&cycles.size()==std::size_t((previous_cell+1)/k)){Accent a{id,k,0,cycles.size(),0.,0.,{},true};for(const auto& c:cycles)a.cycle_starts.push_back(c.front().first);out.push_back(std::move(a));}continue;}
 unsigned phase=unsigned(hi-strength.begin());Accent a{id,k,phase,cycles.size(),1-sse/base,(*hi-*lo)/mean,{}};for(auto& c:cycles){a.accents.push_back(c[phase].first);a.cycle_starts.push_back(c.front().first);}out.push_back(std::move(a));}
 return out;
}
} // namespace
