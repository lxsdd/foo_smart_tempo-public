#include "rhythm_host_receipt.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r6c;
unsigned passed=0,failed=0;
void check(bool ok,const char* name){std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';ok?++passed:++failed;}
const Accent* profile(const Hierarchy& h,Identity id,unsigned cycle){auto it=std::find_if(h.accents.begin(),h.accents.end(),[&](const Accent& a){return a.source==id&&a.cycle==cycle;});return it==h.accents.end()?nullptr:&*it;}
int main(){try{
 constexpr unsigned rate=16000;
 Member slow{0,{1,2},60,.9,true,{}},mid{6,{49153,3},120,.9,false,{}},fast{7,{57345,2},240,.9,true,{}};
 FeatureRun raw{{0,rate*16},{}};
 for(unsigned i=0;i<64;++i){Frame t=2000+4000*i;fast.matched.push_back(t);if(i%2==0)mid.matched.push_back(t);if(i%4==0)slow.matched.push_back(t);Feature x{};x.center=t;x.flux[0]=std::array<double,4>{1,.6,.2,.6}[i%4];raw.frames.push_back(x);}
 Fusion f;f.status=Track::Status::ambiguous;f.reason="unresolved_metric_hierarchy";f.decision_witnesses={slow.id,mid.id,fast.id};f.families={{slow,{slow}},{mid,{mid}},{fast,{fast}}};
 const std::vector<View> views(1);auto h=hierarchy(f,views,raw,rate);auto s2=profile(h,slow.id,2),m2=profile(h,mid.id,2),f2=profile(h,fast.id,2),f4=profile(h,fast.id,4);
 check(s2&&s2->observed_flat&&s2->cycles==8&&s2->accents.empty(),"fully observed slow grid has explicit flat evidence");
 check(m2&&!m2->observed_flat&&m2->r2>.99,"measured middle grid alternates");check(f2&&!f2->observed_flat&&f2->r2<.2,"fast pair does not predict");check(f4&&!f4->observed_flat&&f4->r2>.99,"fast four-beat profile predicts");
 auto p=metric_preference(f,h,rate);check(p.source==std::optional<Identity>(mid.id)&&p.bpm==120&&p.witnesses==f.decision_witnesses,"actual profile path retains measured middle preference");check(!f.source&&f.status==Track::Status::ambiguous,"terminal hold unchanged");
 auto assessment=assess_metric(f,raw,rate);check(assessment&&assessment->profiles.size()==4&&assessment->preference.source==std::optional<Identity>(mid.id),"bounded witness assessment");validate_metric_assessment(assessment,f,rate);check(true,"valid metric ledger replay");
 std::ostringstream json;metric_evidence_json(json,assessment,f,rate);check(json.str().find("\"observed_flat\":true,\"phase\":null,\"r2\":null,\"contrast\":null")!=std::string::npos,"flat JSON does not invent R2 or phase");check(json.str().find("\"preference_source\":[49153,3],\"preference_bpm\":120")!=std::string::npos,"exact preference source JSON");
 auto reject=[&](auto edit,const char* name){auto changed=assessment;edit(changed);bool failed=false;try{validate_metric_assessment(changed,f,rate);}catch(const std::invalid_argument&){failed=true;}check(failed,name);};
 reject([](auto& a){a.reset();},"missing metric gate ledger");reject([](auto& a){std::swap(a->witnesses[0],a->witnesses[1]);},"witness order");reject([](auto& a){a->profiles[0].source.serial++;},"foreign profile identity");reject([](auto& a){a->profiles.pop_back();},"dropped positive profile with retained preference");reject([](auto& a){a->profiles[0].cycle_starts[0]++;},"fabricated cycle start");reject([](auto& a){a->profiles[1].accents[0]+=8000;},"wrong observed accent phase");reject([](auto& a){a->profiles[0].r2=.1;},"flat cannot carry predictive R2");reject([](auto& a){a->profiles[0].accents.push_back(a->profiles[0].cycle_starts[0]);},"flat cannot carry accent phase");reject([](auto& a){a->profiles[0].cycle_starts.pop_back();--a->profiles[0].cycles;},"flat incomplete cycle ledger");reject([](auto& a){a->profiles[2].r2=std::numeric_limits<double>::quiet_NaN();},"nonfinite evidence");reject([&](auto& a){a->preference.source=fast.id;},"preference source substitution");reject([](auto& a){a->preference.bpm+=.01;},"preference BPM substitution");reject([](auto& a){a->preference.reason="invented";},"preference reason substitution");
 reject([](auto& a){std::swap(a->profiles[1],a->profiles[2]);},"metric profile generation order preserved");
 reject([](auto& a){a->profiles[1].contrast=3.;},"impossible two-phase normalized contrast");
 unsigned calls=0;validate_metric_assessment(assessment,f,rate,[&]{++calls;});check(calls>4,"shared metric witness validation checkpoints");
 struct Cancelled{};unsigned seen=0;bool stopped=false;try{validate_metric_assessment(assessment,f,rate,[&]{if(++seen==calls)throw Cancelled{};});}catch(const Cancelled&){stopped=true;}check(stopped&&seen==calls,"metric witness final cancellation");validate_metric_assessment(assessment,f,rate);
 auto noteligible=f;noteligible.reason="coexisting_noninteger_pulses";check(!assess_metric(noteligible,raw,rate),"polyrhythm conflict has no metric assessment");noteligible=f;noteligible.conflicts.push_back({slow.id,fast.id,0});check(!assess_metric(noteligible,raw,rate),"explicit conflict cannot use metric assessment");
 auto missing=raw;missing.frames.erase(missing.frames.begin()+8);h=hierarchy(f,views,missing,rate);check(!profile(h,slow.id,2),"missing complete slow context not negative evidence");check(!metric_preference(f,h,rate).source,"missing negative evidence preserves hold");
 auto silent=raw;for(auto& x:silent.frames)x.flux={};h=hierarchy(f,views,silent,rate);check(h.accents.empty()&&!metric_preference(f,h,rate).source,"silence is not observed flat accent evidence");
 auto flat=raw;for(auto& x:flat.frames)x.flux[0]=1;h=hierarchy(f,views,flat,rate);check(profile(h,mid.id,2)&&profile(h,mid.id,2)->observed_flat,"uniform middle grid explicitly flat");check(!metric_preference(f,h,rate).source,"flat grids cannot manufacture preference");check(accent_profiles(mid,flat,rate).empty(),"legacy nonflat-only API unchanged");
 h=hierarchy(f,views,raw,rate);auto wrong=h;for(auto& a:wrong.accents)if(a.source==mid.id&&a.cycle==2)a.observed_flat=true;check(!metric_preference(f,wrong,rate).source,"flat cannot be positive witness");
 // Actual PCM and original full-view candidates, then full eight-view fusion.
 // No expected BPM enters the analyzer, fusion or hierarchy.
 for(unsigned sr:{8000u,16000u}){
  Extractor ex(sr,1);std::vector<float> pcm(sr*16);for(unsigned n=0;n<32;++n){auto at=sr/10+n*sr/2;for(unsigned j=0;j<100&&at+j<pcm.size();++j)pcm[at+j]=float(.5*std::exp(-double(j)/40)*std::sin(2*pi*730*j/sr));}
  ex.push(0,pcm.data(),pcm.size());auto features=ex.finish();auto robust=suppress_background(features);std::vector<View> v;for(unsigned i=0;i<8;++i)v.push_back(analyze_view(i<4?robust.features:features,i));auto fusion=fuse(v,sr);auto measured=hierarchy(fusion,v,features.runs[0],sr);validate_fusion(fusion,v,sr);
  // The actual isolated capture uses the same full analysis and metric gate.
  Sha256 digest;update_pcm(digest,pcm.data(),pcm.size());CaptureContract contract{{sr,1,4},pcm.size(),digest.finish()};bool sent=false;auto captured=capture([&]()->Block<float>{if(sent)return {PullKind::eof,{},nullptr,0};sent=true;return {PullKind::data,contract.format,pcm.data(),pcm.size()};},contract);auto record=host_result_json(captured);
  check(captured.data().rhythm.decision.source==fusion.source&&captured.data().rhythm.decision.bpm==fusion.bpm&&!captured.data().rhythm.metric,"actual capture keeps stable decision and no metric gate");check(record.find("\"metric_evidence\":null")!=std::string::npos&&record.find("\"write_enabled\":false")!=std::string::npos,"capture serializes null diagnostic and no-write");
  check(fusion.source&&fusion.status==Track::Status::stable&&std::abs(fusion.bpm-120)<1,"actual eight-view PCM stable result preserved");check(!measured.accents.empty(),"actual eight-view acoustic evidence available");
  bool witnessed=true;for(const auto& a:measured.accents){auto member=std::find_if(fusion.families.begin(),fusion.families.end(),[&](const Family& fam){return std::any_of(fam.members.begin(),fam.members.end(),[&](const Member& m){return m.id==a.source&&std::all_of(a.accents.begin(),a.accents.end(),[&](Frame t){return std::binary_search(m.matched.begin(),m.matched.end(),t);});});});witnessed=witnessed&&member!=fusion.families.end();}check(witnessed,"actual profiles bind exact measured source");check(!metric_preference(fusion,measured,sr).source,"already stable fusion not replaced");
 }
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
