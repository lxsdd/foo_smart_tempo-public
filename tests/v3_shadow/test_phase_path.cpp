#include "rhythm_phase_path.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r5e;
int main(){unsigned n=0;auto check=[&](bool ok,const char* s){if(!ok)throw std::runtime_error(s);++n;std::cout<<"PASS "<<s<<'\n';};auto reject=[&](auto fn,const char* s){try{fn();}catch(const std::invalid_argument&){check(true,s);return;}check(false,s);};
 unsigned rate=1000;Span a{0,6000},b{3000,9000},oa{0,4500},ob{4500,9000};
 auto gap=[](Span s,Span o){return SliceChoice{s,o,std::nullopt,0,{}, {}};};
 auto node=[](Span s,Span o,Identity id,Frame offset,double score){SliceChoice c{s,o,id,120,{}, {}};c.evidence.score=score;for(Frame t=s.begin+offset;t<s.end;t+=500)c.matched.push_back(t);return c;};
 auto x=node(a,oa,{2,2},100,.96),y=node(b,ob,{3,2},350,.99),z=node(b,ob,{3,3},100,.90);
 check(link(x,y,rate).kind==Edge::conflict,"opposite phase despite equal BPM");check(link(x,z,rate).kind==Edge::coherent,"matched overlap");
 auto rows=std::vector<std::vector<SliceChoice>>{{gap(a,oa),x},{gap(b,ob),y,z}};auto p=solve(rows,rate,{0,9000});check(p.selected==std::vector<std::size_t>{1,2},"lower emission same-phase node wins globally");check(p.links[0].kind==Edge::coherent&&p.segments.size()==1,"one evidenced beat segment");check(p.coverage==1.,"ownership union exactly once");
 auto c=rows;c[1].pop_back();p=solve(c,rate,{0,9000});check(p.selected[0]==0||p.selected[1]==0,"no compatible node requires gap");check(p.coverage==.5,"gap cannot count coverage");
 auto different=z;different.bpm=140;check(link(x,different,rate).kind==Edge::tempo_change,"tempo change is not a phase confirmation");
 auto thin=z;thin.matched={3100,6600,8100};check(link(x,thin,rate).kind==Edge::insufficient,"sparse overlap remains unproven");
 auto later=node({6500,11000},{6500,11000},{4,2},100,.95);check(link(x,later,rate).kind==Edge::no_overlap,"nonoverlap unproven");p=solve({{gap(a,a),node(a,a,{2,2},100,.96)},{gap(later.support,later.owned),later}},rate,{0,11000});check(p.segments.size()==2,"no beat segment bridges audio gap");
 c=rows;c[1][2].source=c[1][1].source;reject([&]{solve(c,rate,{0,9000});},"duplicate source ID rejected");
 c=rows;c[1][2].matched.push_back(c[1][2].matched.back());reject([&]{solve(c,rate,{0,9000});},"duplicate observed beat rejected");
 c=rows;c[0][1].evidence.score=std::numeric_limits<double>::quiet_NaN();reject([&]{solve(c,rate,{0,9000});},"nonfinite evidence rejected");
 c=rows;c[1][2].owned.begin--;reject([&]{solve(c,rate,{0,9000});},"ownership drift rejected");
 c=rows;c[1][2].matched.front()=2999;reject([&]{solve(c,rate,{0,9000});},"unobserved extent rejected");
 check(solve({},rate,{0,9000}).segments.empty(),"empty board no invented beat");std::cout<<"TOTAL "<<n<<"/"<<n<<'\n';}
