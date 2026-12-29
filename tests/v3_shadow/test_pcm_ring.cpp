#include "rhythm_features.hpp"
#include <chrono>
#include <cstring>
#include <deque>
#include <iostream>
using namespace smart_tempo::rhythm_r1;
namespace {
// Frozen test-only R1 Extractor body: source 7f2c0ef49f4ed78576a9ce4d65d647a34a21fb43,
// rhythm_features.hpp blob baed0d6f0da2b695bd8885c3f9c232dff849fc58.
// Extracted verbatim except class/constructor name. Shared FftPlan and geometry
// are unchanged by R2. Never available to the native product.
class ReferenceExtractor {
 Features out_; std::deque<std::array<float,8>> pcm_; std::vector<double> prev_,win_; Frame start_=0,next_=0; bool active_=false,finished_=false,failed_=false,have_prev_=false,busy_=false; std::size_t limit_;
 // Bounded scratch storage reused across windows and channels.
 std::optional<FftPlan> plan_;std::vector<std::complex<double>> work_;std::vector<double> mag_;
 std::vector<std::size_t> band_;std::array<unsigned,bands> counts_{};
 void emit(WorkPoll& poll){
  const auto n=out_.fft_size;auto& a=work_;auto& mag=mag_;std::fill(mag.begin(),mag.end(),0.);double energy=0;
  for(unsigned c=0;c<out_.channels;++c){poll.check();for(std::size_t i=0;i<n;++i){double v=pcm_[i][c];energy+=v*v;a[i]=v*win_[i];}plan_->apply(a);poll.check();for(std::size_t k=1;k<mag.size();++k)mag[k]+=std::norm(a[k]);}
  Feature f{};f.center=checked_add(start_,n/2);f.rms=std::sqrt(energy/(n*out_.channels));
  for(std::size_t k=1;k<mag.size();++k){auto b=band_[k];double v=std::log1p(100*std::sqrt(mag[k]/out_.channels)/n);if(have_prev_)f.flux[b]+=std::max(0.0,v-prev_[k]);prev_[k]=v;}
  for(std::size_t b=0;b<bands;++b)if(counts_[b])f.flux[b]/=counts_[b];
  have_prev_=true;
  if(limit_==0)throw std::length_error("feature budget exhausted");
  --limit_;out_.runs.back().frames.push_back(f);
  for(std::size_t i=0;i<out_.hop;++i){pcm_.pop_front();}start_=checked_add(start_,out_.hop);
 }
 public:
 ReferenceExtractor(std::uint32_t rate,unsigned channels,std::size_t max_features=360000):out_{rate,channels,0,0,0,{}},limit_(max_features){
  if(rate<8000||rate>192000||channels<1||channels>8||!max_features)throw std::invalid_argument("PCM configuration");
  const auto geometry=feature_geometry(rate);const auto n=geometry.fft_size;out_.fft_size=n;out_.hop=geometry.hop;prev_.resize(n/2+1);win_.resize(n);for(std::size_t i=0;i<n;++i)win_[i]=.5-.5*std::cos(2*pi*i/(n-1));
  plan_.emplace(n);work_.resize(n);mag_.resize(n/2+1);band_.resize(n/2+1);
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
  if(!active_||first!=next_){if(out_.runs.size()>=4096)throw std::length_error("run budget exhausted");pcm_.clear();have_prev_=false;start_=first;out_.runs.push_back({{first,end},{}});active_=true;}
  else out_.runs.back().decoded.end=end;
  out_.read_frames=checked_add(out_.read_frames,count);next_=end;
  for(std::size_t i=0;i<count;++i){poll.tick();std::array<float,8> f{};for(unsigned c=0;c<out_.channels;++c)f[c]=interleaved[i*out_.channels+c];pcm_.push_back(f);if(pcm_.size()==out_.fft_size)emit(poll);}
  poll.check();busy_=false;
  }catch(...){busy_=false;failed_=true;throw;}
 }
 Features finish(){if(finished_||failed_||busy_)throw std::logic_error("extractor closed or busy");finished_=true;return std::move(out_);}
};

