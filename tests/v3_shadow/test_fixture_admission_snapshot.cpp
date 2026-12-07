#include "fixture_admission.hpp"
#include <iostream>
#include <sstream>
using namespace smart_tempo::rhythm_r8a;
int main(){try{
 unsigned pass=0,fail=0;auto check=[&](bool ok,const char* name){ok?++pass:++fail;std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';};
 constexpr unsigned frames=4101,channels=2,rate=16000;
 std::string wav="RIFF";auto word=[&](unsigned x,unsigned n){for(unsigned j=0;j<n;++j)wav+=char((x>>(8*j))&255);};
 word(36+frames*channels*2,4);wav+="WAVEfmt ";word(16,4);word(1,2);word(channels,2);word(rate,4);word(rate*channels*2,4);word(channels*2,2);word(16,2);wav+="data";word(frames*channels*2,4);
 for(unsigned i=0;i<frames*channels;++i)word(unsigned(int((i*7919)%65536)-32768),2);
 const FixtureSpec approved{rate,channels,frames,"fdb283e06e1ffb63fb3002b36026ca055b819f366e1de43d2b55b976a6ae4885","99cdd60966a64379ba5f00da34b9ae190a9005e344b407edf025b818d416a2e2"};
 auto same=[&](const Admission& a){return a.frames==frames&&a.bytes==wav.size()&&a.wav_sha256==approved.wav_sha256&&a.pcm_sha256==approved.pcm_sha256;};
 std::istringstream input(wav);unsigned calls=0;check(same(admit(input,approved,[&]{++calls;}))&&calls==6,"original independent carrier and PCM fingerprints");
 for(unsigned at:{1u,2u,3u,4u,5u})for(bool pcm:{false,true}){
  auto request=approved;if(pcm)request.pcm_sha256=std::string(64,'0');else request.wav_sha256=std::string(64,'0');std::istringstream in(wav);unsigned seen=0;bool rejected=false;
  try{(void)admit(in,request,[&]{if(++seen==at)request=approved;});}catch(const std::invalid_argument&){rejected=true;}
  check(rejected&&seen>=at,"callback cannot repair mismatching admitted digest");
 }
 for(unsigned at=1;at<=calls;++at){auto request=approved;std::istringstream in(wav);unsigned seen=0;bool preserved=false;
  try{preserved=same(admit(in,request,[&]{if(++seen==at){request.rate=8000;request.frames=frames+17;request.wav_sha256=std::string(64,'f');request.pcm_sha256=std::string(64,'f');}}));}catch(const std::invalid_argument&){}
  check(preserved&&seen==calls,"valid carrier preserves admitted identity across every callback");
 }
 auto malformed=approved;malformed.channels=0;std::istringstream bad(wav);bool rejected=false;unsigned seen=0;try{(void)admit(bad,malformed,[&]{++seen;malformed=approved;});}catch(const std::invalid_argument&){rejected=true;}
 check(rejected&&seen==0,"invalid geometry rejected before callback");
 struct Cancelled{};for(unsigned at=1;at<=calls;++at){std::istringstream in(wav);seen=0;bool stopped=false;try{(void)admit(in,approved,[&]{if(++seen==at)throw Cancelled{};});}catch(const Cancelled&){stopped=true;}check(stopped&&seen==at,"original cancellation at every admission boundary");}
 std::cout<<"TOTAL "<<pass<<" PASS / "<<fail<<" FAIL\n";return fail?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
