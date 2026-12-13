#pragma once
// Isolated V3 comparison kernels. No label, prior, source creation or policy
// change to the writable analyzer. R01 also runs in the read-only preview.
#include "rhythm_work.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>
#include <vector>
#include <utility>
namespace smart_tempo::rhythm_r1::frontend_trial {
struct PhaseFit {double score,phase;};
template<class Events>
inline double phase_score(const Events& ev,double period,double phase,WorkPoll& poll){
 double score=0;const auto base=ev.front().frame;
 for(const auto& v:ev){poll.tick();double t=double(v.frame-base)-phase;
  double d=std::abs(t-std::round(t/period)*period);
  if(d<=.12*period)score+=v.strength*(1-d/(.12*period));}
 return score;
}
// Evaluate every actual anchor, not every ordinal stride. For large boards,
// a circular triangular kernel uses sorted folded phases and prefix sums.
// O(E log E) work, O(E) scratch; no fabricated beat positions. Recompute the
// chosen score in the original event order. Earliest anchor wins a numerical
// near-tie (1e-12 relative arithmetic tolerance, not a musical threshold).
template<class Events>
inline PhaseFit fit_phase(const Events& ev,double period,WorkPoll& poll){
 poll.check();
 if(ev.empty()||!std::isfinite(period)||period<=0)throw std::invalid_argument("phase trial extent");
 const auto base=ev.front().frame;const auto n=ev.size();
 std::vector<double> phase;phase.reserve(n);
 for(const auto& e:ev){poll.tick();phase.push_back(std::fmod(double(e.frame-base),period));}
 if(n<=64){
  PhaseFit best{-1,0};
  for(double p:phase){double s=phase_score(ev,period,p,poll);if(s>best.score)best={s,p};}
  poll.check();return best;
 }
 using Wide=long double;using Entry=std::pair<Wide,std::size_t>;
 std::vector<Entry> ordered;ordered.reserve(n);
 for(std::size_t i=0;i<n;++i){poll.tick();ordered.emplace_back(Wide(phase[i])/period,i);}
 std::sort(ordered.begin(),ordered.end(),[&](const Entry& a,const Entry& b){poll.tick();return a<b;});
 std::vector<Wide> x,weight(1,0),moment(1,0);x.reserve(3*n);weight.reserve(3*n+1);moment.reserve(3*n+1);
 for(int wrap=-1;wrap<=1;++wrap)for(const auto& q:ordered){
  poll.tick();const Wide p=q.first+wrap,w=ev[q.second].strength;
  x.push_back(p);weight.push_back(weight.back()+w);moment.push_back(moment.back()+p*w);
 }
 const Wide radius=.12L,eps=1e-12L*std::max(Wide(1),weight[n]);
 Wide best=-1;std::size_t winner=0;
 for(std::size_t i=0;i<n;++i){
  poll.tick();const Wide p=Wide(phase[i])/period;
  const auto left=std::size_t(std::lower_bound(x.begin(),x.end(),p-radius)-x.begin());
  const auto middle=std::size_t(std::lower_bound(x.begin()+left,x.end(),p)-x.begin());
  const auto right=std::size_t(std::upper_bound(x.begin()+middle,x.end(),p+radius)-x.begin());
  const Wide a=weight[middle]-weight[left],b=weight[right]-weight[middle];
  const Wide s=a+b-(p*a-(moment[middle]-moment[left])+(moment[right]-moment[middle])-p*b)/radius;
  if(s>best+eps){best=s;winner=i;}
 }
 const double score=phase_score(ev,period,phase[winner],poll);poll.check();
 return {score,phase[winner]};
}
// A long interruption can restart the phase. Fit a separate time origin
// per uninterrupted train. Never assign beat numbers inside the break.
// Require at least eight observed onsets per train and agreement to within
// two timestamp hops. The independent slopes can also veto a single tempo.
struct RunFit { double period=0; bool changed=false; };
template<class Events>
inline RunFit interrupted_clock(const Events& ev, double fitted, unsigned rate,
                                std::size_t hop, WorkPoll& poll) {
 poll.check();
 if(ev.size()<16||!rate||!hop||!std::isfinite(fitted)||fitted<=0)return {};
 const auto boundary=[&](std::size_t i){
  return i==ev.size()||double(ev[i].frame-ev[i-1].frame)>=std::max(2.*rate,2.*fitted);
 };
 double xy=0,xx=0,fastest=std::numeric_limits<double>::max(),slowest=0;
 std::size_t start=0;
 for(std::size_t end=1;end<=ev.size();++end){
  poll.tick();
  if(end<ev.size()&&ev[end].frame<=ev[end-1].frame)return {};
  if(!boundary(end))continue;
  if((start==0&&end==ev.size())||end-start<8)return {};
  // Center the ordinal within each run. Its sum is zero, so a restart
  // offset cannot contribute to either the slope or the pooled estimate.
  const double mid=.5*double(end-start-1);
  double run_xy=0,run_xx=0;
  for(std::size_t i=start;i<end;++i){
   poll.tick();
   const double x=double(i-start)-mid;
   run_xy+=x*double(ev[i].frame-ev[start].frame);
   run_xx+=x*x;
  }
  const double period=run_xy/run_xx;
  if(!std::isfinite(period)||std::abs(period/fitted-1.)>.10)return {};
  for(std::size_t i=start+1;i<end;++i){
   poll.tick();
   const double error=double(ev[i].frame-ev[start].frame)-double(i-start)*period;
   if(std::abs(error)>std::min(2.*hop,.12*period))return {};
  }
  fastest=std::min(fastest,period);
  slowest=std::max(slowest,period);
  xy+=run_xy;xx+=run_xx;start=end;
 }
 // Same within-tempo tolerance as the local corroboration checks.
 if(std::log(slowest/fastest)>.008)return {0,true};
 const auto period=xy/xx;
 if(!std::isfinite(period)||std::abs(period/fitted-1.)>.03)return {};
 // Preserve a longer, more precise fit when both sides still have the
 // same phase within timestamp resolution. Only a measured phase step
 // justifies throwing away the baseline across the interruption.
 bool restarted=false;
 start=0;
 for(std::size_t i=1;i<ev.size();++i){
  poll.tick();
  if(boundary(i)){
   const double gap=double(ev[i].frame-ev[i-1].frame);
   if(std::abs(std::remainder(gap,period))>2.*hop)restarted=true;
   start=i;continue;
  }
  const double delta=double(ev[i].frame-ev[start].frame)-double(i-start)*period;
  if(std::abs(delta)>std::min(2.*hop,.12*period))return {};
 }
 return {restarted?period:0,false};
}

// The lag histogram can drift by several cells on long recordings.
// After the existing time fit, recover support only if the entire observed
// onset sequence is a single unbroken clock. The measured period, source, phase
// anchor domain and detector are unchanged. No beat is interpolated.
template<class Events, class Frames>
inline bool confirm_refined_clock(const Events& ev, double period, double& score,
                                   Frames& matched, WorkPoll& poll) {
 poll.check();
 if(ev.empty()||matched.size()<3||matched.size()>=ev.size())return false;
 if(!std::isfinite(period)||period<=0)throw std::invalid_argument("refined pulse clock");
 const auto first=ev.front().frame;
 for(std::size_t i=1;i<ev.size();++i){
  poll.tick();
  if(ev[i].frame<=ev[i-1].frame||
     std::abs(double(ev[i].frame-first)-double(i)*period)>.12*period)return false;
 }
 // Reuse the complete observed-anchor fit and reject any unsupported
 // boundary cell even when the aggregate score would improve.
 const auto fit=fit_phase(ev,period,poll);
 if(fit.score<=score)return false;
 const auto shift=fit.phase-std::round(fit.phase/period)*period;
 for(std::size_t i=0;i<ev.size();++i){
  poll.tick();
  if(std::abs(double(ev[i].frame-first)-shift-double(i)*period)>.12*period)return false;
 }
 Frames full;
 full.reserve(ev.size());
 for(const auto& e:ev){poll.tick();full.push_back(e.frame);}
 matched.swap(full);
 score=fit.score;
 return true;
}
// Candidate R02: median of disjoint complete six-second support maxima.
// Use the original reference for short supports or an absent median band.
// Clipping the normalized contribution at one keeps a single large impulse
// from setting the global threshold again. Raw flux and frame identity stay
// unchanged. The effect on noise, dropout and true layers is an experiment.
template<class Band,class Iterator>
inline Band block_reference(Band peak,Iterator first,Iterator last,std::size_t width,WorkPoll& poll){
 if(!width)throw std::invalid_argument("normalization support");
 const auto blocks=std::size_t(last-first)/width;
 if(blocks<3)return peak;
 std::vector<Band> maxima(blocks);
 for(std::size_t k=0;k<blocks;++k)for(std::size_t j=0;j<width;++j){
  poll.tick();const auto& f=first[static_cast<std::ptrdiff_t>(k*width+j)];
  for(std::size_t b=0;b<peak.size();++b)maxima[k][b]=std::max(maxima[k][b],f.flux[b]);
 }
 std::vector<double> values(blocks);
 for(std::size_t b=0;b<peak.size();++b){
  for(std::size_t k=0;k<blocks;++k){poll.tick();values[k]=maxima[k][b];}
  std::sort(values.begin(),values.end(),[&](double a,double c){poll.tick();return a<c;});
  const double median=values[blocks/2];
  if(median>1e-5)peak[b]=std::min(peak[b],median);
 }
 poll.check();return peak;
}
} // namespace
