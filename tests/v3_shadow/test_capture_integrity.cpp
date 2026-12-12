#include "rhythm_host_receipt.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r6c;
unsigned passed=0,failed=0;
void check(bool v,const char* s){std::cout<<(v?"PASS ":"FAIL ")<<s<<'\n';v?++passed:++failed;}
template<class F> void reject(F fn,const char* s){bool rejected=false;try{fn();}catch(const std::invalid_argument&){rejected=true;}check(rejected,s);}
CapturedShadow sample(bool silent){constexpr unsigned rate=8000;std::vector<float> pcm(rate*12);if(!silent)for(std::size_t i=1600;i<pcm.size();i+=rate/2)for(unsigned j=0;j<100&&i+j<pcm.size();++j)pcm[i+j]=float(.5*std::exp(-double(j)/40)*std::sin(2*pi*730*j/rate));Sha256 h;update_pcm(h,pcm.data(),pcm.size());CaptureContract c{{rate,1,4},pcm.size(),h.finish()};bool sent=false;return capture([&]()->Block<float>{if(sent)return {PullKind::eof,{},nullptr,0};sent=true;return {PullKind::data,c.format,pcm.data(),pcm.size()};},c);}
void retrack(CapturedShadowData& c,unsigned i){auto& v=c.rhythm.views[i];v.track=track(v.global,v.local,0,c.rhythm.rate);c.rhythm.decision=fuse(c.rhythm.views,c.rhythm.rate);}
int main(){try{
 auto stable=sample(false),silence=sample(true);auto record=host_result_json(stable);check(stable.data().rhythm.decision.source.has_value()&&!silence.data().rhythm.decision.source&&host_result_json(silence).find("\"warnings\":[]")!=std::string::npos,"actual stable and silent PCM controls");
 check(host_result_json(stable,{},record.size())==record,"exact receipt size accepted");bool limit=false;try{(void)host_result_json(stable,{},record.size()-1);}catch(const std::length_error&){limit=true;}check(limit,"one byte short rejected");
 auto bad=[&](const CapturedShadow& base,auto edit,const char* name){auto c=base.data();reject([&]{edit(c);(void)smart_tempo::rhythm_r6c::detail::host_result_data_json(c);},name);};
 check(record.find("\"tactus_phase_evidence\":null")!=std::string::npos,"stable capture has no metric phase assessment");
 bad(stable,[](auto& c){c.rhythm.tactus.emplace();},"unrelated metric phase assessment rejected");
 bad(stable,[](auto& c){c.format.channel_mask=3;},"invalid physical layout");
 bad(stable,[](auto& c){c.format.channels=c.rhythm.channels=0;},"zero physical channels");
 bad(stable,[](auto& c){++c.frames;++c.rhythm.decoded;++c.rhythm.expected;},"forged capture extent");
 bad(stable,[](auto& c){c.data_blocks=c.frames+1;},"impossible block count");
 bad(stable,[](auto& c){c.rhythm.sections.clear();},"missing entire acoustic ledger");
 bad(stable,[](auto& c){c.rhythm.sections.erase(c.rhythm.sections.begin()+1);},"missing internal acoustic row");
 bad(stable,[](auto& c){++c.rhythm.sections[0].nleft;},"forged left feature count");
 bad(stable,[](auto& c){++c.rhythm.sections[0].nright;},"forged right feature count");
 bad(silence,[](auto& c){c.rhythm.views[7].global.onsets[0].push_back({c.frames,1.,{}});},"out of extent event without candidates");
 bad(silence,[](auto& c){Event e{100,1.,{}};e.flux[0]=-1;c.rhythm.views[7].global.onsets[0].push_back(e);},"negative global flux without candidates");
 bad(silence,[](auto& c){Event e{100,1.,{}};e.flux[0]=std::numeric_limits<double>::quiet_NaN();c.rhythm.views[7].global.onsets[0].push_back(e);},"nonfinite global flux without candidates");
 bad(silence,[](auto& c){auto& e=c.rhythm.views[7].global.onsets[0];e={{100,1.,{}},{100,1.,{}}};},"duplicate event without candidates");
 bad(silence,[](auto& c){auto& e=c.rhythm.views[7].global.onsets[0];e={{200,1.,{}},{100,1.,{}}};},"descending events without candidates");
 bad(silence,[](auto& c){auto& w=c.rhythm.views[7].local[0];w.analysis.onsets[0].push_back({w.support.end,1.,{}});},"local event outside support without candidates");
 bad(silence,[](auto& c){Event e{100,1.,{}};e.flux[0]=-1;c.rhythm.views[7].local[0].analysis.onsets[0].push_back(e);},"invalid local flux without candidates");
 bad(silence,[](auto& c){c.rhythm.views[7].local[0].analysis.observations[0].id.analysis+=100;retrack(c,7);},"foreign local analysis identity");
 bad(silence,[](auto& c){c.rhythm.views[7].local.pop_back();retrack(c,7);},"missing local window even after replay");
 bad(silence,[](auto& c){--c.rhythm.views[7].local[0].support.end;retrack(c,7);},"changed local plan even after replay");
 auto direct=stable.data();direct.format.channel_mask=3;reject([&]{validate_receipt(direct);},"direct receipt validation rejects invalid capture envelope");
 bad(stable,[](auto& c){c.eof_observed=false;},"detached record without EOF rejected");
#ifndef BASELINE
 // Exact physical geometry is cross-checked against the actual extractor,
 // including odd sample rates, short reads and the exclusive boundary.
 for(unsigned rate:{8000u,11025u,16000u,22050u,44100u,48000u,96000u,192000u}){auto geom=feature_geometry(rate);for(Frame n:{Frame(geom.fft_size-1),Frame(geom.fft_size),Frame(geom.fft_size+geom.hop*3+1)}){std::vector<float> pcm(n);Extractor ex(rate,1);ex.push(0,pcm.data(),pcm.size());auto f=ex.finish();auto& rows=f.runs[0].frames;bool same=true;for(Frame b:{Frame(0),n/2,n}){auto count=std::count_if(rows.begin(),rows.end(),[&](const auto& x){return x.center<b;});same=same&&capture_features_before(n,b,geom)==Frame(count);}check(same,"actual extractor geometry parity");}}
 auto plan=tracking_supports({100,48101},8000);check(plan.size()==2&&plan[0].begin==100&&plan[0].end==48100&&plan[1].begin==101&&plan[1].end==48101,"tail anchored exact plan");
 check(tracking_supports({0,23999},8000).empty(),"short run has no local window");
 // Deliberately constructed event boards isolate the original warning rules;
 // these are not claimed as PCM-derived or independent accuracy evidence.
 const unsigned rate=1200;const Frame n=24*rate;std::vector<View> views(8);for(unsigned i=0;i<8;++i){auto& v=views[i];v.index=i;v.global.observations.push_back({{1+8192ULL*i,1},{0,n}});v.global.onsets.emplace_back();v.track.observation=v.global.observations[0].id;}
 auto pulse=[&](unsigned i,unsigned bpm,Frame shift){auto& g=views[i].global;auto id=g.observations[0].id;Pulse p{{id.analysis,g.pulses.size()+2},id,double(bpm),1,1,1,{}};for(Frame t=100+shift;t<n;t+=60*rate/bpm){p.matched.push_back(t);g.onsets[0].push_back({t,1.,{}});}g.pulses.push_back(p);auto& ev=g.onsets[0];std::sort(ev.begin(),ev.end(),[](auto a,auto b){return a.frame<b.frame;});ev.erase(std::unique(ev.begin(),ev.end(),[](auto a,auto b){return a.frame==b.frame;}),ev.end());return p.id;};
 Fusion f;f.status=Track::Status::stable;f.source=pulse(0,120,0);f.bpm=120;views[0].track.stable_source=f.source;auto a=pulse(4,120,0),b=pulse(4,180,0),p=pulse(5,240,0),q=pulse(6,240,0);auto w=warnings(f,views,rate);
 check(w.size()==2&&w[0].kind==WarningKind::raw_noninteger_conflict&&w[0].alternative==b&&w[0].corroborator==a&&w[1].kind==WarningKind::raw_nested_faster_grid&&w[1].alternative==p&&w[1].corroborator==q,"constructed competing and nested pulse witnesses retain source identities");
 views[6].global.pulses.clear();views[6].global.onsets[0].clear();pulse(6,240,150);w=warnings(f,views,rate);check(w.size()==2&&w[1].kind==WarningKind::raw_faster_tempo_phase_unproven,"constructed phase mismatch cannot claim nested grid");
 auto hold=f;hold.source.reset();check(warnings(hold,views,rate).empty(),"hold does not produce incumbent warnings");
 reject([&]{(void)warning_name(static_cast<WarningKind>(99));},"unknown warning kind rejected");
 unsigned calls=0;bool cancelled=false;try{(void)warnings(f,views,rate,[&]{if(++calls==3)throw std::runtime_error("cancel");});}catch(const std::runtime_error&){cancelled=true;}check(cancelled&&calls==3,"warning derivation checkpoints");
#endif
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
