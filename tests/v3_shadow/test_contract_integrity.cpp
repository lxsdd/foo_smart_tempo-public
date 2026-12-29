#include "rhythm_contract.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r0;
int main(){
 unsigned pass=0,fail=0;
 auto check=[&](bool ok,const char* name){std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';ok?++pass:++fail;};
 auto reject=[&](const char* name,auto work){bool failed=false;try{work();}catch(const std::invalid_argument&){failed=true;}check(failed,name);};
 const Hypothesis h{{1,2},{{1,1}},{{{0,8000,16000}}}};
 const auto c=coverage({{0,16001},{0,16001},{32000,40000}},40000);
 validate_coverage(c);check(c.unique_frames==24001&&c.read_frames==40002,"valid merged coverage with duplicate read");
 auto t=tempo_stats(h,c,16000);check(t.mean_rate_bpm==120&&t.supported_frames==16000&&t.covered_interval_fraction==16000./24001,"unchanged tempo and decoded fraction");
 validate_coverage({});check(true,"canonical empty summary");
 const auto m=std::numeric_limits<Frame>::max();validate_coverage(coverage({{0,m}},m));check(true,"max representable extent");
 auto bad=[&](const char* name,Coverage x){reject(name,[&]{(void)tempo_stats(h,x,16000);});};
 auto x=c;--x.unique_frames;bad("forged reduced coverage denominator",x);
 x=c;++x.unique_frames;bad("forged inflated coverage denominator",x);
 x=c;x.read_frames=x.unique_frames-1;bad("impossible read count",x);
 x=c;x.spans.push_back({45000,45000});bad("empty appended span",x);
 x=c;x.spans.push_back({45001,45000});bad("reversed appended span",x);
 bad("overlapping spans",{{{0,16001},{16000,20000}},20000,20001});
 bad("adjacent unmerged spans",{{{0,16001},{16001,20000}},20000,20000});
 bad("out of order spans",{{{32000,40000},{0,16001}},24001,24001});
 bad("duplicated span",{{{0,16001},{0,16001}},32002,32002});
 reject("empty with positive reads",[]{validate_coverage({{},0,1});});
 reject("empty with positive unique count",[]{validate_coverage({{},1,1});});
 reject("empty quantile",[]{(void)quantile({},.5);});
 const auto nan=std::numeric_limits<double>::quiet_NaN(),inf=std::numeric_limits<double>::infinity(),max=std::numeric_limits<double>::max();
 reject("NaN before sort",[&]{(void)quantile({1,nan,3},.5);});
 reject("positive infinity",[&]{(void)quantile({1,inf},.5);});
 reject("infinity outside interpolation bracket",[&]{(void)quantile({1,2,inf},0);});
 reject("negative infinity",[&]{(void)quantile({-inf,1},.5);});
 reject("overflowed interpolation",[&]{(void)quantile({-max,max},.5);});
 reject("NaN quantile fraction",[&]{(void)quantile({1,2},nan);});
 check(quantile({4,2,1,3},.5)==2.5&&quantile({3},.9)==3,"unchanged finite quantile");
 Result r{1,16001,16000,{{{1,1},{0,16001}}},{h},Outcome::proposed,Identity{1,2},Identity{1,2}};
 validate(r);check(true,"valid proposed witness");
 r.selected.reset();r.terminal_witness.reset();
 for(auto status:{Outcome::cancelled,Outcome::incomplete,Outcome::insufficient}){r.outcome=status;validate(r);check(true,"valid nonselection");}
 for(auto status:{static_cast<Outcome>(-1),static_cast<Outcome>(5),static_cast<Outcome>(99)}){r.outcome=status;reject("unknown terminal enum",[&]{validate(r);});}
 std::cout<<"TOTAL "<<pass<<" PASS / "<<fail<<" FAIL\n";return fail?1:0;
}
