#include "rhythm_host_receipt.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r6c;
unsigned passed=0,failed=0;
void check(bool ok,const char* name){std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';ok?++passed:++failed;}
std::vector<float> signal(unsigned sr,unsigned cycle,double weak=.25){std::vector<float> pcm(sr*20);for(unsigned n=0;n<80;++n){auto at=sr/10+n*sr/4;double amp=n%cycle==0?.75:weak;for(unsigned j=0;j<100&&at+j<pcm.size();++j)pcm[at+j]=float(amp*std::exp(-double(j)/40)*std::sin(2*pi*730*j/sr));}return pcm;}
CapturedShadow run(unsigned rate,const std::vector<float>& pcm,std::size_t chunk){Sha256 hash;update_pcm(hash,pcm.data(),pcm.size());CaptureContract c{{rate,1,4},pcm.size(),hash.finish()};std::size_t pos=0;return capture([&]()->Block<float>{if(pos==pcm.size())return {PullKind::eof,{},nullptr,0};auto n=std::min(chunk,pcm.size()-pos);auto p=pcm.data()+pos;pos+=n;return {PullKind::data,c.format,p,n};},c);}
std::string evidence(const ShadowResult& r){std::ostringstream o;slower_metric_json(o,r);return o.str();}
int main(){try{
 for(unsigned sr:{8000u,16000u})for(unsigned cycle:{1u,2u,3u,4u}){
  auto pcm=signal(sr,cycle);auto x=run(sr,pcm,pcm.size());const auto& r=x.data().rhythm;
  check(r.complete&&r.views.size()==8&&r.decision.source&&r.decision.status==Track::Status::stable&&std::abs(r.decision.bpm-240)<1,"actual PCM retains terminal 240 BPM source");
  check(r.slower.size()==(cycle==1?0u:cycle==2?2u:1u),"actual PCM slower evidence cardinality");
  bool expected=cycle==1?r.slower.empty():std::any_of(r.slower.begin(),r.slower.end(),[&](const SlowerMetric& a){return a.ratio==cycle&&!a.shorter_pattern;});check(expected,"actual PCM recurring 2/3/4 accent level detected, flat excluded");
  bool exact=true;for(const auto& a:r.slower){const auto& pulses=r.views[4].global.pulses;auto p=std::find_if(pulses.begin(),pulses.end(),[&](const Pulse& q){return q.id==a.alternative;});exact=exact&&a.incumbent==*r.decision.source&&p!=pulses.end()&&std::abs(p->bpm-240./a.ratio)<1&&a.profile.source==a.incumbent;}check(exact,"both candidates originate from actual measured boards");
  check(cycle!=2||std::any_of(r.slower.begin(),r.slower.end(),[](const auto& a){return a.ratio==4&&a.shorter_pattern;}),"fourfold repetition flagged as correlated shorter pattern");
  auto record=host_result_json(x);check(record.find("\"slower_metric_evidence\":"+evidence(r))!=std::string::npos&&record.find("\"write_enabled\":false")!=std::string::npos,"separate serialized evidence, writer disabled");
 }
 auto pcm=signal(8000,2);auto x=run(8000,pcm,pcm.size()),y=run(8000,pcm,997);const auto& r=x.data().rhythm;check(evidence(r)==evidence(y.data().rhythm)&&r.decision.source==y.data().rhythm.decision.source,"chunk-invariant full diagnostic");
 auto weak=run(8000,signal(8000,2,.70),4096);check(weak.data().rhythm.slower.empty(),"weak contrast cannot assert slower accent evidence");
 auto reject=[&](auto edit,const char* name){auto bad=r;edit(bad);bool caught=false;try{(void)evidence(bad);}catch(const std::invalid_argument&){caught=true;}check(caught,name);};
 reject([](auto& z){z.slower[0].incumbent.serial++;},"foreign incumbent");
 reject([](auto& z){z.slower[0].alternative.serial=99999;},"foreign alternative");
 reject([](auto& z){z.slower[0].ratio=3;},"wrong ratio");
 reject([](auto& z){z.slower[1].ratio=0;},"zero divisor in later witness fails closed");
 reject([](auto& z){z.slower[0].shared_grid--;},"wrong grid support");
 reject([](auto& z){z.slower[0].shared_accents--;},"wrong accent support");
 reject([](auto& z){z.slower[1].shorter_pattern=false;},"false independent multiple");
 reject([](auto& z){z.slower[0].profile.r2=std::numeric_limits<double>::quiet_NaN();},"nonfinite score");
 reject([](auto& z){z.slower[0].profile.contrast=double(z.slower[0].ratio)+1.;},"impossible normalized accent contrast");
 reject([](auto& z){z.slower[0].profile.observed_flat=true;},"flat positive witness");
 reject([](auto& z){z.slower[0].profile.cycle_starts[0]++;},"fabricated cycle start");
 reject([](auto& z){z.slower[0].profile.phase^=1;},"wrong accent phase");
 reject([](auto& z){z.slower[0].profile.accents.pop_back();},"missing accent");
 reject([](auto& z){z.slower.push_back(z.slower[0]);},"duplicate witness");
 reject([](auto& z){std::reverse(z.slower.begin(),z.slower.end());},"source order mutation");
 reject([](auto& z){z.decision.status=Track::Status::ambiguous;},"held decision cannot carry stable diagnostic");
 // The slower branch is evaluated only for a stable incumbent. A matching
 // pulse at the wrong accent phase is not sufficient. Use actual measured
 // raw candidates and actual extracted features for this counterfactual.
 Extractor ex(8000,1);ex.push(0,pcm.data(),pcm.size());auto raw=ex.finish();auto bad=r.views;auto& pulses=bad[4].global.pulses;auto it=std::find_if(pulses.begin(),pulses.end(),[&](const Pulse& p){return p.id==r.slower[0].alternative;});const auto* base=selected(bad[r.decision.view]);std::vector<Frame> opposite;for(std::size_t i=1;i<base->matched.size();i+=2)opposite.push_back(base->matched[i]);
 bool observed=std::all_of(opposite.begin(),opposite.end(),[&](Frame t){return std::any_of(bad[4].global.onsets[0].begin(),bad[4].global.onsets[0].end(),[&](const Event& e){return e.frame==t;});});check(observed,"opposite phase uses real raw onsets");if(observed){it->matched=opposite;auto d=slower_metric(r.decision,bad,raw.runs[0],8000);check(std::none_of(d.begin(),d.end(),[](const auto& a){return a.ratio==2;}),"opposite accent phase rejected despite same measured tempo");}
 auto hold=r.decision;hold.source.reset();hold.status=Track::Status::ambiguous;check(slower_metric(hold,r.views,raw.runs[0],8000).empty(),"hold does not enter stable diagnostic");
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