unsigned passed=0;
void check(bool v,const char* s){if(!v)throw std::runtime_error(s);++passed;}
bool bits(double a,double b){return std::memcmp(&a,&b,sizeof(double))==0;}
bool equal_features(const Features& a,const Features& b){
 if(a.rate!=b.rate||a.channels!=b.channels||a.fft_size!=b.fft_size||a.hop!=b.hop||a.read_frames!=b.read_frames||a.runs.size()!=b.runs.size())return false;
 for(std::size_t i=0;i<a.runs.size();++i){const auto& x=a.runs[i];const auto& y=b.runs[i];
  if(x.decoded.begin!=y.decoded.begin||x.decoded.end!=y.decoded.end||x.frames.size()!=y.frames.size())return false;
  for(std::size_t j=0;j<x.frames.size();++j){const auto& u=x.frames[j];const auto& v=y.frames[j];if(u.center!=v.center||!bits(u.rms,v.rms))return false;
   for(unsigned k=0;k<bands;++k)if(!bits(u.flux[k],v.flux[k]))return false;}
 }
 return true;
}
struct Case{const char* name;unsigned rate,channels,seconds;std::uint64_t mask;};
std::vector<float> signal(const Case& c){
 const auto frames=std::size_t(c.rate)*c.seconds;
 std::vector<float> pcm(frames*c.channels);
 auto grid=[&](unsigned step,unsigned frequency,unsigned offset){
  for(std::size_t pos=offset;pos<frames;pos+=step)for(unsigned j=0;j<c.rate/100&&pos+j<frames;++j){
   const auto wave=float(.22*(1.-double(j)/(c.rate/100))*std::sin(2*pi*frequency*j/c.rate));
   for(unsigned ch=0;ch<c.channels;++ch)pcm[(pos+j)*c.channels+ch]+=wave*float(ch+1)/float(c.channels);
  }
 };
 grid(c.rate/6,270,c.rate/10);grid(c.rate/2,1250,c.rate/10+c.rate/20);
 return pcm;
}

using Clock=std::chrono::steady_clock;
struct PcmRingTimingObservation {Features features;std::uint64_t us,calls;};
template<class T> PcmRingTimingObservation measured(const Case& c,const std::vector<float>& pcm){
 const auto start=Clock::now();std::uint64_t calls=0;
 T ex(c.rate,c.channels);const auto frames=pcm.size()/c.channels;
 for(std::size_t i=0;i<frames;){const auto count=std::min<std::size_t>(4096,frames-i);ex.push(i,pcm.data()+i*c.channels,count,[&]{++calls;});i+=count;}
 auto f=ex.finish();const auto us=std::chrono::duration_cast<std::chrono::microseconds>(Clock::now()-start).count();
 return {std::move(f),static_cast<std::uint64_t>(us),calls};
}
}
int main(){try{
 for(unsigned sr:{8000u,11025u,16000u,22050u,44100u,48000u,96000u,192000u})for(unsigned ch=1;ch<=8;++ch){
  const auto g=feature_geometry(sr);const auto n=g.fft_size+g.hop*5+1;std::vector<float> pcm(n*ch);std::uint32_t seed=1234567;
  for(auto& x:pcm){seed=1664525u*seed+1013904223u;x=float(int(seed>>16)-32768)/65536.f;}
  Extractor ring(sr,ch);ReferenceExtractor old(sr,ch);unsigned a=0,b=0;
  auto push=[&](Frame start,std::size_t offset,std::size_t count){ring.push(start,pcm.data()+offset*ch,count,[&]{++a;});old.push(start,pcm.data()+offset*ch,count,[&]{++b;});};
  // Exercise an exact first window, a wrap, an incomplete trailing window,
  // then gaps including a run too short to emit; never consume stale data.
  push(17,0,g.fft_size);push(17+g.fft_size,g.fft_size,n-g.fft_size);
  push(17+n+7,0,1);
  const Frame start=17+n+20;
  for(std::size_t i=0;i<n;){const auto count=std::min<std::size_t>(g.hop+1,n-i);push(start+i,i,count);i+=count;}
  auto x=ring.finish(),y=old.finish();
  check(equal_features(x,y),"R1 original parity at every rate/channel count, wrap and gaps");
  check(a==b&&a>0&&x.runs.size()==3&&x.runs[1].frames.empty(),"checkpoint cadence and short-run geometry unchanged");
 }
 // Same process, same original/candidate PCM, flags and chunk size. Three
 // paired observations per case, alternating execution order. No speed gate.
 for(const Case c:{Case{"dense_90s",16000,1,90,4},Case{"stereo_24s",48000,2,24,3},Case{"hires_2s",192000,8,2,255}}){
  const auto pcm=signal(c);
  for(unsigned round=0;round<3;++round){
   std::optional<PcmRingTimingObservation> old,ring;
   if(round%2==0){old=measured<ReferenceExtractor>(c,pcm);ring=measured<Extractor>(c,pcm);}
   else{ring=measured<Extractor>(c,pcm);old=measured<ReferenceExtractor>(c,pcm);}
   check(equal_features(old->features,ring->features),"paired full workload feature bit parity");
   const auto count=ring->features.runs.at(0).frames.size();
   check(count==complete_feature_count(pcm.size()/c.channels,feature_geometry(c.rate))&&old->calls==ring->calls&&ring->calls>0,"paired exact feature count and checkpoints");
   std::cout<<"RING "<<c.name<<' '<<round<<' '<<count<<' '<<ring->calls<<' '<<old->us<<' '<<ring->us<<'\n';
  }
 }
 std::cout<<"TOTAL "<<passed<<" PASS\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
