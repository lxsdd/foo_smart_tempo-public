#include "rhythm_phase_path.hpp"
#include <iostream>
#include <random>
#include <limits>
using namespace smart_tempo::rhythm_r5e;
unsigned passed=0,failed=0;
void check(bool ok,const char* name){if(ok)++passed;else{++failed;std::cerr<<"FAIL "<<name<<'\n';}}
template<class F> void reject(F f,const char* name){bool caught=false;try{f();}catch(const std::invalid_argument&){caught=true;}check(caught,name);}
// Independent maximum-cardinality ordered matching, deliberately not the
// linear implementation. Small generated boards keep the oracle bounded.
std::size_t reference_match(const std::vector<Frame>& a,const std::vector<Frame>& b,Frame tol){
 std::vector<std::vector<std::size_t>> dp(a.size()+1,std::vector<std::size_t>(b.size()+1));
 for(std::size_t i=1;i<=a.size();++i)for(std::size_t j=1;j<=b.size();++j){auto x=a[i-1],y=b[j-1];dp[i][j]=std::max(dp[i-1][j],dp[i][j-1]);if((x>y?x-y:y-x)<=tol)dp[i][j]=std::max(dp[i][j],1+dp[i-1][j-1]);}
 return dp.back().back();
}
int main(){try{
 constexpr unsigned rate=1000;SliceChoice a{{0,6000},{0,4500},Identity{2,2},120,{},{}},b{{3000,9000},{4500,9000},Identity{3,2},120,{},{}};
 for(Frame t=100;t<6000;t+=500)a.matched.push_back(t);
 for(Frame t=3100;t<9000;t+=500)b.matched.push_back(t);
 auto l=link(a,b,rate);check(l.kind==Edge::coherent&&l.a==6&&l.b==6&&l.shared==6&&l.tolerance==25&&coherent_overlap(a,b,rate),"shared coherent phase");
 Track t;t.choices={a,b};auto h=phase_links(t,rate);check(h.size()==1&&h[0].coherent&&h[0].shared==l.shared&&h[0].tolerance==l.tolerance,"hierarchy same overlap evidence");
 auto gap=b;gap.owned.begin++;check(link(a,gap,rate).kind==Edge::coherent&&!coherent_overlap(a,gap,rate),"ownership policy remains distinct");
 auto sparse=b;sparse.matched={3100,6600,8100};l=link(a,sparse,rate);check(l.kind==Edge::insufficient&&l.shared==1&&!coherent_overlap(a,sparse,rate),"insufficient support retains actual match count");
 auto bad=b;bad.bpm=std::numeric_limits<double>::quiet_NaN();reject([&]{(void)link(a,bad,rate);},"invalid phase clock");check(!coherent_overlap(a,bad,rate),"tracker invalid clock cannot bridge");reject([&]{(void)link(a,b,0);},"zero sample rate");
 bad=b;bad.source.reset();check(link(a,bad,rate).kind==Edge::gap,"gap source distinct");bad=b;bad.support={6000,9000};check(link(a,bad,rate).kind==Edge::no_overlap,"touching supports not overlap");bad=b;bad.bpm=180;check(link(a,bad,rate).kind==Edge::tempo_change,"tempo change distinct");
 std::mt19937 rng(20261206);for(unsigned n=0;n<1000;++n){std::vector<Frame> x,y;for(unsigned i=0;i<20;++i){if(rng()%2)x.push_back(rng()%200);if(rng()%2)y.push_back(rng()%200);}auto sort=[](auto& v){std::sort(v.begin(),v.end());v.erase(std::unique(v.begin(),v.end()),v.end());};sort(x);sort(y);Frame tol=rng()%30;check(matching(x,y,tol)==reference_match(x,y,tol),"independent ordered matching oracle");}
 const Frame max=std::numeric_limits<Frame>::max();check(matching({0,max-2},{max},3)==1,"unsigned clock difference safe");
 Pulse p{{1,2},{1,1},120,1,1,1,{100,600,1100}};std::vector<Event> ev{{100,1.,{}},{600,.5,{}},{1100,1.,{}}};auto e=measure(p,ev,{0,1500},rate);check(e.score>.999,"valid observed pulse");
 auto q=p;q.bpm=std::numeric_limits<double>::denorm_min();reject([&]{(void)measure(q,ev,{0,1500},rate);},"finite BPM with infinite period rejected");
 auto huge=ev;for(auto& x:huge)x.strength=std::numeric_limits<double>::max();reject([&]{(void)measure(p,huge,{0,1500},rate);},"finite weights with overflowing sum rejected");
 q=p;q.matched[1]=601;reject([&]{(void)measure(q,ev,{0,1500},rate);},"linear cursor cannot invent source event");q=p;q.matched[1]=100;reject([&]{(void)measure(q,ev,{0,1500},rate);},"duplicate event rejected");
 FeatureRun energy{{10,100},{{20,{},0.},{40,{},.7},{80,{},.4}}};
 const Checkpoint cp;WorkPoll poll(cp);
 const auto absent=feature_detail::observed_rms_peak(energy,60,5,poll);
 const auto zero=feature_detail::observed_rms_peak(energy,20,1,poll);
 const auto peak=feature_detail::observed_rms_peak(energy,45,6,poll);
 check(!absent&&zero&&*zero==0.&&peak&&*peak==.7,"one acoustic observation kernel distinguishes absent, silence and peak");
 check(feature_detail::observed_rms_peak(energy,99,50,poll)==std::optional<double>{.4},"energy window clipped at original end");
 reject([&]{(void)feature_detail::observed_rms_peak(energy,100,5,poll);},"energy outside original extent rejected");
 FeatureRun r{{0,6000},{}};for(Frame f=10;f<6000;f+=10){Feature x{};x.center=f;x.flux[0]=1+std::cos(2*pi*f/500);r.frames.push_back(x);}auto direct=tempogram(r,r.decoded,rate),fast=fast_tempogram(r,r.decoded,rate);check(direct.size()==331&&fast.size()==331&&std::equal(direct.begin(),direct.end(),fast.begin(),[](auto x,auto y){return x.bpm==y.bpm&&std::abs(x.amplitude-y.amplitude)<1e-11;}),"shared preprocessing preserves distinct DFT paths");
 auto malformed=r;malformed.frames[3].center=malformed.frames[2].center;reject([&]{(void)tempogram(malformed,r.decoded,rate);},"direct duplicate frame rejected");reject([&]{(void)fast_tempogram(malformed,r.decoded,rate);},"fast duplicate frame rejected");malformed=r;std::swap(malformed.frames[3],malformed.frames[4]);reject([&]{(void)tempogram(malformed,r.decoded,rate);},"direct reversed frame rejected");reject([&]{(void)fast_tempogram(malformed,r.decoded,rate);},"fast reversed frame rejected");
 malformed=r;malformed.frames[3].flux[0]=std::numeric_limits<double>::infinity();reject([&]{(void)tempogram(malformed,r.decoded,rate);},"direct nonfinite flux rejected");reject([&]{(void)fast_tempogram(malformed,r.decoded,rate);},"fast nonfinite flux rejected");
 malformed=r;malformed.frames[3].center++;direct=tempogram(malformed,r.decoded,rate);fast=fast_tempogram(malformed,r.decoded,rate);check(direct.size()==fast.size()&&std::equal(direct.begin(),direct.end(),fast.begin(),[](auto x,auto y){return x.bpm==y.bpm&&x.amplitude==y.amplitude;}),"irregular clock uses identical direct preparation");
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
