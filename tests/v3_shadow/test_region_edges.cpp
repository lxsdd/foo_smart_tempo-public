#include "rhythm_region_edges.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_regions;
struct Event {std::uint64_t frame;};
unsigned passed=0,failed=0;
void check(bool v,const char* s){std::cout<<(v?"PASS ":"FAIL ")<<s<<'\n';v?++passed:++failed;}
template<class F> void reject(F fn,const char* s){bool caught=false;try{fn();}catch(const std::invalid_argument&){caught=true;}check(caught,s);}
TempoRegion region(std::uint64_t first,std::uint64_t last,double bpm){TempoRegion r;r.first=first;r.last=last;r.interval_count=2;r.candidate_bpm=bpm;return r;}
int main(){try{
 const std::vector<TempoRegion> rows{region(1200,2400,100),region(3800,4600,150)};
 const std::vector<Event> ev{{0},{600},{1200},{1800},{2400},{3000},{3400},{3800},{4200},{4600},{5000},{5400},{5800}};
 auto x=region_edges(rows,ev,1000);check(x.size()==2&&x[0].left==std::vector<std::uint64_t>{0,600}&&x[1].right==std::vector<std::uint64_t>{5000,5400},"bounded actual outer observations");
 check(x[0].right==std::vector<std::uint64_t>{3000}&&x[1].left==std::vector<std::uint64_t>{3000,3400},"distinct rates meet only at observed shared onset");
 auto gap=ev;gap.erase(gap.begin()+5);x=region_edges(rows,gap,1000);check(x[0].right.empty()&&x[1].left==std::vector<std::uint64_t>{3400},"missing beat not bridged");
 auto extra=ev;extra.insert(extra.begin()+5,{2600});x=region_edges(rows,extra,1000);check(x[0].right.empty(),"intervening onset blocks extension");
 auto missing=ev;missing.erase(missing.begin()+4);x=region_edges(rows,missing,1000);check(x[0].right.empty(),"unobserved raw anchor cannot extend");
 auto related=rows;related[1].candidate_bpm=200;x=region_edges(related,ev,1000);check(x[0].right.empty()&&x[1].left.empty(),"integer relation remains unresolved");
 related[1].candidate_bpm=100;x=region_edges(related,ev,1000);check(x[0].right.empty()&&x[1].left.empty(),"same tempo gap remains unresolved");
 std::vector<TempoRegion> conflict{region(0,1200,100),region(2300,3320,118)};std::vector<Event> ambiguous{{0},{600},{1200},{1750},{2300},{2810},{3320}};x=region_edges(conflict,ambiguous,1000);check(x[0].right.empty()&&x[1].left.empty(),"competing positive-duration claims both discarded");
 check(region_edges(std::vector<TempoRegion>{},ev,1000).empty(),"empty regions");x=region_edges(rows,std::vector<Event>{},1000);check(x[0].left.empty()&&x[1].right.empty(),"no raw observations no extension");
 reject([&]{region_edges(rows,ev,0);},"zero sample clock");auto bad=rows;bad[1].first=2000;reject([&]{region_edges(bad,ev,1000);},"overlap rejected");bad=rows;bad[0].candidate_bpm=0;reject([&]{region_edges(bad,ev,1000);},"invalid rate rejected");auto dup=ev;dup[1]=dup[0];reject([&]{region_edges(rows,dup,1000);},"duplicate raw onset rejected");
 bool stopped=false;unsigned calls=0;try{region_edges(rows,ev,1000,[&]{if(++calls==2)throw std::runtime_error("cancel");});}catch(const std::runtime_error&){stopped=true;}check(stopped&&region_edges(rows,ev,1000)[0].right.size()==1,"cancellation leaves input reusable");
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
