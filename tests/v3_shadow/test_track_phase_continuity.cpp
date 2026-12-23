#include "rhythm_tracking.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r3;
unsigned passed=0,failed=0;
void check(bool ok,const char* name){std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';ok?++passed:++failed;}
constexpr unsigned rate=1000;
ResearchResult board(std::uint64_t id,Span extent,Span support,Frame offset,Frame step=500){
 ResearchResult r;r.observations.push_back({{id,1},extent});r.onsets.emplace_back();std::vector<Frame> b;
 for(Frame f=offset;f<support.end;f+=step)if(f>=support.begin){b.push_back(f);r.onsets[0].push_back({f,1.,{}});}
 r.pulses.push_back({{id,2},{id,1},60.*rate/step,1,1,1,b});return r;
}
std::vector<LocalSlice> windows(Span extent,Span a,Span b,Frame second,Frame step=500){return {{{1,1},a,board(2,extent,a,100)},{{1,1},b,board(3,extent,b,second,step)}};}
void run_case(Span extent,Span a,Span b,Frame second,Frame step,bool joined,const char* name){
 auto g=board(1,extent,extent,100);auto l=windows(extent,a,b,second,step);auto t=track(g,l,0,rate);
 check(t.choices.size()==2&&t.choices[0].source==std::optional<Identity>({2,2})&&t.choices[1].source==std::optional<Identity>({3,2}),"selected measured identities unchanged");
 check(t.segments.size()==(joined?1u:2u),name);if(t.segments.size()==2){check(t.segments[0].beats.back()<t.segments[1].beats.front(),"split retains ordered observed beats");}
 validate_track(t,g,l,rate);check(true,"exact replay");
}
int main(){try{
 const Span e{0,9000},a{0,6000},b{3000,9000};
 run_case(e,a,b,100,500,true,"coherent overlap joins");
 run_case(e,a,b,115,500,true,"15 ms phase jitter joins");
 run_case(e,a,b,125,500,true,"inclusive 25 ms phase tolerance joins");
 run_case(e,a,b,126,500,false,"26 ms mismatch splits despite plausible boundary interval");
 run_case(e,a,b,200,500,false,"100 ms phase displacement splits at equal BPM");
 run_case(e,a,b,100,480,false,"tempo change splits without inventing phase continuity");
 run_case({0,12000},{0,6000},{6000,12000},100,500,false,"touching supports without overlap split");
 run_case({0,12500},{0,6000},{6500,12500},100,500,false,"unobserved ownership gap splits");
 run_case({0,11500},{0,6000},{5500,11500},100,500,false,"one matched overlap event cannot prove continuity");
 // The overlap criterion uses the larger board, not the smaller board,
 // and counts one-to-one observed matches. Exactly 70 percent is admitted.
 SliceChoice x{{0,7000},{0,3500},Identity{2,2},120,{},{}},y{{1000,8000},{3500,8000},Identity{3,2},120,{}, {}};
 for(Frame i=0;i<10;++i){x.matched.push_back(1100+500*i);y.matched.push_back(1100+500*i+(i>=7?100:0));}
 check(coherent_overlap(x,y,rate),"seven of ten overlap matches admitted");
 y.matched[6]+=100;check(!coherent_overlap(x,y,rate),"six of ten overlap matches rejected");
 y=x;y.source=Identity{3,2};y.owned={3500,7000};y.matched.resize(6);
 check(!coherent_overlap(x,y,rate),"six shared of ten not six of six");
 y.matched=x.matched;check(coherent_overlap(x,y,rate),"all matches admitted");
 y.owned.begin++;check(!coherent_overlap(x,y,rate),"ownership gap rejected despite perfect phase");y.owned.begin--;
 y.source.reset();check(!coherent_overlap(x,y,rate),"gap node cannot bridge");y.source=Identity{3,2};
 check(!coherent_overlap(x,y,0),"invalid clock rejected");y.bpm=-120;x.bpm=-120;check(!coherent_overlap(x,y,rate),"negative tempo rejected");
 // Actual PCM through original feature extraction, autocorrelation and local
 // tracking; BPM and phase controls are generated without oracle input.
 for(unsigned sr:{8000u,16000u})for(unsigned shift:{0u,25u,60u,100u,150u}){
  Extractor ex(sr,1);std::vector<float> pcm(sr*24);
  for(unsigned n=0;n<48;++n){auto p=sr/10+n*sr/2+(n>=24?sr*shift/1000:0);for(unsigned j=0;j<100&&p+j<pcm.size();++j)pcm[p+j]=float(.5*std::exp(-double(j)/40)*std::sin(2*pi*730*j/sr));}
  ex.push(0,pcm.data(),pcm.size());auto features=ex.finish();auto g=analyze(features);auto l=tracking_windows(features,g);auto t=track(g,l,0,sr);validate_track(t,g,l,sr);
  check(t.choices.size()==7,"actual PCM seven original local windows");
  check(shift<100?(t.status==Track::Status::stable&&t.stable_source&&t.segments.size()==1):(t.status==Track::Status::partial&&!t.stable_source&&t.segments.size()==2),"actual PCM stable/partial phase control");
  bool witnessed=true;for(const auto& segment:t.segments)for(auto beat:segment.beats){auto c=std::find_if(t.choices.begin(),t.choices.end(),[&](const SliceChoice& q){return q.source&&beat>=q.owned.begin&&beat<q.owned.end&&std::binary_search(q.matched.begin(),q.matched.end(),beat);});witnessed=witnessed&&c!=t.choices.end();}
  check(witnessed,"actual PCM segment retains observed source matches");
 }
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
