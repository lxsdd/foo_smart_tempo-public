#include "rhythm_shadow.hpp"
#include <cstring>
#include <iostream>
#include <type_traits>
using namespace smart_tempo::rhythm_r5f;
namespace {
unsigned passed=0,failed=0;
void check(bool ok,const char* label){ok?++passed:++failed;if(!ok)std::cerr<<"FAIL "<<label<<'\n';}
struct Cancelled{};
template<class F> bool closed(F f){try{f();}catch(const std::logic_error&){return true;}return false;}
bool same(const Features& a,const Features& b){
 if(a.rate!=b.rate||a.channels!=b.channels||a.fft_size!=b.fft_size||a.hop!=b.hop||a.read_frames!=b.read_frames||a.runs.size()!=b.runs.size())return false;
 for(std::size_t i=0;i<a.runs.size();++i){const auto& x=a.runs[i];const auto& y=b.runs[i];
  if(x.decoded.begin!=y.decoded.begin||x.decoded.end!=y.decoded.end||x.frames.size()!=y.frames.size())return false;
  for(std::size_t j=0;j<x.frames.size();++j){const auto& u=x.frames[j];const auto& v=y.frames[j];if(u.center!=v.center||std::memcmp(&u.rms,&v.rms,sizeof(double))||std::memcmp(u.flux.data(),v.flux.data(),bands*sizeof(double)))return false;}
 }return true;
}
std::vector<float> signal(std::size_t frames,unsigned channels){std::vector<float> v(frames*channels);std::uint32_t seed=1234567;for(auto& x:v){seed=1664525u*seed+1013904223u;x=float(int(seed>>16)-32768)/65536.f;}return v;}
}
int main(){try{
 check(std::is_constructible_v<WorkPoll,const Checkpoint&>,"named callback remains supported");
 check(!std::is_constructible_v<WorkPoll,Checkpoint&&>,"temporary callback rejected");
 check(!std::is_constructible_v<WorkPoll,const Checkpoint&&>,"const temporary callback rejected");
 for(unsigned rate:{8000u,44100u,192000u})for(unsigned ch:{1u,2u,8u}){
  const std::size_t n=rate/20+37;auto pcm=signal(n,ch);Extractor a(rate,ch),b(rate,ch);unsigned calls=0;
  a.push(17,pcm.data(),n);a.push(n+100,pcm.data(),n);
  for(std::size_t off=0;off<n;){const auto k=std::min<std::size_t>(137,n-off);b.push(17+off,pcm.data()+off*ch,k,[&]{++calls;});off+=k;}
  b.push(n+100,pcm.data(),n,[&]{++calls;});
  check(calls>2&&same(a.finish(),b.finish()),"checkpointed irregular chunks and gaps preserve all feature bits");
 }
 constexpr std::size_t n=4096;constexpr unsigned ch=8;auto pcm=signal(n,ch);
 unsigned total=0;Extractor base(8000,ch);base.push(0,pcm.data(),n,[&]{++total;});const auto want=base.finish();
 // 1 initial check, 128 sample-validation quanta, then ingestion and
 // per-channel FFT boundary checks. Cancel at the first, validation,
 // first channel, later channel, and final successful-return boundary.
 check(total>140,"inner work and final boundary poll");
 for(unsigned at:{1u,2u,130u,131u,140u,total}){
  Extractor e(8000,ch);unsigned calls=0;bool caught=false;try{e.push(0,pcm.data(),n,[&]{if(++calls==at)throw Cancelled{};});}catch(const Cancelled&){caught=true;}
  check(caught&&calls==at,"cancel at actual PCM/FFT work boundary");
  check(closed([&]{(void)e.finish();})&&closed([&]{e.push(0,pcm.data(),1);}),"cancelled extractor cannot publish or resume");
 }
 Extractor reentrant(8000,ch);bool first=true;unsigned denied=0;
 reentrant.push(0,pcm.data(),n,[&]{if(first){first=false;denied+=unsigned(closed([&]{reentrant.push(0,pcm.data(),1);}));denied+=unsigned(closed([&]{(void)reentrant.finish();}));}});
 check(denied==2&&same(want,reentrant.finish()),"reentrant extractor operations rejected without corrupting outer result");
 unsigned calls=0;ShadowSession cancelled(8000,ch,n,[&]{if(++calls==4)throw Cancelled{};});
 bool caught=false;try{cancelled.push(0,pcm.data(),n);}catch(const Cancelled&){caught=true;}
 check(caught&&calls==4,"shadow session forwards cancellation into extractor");
 check(closed([&]{(void)cancelled.finish();})&&closed([&]{cancelled.push(0,pcm.data(),1);}),"cancelled shadow cannot publish or resume");
 // A short complete silent session has no candidate; reentrant entry must
 // not admit a second block or expose an incomplete result.
 std::vector<float> silence(8000);ShadowSession* ptr=nullptr;first=true;denied=0;
 ShadowSession session(8000,1,silence.size(),[&]{if(first){first=false;denied+=unsigned(closed([&]{ptr->push(0,silence.data(),1);}));denied+=unsigned(closed([&]{(void)ptr->finish();}));}});ptr=&session;
 session.push(0,silence.data(),silence.size());auto result=session.finish();
 check(denied==2&&result.complete&&result.decoded==silence.size()&&!result.decision.source,"shadow callback reentry denied; exact complete silent result");
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}catch(...){std::cerr<<"ERROR unexpected cancellation\n";return 3;}}
