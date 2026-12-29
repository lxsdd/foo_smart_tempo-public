#include "rhythm_host_receipt.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r6c;
using smart_tempo::rhythm_subdivision::Shape;
using smart_tempo::rhythm_subdivision::subdivision_profiles;
unsigned passed=0,failed=0;
void check(bool v,const char* s){std::cout<<(v?"PASS ":"FAIL ")<<s<<'\n';v?++passed:++failed;}
std::vector<float> make_pcm(unsigned sr,unsigned mode){
 std::vector<float> pcm(sr*24);
 auto click=[&](double t,double amp){auto at=std::size_t(std::llround(t*sr));for(unsigned j=0;j<100&&at+j<pcm.size();++j)pcm[at+j]+=float(amp*std::exp(-double(j)/40)*std::sin(2*pi*730*j/sr));};
 for(unsigned i=0;i<39;++i){double t=.2+.6*i;click(t,.7);
  if(mode==0)click(t+.3,.35);
  if(mode==1)click(t+.4,.35);
  if(mode==2)click(t+.2,.35);
  if(mode==4){click(t+.2,.35);click(t+.4,.35);}
  if(mode==5)click(t+(i<20?.3:.4),.35);
 }
 return pcm;
}
CapturedShadow capture_pcm(unsigned sr,const std::vector<float>& pcm,std::size_t chunk){
 Sha256 hash;update_pcm(hash,pcm.data(),pcm.size());CaptureContract c{{sr,1,4},pcm.size(),hash.finish()};std::size_t pos=0;
 return capture([&]()->Block<float>{if(pos==pcm.size())return {PullKind::eof,{},nullptr,0};auto n=std::min(chunk,pcm.size()-pos);auto p=pcm.data()+pos;pos+=n;return {PullKind::data,c.format,p,n};},c);
}
int main(){try{
 for(unsigned sr:{8000u,16000u})for(unsigned mode=0;mode<6;++mode){
  auto pcm=make_pcm(sr,mode);auto c=capture_pcm(sr,pcm,4096);const auto& r=c.data().rhythm;const auto& v=r.views.at(4);
  const auto profiles=subdivision_profiles(v,sr);bool provenance=true,found=false,recognized=false;
  for(const auto& row:profiles){const auto& p=v.global.pulses.at(row.index);provenance=provenance&&p.id==row.id&&p.bpm==row.bpm;
   if(std::abs(row.bpm-100)<1.){found=true;const Shape expected=mode==0?Shape::straight_binary:mode==1?Shape::late_binary:mode==2?Shape::early_binary:Shape::unresolved;
    if(row.timing.shape==expected)recognized=true;
    if(mode>=3&&row.timing.shape!=Shape::unresolved)provenance=false;
   }
  }
  check(provenance,"raw PCM profiles preserve measured candidate identity and negative controls");
  check(found&&recognized,"raw PCM actual 100 BPM candidate exposes expected subdivision timing");
  std::ostringstream o;o.imbue(std::locale::classic());subdivision_json(o,r);
  const auto record=host_result_json(c);check(record.find("\"subdivision_evidence\":"+o.str())!=std::string::npos,"complete actual capture contains subdivision evidence");
  check(record.find("\"write_enabled\":false")!=std::string::npos,"no writer or scalar override");
  if(sr==8000&&mode==1){auto c2=capture_pcm(sr,pcm,997);std::ostringstream o2;o2.imbue(std::locale::classic());subdivision_json(o2,c2.data().rhythm);
   check(o.str()==o2.str()&&c.data().rhythm.decision.source==c2.data().rhythm.decision.source,"PCM chunk partition preserves subdivision and original decision");}
 }
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
