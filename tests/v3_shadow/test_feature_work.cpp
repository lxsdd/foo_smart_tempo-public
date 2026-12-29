#include "rhythm_host_receipt.hpp"
#include <iostream>
#include <random>
#include <cstring>
using namespace smart_tempo::rhythm_r6c;
unsigned pass=0,fail=0;
void check(bool ok,const char* s){if(!ok)std::cerr<<"FAIL "<<s<<'\n';ok?++pass:++fail;}
bool bits(double a,double b){return std::memcmp(&a,&b,sizeof(double))==0;}
struct Cancelled{};
template<class F> void abort_at(F fn,unsigned at,const char* name){unsigned calls=0;bool caught=false;try{fn([&]{if(++calls==at)throw Cancelled{};});}catch(const Cancelled&){caught=true;}check(caught&&calls==at,name);}
// Independent original two-sort filter; public quantile retains its original
// checked interpolation. Compare every noise field and every feature value.
RobustFeatures reference(const Features& f){RobustFeatures out{f,{}};for(auto& r:out.features.runs){NoiseRun d{r.decoded,{}};for(unsigned b=0;b<bands;++b){std::vector<double> x;for(const auto& v:r.frames)x.push_back(v.flux[b]);if(x.empty())continue;auto& m=d.band[b];m.median=quantile(x,.5);m.q90=quantile(x,.9);m.peak=*std::max_element(x.begin(),x.end());m.floor=m.median+4*(m.q90-m.median);for(auto& v:r.frames)v.flux[b]=std::max(0.,v.flux[b]-m.floor);}out.diagnostics.push_back(d);}return out;}
bool same_features(const Features& a,const Features& b){if(a.rate!=b.rate||a.channels!=b.channels||a.fft_size!=b.fft_size||a.hop!=b.hop||a.read_frames!=b.read_frames||a.runs.size()!=b.runs.size())return false;for(std::size_t i=0;i<a.runs.size();++i){auto& x=a.runs[i];auto& y=b.runs[i];if(x.decoded.begin!=y.decoded.begin||x.decoded.end!=y.decoded.end||x.frames.size()!=y.frames.size())return false;for(std::size_t j=0;j<x.frames.size();++j){auto& u=x.frames[j];auto& v=y.frames[j];if(u.center!=v.center||!bits(u.rms,v.rms))return false;for(unsigned k=0;k<bands;++k)if(!bits(u.flux[k],v.flux[k]))return false;}}return true;}
bool same(const RobustFeatures& a,const RobustFeatures& b){if(!same_features(a.features,b.features)||a.diagnostics.size()!=b.diagnostics.size())return false;for(std::size_t i=0;i<a.diagnostics.size();++i){for(unsigned k=0;k<bands;++k){auto x=a.diagnostics[i].band[k],y=b.diagnostics[i].band[k];if(!bits(x.median,y.median)||!bits(x.q90,y.q90)||!bits(x.peak,y.peak)||!bits(x.floor,y.floor))return false;}}return true;}
int main(){try{
 std::mt19937 rng(20261206);for(unsigned n=0;n<1000;++n){Features f{1000,1,256,5,0,{{{0,10000},{}}}};unsigned count=rng()%300;for(unsigned j=0;j<count;++j){Feature x{};x.center=5*j+1;x.rms=.1;for(auto& v:x.flux){auto q=rng()%20;v=q==0?-0.:q==1?0.:double(q)/20;}f.runs[0].frames.push_back(x);}check(same(reference(f),suppress_background(f)),"original two-sort oracle bit parity");}
 constexpr unsigned rate=8000;std::vector<float> pcm(rate*24);for(unsigned n=0;n<96;++n){auto at=rate/10+n*rate/4;double amp=n%2?.25:.75;for(unsigned j=0;j<100&&at+j<pcm.size();++j)pcm[at+j]=float(amp*std::exp(-double(j)/40)*std::sin(2*pi*730*j/rate));}Extractor ex(rate,1);ex.push(0,pcm.data(),pcm.size());auto raw=ex.finish();const auto initial=raw;unsigned calls=0;auto robust=suppress_background(raw,[&]{++calls;});check(calls>100&&same(robust,reference(raw)),"actual PCM background filter parity with checkpoints");
 abort_at([&](const Checkpoint& cp){validate_features(raw,false,cp);},3,"cancel within feature validation");
 abort_at([&](const Checkpoint& cp){(void)events(raw.runs[0],rate,raw.hop,cp);},24,"cancel within event normalization after validation");
 abort_at([&](const Checkpoint& cp){(void)suppress_background(raw,cp);},50,"cancel within background sorting");
 abort_at([&](const Checkpoint& cp){(void) spectral_view(raw,1,cp);},24,"cancel while masking spectral view");
 abort_at([&](const Checkpoint& cp){(void)section_evidence(raw,cp);},24,"cancel while accumulating section prefixes");
 auto g=analyze(raw);auto p=std::find_if(g.pulses.begin(),g.pulses.end(),[](auto& q){return std::abs(q.bpm-240)<1;});check(p!=g.pulses.end(),"actual fast candidate exists");if(p!=g.pulses.end()){
  auto expected=accent_profiles(p->id,p->bpm,p->matched,raw.runs[0],rate,true);calls=0;auto got=accent_profiles(p->id,p->bpm,p->matched,raw.runs[0],rate,true,[&]{++calls;});bool identical=expected.size()==got.size();for(std::size_t j=0;j<expected.size()&&identical;++j){auto& a=expected[j];auto& b=got[j];identical=a.source==b.source&&a.cycle==b.cycle&&a.phase==b.phase&&a.cycles==b.cycles&&bits(a.r2,b.r2)&&bits(a.contrast,b.contrast)&&a.accents==b.accents&&a.cycle_starts==b.cycle_starts&&a.observed_flat==b.observed_flat;}check(calls>30&&!got.empty()&&identical,"actual accent profiles with polling unchanged");abort_at([&](const Checkpoint& cp){(void)accent_profiles(p->id,p->bpm,p->matched,raw.runs[0],rate,true,cp);},24,"cancel accent normalization after validation");}
 check(same_features(raw,initial),"all cancellations preserve original features");
 auto windows=tracking_windows(raw,g);
 bool exact=true;
 for(const auto& w:windows){
  auto& run=raw.runs[0];auto lo=std::lower_bound(run.frames.begin(),run.frames.end(),w.support.begin,[](const Feature& f,Frame t){return f.center<t;});
  auto hi=std::lower_bound(lo,run.frames.end(),w.support.end,[](const Feature& f,Frame t){return f.center<t;});
  Features copied{raw.rate,raw.channels,raw.fft_size,raw.hop,0,{{run.decoded,{lo,hi}}}};
  auto old=analyze(copied,w.analysis.observations[0].id.analysis);
  exact=exact&&old.observations.size()==w.analysis.observations.size()&&old.pulses.size()==w.analysis.pulses.size()&&old.onsets[0].size()==w.analysis.onsets[0].size();
  for(std::size_t k=0;k<old.pulses.size()&&exact;++k){const auto& a=old.pulses[k];const auto& b=w.analysis.pulses[k];
   exact=a.id==b.id&&a.observation==b.observation&&bits(a.bpm,b.bpm)&&bits(a.periodicity,b.periodicity)&&bits(a.phase_support,b.phase_support)&&bits(a.event_support,b.event_support)&&a.matched==b.matched;}
  for(std::size_t k=0;k<old.onsets[0].size()&&exact;++k){const auto& a=old.onsets[0][k];const auto& b=w.analysis.onsets[0][k];exact=a.frame==b.frame&&bits(a.strength,b.strength)&&a.flux==b.flux;}
 }
 check(exact&&!windows.empty(),"borrowed original local windows reproduce copied board fields");
 for(unsigned index:{0u,4u}){const auto& source=index?raw:robust.features;auto copied=spectral_view(source,0);auto board=analyze(copied,1+8192ULL*index);auto windows=tracking_windows(copied,board);auto old=track(board,windows,0,rate);auto v=analyze_view(source,index);validate_track(v.track,board,windows,rate);check(old.stable_source==v.track.stable_source&&old.status==v.track.status,"borrowed full view equals original copy path");}
 std::cout<<"TOTAL "<<pass<<" PASS / "<<fail<<" FAIL\n";return fail?1:0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 2;}catch(...){return 3;}}
