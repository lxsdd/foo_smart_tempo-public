#pragma once
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <limits>
#include <stdexcept>
#include <vector>

namespace smart_tempo::rhythm_regions {
// Descriptive tempo regions from already observed, source-owned intervals.
// A reported BPM is an actual endpoint candidate, never the derived rate.
// No global scalar selection, confidence calibration, metadata or writer.
struct TempoRegion {
 std::size_t first_interval=0,interval_count=0,source_interval=0;
 bool source_last_endpoint=false;
 std::uint64_t first=0,last=0;
 double candidate_bpm=0,observed_rate_bpm=0,min_bpm=0,max_bpm=0;
};
inline bool within_region(double lo,double hi){return std::log(hi/lo)<=.04;}
// Input contract is the original SectionInterval board. Use a template so
// the core can be tested independently of the FFT and host SDK.
template<class Interval> std::vector<TempoRegion> tempo_regions(
 const std::vector<Interval>& intervals,unsigned rate,
 const std::function<void()>& checkpoint={}){
 if(!rate)throw std::invalid_argument("tempo region clock");
 std::size_t work=0;auto poll=[&]{if(checkpoint&&++work%64==0)checkpoint();};
 if(checkpoint)checkpoint();
 std::vector<TempoRegion> out;
 std::size_t start=0;double lo=0,hi=0;
 auto emit=[&](std::size_t end){
  // Two consecutive intervals are the minimum existing section evidence.
  // Never claim a region from a lone interval or join across a missing one.
  if(end-start<2)return;
  TempoRegion region;region.first_interval=start;region.interval_count=end-start;
  region.first=intervals[start].first;region.last=intervals[end-1].last;
  region.min_bpm=lo;region.max_bpm=hi;
  region.observed_rate_bpm=60.*rate*region.interval_count/double(region.last-region.first);
  double best=std::numeric_limits<double>::infinity();
  for(std::size_t i=start;i<end;++i){poll();const auto& x=intervals[i];
   for(bool last:{false,true}){const double bpm=last?x.last_bpm:x.first_bpm;
    const double error=std::abs(std::log(bpm/region.observed_rate_bpm));
    if(error<best){best=error;region.source_interval=i;region.source_last_endpoint=last;region.candidate_bpm=bpm;}
   }
  }
  out.push_back(region);
 };
 for(std::size_t i=0;i<intervals.size();++i){poll();const auto& x=intervals[i];
  if(x.first>=x.last||!std::isfinite(x.first_bpm)||!std::isfinite(x.last_bpm)||x.first_bpm<=0||x.last_bpm<=0)throw std::invalid_argument("invalid tempo region interval");
  const double a=std::min(x.first_bpm,x.last_bpm),b=std::max(x.first_bpm,x.last_bpm);
  if(!within_region(a,b))throw std::invalid_argument("inconsistent interval rates");
  const auto supports=[&](double bpm){return std::abs(double(x.last-x.first)/(60.*rate/bpm)-1.)<=.10;};
  if(!supports(a)||!supports(b))throw std::invalid_argument("interval does not support candidate");
  if(i){const auto& prev=intervals[i-1];
   if(x.first<prev.last)throw std::invalid_argument("overlapping tempo intervals");
   if(x.first==prev.last&&(!(x.first_source==prev.last_source)||x.first_bpm!=prev.last_bpm))throw std::invalid_argument("shared endpoint identity drift");
   const double next_lo=std::min(lo,a),next_hi=std::max(hi,b);
   if(x.first!=prev.last||!within_region(next_lo,next_hi)){emit(i);start=i;lo=a;hi=b;}
   else{lo=next_lo;hi=next_hi;}
  }else{lo=a;hi=b;}
 }
 emit(intervals.size());if(checkpoint)checkpoint();return out;
}
} // namespace
