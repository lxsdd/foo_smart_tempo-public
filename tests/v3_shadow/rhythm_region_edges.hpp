#pragma once
#include "rhythm_tempo_regions.hpp"
namespace smart_tempo::rhythm_regions {
// Additional raw-onset support, separate from the selected local interval
// board. Never extrapolate, interpolate or modify a measured region.
struct RegionEdgeSupport {std::vector<std::uint64_t> left,right;};
inline bool distinct_edge_rates(double a,double b){
 const double ratio=std::max(a,b)/std::min(a,b);
 if(std::log(ratio)<=.15)return false;
 for(unsigned n=2;n<=4;++n)if(std::abs(std::log(ratio/n))<=.015)return false;
 return true;
}
template<class Events> std::vector<RegionEdgeSupport> region_edges(
 const std::vector<TempoRegion>& regions,const Events& events,unsigned rate,
 const std::function<void()>& checkpoint={}){
 if(!rate)throw std::invalid_argument("region edge clock");
 std::size_t work=0;auto poll=[&]{if(checkpoint&&++work%64==0)checkpoint();};if(checkpoint)checkpoint();
 for(std::size_t i=1;i<events.size();++i){poll();if(events[i-1].frame>=events[i].frame)throw std::invalid_argument("region edge event order");}
 for(std::size_t i=0;i<regions.size();++i){poll();const auto& r=regions[i];
  if(r.first>=r.last||r.interval_count<2||!std::isfinite(r.candidate_bpm)||r.candidate_bpm<30||r.candidate_bpm>360||(i&&regions[i-1].last>r.first))throw std::invalid_argument("region edge extent or rate");}
 std::vector<RegionEdgeSupport> out(regions.size());
 for(std::size_t i=0;i<regions.size();++i){poll();const auto& r=regions[i];const double period=60.*rate/r.candidate_bpm;
  auto anchor=[&](std::uint64_t t){return std::lower_bound(events.begin(),events.end(),t,[](const auto& e,auto f){return e.frame<f;});};
  auto fits=[&](std::uint64_t delta){return std::abs(double(delta)/period-1.)<=.10;};
  // Only the two immediately adjacent observed intervals on each edge.
  // Same-rate and integer-related internal gaps are deliberately unresolved.
  if(!i||distinct_edge_rates(regions[i-1].candidate_bpm,r.candidate_bpm)){
   auto it=anchor(r.first);if(it!=events.end()&&it->frame==r.first){
    for(unsigned n=0;n<2&&it!=events.begin();++n){poll();auto prev=it-1;
     if((i&&prev->frame<regions[i-1].last)||!fits(it->frame-prev->frame))break;
     out[i].left.push_back(prev->frame);it=prev;}
    std::reverse(out[i].left.begin(),out[i].left.end());}}
  if(i+1==regions.size()||distinct_edge_rates(r.candidate_bpm,regions[i+1].candidate_bpm)){
   auto it=anchor(r.last);if(it!=events.end()&&it->frame==r.last){
    for(unsigned n=0;n<2&&it+1!=events.end();++n){poll();auto next=it+1;
     if((i+1<regions.size()&&next->frame>regions[i+1].first)||!fits(next->frame-it->frame))break;
     out[i].right.push_back(next->frame);it=next;}}}
 }
 // An observed shared endpoint is permissible; competing ownership of a
 // positive-duration interval is not. Drop both competing extensions.
 for(std::size_t i=1;i<regions.size();++i){poll();auto& a=out[i-1].right;auto& b=out[i].left;
  if(!a.empty()&&!b.empty()&&a.back()>b.front()){a.clear();b.clear();}}
 if(checkpoint)checkpoint();
 return out;
}
} // namespace
