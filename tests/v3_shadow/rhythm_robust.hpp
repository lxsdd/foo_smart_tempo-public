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
inline RobustFeatures suppress_background(const Features& input,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();validate_features(input,false,checkpoint);
 RobustFeatures out{input,{}};
 for(auto& run:out.features.runs){NoiseRun d{run.decoded,{}};
  std::vector<double> x;x.reserve(run.frames.size());
  for(std::size_t b=0;b<bands;++b){poll.check();x.clear();for(auto& f:run.frames){poll.tick();x.push_back(f.flux[b]);}if(x.empty())continue;
   auto& m=d.band[b];m.peak=*std::max_element(x.begin(),x.end());
   // Same sorted sample and interpolation for both quantiles. The comparator
   // polls only; it retains the exact original ordering predicate.
   std::sort(x.begin(),x.end(),[&](double a,double b){poll.tick();return a<b;});
   m.median=rhythm_r0::detail::quantile_sorted(x,.5);m.q90=rhythm_r0::detail::quantile_sorted(x,.9);m.floor=m.median+4*(m.q90-m.median);if(!std::isfinite(m.floor))throw std::invalid_argument("noise floor overflow");
   for(auto& f:run.frames){poll.tick();f.flux[b]=std::max(0.,f.flux[b]-m.floor);}
  }out.diagnostics.push_back(d);
 }poll.check();return out;
}
} // namespace
