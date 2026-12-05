#pragma once
#include "rhythm_structure.hpp"
namespace smart_tempo::rhythm_r5 {
using namespace rhythm_r3;
struct NoiseBand { double median=0, q90=0, floor=0, peak=0; };
struct NoiseRun { Span decoded; std::array<NoiseBand,bands> band{}; };
struct RobustFeatures { Features features; std::vector<NoiseRun> diagnostics; };
// Exploratory, fixed per-run robust background removal. The original features
// are retained; all derived frames retain their original decoded time stamp.
// This is an alternative acoustic view, not statistically independent evidence.
inline RobustFeatures suppress_background(const Features& input){
 if(!input.rate||!input.hop)throw std::invalid_argument("clock");
 RobustFeatures out{input,{}};
 for(auto& run:out.features.runs){NoiseRun d{run.decoded,{}};
  for(std::size_t b=0;b<bands;++b){std::vector<double> x; x.reserve(run.frames.size());for(auto& f:run.frames){if(!std::isfinite(f.flux[b])||f.flux[b]<0)throw std::invalid_argument("flux");x.push_back(f.flux[b]);}if(x.empty())continue;
   auto& m=d.band[b];m.median=quantile(x,.5);m.q90=quantile(x,.9);m.peak=*std::max_element(x.begin(),x.end());m.floor=m.median+4*(m.q90-m.median);
   for(auto& f:run.frames)f.flux[b]=std::max(0.,f.flux[b]-m.floor);
  }out.diagnostics.push_back(d);
 }return out;
}
} // namespace
