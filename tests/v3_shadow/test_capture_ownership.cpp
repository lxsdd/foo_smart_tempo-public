#include "rhythm_host_receipt.hpp"
#include <iostream>
#include <type_traits>
using namespace smart_tempo::rhythm_r6c;
// These are API admission properties, not just successful runtime checks.
static_assert(!std::is_default_constructible_v<CapturedShadow>);
static_assert(!std::is_constructible_v<CapturedShadow,CapturedShadowData>);
static_assert(!std::is_copy_constructible_v<CapturedShadow>);
static_assert(std::is_nothrow_move_constructible_v<CapturedShadow>);
static_assert(std::is_same_v<decltype(std::declval<CapturedShadow&>().data()),const CapturedShadowData&>);
static_assert(!std::is_assignable_v<decltype((std::declval<CapturedShadow&>().data().rhythm.sections[0].level_log_ratio)),double>);
static_assert(std::is_same_v<decltype(std::declval<const CapturedShadow&>().snapshot()),std::shared_ptr<const CapturedShadowData>>);
static_assert(!std::is_invocable_v<decltype(&host_result_json),const CapturedShadowData&,const std::function<void()>&,std::size_t>);
static_assert(!std::is_invocable_v<decltype(&receipt_json),std::ostream&,const CapturedShadowData&>);
unsigned passed=0,failed=0;
void check(bool ok,const char* name){std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';ok?++passed:++failed;}
template<class F> void reject(F fn,const char* name){bool caught=false;try{fn();}catch(const std::invalid_argument&){caught=true;}check(caught,name);}
std::vector<float> signal(unsigned rate,unsigned seconds,bool accented){std::vector<float> pcm(rate*seconds);if(accented)for(unsigned n=0;n<seconds*4;++n){auto at=rate/10+n*rate/4;double amp=n%2?.25:.75;for(unsigned j=0;j<100&&at+j<pcm.size();++j)pcm[at+j]=float(amp*std::exp(-double(j)/40)*std::sin(2*pi*730*j/rate));}return pcm;}
CapturedShadow run(const std::vector<float>& pcm,unsigned rate,ResearchCapture research=ResearchCapture::disabled,std::size_t chunk=0){
 Sha256 hash;update_pcm(hash,pcm.data(),pcm.size());CaptureContract c{{rate,1,4},pcm.size(),hash.finish()};std::size_t pos=0;
 return capture([&]()->Block<float>{if(pos==pcm.size())return {PullKind::eof,{},nullptr,0};const auto n=std::min(chunk?chunk:pcm.size(),pcm.size()-pos);auto p=pcm.data()+pos;pos+=n;return {PullKind::data,c.format,p,n};},c,{},360000,research);
}
int main(){try{
 constexpr unsigned rate=8000;
 auto original=run(signal(rate,20,true),rate);const auto& data=original.data();const auto record=host_result_json(original);
 check(data.eof_observed&&data.rhythm.complete&&data.rhythm.decision.source&&data.rhythm.slower.size()==2&&!data.rhythm.sections.empty(),"actual accented PCM has complete original acoustic evidence");
 check(!data.pulse_research&&record.find("\"pulse_research_evidence\"")==std::string::npos,"default native capture remains byte-compatible and research disabled");
 auto pcm_research=signal(rate,20,true);
 auto researched=run(pcm_research,rate,ResearchCapture::enabled),chunked=run(pcm_research,rate,ResearchCapture::enabled,997);
 const auto& re=researched.data();const auto& ch=chunked.data();
 check(re.pulse_research&&ch.pulse_research&&re.pcm_sha256==ch.pcm_sha256&&re.rhythm.decision.source==data.rhythm.decision.source&&re.rhythm.decision.bpm==data.rhythm.decision.bpm,
       "opt-in research preserves exact original terminal decision");
 check(re.pulse_research&&!re.pulse_research->sections.empty(),"actual selected PCM retains complete section board");
 std::ostringstream a,b,raw_json;
 smart_tempo::rhythm_pulse_research::write_research_rows(a,re.rhythm,*re.pulse_research);
 smart_tempo::rhythm_pulse_research::write_research_rows(b,ch.rhythm,*ch.pulse_research);
 smart_tempo::rhythm_pulse_research::write_research_rows(raw_json,re.rhythm,*re.pulse_research,true);
 check(a.str()==b.str()&&a.str().find("SECTION ")!=std::string::npos,"research canonical rows chunk invariant");
 auto new_record=host_result_json(researched);
 check(new_record.find("\"pulse_research_evidence\":{\"schema\":\"rhythm-pulse-research-rows-v1\",\"rows\":"+raw_json.str()+"}")!=std::string::npos,
       "native JSON emits exact shared research rows");
 auto stripped=new_record;const auto where=stripped.find(",\"pulse_research_evidence\":");
 if(where!=std::string::npos)stripped.erase(where,stripped.size()-where-2);
 check(where!=std::string::npos&&stripped==record,"opt-in adds only research evidence without altering original receipt");
 auto corrupted=re;corrupted.pulse_research->sections[0].source.serial+=100000;
 reject([&]{(void)smart_tempo::rhythm_r6c::detail::host_result_data_json(corrupted);},"foreign research board identity rejected");
 corrupted=re;corrupted.pulse_research->sections[0].bins[0].matched++;
 reject([&]{(void)smart_tempo::rhythm_r6c::detail::host_result_data_json(corrupted);},"forged research matched count rejected");
 corrupted=re;corrupted.pulse_research.reset();check(host_result_json(researched)==new_record,"detached research edits cannot alter sealed native receipt");
 auto silence=run(signal(rate,1,false),rate,ResearchCapture::enabled);
 check(silence.data().pulse_research&&silence.data().pulse_research->sections.empty()&&silence.data().pulse_research->research_sections.empty(),
       "complete unconditionally held capture records explicit no research source");
 // Native music-matrix geometry uses the exact same C++ grid collector.
 auto matrix_pcm=signal(16000,24,true);
 auto native_grid=run(matrix_pcm,16000,ResearchCapture::enabled,997);
 auto native_default=run(matrix_pcm,16000);
 const auto& mg=native_grid.data();
 check(mg.grid_research&&mg.pulse_research&&mg.rhythm.decision.source==native_default.data().rhythm.decision.source&&
       mg.rhythm.decision.bpm==native_default.data().rhythm.decision.bpm,"native grid research preserves original terminal source");
 const auto grid_json=host_result_json(native_grid);
 check(grid_json.find("\"grid_research_evidence\":{\"schema\":\"rhythm-grid-research-rows-v1\",\"rows\":\"FATE_ROUTE ")!=std::string::npos&&
       grid_json.find("GRID_NATIVE ")!=std::string::npos,"native host receipt includes original C++ grid decision");
 check(mg.terminal_grid_trial&&mg.terminal_grid_trial->proposed==mg.grid_research->grid_native&&
       grid_json.find("\"terminal_grid_trial_evidence\":{\"schema\":\"rhythm-grid-terminal-trial-rows-v1\",\"rows\":\"GRID_TERMINAL ")!=std::string::npos,
       "native decoder publishes separately admitted terminal grid experiment");
 check(!native_default.data().grid_research&&!re.grid_research&&!native_default.data().terminal_grid_trial&&!re.terminal_grid_trial,
       "default and out-of-scope captures do not run grid research");
 auto missing_terminal=mg;missing_terminal.terminal_grid_trial.reset();
 reject([&]{(void)smart_tempo::rhythm_r6c::detail::host_result_data_json(missing_terminal);},"missing in-scope terminal experiment rejected");
 auto foreign_terminal=mg;foreign_terminal.terminal_grid_trial->proposed=Identity{999999,999999};
 reject([&]{(void)smart_tempo::rhythm_r6c::detail::host_result_data_json(foreign_terminal);},"foreign terminal proposal rejected");
 auto unexpected_terminal=native_default.data();unexpected_terminal.terminal_grid_trial=mg.terminal_grid_trial;
 reject([&]{(void)smart_tempo::rhythm_r6c::detail::host_result_data_json(unexpected_terminal);},"unexpected default terminal experiment rejected");
 auto missing_grid=mg;missing_grid.grid_research.reset();
 reject([&]{(void)smart_tempo::rhythm_r6c::detail::host_result_data_json(missing_grid);},"missing in-scope native grid evidence rejected");
 const auto* address=&data;const auto* rows=data.rhythm.sections.data();const auto* slower=data.rhythm.slower.data();
 // Deliberate edits to an untrusted, detached research copy. A structurally
 // plausible score change cannot be authenticated by replay after raw feature
 // disposal; the copy must never become an owning native capture.
 auto detached=data;detached.rhythm.slower.clear();detached.rhythm.sections[0].level_log_ratio+=.5;
 check(detached.rhythm.slower.empty()&&detached.rhythm.sections[0].level_log_ratio!=data.rhythm.sections[0].level_log_ratio,"detached research edits do not alias owned acoustic evidence");
 check(host_result_json(original)==record&&original.data().rhythm.slower.size()==2,"native publication retains complete acoustic ledger");
 auto moved=std::move(original);
 check(&moved.data()==address&&moved.data().rhythm.sections.data()==rows&&moved.data().rhythm.slower.data()==slower,"move transfers one owned record without copying evidence");
 reject([&]{(void)original.data();},"moved-from capture cannot be inspected");
 reject([&]{(void)host_result_json(original);},"moved-from capture cannot produce host receipt");
 std::ostringstream invalid;reject([&]{receipt_json(invalid,original);},"moved-from capture cannot produce direct receipt");check(invalid.str().empty(),"invalid owner produces no direct bytes");
 check(host_result_json(moved)==record,"valid moved owner preserves all receipt bytes");
 auto short_capture=run(signal(rate,1,false),rate);check(short_capture.data().rhythm.complete&&short_capture.data().rhythm.sections.empty()&&!short_capture.data().rhythm.metric&&short_capture.data().rhythm.slower.empty()&&!short_capture.data().rhythm.decision.source,"complete short silence may legitimately have no optional evidence");
 check(!host_result_json(short_capture).empty(),"complete empty diagnostic is distinct from missing capture ownership");
 short_capture=std::move(moved);check(&short_capture.data()==address&&host_result_json(short_capture)==record,"move assignment replaces the whole capture, never individual fields");
 reject([&]{(void)host_result_json(moved);},"move-assigned source cannot publish");
 unsigned calls=0;bool cancelled=false;try{(void)host_result_json(short_capture,[&]{if(++calls==2)throw std::runtime_error("cancel");});}catch(const std::runtime_error&){cancelled=true;}check(cancelled&&calls==2,"receipt cancellation does not transfer or modify ownership");
 check(host_result_json(short_capture)==record,"original sealed evidence remains usable after cancellation");
 // A synchronous checkpoint may release the original owner. The serializer
 // must keep its own lifetime pin, not borrow through the callback.
 auto pin=short_capture.snapshot();check(pin.get()==address,"snapshot shares exact immutable evidence storage");pin.reset();
 calls=0;auto reentrant=host_result_json(short_capture,[&]{if(++calls==1){auto released=std::move(short_capture);(void)released;}});
 check(reentrant==record&&calls>1,"serializer pins evidence across callback releasing owner");
 reject([&]{(void)host_result_json(short_capture);},"released owner cannot start a second publication");
 auto held=run(signal(rate,1,false),rate);auto saved=held.snapshot();const auto* saved_address=saved.get();{auto discarded=std::move(held);(void)discarded;}
 check(saved.get()==saved_address&&saved->rhythm.complete&&saved->frames==rate,"immutable snapshot remains alive independently of outer owner");
 reject([&]{(void)held.snapshot();},"empty owner cannot issue another snapshot");
 // A callback must not rebind the approved PCM identity after admission.
 auto pcm=signal(rate,1,false);Sha256 digest;update_pcm(digest,pcm.data(),pcm.size());const auto correct=digest.finish();
 const CaptureContract approved{{rate,1,4},pcm.size(),correct};
 for(unsigned mode:{0u,1u}){
  auto requested=approved;requested.expected_pcm_sha256=std::string(64,'0');bool sent=false;
  reject([&]{(void)capture([&]()->Block<float>{if(sent)return {PullKind::eof,{},nullptr,0};sent=true;if(mode==1)requested.expected_pcm_sha256=correct;return {PullKind::data,approved.format,pcm.data(),pcm.size()};},requested,[&]{if(mode==0)requested.expected_pcm_sha256=correct;});},"callback cannot replace rejected PCM fingerprint");
 }
 auto requested=approved;bool sent=false;
 auto pinned=capture([&]()->Block<float>{if(sent){requested.format.rate=16000;requested.expected_frames=1;return {PullKind::eof,{},nullptr,0};}sent=true;return {PullKind::data,approved.format,pcm.data(),pcm.size()};},requested,[&]{requested.expected_pcm_sha256=std::string(64,'f');});
 check(pinned.data().pcm_sha256==correct&&pinned.data().frames==approved.expected_frames&&same_format(pinned.data().format,approved.format)&&host_result_json(pinned)==host_result_json(run(pcm,rate)),"successful capture retains original admission despite callback edits");
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
