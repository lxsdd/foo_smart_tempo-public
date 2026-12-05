#pragma once
// Portable read-only PCM research engine; no foobar SDK or metadata input.
#include "rhythm_contract.hpp"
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
inline void fft(std::vector<std::complex<double>>& a) {
 const auto n=a.size();
 if(n<2 || (n&(n-1))) throw std::invalid_argument("fft size");
 for(std::size_t i=1,j=0;i<n;++i){std::size_t bit=n>>1;for(;j&bit;bit>>=1)j^=bit;j^=bit;if(i<j)std::swap(a[i],a[j]);}
 for(std::size_t len=2;len<=n;len*=2){auto wlen=std::polar(1.0,-2*pi/len);for(std::size_t i=0;i<n;i+=len){std::complex<double>w=1;for(std::size_t j=0;j<len/2;++j){auto u=a[i+j],v=a[i+j+len/2]*w;a[i+j]=u+v;a[i+j+len/2]=u-v;w*=wlen;}}if(len==n)break;}
}
class Extractor {
 Features out_; std::deque<std::array<float,8>> pcm_; std::vector<double> prev_,win_; Frame start_=0,next_=0; bool active_=false,finished_=false,failed_=false,have_prev_=false; std::size_t limit_;
 void emit(){
  const auto n=out_.fft_size; std::vector<std::complex<double>> a(n);std::vector<double> mag(n/2+1); double energy=0;
  for(unsigned c=0;c<out_.channels;++c){for(std::size_t i=0;i<n;++i){double v=pcm_[i][c];energy+=v*v;a[i]=v*win_[i];}fft(a);for(std::size_t k=1;k<mag.size();++k)mag[k]+=std::norm(a[k]);}
  Feature f{};f.center=checked_add(start_,n/2);f.rms=std::sqrt(energy/(n*out_.channels));
  constexpr std::array<double,5> edges{100,250,600,1500,4000};std::array<unsigned,bands> counts{};
  for(std::size_t k=1;k<mag.size();++k){double hz=double(k)*out_.rate/n;auto b=std::upper_bound(edges.begin(),edges.end(),hz)-edges.begin();double v=std::log1p(100*std::sqrt(mag[k]/out_.channels)/n);if(have_prev_)f.flux[b]+=std::max(0.0,v-prev_[k]);prev_[k]=v;++counts[b];}
  for(std::size_t b=0;b<bands;++b)if(counts[b])f.flux[b]/=counts[b];
  have_prev_=true;
  if(limit_==0)throw std::length_error("feature budget exhausted");
  --limit_;out_.runs.back().frames.push_back(f);
  for(std::size_t i=0;i<out_.hop;++i){pcm_.pop_front();}start_=checked_add(start_,out_.hop);
 }
 public:
 Extractor(std::uint32_t rate,unsigned channels,std::size_t max_features=360000):out_{rate,channels,0,0,0,{}},limit_(max_features){
  if(rate<8000||rate>192000||channels<1||channels>8||!max_features)throw std::invalid_argument("PCM configuration");
  std::size_t n=256;while(n<rate*.025)n*=2;out_.fft_size=n;out_.hop=std::max<std::size_t>(1,rate/200);prev_.resize(n/2+1);win_.resize(n);for(std::size_t i=0;i<n;++i)win_[i]=.5-.5*std::cos(2*pi*i/(n-1));
 }
 // Caller supplies actual decoded frames, in increasing track-relative order.
 // Reject overlap rather than silently count it; gaps explicitly reset spectral history.
 void push(Frame first,const float* interleaved,std::size_t count){
  if(finished_||failed_)throw std::logic_error("extractor closed");
  try {if(!count||!interleaved||count>std::numeric_limits<std::size_t>::max()/out_.channels)throw std::invalid_argument("PCM block");
  Frame end=checked_add(first,count);if(active_&&first<next_)throw std::invalid_argument("overlap/backward PCM");
  for(std::size_t i=0;i<count*out_.channels;++i)if(!std::isfinite(interleaved[i])||std::abs(interleaved[i])>1.0f)throw std::invalid_argument("invalid normalized PCM");
  if(!active_||first!=next_){if(out_.runs.size()>=4096)throw std::length_error("run budget exhausted");pcm_.clear();have_prev_=false;start_=first;out_.runs.push_back({{first,end},{}});active_=true;}
  else out_.runs.back().decoded.end=end;
  out_.read_frames=checked_add(out_.read_frames,count);next_=end;
  for(std::size_t i=0;i<count;++i){std::array<float,8> f{};for(unsigned c=0;c<out_.channels;++c)f[c]=interleaved[i*out_.channels+c];pcm_.push_back(f);if(pcm_.size()==out_.fft_size)emit();}
  }catch(...){failed_=true;throw;}
 }
 Features finish(){if(finished_||failed_)throw std::logic_error("extractor closed");finished_=true;return std::move(out_);}
};
struct Event {Frame frame; double strength; Band flux;};
inline std::vector<Event> events(const FeatureRun& r,std::uint32_t rate,std::size_t hop){
 std::vector<Event> e;if(r.frames.size()<3)return e;
 // Band normalization is computed once per observed run; no oracle or metadata.
 Band peak{};for(auto& f:r.frames)for(std::size_t b=0;b<bands;++b)peak[b]=std::max(peak[b],f.flux[b]);
 std::vector<double> x;for(auto& f:r.frames){double s=0;for(std::size_t b=0;b<bands;++b)if(peak[b]>1e-5)s+=f.flux[b]/peak[b];x.push_back(s/bands);}
 double max=*std::max_element(x.begin(),x.end());if(max<1e-4)return e;
 auto radius=std::max<std::size_t>(1,static_cast<std::size_t>(.035*rate/hop));
 for(std::size_t i=1;i+1<x.size();++i){if(x[i]<.12*max||x[i]<=x[i-1]||x[i]<x[i+1])continue;
  bool best=true;for(std::size_t j=i>radius?i-radius:0;j<std::min(x.size(),i+radius+1);++j)if(x[j]>x[i]||(x[j]==x[i]&&j<i)){best=false;break;}
  if(best)e.push_back({r.frames[i].center,x[i],r.frames[i].flux});
 }return e;
}
} // namespace
