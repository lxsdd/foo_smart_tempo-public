#include "rhythm_accent.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r5d;
unsigned passed=0,failed=0;
void check(bool ok,const char* name){std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';ok?++passed:++failed;}
template<class F> void reject(F f,const char* name){bool caught=false;try{f();}catch(const std::invalid_argument&){caught=true;}check(caught,name);}
const Accent* find_cycle(const std::vector<Accent>& a,unsigned k){auto it=std::find_if(a.begin(),a.end(),[&](const auto& x){return x.cycle==k;});return it==a.end()?nullptr:&*it;}
int main(){try{
 constexpr unsigned rate=16000;const Identity id{1,2};std::vector<Frame> beats;FeatureRun raw{{0,rate*24},{}};
 for(unsigned i=0;i<48;++i){Frame t=4000+8000*i;beats.push_back(t);Feature f{};f.center=t;f.flux[0]=i%3==0?1:.2;f.flux[3]=i%3==1?1:.1;raw.frames.push_back(f);}
 auto profiles=[&](const FeatureRun& r){return accent_profiles(id,120,beats,r,rate);};auto a=profiles(raw);auto c=find_cycle(a,3);check(c&&c->r2>.999&&c->cycles==16,"observed triple motif");check(c&&c->source==id&&c->accents.size()==16,"exact source and accent count");
 auto missing=raw;missing.frames.erase(missing.frames.begin()+4);a=profiles(missing);c=find_cycle(a,3);check(c&&c->cycles==15&&c->r2>.999,"missing feature excludes complete cycle");
 auto flat=raw;for(auto& f:flat.frames)f.flux=raw.frames.front().flux;check(profiles(flat).empty(),"flat accents give no metrical claim");
 auto sparse=flat;sparse.frames.erase(std::remove_if(sparse.frames.begin(),sparse.frames.end(),[&](auto f){return ((f.center-4000)/8000)%3!=0;}),sparse.frames.end());check(profiles(sparse).empty(),"periodic missing contexts cannot create meter");
 auto zero=flat;for(unsigned i=0;i<zero.frames.size();++i)if(i%3)zero.frames[i].flux={};a=profiles(zero);c=find_cycle(a,3);check(c&&c->cycles==16&&c->r2>.999,"observed zero is distinct from missing context");
 auto empty=raw;empty.frames.clear();check(profiles(empty).empty(),"empty context yields no profiles");
 auto bad=raw;std::swap(bad.frames[0],bad.frames[1]);reject([&]{profiles(bad);},"unordered feature clock");bad=raw;bad.frames[1].center=bad.frames[0].center;reject([&]{profiles(bad);},"duplicate feature center");bad=raw;bad.frames.back().center=bad.decoded.end;reject([&]{profiles(bad);},"exclusive end feature");bad=raw;bad.decoded.begin=bad.decoded.end;reject([&]{profiles(bad);},"invalid extent");bad=raw;bad.frames.front().flux[0]=std::numeric_limits<double>::quiet_NaN();reject([&]{profiles(bad);},"nonfinite flux");bad=raw;bad.frames.front().flux[0]=-1;reject([&]{profiles(bad);},"negative flux");
 auto short_beats=std::vector<Frame>{raw.decoded.end};reject([&]{accent_profiles(id,120,short_beats,raw,rate);},"invalid short source is not ignored");
 auto nearmax=raw;auto max=std::numeric_limits<Frame>::max();const Frame delta=max-raw.decoded.end;nearmax.decoded={delta,max};for(auto& f:nearmax.frames)f.center+=delta;auto shifted=beats;for(auto& t:shifted)t+=delta;a=accent_profiles(id,120,shifted,nearmax,rate);c=find_cycle(a,3);check(c&&c->cycles==16,"near-maximum clock preserves valid motif");
 // Actual measured pulses, not supplied BPM candidates. The cycle labels only
 // score the development signal after extraction and periodicity analysis.
 for(unsigned sr:{8000u,16000u})for(unsigned cycle:{2u,3u,4u}){
  Extractor ex(sr,1);std::vector<float> pcm(sr*32);for(unsigned n=0;n<64;++n){auto p=sr/10+n*sr/2;double amp=n%cycle==0?.8:.2;for(unsigned j=0;j<100&&p+j<pcm.size();++j)pcm[p+j]=float(amp*std::exp(-double(j)/40)*std::sin(2*pi*730*j/sr));}
  ex.push(0,pcm.data(),pcm.size());auto f=ex.finish();auto g=analyze(f);auto it=std::min_element(g.pulses.begin(),g.pulses.end(),[](auto& a,auto& b){return std::abs(a.bpm-120)<std::abs(b.bpm-120);});
  bool measured=it!=g.pulses.end()&&std::abs(it->bpm-120)<1;check(measured,"actual PCM contains measured 120 BPM candidate");if(!measured)continue;
  auto evidence=accent_profiles(it->id,it->bpm,it->matched,f.runs[0],sr);auto motif=find_cycle(evidence,cycle);check(motif&&motif->r2>.9,"actual PCM recurring accent detected");check(motif&&motif->source==it->id&&std::all_of(motif->accents.begin(),motif->accents.end(),[&](Frame t){return std::binary_search(it->matched.begin(),it->matched.end(),t);}),"actual PCM accent source provenance");
 }
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
