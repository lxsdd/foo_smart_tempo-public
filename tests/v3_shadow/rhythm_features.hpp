#pragma once
// Portable read-only PCM research engine; no foobar SDK or metadata input.
#include "rhythm_contract.hpp"
#include "rhythm_work.hpp"
#ifdef ST3_TRIAL_ONSETS
#include "rhythm_frontend_trial.hpp"
#endif
#include <array>
#include <complex>
#include <deque>
#include <numeric>
namespace smart_tempo::rhythm_r1 {
using namespace rhythm_r0;
constexpr double pi=3.14159265358979323846;
constexpr std::size_t bands=6;
using Band=std::array<double,bands>;
struct Feature { Frame center; Band flux{}; double rms=0; };
struct FeatureRun { Span decoded; std::vector<Feature> frames; };
struct Features { std::uint32_t rate; unsigned channels; std::size_t fft_size,hop; Frame read_frames=0; std::vector<FeatureRun> runs; };
// Shared input contract. Subsets may retain their original decoded extent;
// read_frames and complete FFT-edge coverage are deliberately not inferred.
inline void validate_feature_clock(unsigned rate,std::size_t hop){
 if(!rate||rate>192000||!hop||hop>rate)throw std::invalid_argument("feature clock");
}
namespace feature_detail {
using FeatureIterator=std::vector<Feature>::const_iterator;
inline void validate_feature_range(Span decoded,FeatureIterator first_frame,FeatureIterator last_frame,
 std::size_t contiguous_hop,const Checkpoint& checkpoint={}){

 WorkPoll poll(checkpoint);poll.check();
 if(decoded.begin>=decoded.end)throw std::invalid_argument("feature extent");
 Frame previous=0;bool first=true;
 for(auto it=first_frame;it!=last_frame;++it){poll.tick();const auto& x=*it;
  if(x.center<decoded.begin||x.center>=decoded.end||(!first&&(x.center<=previous||(contiguous_hop&&x.center-previous!=contiguous_hop))))throw std::invalid_argument("feature frame clock");
  if(!std::isfinite(x.rms)||x.rms<0)throw std::invalid_argument("feature rms");
  for(double v:x.flux)if(!std::isfinite(v)||v<0)throw std::invalid_argument("feature flux");
  first=false;previous=x.center;
 }
}
} // namespace feature_detail
inline void validate_feature_run(const FeatureRun& r,std::size_t contiguous_hop=0,const Checkpoint& checkpoint={}){
 feature_detail::validate_feature_range(r.decoded,r.frames.cbegin(),r.frames.cend(),contiguous_hop,checkpoint);
}
inline void validate_feature_layout(const Features& f){
 validate_feature_clock(f.rate,f.hop);
 if(!f.channels||f.channels>8||f.fft_size<2||f.fft_size>8192||(f.fft_size&(f.fft_size-1))||f.hop>f.fft_size)throw std::invalid_argument("feature geometry");
 Frame end=0;bool first=true;
 for(const auto& r:f.runs){if(r.decoded.begin>=r.decoded.end||(!first&&r.decoded.begin<end))throw std::invalid_argument("feature run order");end=r.decoded.end;first=false;}
}
inline void validate_features(const Features& f,bool contiguous=false,const Checkpoint& checkpoint={}){
 validate_feature_layout(f);
 for(const auto& r:f.runs)validate_feature_run(r,contiguous?f.hop:0,checkpoint);
}
inline void fft(std::vector<std::complex<double>>& a) {
 const auto n=a.size();
 if(n<2 || (n&(n-1))) throw std::invalid_argument("fft size");
 for(std::size_t i=1,j=0;i<n;++i){std::size_t bit=n>>1;for(;j&bit;bit>>=1)j^=bit;j^=bit;if(i<j)std::swap(a[i],a[j]);}
 for(std::size_t len=2;len<=n;len*=2){auto wlen=std::polar(1.0,-2*pi/len);for(std::size_t i=0;i<n;i+=len){std::complex<double>w=1;for(std::size_t j=0;j<len/2;++j){auto u=a[i+j],v=a[i+j+len/2]*w;a[i+j]=u+v;a[i+j+len/2]=u-v;w*=wlen;}}if(len==n)break;}
}
// Per-extractor FFT plan. Reproduce the original bit reversal and repeated
// twiddle multiplication (not a different trigonometric formula). No shared
// mutable cache, no changed arithmetic or candidate ordering.
class FftPlan {
 std::size_t n_; std::vector<std::pair<std::size_t,std::size_t>> swaps_;
 std::vector<std::complex<double>> twiddles_;
public:
 explicit FftPlan(std::size_t n):n_(n){
  if(n<2||(n&(n-1))||n>8192)throw std::invalid_argument("fft plan size");
  for(std::size_t i=1,j=0;i<n;++i){std::size_t bit=n>>1;for(;j&bit;bit>>=1)j^=bit;j^=bit;if(i<j)swaps_.emplace_back(i,j);}
  twiddles_.reserve(n-1);
  for(std::size_t len=2;len<=n;len*=2){auto wlen=std::polar(1.0,-2*pi/len);std::complex<double> w=1;for(std::size_t j=0;j<len/2;++j){twiddles_.push_back(w);w*=wlen;}if(len==n)break;}
 }
 void apply(std::vector<std::complex<double>>& a)const{
  if(a.size()!=n_)throw std::invalid_argument("fft plan extent");
  for(const auto& p:swaps_)std::swap(a[p.first],a[p.second]);
  for(std::size_t len=2;len<=n_;len*=2){const auto offset=len/2-1;for(std::size_t i=0;i<n_;i+=len)for(std::size_t j=0;j<len/2;++j){auto u=a[i+j],v=a[i+j+len/2]*twiddles_[offset+j];a[i+j]=u+v;a[i+j+len/2]=u-v;}if(len==n_)break;}
 }
};
// Shared physical PCM FFT geometry, also used to audit the full capture clock.
struct FeatureGeometry {std::size_t fft_size,hop;};
inline FeatureGeometry feature_geometry(unsigned rate){
 if(rate<8000||rate>192000)throw std::invalid_argument("PCM configuration");
 std::size_t n=256;while(n<rate*.025)n*=2;
 return {n,std::max<std::size_t>(1,rate/200)};
}
// Exact number of complete FFT windows for one contiguous physical extent.
// Subtract before dividing; no rounding through double and no extent*rate.
inline Frame complete_feature_count(Frame total,FeatureGeometry geometry){
 if(!geometry.fft_size||!geometry.hop)throw std::invalid_argument("capture feature clock");
 const Frame n=geometry.fft_size,hop=geometry.hop;
 return total<n?0:(total-n)/hop+1;
}
inline std::size_t admit_complete_feature_budget(unsigned rate,Frame expected,std::size_t budget){
 if(!expected||!budget)throw std::invalid_argument("capture feature budget");
 if(complete_feature_count(expected,feature_geometry(rate))>budget)throw std::length_error("feature budget exhausted");
 return budget;
}
class Extractor {
 Features out_; std::vector<float> pcm_; std::size_t head_=0,used_=0; std::vector<double> prev_,win_; Frame start_=0,next_=0; bool active_=false,finished_=false,failed_=false,have_prev_=false,busy_=false; std::size_t limit_;
 // Bounded scratch storage reused across windows and channels.
 std::optional<FftPlan> plan_;std::vector<std::complex<double>> work_;std::vector<double> mag_;
 std::vector<std::size_t> band_;std::array<unsigned,bands> counts_{};
 void emit(WorkPoll& poll){
  const auto n=out_.fft_size;auto& a=work_;auto& mag=mag_;std::fill(mag.begin(),mag.end(),0.);double energy=0;
  // Channel-major circular storage. Read the two chronological contiguous
  // spans in the original sample/channel order; FFT and sums are unchanged.
  const auto first=n-head_;
  for(unsigned c=0;c<out_.channels;++c){
   poll.check();const auto* channel=pcm_.data()+std::size_t(c)*n;
   for(std::size_t i=0;i<first;++i){double v=channel[head_+i];energy+=v*v;a[i]=v*win_[i];}
   for(std::size_t i=first;i<n;++i){double v=channel[i-first];energy+=v*v;a[i]=v*win_[i];}
   plan_->apply(a);poll.check();for(std::size_t k=1;k<mag.size();++k)mag[k]+=std::norm(a[k]);
  }
  Feature f{};f.center=checked_add(start_,n/2);f.rms=std::sqrt(energy/(n*out_.channels));
  for(std::size_t k=1;k<mag.size();++k){auto b=band_[k];double v=std::log1p(100*std::sqrt(mag[k]/out_.channels)/n);if(have_prev_)f.flux[b]+=std::max(0.0,v-prev_[k]);prev_[k]=v;}
  for(std::size_t b=0;b<bands;++b)if(counts_[b])f.flux[b]/=counts_[b];
  have_prev_=true;
  if(limit_==0)throw std::length_error("feature budget exhausted");
  --limit_;out_.runs.back().frames.push_back(f);
  head_=(head_+out_.hop)&(n-1);used_-=out_.hop;start_=checked_add(start_,out_.hop);
 }
 public:
 Extractor(std::uint32_t rate,unsigned channels,std::size_t max_features=360000):out_{rate,channels,0,0,0,{}},limit_(max_features){
  if(rate<8000||rate>192000||channels<1||channels>8||!max_features)throw std::invalid_argument("PCM configuration");
  const auto geometry=feature_geometry(rate);const auto n=geometry.fft_size;out_.fft_size=n;out_.hop=geometry.hop;prev_.resize(n/2+1);win_.resize(n);for(std::size_t i=0;i<n;++i)win_[i]=.5-.5*std::cos(2*pi*i/(n-1));
  pcm_.resize(n*out_.channels);plan_.emplace(n);work_.resize(n);mag_.resize(n/2+1);band_.resize(n/2+1);
  constexpr std::array<double,5> edges{100,250,600,1500,4000};
  for(std::size_t k=1;k<mag_.size();++k){double hz=double(k)*out_.rate/n;auto b=std::upper_bound(edges.begin(),edges.end(),hz)-edges.begin();band_[k]=static_cast<std::size_t>(b);++counts_[b];}
 }
 // Caller supplies actual decoded frames, in increasing track-relative order.
 // Reject overlap rather than silently count it; gaps explicitly reset spectral history.
 // The callback is borrowed only for this call. Reentry cannot mutate the
 // in-flight state; a propagated cancellation poisons the entire extractor.
 void push(Frame first,const float* interleaved,std::size_t count,const Checkpoint& checkpoint={}){
  if(finished_||failed_||busy_)throw std::logic_error("extractor closed or busy");
  busy_=true;
  try {WorkPoll poll(checkpoint);poll.check();if(!count||!interleaved||count>std::numeric_limits<std::size_t>::max()/out_.channels)throw std::invalid_argument("PCM block");
  Frame end=checked_add(first,count);if(active_&&first<next_)throw std::invalid_argument("overlap/backward PCM");
  for(std::size_t i=0;i<count*out_.channels;++i){poll.tick();if(!std::isfinite(interleaved[i])||std::abs(interleaved[i])>1.0f)throw std::invalid_argument("invalid normalized PCM");}
  if(!active_||first!=next_){if(out_.runs.size()>=4096)throw std::length_error("run budget exhausted");head_=0;used_=0;have_prev_=false;start_=first;out_.runs.push_back({{first,end},{}});active_=true;}
  else out_.runs.back().decoded.end=end;
  out_.read_frames=checked_add(out_.read_frames,count);next_=end;
  const auto n=out_.fft_size;
  for(std::size_t i=0;i<count;++i){poll.tick();const auto tail=(head_+used_)&(n-1);
   for(unsigned c=0;c<out_.channels;++c)pcm_[std::size_t(c)*n+tail]=interleaved[i*out_.channels+c];
   if(++used_==n)emit(poll);
  }
  poll.check();busy_=false;
  }catch(...){busy_=false;failed_=true;throw;}
 }
 Features finish(){if(finished_||failed_||busy_)throw std::logic_error("extractor closed or busy");finished_=true;return std::move(out_);}
};
namespace feature_detail {
// Borrow the already validated acoustic run; callers choose their own
// radius but use one observation kernel. Missing windows are not zero energy.
inline std::optional<double> observed_rms_peak(const FeatureRun& raw,Frame t,Frame radius,WorkPoll& poll){
 if(t<raw.decoded.begin||t>=raw.decoded.end)throw std::invalid_argument("energy observation extent");
 const auto begin=t>radius?t-radius:0,end=t+std::min(radius,raw.decoded.end-1-t);
 auto it=std::lower_bound(raw.frames.begin(),raw.frames.end(),begin,[](const Feature& f,Frame p){return f.center<p;});
 if(it==raw.frames.end()||it->center>end)return std::nullopt;
 double peak=0;
 for(;it!=raw.frames.end()&&it->center<=end;++it){poll.tick();peak=std::max(peak,it->rms);}
 return peak;
}
} // namespace feature_detail
struct Event {Frame frame; double strength; Band flux;};
namespace feature_detail {
inline std::vector<Event> events_range(Span decoded,FeatureIterator first,FeatureIterator last,
 std::uint32_t rate,std::size_t hop,const Checkpoint& checkpoint={},
 std::optional<std::pair<FeatureIterator,FeatureIterator>> context={}){

 WorkPoll poll(checkpoint);poll.check();
 // Index-based peak neighborhoods require consecutive observed hop centers.
 validate_feature_clock(rate,hop);validate_feature_range(decoded,first,last,hop,checkpoint);
 const auto count=std::size_t(last-first);
 std::vector<Event> e;if(!count||(!context&&count<3))return e;
 const auto lo=context?context->first:first,hi=context?context->second:last;
 if(lo>first||hi<last)throw std::invalid_argument("local peak context");
 if(context)validate_feature_range(decoded,lo,hi,hop,checkpoint);
 const auto offset=std::size_t(first-lo),limit=offset+count;
 // Band normalization is computed once per observed run; no oracle or metadata.
 Band peak{};for(auto it=first;it!=last;++it){poll.tick();const auto& f=*it;for(std::size_t b=0;b<bands;++b)peak[b]=std::max(peak[b],f.flux[b]);}
#ifdef ST3_TRIAL_ONSETS
 peak=frontend_trial::block_reference(peak,first,last,std::size_t(6ULL*rate/hop),poll);
 std::vector<double> x;x.reserve(std::size_t(hi-lo));for(auto it=lo;it!=hi;++it){poll.tick();const auto& f=*it;double s=0;for(std::size_t b=0;b<bands;++b)if(peak[b]>1e-5)s+=std::min(1.,f.flux[b]/peak[b]);x.push_back(s/bands);}
#else
 std::vector<double> x;x.reserve(std::size_t(hi-lo));for(auto it=lo;it!=hi;++it){poll.tick();const auto& f=*it;double s=0;for(std::size_t b=0;b<bands;++b)if(peak[b]>1e-5)s+=f.flux[b]/peak[b];x.push_back(s/bands);}
#endif
 // Normalize and threshold on the original support, not on the halo.
 double max=*std::max_element(x.begin()+offset,x.begin()+limit);if(max<1e-4)return e;
 auto radius=std::max<std::size_t>(1,static_cast<std::size_t>(.035*rate/hop));
 for(std::size_t i=std::max<std::size_t>(1,offset);i<limit&&i+1<x.size();++i){poll.tick();if(x[i]<.12*max||x[i]<=x[i-1]||x[i]<x[i+1])continue;
  bool best=true;for(std::size_t j=i>radius?i-radius:0;j<std::min(x.size(),i+radius+1);++j){poll.tick();if(x[j]>x[i]||(x[j]==x[i]&&j<i)){best=false;break;}}
  if(best){const auto& f=lo[static_cast<std::ptrdiff_t>(i)];e.push_back({f.center,x[i],f.flux});}
 }poll.check();return e;
}
} // namespace feature_detail
inline std::vector<Event> events(const FeatureRun& r,std::uint32_t rate,std::size_t hop,const Checkpoint& checkpoint={}){
 return feature_detail::events_range(r.decoded,r.frames.cbegin(),r.frames.cend(),rate,hop,checkpoint);
}
} // namespace
