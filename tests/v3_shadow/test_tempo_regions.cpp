#include "rhythm_tempo_regions.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_regions;
struct Interval {unsigned first_source,last_source;double first_bpm,last_bpm;std::uint64_t first,last;};
unsigned passed=0,failed=0;
void check(bool ok,const char* s){std::cout<<(ok?"PASS ":"FAIL ")<<s<<'\n';ok?++passed:++failed;}
template<class F> void reject(F fn,const char* s){bool caught=false;try{fn();}catch(const std::invalid_argument&){caught=true;}check(caught,s);}
int main(){try{
 const std::vector<Interval> input{{1,1,120,120,0,500},{1,2,120,121,500,1000},{2,2,121,121,1000,1500},
  {3,3,180,180,1800,2133},{3,4,180,181,2133,2466},{4,4,181,181,2466,2799},
  {5,5,120,120,4000,4500}};
 auto r=tempo_regions(input,1000);check(r.size()==2,"distinct tempo regions without invented bridge or isolated interval");
 check(r[0].first==0&&r[0].last==1500&&r[0].first_interval==0&&r[0].interval_count==3,"first observed extent and range");
 check(r[1].first==1800&&r[1].last==2799&&r[1].first_interval==3&&r[1].interval_count==3,"second observed extent and range");
 check(r[0].candidate_bpm==120&&r[0].source_interval==0&&!r[0].source_last_endpoint&&r[0].observed_rate_bpm==120,"measured candidate and deterministic tie");
 for(auto& q:r){const auto& w=input[q.source_interval];check(q.candidate_bpm==(q.source_last_endpoint?w.last_bpm:w.first_bpm)&&q.source_interval>=q.first_interval&&q.source_interval-q.first_interval<q.interval_count,"candidate identity retained through source interval");}
 check(tempo_regions(std::vector<Interval>{},1000).empty(),"empty input no tempo region");
 auto same=input;same[3]={3,3,120,120,1800,2300};same[4]={3,4,120,120,2300,2800};same[5]={4,4,120,120,2800,3300};check(tempo_regions(same,1000).size()==2,"equal BPM separated across a gap");
 std::vector<Interval> drift{{1,2,100,103,0,590},{2,3,103,106,590,1164},{3,4,106,109,1164,1722},{4,4,109,109,1722,2272}};
 auto d=tempo_regions(drift,1000);check(d.size()==1&&d[0].first_interval==2&&d[0].interval_count==2,"bounded range prevents single-link gradual drift chaining");
 reject([&]{tempo_regions(input,0);},"zero sample clock");auto bad=input;bad[1].first=400;reject([&]{tempo_regions(bad,1000);},"overlapping interval rejected");bad=input;bad[1].first_source=99;reject([&]{tempo_regions(bad,1000);},"same frame different source rejected");bad=input;bad[0].first_bpm=std::numeric_limits<double>::quiet_NaN();reject([&]{tempo_regions(bad,1000);},"nonfinite BPM rejected");bad=input;bad[0].last_bpm=180;reject([&]{tempo_regions(bad,1000);},"inconsistent endpoint BPM rejected");bad=input;bad[0].first_bpm=bad[0].last_bpm=60;reject([&]{tempo_regions(bad,1000);},"unmeasured interval rate rejected");
 std::vector<Interval> long_run;for(unsigned i=0;i<1000;++i)long_run.push_back({1,1,120,120,i*500ULL,(i+1)*500ULL});unsigned calls=0;auto x=tempo_regions(long_run,1000,[&]{++calls;});check(x.size()==1&&x[0].interval_count==1000&&calls>20,"linear scan and representative search poll cancellation");
 bool stopped=false;unsigned seen=0;try{tempo_regions(long_run,1000,[&]{if(++seen==20)throw std::runtime_error("cancel");});}catch(const std::runtime_error&){stopped=true;}check(stopped&&seen==20&&tempo_regions(long_run,1000)[0].interval_count==1000,"cancelled scan leaves immutable input reusable");
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
