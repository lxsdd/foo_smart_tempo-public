#include "rhythm_late_selection.hpp"
#include "rhythm_pause_trial.hpp"
#include "rhythm_pause_conflict.hpp"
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
 namespace late=smart_tempo::rhythm_late_selection;
 auto split=solve(c,rate,{0,9000},PhaseTreatment::segment_conflict);
 check(split.selected==std::vector<std::size_t>{1,1}&&split.coverage==1.,"late same rate retains both original phase roles");
 check(split.links[0].kind==Edge::conflict&&split.segments.size()==2,"phase reset remains two observed beat segments");
 check(split.score==emission(x,rate)+emission(y,rate)-cost(x,y),"late path uses identical original transition and emission");
 auto different_rate=y;different_rate.bpm=140;
 auto constrained=late::conditioned({{gap(a,oa),x},{gap(b,ob),different_rate}},120);
 check(constrained[1].size()==1,"different tempo cannot enter the same rate path");
 auto partial=solve(std::move(constrained),rate,{0,9000},PhaseTreatment::segment_conflict);
 check(partial.coverage<.95,"real rate change is not constant full coverage");
 check(late::stable_rate_path(split),"same-rate phase reset preserves rate");
 auto low=x,high=y;low.bpm=116;high.bpm=124;
 auto broad=late::conditioned({{gap(a,oa),low},{gap(b,ob),high}},120);
 check(broad[0].size()==2&&broad[1].size()==2,"both near-anchor rates retained for comparison");
 auto spread=solve(std::move(broad),rate,{0,9000},PhaseTreatment::segment_conflict);
 check(spread.coverage==1.&&!late::stable_rate_path(spread),"whole-path rate spread cannot bypass original variation gate");
 late::Role role{};role.source={1,1};role.bpm=120;role.gate="eligible";role.section_scores={.8,.8,.8,.8};
 late::Role rival=role;rival.source={1,2};rival.bpm=60;rival.section_scores={.5,.5,.5,.5};
 check(late::choose_sections({role,rival})==std::optional<Identity>{role.source},"same original role wins every section");
 rival.section_scores={.5,.5,.9,.9};
 check(!late::choose_sections({role,rival}),"section winner change cannot select a scalar role");
 rival.section_scores={.79,.79,.79,.79};
 check(!late::choose_sections({role,rival}),"competitive section scores abstain");
 rival.gate="section_unqualified";rival.section_scores.clear();
 check(!late::choose_sections({role,rival}),"missing rival section cannot manufacture a winner");
 reject([&]{solve(c,rate,{0,9000},PhaseTreatment::segment_conflict,[]{throw std::invalid_argument("cancel");});},"late path cancellation");
 namespace pause=smart_tempo::rhythm_pause_trial;
 const unsigned pr=8000;const auto geo=feature_geometry(pr);
 FeatureRun raw{{0,Frame(pr)*24},{}};
 const Frame pa=Frame(pr)*6,pb=Frame(pr)*10,guard=2*Frame(.045*pr);
 for(Frame t=geo.fft_size/2;t+geo.fft_size/2<=raw.decoded.end;t+=geo.hop){
  Feature f{};f.center=t;f.rms=(t>=pa+guard&&t<pb-guard)?.001:.1;raw.frames.push_back(f);
 }
 const std::vector<Event> ev{{pa,1.,{}},{pb,1.,{}}};
 const auto gaps=pause::find_gaps(raw,ev,pr);
 check(gaps.size()==1&&gaps.front().quiet.begin==pa+guard&&gaps.front().quiet.end==pb-guard,"quiet interior requires positive observed energy contrast");
 const auto active=pause::active_spans(raw.decoded,gaps,pr);
 namespace pc=smart_tempo::rhythm_pause_conflict;
 Pulse ca{},cb{};ca.bpm=120;cb.bpm=80;
 std::vector<Event> ce;
 for(Frame t=0;t<Frame(pr)*6;t+=pr/2){ca.matched.push_back(t);Event e{t,1.,{}};e.flux[0]=1;ce.push_back(e);}
 for(Frame t=pr/8;t<Frame(pr)*6;t+=3*pr/4){cb.matched.push_back(t);Event e{t,1.,{}};e.flux[3]=1;ce.push_back(e);}
 std::sort(ce.begin(),ce.end(),[](const Event& a,const Event& b){return a.frame<b.frame;});
 const auto co=pc::inspect(ca,cb,ce,{0,Frame(pr)*6},pr);
 check(co.joint==Frame(pr)*6&&co.measured&&co.distinct,"active competing layers retain joint and distinct evidence");
 cb.matched.erase(cb.matched.begin()+2,cb.matched.end());
 const auto sparse=pc::inspect(ca,cb,ce,{0,Frame(pr)*6},pr);
 check(!sparse.joint&&!sparse.measured&&!sparse.distinct,"sparse rival is not sustained evidence or proof of absence");
 check(active.size()==2&&active.front().end==pa+guard&&active.back().begin==pb-guard,"active spans do not bridge pause");
 auto noisy=raw;for(auto& f:noisy.frames)f.rms=.1;
 check(pause::find_gaps(noisy,ev,pr).empty(),"onset absence with sustained energy is not quiet");
 noisy=raw;noisy.frames.erase(noisy.frames.begin()+10);
 reject([&]{(void)pause::find_gaps(noisy,ev,pr);},"missing audio feature cannot certify pause");
 reject([&]{(void)pause::find_gaps(raw,ev,pr,[]{throw std::invalid_argument("cancel");});},"pause cancellation");
 pause::Role first{{1,1},120,"eligible",{.8,.8},true},second{{1,2},60,"eligible",{.5,.9},false};
 check(!pause::choose({first,second}),"missing-local rival still prevents a false consistent winner");
 second.scores={.5,.5};check(pause::choose({first,second})==std::optional<Identity>{first.source},"same original candidate wins across active regions");
 second.scores={.79,.79};check(!pause::choose({first,second}),"competitive active roles abstain");
 auto different=z;different.bpm=140;check(link(x,different,rate).kind==Edge::tempo_change,"tempo change is not a phase confirmation");
 auto thin=z;thin.matched={3100,6600,8100};check(link(x,thin,rate).kind==Edge::insufficient,"sparse overlap remains unproven");
 auto later=node({6500,11000},{6500,11000},{4,2},100,.95);check(link(x,later,rate).kind==Edge::no_overlap,"nonoverlap unproven");p=solve({{gap(a,a),node(a,a,{2,2},100,.96)},{gap(later.support,later.owned),later}},rate,{0,11000});check(p.segments.size()==2,"no beat segment bridges audio gap");
 c=rows;c[1][2].source=c[1][1].source;reject([&]{solve(c,rate,{0,9000});},"duplicate source ID rejected");
 c=rows;c[1][2].matched.push_back(c[1][2].matched.back());reject([&]{solve(c,rate,{0,9000});},"duplicate observed beat rejected");
 c=rows;c[0][1].evidence.score=std::numeric_limits<double>::quiet_NaN();reject([&]{solve(c,rate,{0,9000});},"nonfinite evidence rejected");
 c=rows;c[1][2].owned.begin--;reject([&]{solve(c,rate,{0,9000});},"ownership drift rejected");
 c=rows;c[1][2].matched.front()=2999;reject([&]{solve(c,rate,{0,9000});},"unobserved extent rejected");
 // Measured peak support at an artificial window edge: borrow the halo,
 // but do not emit its events or normalize on its energy.
 FeatureRun halo{{0,1000},{}};
 for(Frame t=10;t<1000;t+=10){Feature feature{};feature.center=t;halo.frames.push_back(feature);}
 auto set_flux=[&](Frame t,double value){halo.frames.at(t/10-1).flux[0]=value;};
 set_flux(300,.8);set_flux(590,1.);set_flux(650,10.);
 auto hf=halo.frames.cbegin()+29,hl=halo.frames.cbegin()+59;
 const auto cut=feature_detail::events_range(halo.decoded,hf,hl,1000,10);
 const auto kept=feature_detail::events_range(halo.decoded,hf,hl,1000,10,{},std::make_pair(hf-3,hl+3));
 check(cut.empty()&&kept.size()==2&&kept.front().frame==300&&kept.back().frame==590,"real edge context, support-only normalization/emission");
 set_flux(610,2.);
 const auto competed=feature_detail::events_range(halo.decoded,hf,hl,1000,10,{},std::make_pair(hf-3,hl+3));
 check(competed.size()==1&&competed.front().frame==300,"strong halo suppresses artificial boundary peak but is never emitted");
 reject([&]{(void)feature_detail::events_range(halo.decoded,hf,hl,1000,10,[]{throw std::invalid_argument("cancel");},std::make_pair(hf-3,hl+3));},"local context cancellation");
 // Full role, exact nested alias, and a distinct other role.
 namespace roles=smart_tempo::rhythm_pulse_research;
 ResearchResult role_board;role_board.observations.push_back({{100,1},{0,24000}});
 Pulse full{{100,2},{100,1},120,1,1,1,{}},sub{{100,3},{100,1},60,1,1,1,{}},other{{100,4},{100,1},80,1,1,1,{}};
 std::vector<Event> role_events;
 for(Frame t=0;t<24000;t+=500){full.matched.push_back(t);if(t%1000==0)sub.matched.push_back(t);Event e{t,1.,{}};e.flux[0]=1;role_events.push_back(e);}
 for(Frame t=125;t<24000;t+=750){other.matched.push_back(t);Event e{t,1.,{}};e.flux[3]=1;role_events.push_back(e);}
 std::sort(role_events.begin(),role_events.end(),[](const Event& u,const Event& v){return u.frame<v.frame;});
 role_board.pulses={full,sub,other};role_board.onsets.push_back(role_events);
 const roles::LayerPair main_pair{full.id,other.id,120,80},alias_pair{other.id,sub.id,80,60};
 auto chosen=roles::unique_role_pair({main_pair,alias_pair},role_board);
 check(chosen&&chosen->a==full.id&&chosen->b==other.id,"nested same-spectrum source role cannot delete original pair");
 chosen=roles::unique_role_pair({alias_pair,main_pair},role_board);
 check(chosen&&chosen->a==full.id,"pair result independent of enumeration");
 auto shifted=sub;shifted.matched[0]=125;
 check(!roles::nested_role_alias(full,shifted,role_events,{0,24000}),"equal ratio with nonincluded events is not an alias");
 auto distinct_flux=role_events;
 for(auto& e:distinct_flux)if(e.frame%1000==500){e.flux[0]=0;e.flux[2]=1;}
 check(!roles::nested_role_alias(full,sub,distinct_flux,{0,24000}),"genuine distinct spectral subdivision not collapsed");
 auto sparse_alias=sub;sparse_alias.matched.resize(3);
 check(!roles::nested_role_alias(full,sparse_alias,role_events,{0,24000}),"unmeasured spectrum does not prove equivalence");
 check(!roles::unique_role_pair({main_pair,{full.id,sub.id,120,60}},role_board),"unexplained third relation cannot be collapsed");
 auto same_rate_board=role_board;auto different_source=other;different_source.id={100,5};same_rate_board.pulses.push_back(different_source);
 check(!roles::unique_role_pair({main_pair,{full.id,different_source.id,120,80}},same_rate_board),"same BPM does not establish same source role");
 reject([&]{(void)roles::unique_role_pair({main_pair,main_pair},role_board);},"duplicate role explanation rejected");
 reject([&]{(void)roles::unique_role_pair({{full.id,{100,99},120,80}},role_board);},"foreign role source rejected");
 auto scoped=pc::scoped_board(role_board,{0,6000},1000);
 scoped.pulses.erase(scoped.pulses.begin()+1);
 auto sparse_board=scoped;sparse_board.observations[0].decoded.end=24000;
 check(relations(sparse_board,0,1000).empty(),"global occupancy hides sparse-region roles");
 const auto recovered_edges=pc::scoped_conflicts(sparse_board,{{0,6000}},1000);
 check(recovered_edges.size()==1&&recovered_edges.front().a==full.id&&recovered_edges.front().b==other.id,"same-support topology recovers existing independent roles");
 reject([&]{(void)pc::scoped_board(sparse_board,{0,24001},1000);},"role scope rejects foreign extent");
 auto invalid_scope=sparse_board;invalid_scope.pulses[0].matched.push_back(19001);
 reject([&]{(void)pc::scoped_board(invalid_scope,{0,6000},1000);},"invalid original frame cannot disappear at scope boundary");
 reject([&]{(void)pc::scoped_conflicts(sparse_board,{{0,6000}},1000,[]{throw std::invalid_argument("cancel");});},"role scope cancellation");
 check(solve({},rate,{0,9000}).segments.empty(),"empty board no invented beat");std::cout<<"TOTAL "<<n<<"/"<<n<<'\n';}
