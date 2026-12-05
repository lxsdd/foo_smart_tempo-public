#include "rhythm_contract.hpp"
#include <iostream>
#include <string>
using namespace smart_tempo::rhythm_r0;
int passed=0, failed=0;
void check(bool b,const char* n){if(b){++passed;std::cout<<"PASS "<<n<<'\n';}else{++failed;std::cout<<"FAIL "<<n<<'\n';}}
template<class F> void rejects(const char* n,F f){try{f();check(false,n);}catch(const std::invalid_argument&){check(true,n);}}
bool near(double a,double b){return std::abs(a-b)<1e-10;}
Hypothesis h(std::uint64_t id,std::vector<Frame> beats){return {{1,id},{{1,1}},{{std::move(beats)}}};}
Result base(){return {1,160001,16000,{{{1,1},{0,160001}}},{h(2,{0,8000,16000,24000,32000}),h(3,{0,8000,16000,24000,32000})},Outcome::proposed,Identity{1,2},Identity{1,2}};}
int main(){
 auto c=coverage({{0,100},{50,150},{0,100},{180,200}},200);
 check(c.unique_frames==170 && c.read_frames==320,"overlap counted once");
 check(c.spans.size()==2,"coverage retains gaps");
 auto repeat=coverage(std::vector<Span>(50,{0,304000}),320000);
 check(repeat.unique_frames==304000&&repeat.read_frames==15200000,"50 identical reads do not increase unique coverage");
 check(coverage({{10,20},{0,10}},20).spans.size()==1,"adjacent reads join");
 rejects("zero length read",[]{coverage({{0,0}},20);});
 rejects("out of track read",[]{coverage({{0,21}},20);});
 rejects("overflow of repeated reads",[]{auto m=std::numeric_limits<Frame>::max();coverage({{0,m},{0,m}},m);});
 auto full=coverage({{0,160001}},160001);
 auto a=tempo_stats(h(2,{0,8000,16000,24000,32000}),full,16000);
 check(near(a.mean_rate_bpm,120)&&near(a.median_interval_bpm,120),"constant 120 bpm interval math");
 check(near(a.p90_relative_interval_deviation,0),"constant interval dispersion zero");
 auto b=tempo_stats(h(3,{0,12000,24000,36000,48000}),full,16000);
 check(near(b.mean_rate_bpm,80)&&near(a.mean_rate_bpm/b.mean_rate_bpm,1.5),"3:2 pulse relationship preserved");
 auto v=tempo_stats(h(2,{0,8000,16000,26000,36000}),full,16000);
 check(v.p90_relative_interval_deviation>0&&near(v.mean_rate_bpm,106.66666666666667),"variable tempo not stable");
 auto g=h(2,{0,8000,16000});g.segments.push_back({{80000,88000,96000}});
 auto gc=coverage({{0,16001},{80000,96001}},160001);
 auto gs=tempo_stats(g,gc,16000);
 check(near(gs.mean_rate_bpm,120)&&gs.supported_frames==32000&&gs.interval_count==4,"no fabricated intervals across gaps");
 check(gs.covered_interval_fraction>0.99&&static_cast<double>(gs.supported_frames)/160001<0.21,"decoded coverage is not track coverage");
 rejects("gap crossing",[&]{tempo_stats(h(2,{0,8000,88000}),gc,16000);});
 rejects("duplicated beat",[&]{tempo_stats(h(2,{0,8000,8000}),full,16000);});
 rejects("descending beats",[&]{tempo_stats(h(2,{0,16000,8000}),full,16000);});
 rejects("beat on exclusive end",[]{tempo_stats(h(2,{0,10}),coverage({{0,10}},10),16000);});
 rejects("empty intervals",[&]{tempo_stats(h(2,{0}),full,16000);});
 rejects("overlapping beat segments",[&]{auto x=h(2,{0,8000,16000});x.segments.push_back({{8000,24000}});tempo_stats(x,full,16000);});
 auto r=base();validate(r);check(true,"valid distinct equal-BPM sources");
 r.terminal_witness=Identity{1,3};rejects("same BPM swapped identity",[&]{validate(r);});
 r=base();r.hypotheses[1].id=r.hypotheses[0].id;rejects("duplicate candidate id",[&]{validate(r);});
 r=base();r.hypotheses[0].observation_ids={{9,1}};rejects("foreign analysis parent",[&]{validate(r);});
 r=base();r.hypotheses[0].observation_ids.clear();rejects("missing source parents",[&]{validate(r);});
 r=base();r.hypotheses[0].observation_ids.push_back({1,1});rejects("duplicate observation parent",[&]{validate(r);});
 r=base();r.observations[0].decoded.end=8001;rejects("beats outside parent coverage",[&]{validate(r);});
 r=base();r.selected=Identity{1,99};r.terminal_witness=r.selected;rejects("invented selected source",[&]{validate(r);});
 r=base();r.outcome=Outcome::cancelled;rejects("cancelled selection",[&]{validate(r);});
 r=base();r.outcome=Outcome::ambiguous;r.selected.reset();r.terminal_witness.reset();validate(r);check(true,"ambiguous retains alternatives without selection");
 r.hypotheses.pop_back();rejects("false ambiguity without alternatives",[&]{validate(r);});
 r=base();r.outcome=Outcome::insufficient;r.hypotheses.clear();r.observations.clear();r.selected.reset();r.terminal_witness.reset();validate(r);check(true,"no evidence produces no selection");
 std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}
