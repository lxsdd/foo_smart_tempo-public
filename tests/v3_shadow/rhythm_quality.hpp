#pragma once
#include "rhythm_robust.hpp"
namespace smart_tempo::rhythm_r5 {
struct SpectralBin {double bpm, amplitude;};
// Hann-tapered continuous novelty spectrum, not a second vote from independent audio.
// Direct DFT on the requested tempo grid, using actual feature timestamps.
// Prepared data owns its clock and values; no borrowed feature pointers.
struct TempogramInput {std::vector<Frame> centers;std::vector<double> values;double norm=0;};
// One normalization, validation and taper for direct and recurrence paths.
// This keeps the original tempo grid and floating point accumulation order.
inline TempogramInput prepare_tempogram(const FeatureRun& r,Span span,unsigned rate){
 if(!rate||span.begin<r.decoded.begin||span.end>r.decoded.end||span.begin>=span.end)throw std::invalid_argument("tempogram span");
 TempogramInput input;Band peak{};std::vector<const Feature*> frames;
 for(auto& f:r.frames)if(f.center>=span.begin&&f.center<span.end){if(!frames.empty()&&frames.back()->center>=f.center)throw std::invalid_argument("feature order");frames.push_back(&f);for(std::size_t b=0;b<bands;++b){if(!std::isfinite(f.flux[b])||f.flux[b]<0)throw std::invalid_argument("flux");peak[b]=std::max(peak[b],f.flux[b]);}}
 if(frames.size()<3)return input;
 auto& y=input.values;double mean=0;for(auto f:frames){input.centers.push_back(f->center);double v=0;for(std::size_t b=0;b<bands;++b)if(peak[b]>1e-5)v+=f->flux[b]/peak[b];y.push_back(v);mean+=v;}mean/=y.size();
 for(std::size_t i=0;i<y.size();++i){double w=.5-.5*std::cos(2*pi*double(i)/(y.size()-1));y[i]=(y[i]-mean)*w;input.norm+=std::abs(y[i]);}
 return input;
}
inline std::vector<SpectralBin> direct_tempogram(const TempogramInput& input,Span span,unsigned rate){
 std::vector<SpectralBin> bins;if(input.norm<=1e-12)return bins;
 if(!rate||input.centers.size()!=input.values.size())throw std::invalid_argument("tempogram prepared shape");
 const auto& y=input.values;std::vector<double> t;for(auto center:input.centers)t.push_back(double(center-span.begin)/rate);
 for(unsigned bpm=30;bpm<=360;++bpm){std::complex<double> sum{};for(std::size_t i=0;i<y.size();++i){double a=2*pi*bpm*t[i]/60.;sum+=y[i]*std::complex<double>(std::cos(a),std::sin(a));}bins.push_back({double(bpm),std::min(1.,std::abs(sum)/input.norm)});}return bins;
}
inline std::vector<SpectralBin> tempogram(const FeatureRun& r,Span span,unsigned rate){return direct_tempogram(prepare_tempogram(r,span,rate),span,rate);}
struct GapEstimate {Identity source; Frame before,after;unsigned missing;double relative_residual;};
// Never append interpolated beats to observed segments or source candidates.
inline std::vector<GapEstimate> gaps(const Track& t,unsigned rate){
 if(!rate)throw std::invalid_argument("rate");
 std::vector<GapEstimate> out;
 for(auto& c:t.choices)if(c.source){if(!std::isfinite(c.bpm)||c.bpm<=0)throw std::invalid_argument("bpm");double period=60.*rate/c.bpm;for(std::size_t i=1;i<c.matched.size();++i){auto a=c.matched[i-1],b=c.matched[i];if(b<=a)throw std::invalid_argument("order");if(a<c.owned.begin||b>=c.owned.end)continue;double ratio=double(b-a)/period;if(ratio<1.5||ratio>3.5)continue;auto n=std::lround(ratio);double residual=std::abs(ratio-n);if(n>=2&&n<=3&&residual<=.12)out.push_back({*c.source,a,b,unsigned(n-1),residual});}}
 return out;
}
struct Quality {std::optional<double> stability_index, min_score, min_distinct_margin;double observed_coverage=0, selected_coverage=0;std::size_t observed_intervals=0;};
// Experimental stability scale: 100/(1+(d90/0.05)^2). No calibrated probability.
// Not available on ambiguous, partial or insufficient tracks; no write effect.
inline Quality quality(const Track& t,const ResearchResult& g,const std::vector<LocalSlice>& local,unsigned rate){
 validate_track(t,g,local,rate);Quality q;
 // validate_track has already replayed and compared every derived field.
 // Reuse the validated immutable result instead of running the same track twice.
 const auto& v=t;q.selected_coverage=v.coverage;
 if(v.stats){q.observed_coverage=v.stats->covered_interval_fraction;q.observed_intervals=v.stats->interval_count;}
 if((v.status==Track::Status::stable||v.status==Track::Status::variable)&&v.stats&&v.stats->interval_count>=8&&q.observed_coverage>=.5){double d=v.stats->p90_relative_interval_deviation/.05;q.stability_index=100./(1.+d*d);}
 std::size_t j=0;for(auto& w:local)if(w.parent==v.observation){auto& c=v.choices.at(j++);if(!c.source)continue;double score=c.evidence.score;q.min_score=q.min_score?std::min(*q.min_score,score):score;std::optional<double> competitor;
 for(auto& p:w.analysis.pulses)if(!(p.id==*c.source)&&!near(p.bpm,c.bpm,.08)){auto e=measure(p,w.analysis.onsets.at(0),w.support,rate);competitor=competitor?std::max(*competitor,e.score):e.score;}
 if(competitor){double m=score-*competitor;q.min_distinct_margin=q.min_distinct_margin?std::min(*q.min_distinct_margin,m):m;}}
 return q;
}
} // namespace
