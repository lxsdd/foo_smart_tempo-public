#pragma once
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <stdexcept>
#include <vector>
namespace smart_tempo::rhythm_subdivision {
// Descriptive timing of actually observed binary subdivisions. No invented
// onsets, metrical label, scalar selection, confidence or tag writer.
enum class Shape { unresolved, straight_binary, late_binary, early_binary };
inline const char* shape_name(Shape s){switch(s){case Shape::straight_binary:return "straight_binary";case Shape::late_binary:return "late_binary";case Shape::early_binary:return "early_binary";default:return "unresolved";}}
struct Profile {Shape shape=Shape::unresolved;std::size_t eligible[2]{},observed[2]{},multiple[2]{};double phase[2]{},prediction_error[2]{};};
// Events need only their original chronological frame field; no reference
// labels or amplitudes are used. Beat cells are bounded by observed endpoints.
template<class Events> Profile measure_subdivision(const std::vector<std::uint64_t>& beats,const Events& events,double bpm,unsigned rate,const std::function<void()>& checkpoint={}){
 if(!rate||!std::isfinite(bpm)||bpm<30||bpm>360)throw std::invalid_argument("subdivision clock");
 std::size_t work=0;auto poll=[&]{if(checkpoint&&++work%64==0)checkpoint();};if(checkpoint)checkpoint();
 Profile out;std::vector<double> phases[2];
 for(std::size_t j=1;j<events.size();++j){poll();if(events[j-1].frame>=events[j].frame)throw std::invalid_argument("unordered subdivision events");}
 for(std::size_t j=0;j<beats.size();++j){poll();if(j&&beats[j]<=beats[j-1])throw std::invalid_argument("unordered subdivision beats");
  auto it=std::lower_bound(events.begin(),events.end(),beats[j],[](const auto& e,auto f){return e.frame<f;});
  if(it==events.end()||it->frame!=beats[j])throw std::invalid_argument("unobserved subdivision endpoint");}
 if(beats.size()<2){if(checkpoint)checkpoint();return out;}
 const double period=60.*rate/bpm;const auto mid=beats.front()+(beats.back()-beats.front())/2;
 for(std::size_t j=1;j<beats.size();++j){poll();const auto a=beats[j-1],b=beats[j];const double span=double(b-a);
  if(std::abs(span/period-1.)>.10)continue; // do not bridge a missing beat
  const unsigned half=a<mid?0:1;++out.eligible[half];
  auto it=std::upper_bound(events.begin(),events.end(),a,[](auto f,const auto& e){return f<e.frame;});
  // Exactly one observed interior onset, away from beat-edge attacks. A
  // dense or triplet cell is not evidence for a binary subdivision.
  if(it==events.end()||it->frame>=b)continue;
  const double p=double(it->frame-a)/span;++it;
  if(it!=events.end()&&it->frame<b){++out.multiple[half];continue;}
  if(p<.15||p>.85)continue;
  phases[half].push_back(p);++out.observed[half];
 }
 for(unsigned h=0;h<2;++h){if(phases[h].empty())continue;
  std::sort(phases[h].begin(),phases[h].end(),[&](double a,double b){poll();return a<b;});const auto n=phases[h].size();out.phase[h]=(phases[h][(n-1)/2]+phases[h][n/2])*.5;}
 // Fit each half independently and predict the other. Missing or multiple
 // cells reduce coverage, and a one-off fill cannot define the rhythm.
 for(unsigned h=0;h<2;++h){if(out.observed[h]<4||double(out.observed[h])<.6*out.eligible[h]){if(checkpoint)checkpoint();return out;}}
 for(unsigned h=0;h<2;++h){double error=0;for(double p:phases[h]){poll();error+=std::abs(p-out.phase[1-h]);}out.prediction_error[h]=error/phases[h].size();}
 if(std::abs(out.phase[0]-out.phase[1])<=.04&&std::max(out.prediction_error[0],out.prediction_error[1])<=.035){
  const double lo=std::min(out.phase[0],out.phase[1]),hi=std::max(out.phase[0],out.phase[1]);
  if(lo>=.46&&hi<=.54)out.shape=Shape::straight_binary;
  else if(lo>=.56&&hi<=.78)out.shape=Shape::late_binary;
  else if(lo>=.22&&hi<=.44)out.shape=Shape::early_binary;
 }
 if(checkpoint)checkpoint();
 return out;
}
} // namespace
