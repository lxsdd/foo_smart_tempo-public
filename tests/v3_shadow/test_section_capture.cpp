// Simulate the empty Windows SDK near macro before the complete engine/receipt include closure.
#define near
#include "rhythm_host_receipt.hpp"
#ifndef near
#error "Engine must not remove the caller SDK near macro"
#endif
#include <iostream>
using namespace smart_tempo::rhythm_r6c;
unsigned passed=0,failed=0;
void check(bool v,const char* s){std::cout<<(v?"PASS ":"FAIL ")<<s<<'\n';v?++passed:++failed;}
std::vector<float> make_pcm(unsigned sr,unsigned mode){std::vector<float> pcm(sr*24);if(mode==5)return pcm;double t=.2;while(t<24){auto p=std::size_t(std::llround(t*sr));double hz=mode==1&&t>=12?2200:240;double amp=mode==2&&t>=12?.15:.6;for(unsigned j=0;j<100&&p+j<pcm.size();++j)pcm[p+j]=float(amp*std::exp(-double(j)/40)*std::sin(2*pi*hz*j/sr));t+=mode==3&&t>=12?1./3:mode==4&&t>=12?1.:.5;}return pcm;}
CapturedShadow capture_pcm(unsigned sr,const std::vector<float>& pcm,std::size_t chunk){Sha256 hash;update_pcm(hash,pcm.data(),pcm.size());CaptureContract c{{sr,1,4},pcm.size(),hash.finish()};std::size_t pos=0;return capture([&]()->Block<float>{if(pos==pcm.size())return {PullKind::eof,{},nullptr,0};auto n=std::min(chunk,pcm.size()-pos);auto p=pcm.data()+pos;pos+=n;return {PullKind::data,c.format,p,n};},c);}
std::string section_json(const ShadowResult& r){std::ostringstream o;o.imbue(std::locale::classic());section_context_json(o,r.sections,r.views.at(4),r.rate);return o.str();}
int main(int argc,char** argv){try{
 for(unsigned sr:{8000u,16000u})for(unsigned mode=0;mode<6;++mode){auto pcm=make_pcm(sr,mode);auto c=capture_pcm(sr,pcm,4096);const auto& r=c.data().rhythm;
  check(c.data().eof_observed&&r.complete&&r.views.size()==8&&c.data().frames==pcm.size()&&r.sections.size()==81,"actual complete eight-view PCM capture and section rows");
  auto evidence=section_json(r);auto record=host_result_json(c);check(record.find("\"section_context_evidence\":"+evidence)!=std::string::npos&&record.find("\"write_enabled\":false")!=std::string::npos,"actual receipt includes section context and no writer");
  const auto& v=r.views.at(4);auto intervals=section_intervals(v,sr);auto left=section_rate(intervals,{6*sr,12*sr}),right=section_rate(intervals,{12*sr,18*sr});auto rel=section_rate_relation(left,right);auto expected=mode<3?SectionRateRelation::similar:mode==3?SectionRateRelation::distinct:mode==4?SectionRateRelation::integer_related:SectionRateRelation::unresolved;check(rel==expected,"actual capture discriminates acoustic and selected-rate evidence");
  if(mode<3)check(r.decision.source&&std::abs(r.decision.bpm-120)<1,"stable actual terminal source preserved");
  if(mode==5)check(!r.decision.source&&intervals.empty()&&evidence.find("\"spectral_distance\":null")!=std::string::npos,"silence no terminal or structural claim");
  if(argc>1)std::cerr<<record;
  if(sr==8000&&mode==1){auto another=capture_pcm(sr,pcm,997);check(section_json(another.data().rhythm)==evidence&&another.data().rhythm.decision.source==r.decision.source&&another.data().pcm_sha256==c.data().pcm_sha256,"section evidence and decision invariant to chunking");
   auto bad=c.data();bad.rhythm.sections[0].nleft=0;bool rejected=false;try{(void)smart_tempo::rhythm_r6c::detail::host_result_data_json(bad);}catch(const std::invalid_argument&){rejected=true;}check(rejected,"invalid acoustic summary cannot publish complete receipt");
   rejected=false;try{(void)host_result_json(c,{},64);}catch(const std::exception&){rejected=true;}check(rejected,"complete host result cannot exceed configured receipt limit");
   unsigned calls=0;rejected=false;try{(void)host_result_json(c,[&]{if(++calls==2)throw std::runtime_error("receipt cancellation");});}catch(const std::runtime_error&){rejected=true;}check(rejected&&calls==2,"host result cancellation prevents delivery");
   check(host_result_json(c)==record,"budget and cancellation failures leave original capture unchanged");}
 }
 (void)argv;std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
