#include "rhythm_host_receipt.hpp"
#include <chrono>
#include <iostream>
using namespace smart_tempo::rhythm_r6c;
namespace {
using Clock=std::chrono::steady_clock;
using Microseconds=std::chrono::microseconds;
struct Cancelled{};
unsigned passed=0;
void check(bool v,const char* name){if(!v)throw std::runtime_error(name);++passed;}
struct WorkObservation{
 Clock::time_point start=Clock::now(),last=start;
 std::uint64_t calls=0,max_gap_us=0,elapsed_us=0;
 void mark(){const auto now=Clock::now();max_gap_us=std::max(max_gap_us,static_cast<std::uint64_t>(std::chrono::duration_cast<Microseconds>(now-last).count()));last=now;}
 void checkpoint(){++calls;mark();}
 void finish(){mark();elapsed_us=static_cast<std::uint64_t>(std::chrono::duration_cast<Microseconds>(last-start).count());}
};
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
CapturedShadow run(const std::vector<float>& pcm,const CaptureContract& c,std::size_t chunk,std::size_t budget,const Checkpoint& cp={}){
 std::size_t pos=0;return capture([&]()->Block<float>{
  if(pos==c.expected_frames)return {PullKind::eof,{},nullptr,0};
  const auto n=std::min(chunk,static_cast<std::size_t>(c.expected_frames)-pos);auto ptr=pcm.data()+pos*c.format.channels;pos+=n;
  return {PullKind::data,c.format,ptr,n};
 },c,cp,budget);
}
// Preserve all bytes except the two explicit decoder-block counters, which
// legitimately differ between equivalent PCM partitionings.
std::string normalize_blocks(std::string record,std::size_t count){
 const auto from=std::string("\"data_blocks\":")+std::to_string(count)+",";
 const std::string to="\"data_blocks\":0,";
 std::size_t pos=0;unsigned replaced=0;
 while((pos=record.find(from,pos))!=std::string::npos){record.replace(pos,from.size(),to);pos+=to.size();++replaced;}
 check(replaced==2,"exact two decoder count fields");return record;
}
template<class F> void reject_budget(F f){bool rejected=false;try{f();}catch(const std::length_error&){rejected=true;}check(rejected,"feature budget fail closed");}
}
int main(){try{
 for(unsigned sr:{8000u,11025u,16000u,22050u,44100u,48000u,96000u,192000u}){
  const auto g=feature_geometry(sr);const Frame n=g.fft_size,h=g.hop;
  check(complete_feature_count(n-1,g)==0&&complete_feature_count(n,g)==1&&complete_feature_count(n+h-1,g)==1&&complete_feature_count(n+h,g)==2,"exact FFT budget boundary");
  check(admit_complete_feature_budget(sr,n+h,2)==2,"exact fit admitted");
  reject_budget([&]{(void)admit_complete_feature_budget(sr,n+h,1);});
  reject_budget([&]{(void)admit_complete_feature_budget(sr,std::numeric_limits<Frame>::max(),1);});
  CaptureContract impossible{{sr,1,4},n+h,std::string(64,'a')};unsigned pulls=0,checks=0;
  reject_budget([&]{(void)capture([&]()->Block<float>{++pulls;return {PullKind::eof,{},nullptr,0};},impossible,[&]{++checks;},1);});
  check(!pulls&&!checks,"known impossible capture rejected before caller work");
 }
 for(const Case c: {Case{"dense_90s",16000,1,90,4},Case{"stereo_24s",48000,2,24,3},Case{"hires_2s",192000,8,2,255}}){
  const auto pcm=signal(c);const Frame frames=pcm.size()/c.channels;
  Sha256 digest;update_pcm(digest,pcm.data(),pcm.size());const CaptureContract contract{{c.rate,c.channels,c.mask},frames,digest.finish()};
  const auto budget=static_cast<std::size_t>(complete_feature_count(frames,feature_geometry(c.rate)));
  check(budget>1,"nontrivial complete feature budget");
  unsigned pulls=0,calls=0;
  reject_budget([&]{(void)capture([&]()->Block<float>{++pulls;return {PullKind::eof,{},nullptr,0};},contract,[&]{++calls;},budget-1);});
  check(!pulls&&!calls,"one-feature budget deficit rejected before pull");
  WorkObservation captured;
  auto a=run(pcm,contract,65537,budget,[&]{captured.checkpoint();});captured.finish();
  check(a.data().eof_observed&&a.data().rhythm.complete&&a.data().rhythm.views.size()==8&&a.data().frames==frames&&a.data().pcm_sha256==contract.expected_pcm_sha256,"complete physical PCM identity");
  check(a.data().data_blocks==(frames+65536)/65537&&captured.calls>0,"observed pulls and capture checkpoints");
  WorkObservation serialized;
  const auto record=host_result_json(a,[&]{serialized.checkpoint();});serialized.finish();
  check(!record.empty()&&record.size()<=receipt_byte_limit&&serialized.calls>0&&record.find("\"write_enabled\":false")!=std::string::npos,"complete bounded no-write research receipt");
  auto b=run(pcm,contract,997,budget);
  check(b.data().data_blocks==(frames+996)/997&&b.data().pcm_sha256==a.data().pcm_sha256,"second decoder partition matches source");
  check(normalize_blocks(record,a.data().data_blocks)==normalize_blocks(host_result_json(b),b.data().data_blocks),"all receipt bytes except decoder block counters identical");
  const auto exact=host_result_json(a,{},record.size());check(exact==record,"receipt exact byte budget");
  bool refused=false;try{(void)host_result_json(a,{},record.size()-1);}catch(const std::exception&){refused=true;}check(refused,"one-byte receipt deficit rejected");
  std::uint64_t seen=0;bool stopped=false;try{(void)host_result_json(a,[&]{if(++seen==serialized.calls)throw Cancelled{};});}catch(const Cancelled&){stopped=true;}
  check(stopped&&seen==serialized.calls,"late receipt cancellation");
  check(host_result_json(a)==record,"budget and cancellation preserve complete immutable capture");
  // Diagnostic observations only: current process wall clock, not a hard
  // deadline, native time, decoder time, benchmark comparison or RSS bound.
  std::cout<<"RESOURCE "<<c.name<<' '<<c.rate<<' '<<c.channels<<' '<<frames<<' '<<budget<<' '<<record.size()<<' '<<a.data().data_blocks<<' '<<captured.elapsed_us<<' '<<serialized.elapsed_us<<' '<<captured.max_gap_us<<' '<<serialized.max_gap_us<<' '<<captured.calls<<' '<<serialized.calls<<'\n';
 }
 std::cout<<"TOTAL "<<passed<<" PASS\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}catch(...){std::cerr<<"FAIL unexpected cancellation\n";return 1;}}
