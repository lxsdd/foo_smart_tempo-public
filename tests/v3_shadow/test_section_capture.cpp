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
// Compare the actual emitted JSON number tokens with the immutable measured
// double values. The independent Python auditor compares decoded numbers
// exactly across the outer source ledger, terminal decision and nested board.
std::string number_token(double value,int precision){std::ostringstream o;o.imbue(std::locale::classic());o<<std::setprecision(precision)<<value;return o.str();}
std::string source_key(Identity id){return "\"id\":["+std::to_string(id.analysis)+","+std::to_string(id.serial)+"],\"bpm\":";}
bool exact_source_ledger(const std::string& record,const ShadowResult& r){
 const auto end=record.find("],\"write_enabled\":false");
 const auto start=record.find("\"sources\":[");
 if(start==std::string::npos||end==std::string::npos||start>=end)return false;
 const auto outer=record.substr(start,end-start);
 const auto nested=record.find("\"receipt\":",end);
 if(nested==std::string::npos)return false;
 const auto nested_end=record.find(",\"decision_evidence\":",nested);
 if(nested_end==std::string::npos)return false;
 const auto boards=record.substr(nested,nested_end-nested);
 for(const auto& v:r.views)for(const auto& p:v.global.pulses){
  const auto token=source_key(p.id)+number_token(p.bpm,17);
  if(outer.find(token+",\"view\":"+std::to_string(v.index)+",")==std::string::npos||
     boards.find(token+",\"matched\":")==std::string::npos)return false;
 }
 if(r.decision.source){
  const auto token=number_token(r.decision.bpm,17);
  if(record.substr(0,start).find("\"bpm\":"+token+",\"reason\":")==std::string::npos||
     boards.find("\"terminal_bpm\":"+token+",\"status\":")==std::string::npos)return false;
 }
 return true;
}
int main(int argc,char** argv){try{
 bool rounding_witness=false;
 for(unsigned sr:{8000u,16000u})for(unsigned mode=0;mode<6;++mode){auto pcm=make_pcm(sr,mode);auto c=capture_pcm(sr,pcm,4096);const auto& r=c.data().rhythm;
  check(c.data().eof_observed&&r.complete&&r.views.size()==8&&c.data().frames==pcm.size()&&r.sections.size()==81,"actual complete eight-view PCM capture and section rows");
  auto evidence=section_json(r);auto record=host_result_json(c);check(record.find("\"section_context_evidence\":"+evidence)!=std::string::npos&&record.find("\"write_enabled\":false")!=std::string::npos,"actual receipt includes section context and no writer");
  check(exact_source_ledger(record,r),"exact outer and nested measured BPM provenance");
  bool diagnostics=true;for(const auto& view:r.views){std::ostringstream o;o.imbue(std::locale::classic());o<<std::setprecision(17);tracking_diagnostics_json(o,view);diagnostics=diagnostics&&record.find("\"tracking_diagnostics\":"+o.str())!=std::string::npos;}
  check(diagnostics&&record.find("\"selected_evidence\":")!=std::string::npos,"actual eight-view first-gate and local evidence serialization");
  if(!rounding_witness){
   for(const auto& view:r.views)for(const auto& p:view.global.pulses){
    if(rounding_witness||number_token(p.bpm,12)==number_token(p.bpm,17))continue;
    auto rounded=record;const auto exact=source_key(p.id)+number_token(p.bpm,17)+",\"view\":"+std::to_string(view.index)+",";
    const auto at=rounded.find(exact);
    if(at==std::string::npos)throw std::runtime_error("missing precision witness");
    rounded.replace(at,exact.size(),source_key(p.id)+number_token(p.bpm,12)+",\"view\":"+std::to_string(view.index)+",");
    check(!exact_source_ledger(rounded,r),"reject old twelve-digit rounding of a real measured candidate");
    rounding_witness=true;
   }
  }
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
 check(rounding_witness,"actual PCM exercises nontrivial double precision");
 (void)argv;std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
