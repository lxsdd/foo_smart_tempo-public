#include "rhythm_subdivision.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_subdivision;
struct Event {std::uint64_t frame;};
unsigned passed=0,failed=0;
void check(bool ok,const char* s){std::cout<<(ok?"PASS ":"FAIL ")<<s<<'\n';ok?++passed:++failed;}
template<class F> void reject(F fn,const char* s){bool caught=false;try{fn();}catch(const std::invalid_argument&){caught=true;}check(caught,s);}
int main(){try{
 std::vector<std::uint64_t> beats;for(unsigned i=0;i<=24;++i)beats.push_back(600*i);
 auto make=[&](unsigned a,unsigned b,bool triple=false,bool sparse=false){std::vector<Event> ev;for(unsigned i=0;i<24;++i){ev.push_back({beats[i]});if(!sparse||i%3==0){ev.push_back({beats[i]+(i<12?a:b)});if(triple)ev.push_back({beats[i]+400});}}ev.push_back({beats.back()});return ev;};
 auto p=measure_subdivision(beats,make(300,300),100,1000);check(p.shape==Shape::straight_binary&&p.phase[0]==.5&&p.phase[1]==.5,"straight measured subdivision");
 p=measure_subdivision(beats,make(400,400),100,1000);check(p.shape==Shape::late_binary&&std::abs(p.phase[0]-2./3)<1e-12,"late measured subdivision");
 p=measure_subdivision(beats,make(200,200),100,1000);check(p.shape==Shape::early_binary,"early measured subdivision");
 p=measure_subdivision(beats,make(300,400),100,1000);check(p.shape==Shape::unresolved,"changing subdivision not forced into one shape");
 p=measure_subdivision(beats,make(200,200,true),100,1000);check(p.shape==Shape::unresolved&&p.multiple[0]==12&&p.multiple[1]==12,"triplet cells not binary swing");
 p=measure_subdivision(beats,make(400,400,false,true),100,1000);check(p.shape==Shape::unresolved&&p.observed[0]==4,"sparse fills not sustained subdivision");
 p=measure_subdivision(beats,make(50,50),100,1000);check(p.shape==Shape::unresolved&&p.observed[0]==0,"edge attacks not offbeats");
 auto ev=make(400,400);auto gap=beats;gap.erase(gap.begin()+10);p=measure_subdivision(gap,ev,100,1000);check(p.eligible[0]+p.eligible[1]==22&&p.shape==Shape::late_binary,"missing beat not bridged");
 auto jitter=make(400,400);for(unsigned i=0;i<24;++i)jitter[2*i+1].frame+=i%2?12:0;p=measure_subdivision(beats,jitter,100,1000);check(p.shape==Shape::late_binary&&p.prediction_error[0]<.02,"bounded timing jitter");
 auto inconsistent=make(340,340);for(unsigned i=0;i<24;++i)inconsistent[2*i+1].frame+=(i%2?100:0);p=measure_subdivision(beats,inconsistent,100,1000);check(p.shape==Shape::unresolved,"same medians cannot hide high prediction error");
 reject([&]{measure_subdivision(beats,ev,0,1000);},"invalid tempo");reject([&]{measure_subdivision(beats,ev,100,0);},"invalid clock");auto bad=beats;bad[2]++;reject([&]{measure_subdivision(bad,ev,100,1000);},"unobserved endpoint rejected");bad=beats;bad[2]=bad[1];reject([&]{measure_subdivision(bad,ev,100,1000);},"duplicate beat rejected");auto e=ev;e[2]=e[1];reject([&]{measure_subdivision(beats,e,100,1000);},"duplicate event rejected");
 unsigned calls=0;bool stopped=false;try{measure_subdivision(beats,ev,100,1000,[&]{if(++calls==2)throw std::runtime_error("cancel");});}catch(const std::runtime_error&){stopped=true;}check(stopped&&calls==2,"cancellation stops publication");
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
