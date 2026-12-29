#include "rhythm_multiview.hpp"
#include <iostream>
#include <chrono>
using namespace smart_tempo::rhythm_r5b;
static unsigned count=0;
void check(bool x,const char* name){if(!x)throw std::runtime_error(name);++count;std::cout<<"PASS "<<name<<'\n';}
template<class F> void reject(F f,const char* n){bool caught=false;try{f();}catch(const std::invalid_argument&){caught=true;}check(caught,n);}
int main(){try{
 constexpr unsigned rate=16000;FeatureRun r{{0,rate*6},{}};for(Frame i=256;i<r.decoded.end;i+=80){Feature f{};f.center=i;for(unsigned b=0;b<bands;++b)f.flux[b]=.03*(b+1)+.1*(1+std::cos(2*pi*2*i/rate));r.frames.push_back(f);}Features f{rate,1,512,80,rate*6,{r}};
 auto v=spectral_view(f,2);check(v.read_frames==f.read_frames&&v.runs[0].frames.size()==r.frames.size(),"view preserves read geometry");
 check(v.runs[0].frames[0].flux[0]==0&&v.runs[0].frames[0].flux[2]==r.frames[0].flux[2]&&v.runs[0].frames[0].flux[4]==0,"mid band mask");check(f.runs[0].frames[0].flux==r.frames[0].flux,"input unmodified");
 reject([&]{spectral_view(f,4);},"reject unknown band mask");reject([&]{analyze_view(f,8);},"reject unknown view identity");
 auto a=analyze_view(f,0),b=analyze_view(f,4);check(a.global.observations[0].id.analysis!=b.global.observations[0].id.analysis,"separate preprocessing identity");
 check(matching({100,200,300},{90,101,205,600},10)==2,"one to one timestamp match");check(matching({100},{98,99,100},5)==1,"no duplicate match");check(matching({1},{100},2)==0,"disjoint match");
 View bad{};bad.track.stable_source=Identity{1,5};reject([&]{selected(bad);},"foreign source rejected");
 auto direct=tempogram(r,r.decoded,rate),fast=fast_tempogram(r,r.decoded,rate);double delta=0;for(std::size_t i=0;i<direct.size();++i){if(direct[i].bpm!=fast[i].bpm)throw std::runtime_error("grid mismatch");delta=std::max(delta,std::abs(direct[i].amplitude-fast[i].amplitude));}check(direct.size()==331&&fast.size()==331&&delta<1e-11,"regular DFT parity");
 auto irregular=r;irregular.frames[10].center++;auto d=tempogram(irregular,r.decoded,rate),g=fast_tempogram(irregular,r.decoded,rate);check(d.size()==g.size()&&std::equal(d.begin(),d.end(),g.begin(),[](auto x,auto y){return x.bpm==y.bpm&&x.amplitude==y.amplitude;}),"irregular clock fallback parity");
 auto wrong=r;wrong.frames[10].center=wrong.frames[9].center;reject([&]{fast_tempogram(wrong,r.decoded,rate);},"duplicate feature clock rejected");wrong=r;wrong.frames[10].flux[1]=-1;reject([&]{fast_tempogram(wrong,r.decoded,rate);},"negative novelty rejected");
 FeatureRun silence=r;for(auto& x:silence.frames)x.flux={};check(fast_tempogram(silence,r.decoded,rate).empty(),"zero evidence spectrum absent");
 Track t{};SliceChoice x{},y{};x.source=Identity{2,2};y.source=Identity{3,2};x.bpm=120;y.bpm=180;x.support={0,64000};y.support={24000,96000};x.owned={0,36000};y.owned={36000,96000};x.matched={8000,16000,24000,32000,40000};y.matched={48000,53333,58666,63999};t.choices={x,y};auto c=refine_changes(t,rate);check(c.size()==1&&c[0].original.begin==32000&&c[0].bracket.begin==40000&&c[0].bracket.end==48000&&c[0].refined,"observed interval narrows bracket");
 t.choices[0].matched={8000,16000,24000,32000,38500};c=refine_changes(t,rate);check(c.size()==1&&!c[0].refined,"unsupported boundary not invented");
 using clock=std::chrono::steady_clock;volatile double sink=0;auto bench=[&](auto fn){auto start=clock::now();for(int i=0;i<10;++i){auto z=fn(r,r.decoded,rate);sink+=z.at(90).amplitude;}return std::chrono::duration<double,std::milli>(clock::now()-start).count()/10;};double old=bench(tempogram),now=bench(fast_tempogram);std::cout<<"DFT max abs delta="<<delta<<" direct_ms="<<old<<" recurrence_ms="<<now<<" sink="<<sink<<'\n';std::cout<<count<<'/'<<count<<" PASS\n";
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
