#pragma once
#include "rhythm_features.hpp"
#include "rhythm_work.hpp"
#ifdef ST3_TRIAL_PHASE
#include "rhythm_frontend_trial.hpp"
#endif
namespace smart_tempo::rhythm_r1 {
struct Pulse { Identity id; Identity observation; double bpm,periodicity,phase_support,event_support; std::vector<Frame> matched; };
struct ResearchResult { std::vector<Observation> observations;std::vector<Pulse> pulses;std::vector<std::vector<Event>> onsets; };
// Event pair autocorrelation, interpolated lag bins. Positive peaks only; no
// forced octave selection. Candidate timing fit uses observed onsets, not oracle.
namespace periodicity_detail {
// Same kernel for full runs and local windows. The event vector is owned
// directly by its board; no intermediate copy or invented observation.
inline void append_run(ResearchResult& out,Span decoded,feature_detail::FeatureIterator first,
 feature_detail::FeatureIterator last,unsigned rate,std::size_t hop,std::uint64_t analysis_id,
 std::uint64_t& serial,WorkPoll& poll,const Checkpoint& checkpoint,
 std::optional<std::pair<feature_detail::FeatureIterator,feature_detail::FeatureIterator>> context={}){
 poll.check();Identity parent{analysis_id,++serial};out.observations.push_back({parent,decoded});
 out.onsets.push_back(feature_detail::events_range(decoded,first,last,rate,hop,checkpoint,context));
 const auto& ev=out.onsets.back();if(ev.size()<4)return;
  const double step=double(hop), min_lag=60.*rate/360, max_lag=60.*rate/30;
  auto bins=std::size_t(std::ceil(max_lag/step))+2;std::vector<double> h(bins),smooth(bins);
  for(std::size_t i=0;i<ev.size();++i)for(std::size_t j=i+1;j<ev.size();++j){poll.tick();double lag=double(ev[j].frame-ev[i].frame);if(lag>max_lag+step)break;if(lag<min_lag-step)continue;double p=lag/step;auto k=std::size_t(p);if(k+1<bins){double w=std::sqrt(ev[i].strength*ev[j].strength);h[k]+=w*(1-(p-k));h[k+1]+=w*(p-k);}}
  for(std::size_t k=2;k+2<bins;++k)smooth[k]=(h[k-2]+2*h[k-1]+3*h[k]+2*h[k+1]+h[k+2])/9;
  double top=*std::max_element(smooth.begin(),smooth.end());if(top<=0)return;
  std::optional<double> event_weight;
  for(std::size_t k=std::max<std::size_t>(2,std::size_t(std::ceil(min_lag/step)));k+2<bins&&k*step<=max_lag;++k){poll.tick();if(smooth[k]<.12*top||smooth[k]<=smooth[k-1]||smooth[k]<smooth[k+1])continue;
   double denom=smooth[k-1]-2*smooth[k]+smooth[k+1];double delta=denom<0?.5*(smooth[k-1]-smooth[k+1])/denom:0;double period=(k+std::clamp(delta,-.5,.5))*step;
   // Score all observed events against a common circular phase. Fit phase from
   // event anchors rather than inventing beat positions at absent onsets.
   double best=-1,phase=0;const Frame base=ev.front().frame;
#ifdef ST3_TRIAL_PHASE
   const auto fitted=frontend_trial::fit_phase(ev,period,poll);best=fitted.score;phase=fitted.phase;
#else
   for(std::size_t a=0;a<ev.size();a+=std::max<std::size_t>(1,(ev.size()+63)/64)){double p=std::fmod(double(ev[a].frame-base),period);double score=0;for(auto& v:ev){poll.tick();double t=double(v.frame-base)-p;double d=std::abs(t-std::round(t/period)*period);if(d<=.12*period)score+=v.strength*(1-d/(.12*period));}if(score>best){best=score;phase=p;}}
#endif
   // Retain at most one observed onset per beat cell. Gaps stay unmatched.
   std::vector<Frame> matched;std::vector<double> strength;long long last=std::numeric_limits<long long>::min();
   for(auto& v:ev){poll.tick();double t=double(v.frame-base)-phase;auto cell=std::llround(t/period);double d=std::abs(t-cell*period);if(d>.12*period)continue;double q=v.strength*(1-d/(.12*period));if(cell==last){if(q>strength.back()){matched.back()=v.frame;strength.back()=q;}}else{matched.push_back(v.frame);strength.push_back(q);last=cell;}}
   if(matched.size()<3)continue;
   // Refine from actual matched event time and integer cell index, not BPM labels.
   double sx=0,sy=0,sxx=0,sxy=0;for(auto m:matched){poll.tick();double y=double(m-matched.front());double x=std::round(y/period);sx+=x;sy+=y;sxx+=x*x;sxy+=x*y;}double n=matched.size(),d=n*sxx-sx*sx;double refined=d>0?(n*sxy-sx*sy)/d:period;if(!std::isfinite(refined)||refined<min_lag||refined>max_lag||std::abs(refined/period-1)>.03)refined=period;
#if defined(ST3_TRIAL_PHASE) && defined(ST3_PREVIEW_REFINED_CLOCK)
   // Correct the slope only when every observed event was already
   // matched. Separate clocks cannot create a new candidate or beat.
   if(matched.size()==ev.size()){
    const auto fit=frontend_trial::interrupted_clock(ev,refined,rate,hop,poll);
    if(fit.period>=min_lag&&fit.period<=max_lag&&std::abs(fit.period/period-1.)<=.03)refined=fit.period;
   }
   // Opt-in only. A complete subdivision grid can still be double time.
   if(refined!=period)frontend_trial::confirm_refined_clock(ev,refined,best,matched,poll);
#endif
   if(!event_weight){double sum=0;for(const auto& v:ev){poll.tick();sum+=v.strength;}event_weight=sum;}
   double cells=1+std::round(double(matched.back()-matched.front())/refined);
   const double event_support=std::min(1.0,double(matched.size())/cells);
   out.pulses.push_back({{analysis_id,++serial},parent,60.*rate/refined,smooth[k]/top,best/(*event_weight),event_support,std::move(matched)});
  }
}
// Callers must have admitted the original parent/layout and contiguous run.
// Iterators stay entirely inside this call; output owns every observation.
inline ResearchResult analyze_valid_window(const FeatureRun& run,Span support,unsigned rate,
 std::size_t hop,std::uint64_t analysis_id,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!analysis_id||support.begin<run.decoded.begin||support.end>run.decoded.end||support.begin>=support.end)
  throw std::invalid_argument("window analysis extent");
 auto first=std::lower_bound(run.frames.cbegin(),run.frames.cend(),support.begin,[](const Feature& f,Frame t){return f.center<t;});
 auto last=std::lower_bound(first,run.frames.cend(),support.end,[](const Feature& f,Frame t){return f.center<t;});
 ResearchResult out;std::uint64_t serial=0;
#ifdef ST3_TRIAL_ROLE_CONTEXT
 // Peak neighborhoods borrow only actual contiguous features from this run.
 // No context is manufactured across a real decode boundary.
 validate_feature_clock(rate,hop);
 const auto radius=std::max<std::size_t>(1,static_cast<std::size_t>(.035*rate/hop));
 const auto lo=first-std::min<std::ptrdiff_t>(first-run.frames.cbegin(),static_cast<std::ptrdiff_t>(radius));
 const auto hi=last+std::min<std::ptrdiff_t>(run.frames.cend()-last,static_cast<std::ptrdiff_t>(radius));
 append_run(out,run.decoded,first,last,rate,hop,analysis_id,serial,poll,checkpoint,std::make_pair(lo,hi));
#else
 append_run(out,run.decoded,first,last,rate,hop,analysis_id,serial,poll,checkpoint);
#endif
 poll.check();return out;
}
} // namespace periodicity_detail
inline ResearchResult analyze(const Features& f,std::uint64_t analysis_id=1,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!analysis_id)throw std::invalid_argument("invalid analysis identity");
 validate_feature_layout(f);
 ResearchResult out;std::uint64_t serial=0;
 for(const auto& run:f.runs)periodicity_detail::append_run(out,run.decoded,run.frames.cbegin(),run.frames.cend(),f.rate,f.hop,analysis_id,serial,poll,checkpoint);
 poll.check();return out;
}
} // namespace
