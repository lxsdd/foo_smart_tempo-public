#pragma once
#include "rhythm_tracking.hpp"
#include <map>
namespace smart_tempo::rhythm_r5d {
using namespace rhythm_r3;
struct Accent { Identity source; unsigned cycle,phase; std::size_t cycles; double r2,contrast; std::vector<Frame> accents; bool observed_flat=false; std::vector<Frame> cycle_starts{}; };
// A missing feature context is not a measured zero accent.
inline std::vector<Accent> accent_profiles(Identity id,double bpm,const std::vector<Frame>& matched,const FeatureRun& raw,unsigned rate,bool include_flat=false,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||!std::isfinite(bpm)||bpm<30||bpm>360||!id.analysis||!id.serial||!std::is_sorted(matched.begin(),matched.end())||std::adjacent_find(matched.begin(),matched.end())!=matched.end())throw std::invalid_argument("accent source");
 validate_feature_run(raw,0,checkpoint);
 for(auto t:matched){poll.tick();if(t<raw.decoded.begin||t>=raw.decoded.end)throw std::invalid_argument("accent outside observation");}
 if(matched.size()<8)return {};
 const double period=60.*rate/bpm; const Frame radius=Frame(std::min(.045*rate,.16*period));
 Band maxband{};for(auto& x:raw.frames){poll.tick();for(std::size_t b=0;b<bands;++b)maxband[b]=std::max(maxband[b],x.flux[b]);}
 std::map<long long,std::pair<Frame,Band>> cells;long long previous_cell=-1;
 for(auto t:matched){poll.tick();double pos=double(t-matched.front())/period;if(pos>3600000.)return {};auto cell=std::llround(pos);if(std::abs(pos-cell)>.20||cell<=previous_cell)return {};previous_cell=cell;Band vec{};auto begin=t>radius?t-radius:0;auto end=t+std::min(radius,raw.decoded.end-1-t);auto it=std::lower_bound(raw.frames.begin(),raw.frames.end(),begin,[](const Feature& a,Frame b){return a.center<b;});if(it==raw.frames.end()||it->center>end)continue;for(;it!=raw.frames.end()&&it->center<=end;++it){poll.tick();for(std::size_t b=0;b<bands;++b)if(maxband[b]>1e-5)vec[b]=std::max(vec[b],it->flux[b]/maxband[b]);}if(!cells.emplace(cell,std::make_pair(t,vec)).second)return {};}
 std::vector<Accent> out;
 if(cells.empty())return out;
 for(unsigned k=2;k<=7;++k){poll.check();std::vector<std::vector<std::pair<Frame,Band>>> cycles;for(const auto& entry:cells){poll.tick();auto j=entry.first;if(j%k)continue;std::vector<std::pair<Frame,Band>> cycle;for(unsigned p=0;p<k;++p){auto it=cells.find(j+p);if(it!=cells.end())cycle.push_back(it->second);}if(cycle.size()==k)cycles.push_back(std::move(cycle));}if(cycles.size()<6)continue;
 // Averages per phase and band, trained on alternating complete cycles. Compare
 // to training-only constant model. No fill-in of missing beat cells.
 double sse=0,base=0;std::array<Band,7> full{};
 for(auto& c:cycles){poll.tick();for(unsigned p=0;p<k;++p)for(std::size_t b=0;b<bands;++b)full[p][b]+=c[p].second[b]/cycles.size();}
 for(unsigned fold=0;fold<2;++fold){std::array<Band,7> fit{};Band mean{};unsigned n=0;for(std::size_t j=fold;j<cycles.size();j+=2){poll.tick();++n;for(unsigned p=0;p<k;++p)for(std::size_t b=0;b<bands;++b)fit[p][b]+=cycles[j][p].second[b];}for(unsigned p=0;p<k;++p)for(std::size_t b=0;b<bands;++b){fit[p][b]/=n;mean[b]+=fit[p][b]/k;}for(std::size_t j=1-fold;j<cycles.size();j+=2){poll.tick();for(unsigned p=0;p<k;++p)for(std::size_t b=0;b<bands;++b){double a=cycles[j][p].second[b]-fit[p][b],z=cycles[j][p].second[b]-mean[b];sse+=a*a;base+=z*z;}}}
 std::vector<double> strength;for(unsigned p=0;p<k;++p)strength.push_back(std::accumulate(full[p].begin(),full[p].end(),0.));double mean=std::accumulate(strength.begin(),strength.end(),0.)/k;auto hi=std::max_element(strength.begin(),strength.end());auto lo=std::min_element(strength.begin(),strength.end());if(mean<1e-8)continue;
 // A nonzero, flat observation has no defined predictive R2 or accent phase.
 // Retain it only on request, and only if every complete grid cycle is
 // observed. A missing cycle or silence is not evidence against a meter.
 if(base<1e-10){if(include_flat&&cycles.size()==std::size_t((previous_cell+1)/k)){Accent a{id,k,0,cycles.size(),0.,0.,{},true};for(const auto& c:cycles){poll.tick();a.cycle_starts.push_back(c.front().first);}out.push_back(std::move(a));}continue;}
 unsigned phase=unsigned(hi-strength.begin());Accent a{id,k,phase,cycles.size(),1-sse/base,(*hi-*lo)/mean,{}};for(auto& c:cycles){poll.tick();a.accents.push_back(c[phase].first);a.cycle_starts.push_back(c.front().first);}out.push_back(std::move(a));}
 poll.check();return out;
}
// Shared structural validation of an observed accent witness. This verifies
// source membership and complete listed cycles, not the discarded spectrum.
// Flat profiles must account for every complete cycle in the measured grid.
inline void validate_accent_witness(const Accent& p,Identity source,double bpm,const std::vector<Frame>& matched,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||!(p.source==source)||!source.analysis||!source.serial||!std::isfinite(bpm)||bpm<30||bpm>360||matched.empty()||p.cycle<2||p.cycle>7||p.phase>=p.cycle||p.cycles<6||p.cycle_starts.size()!=p.cycles||!std::isfinite(p.r2)||p.r2>1||!std::isfinite(p.contrast)||p.contrast<0||p.contrast>double(p.cycle)+1e-10)throw std::invalid_argument("accent witness shape");
 // One chronological source-cell scan. A source event never needs a
 // binary search for membership in its own vector.
 std::vector<long long> cells;cells.reserve(matched.size());
 for(Frame t:matched){poll.tick();if(t<matched.front())throw std::invalid_argument("accent witness clock");const double pos=double(t-matched.front())/(60.*rate/bpm);if(pos>3600000.)throw std::invalid_argument("accent witness cell limit");const auto c=std::llround(pos);if(std::abs(pos-c)>.20||(!cells.empty()&&c<=cells.back()))throw std::invalid_argument("accent witness cell order");cells.push_back(c);}
 auto observed=[&](Frame t){auto it=std::lower_bound(matched.begin(),matched.end(),t);if(it==matched.end()||*it!=t)throw std::invalid_argument("accent witness frame outside source");return cells[std::size_t(it-matched.begin())];};
 if(p.observed_flat){if(p.phase||p.r2||p.contrast||!p.accents.empty()||p.cycles!=std::size_t((cells.back()+1)/p.cycle))throw std::invalid_argument("flat accent witness shape");}
 else if(p.accents.size()!=p.cycles)throw std::invalid_argument("accent witness count");
 long long previous=-1;
 for(std::size_t j=0;j<p.cycles;++j){poll.tick();auto c=observed(p.cycle_starts[j]);if(c%p.cycle||c<=previous||(p.observed_flat&&c!=static_cast<long long>(j)*p.cycle))throw std::invalid_argument("accent witness cycle");for(unsigned k=0;k<p.cycle;++k)if(!std::binary_search(cells.begin(),cells.end(),c+k))throw std::invalid_argument("accent witness incomplete cycle");if(!p.observed_flat&&observed(p.accents[j])!=c+p.phase)throw std::invalid_argument("accent witness phase");previous=c;}
 poll.check();
}
} // namespace
