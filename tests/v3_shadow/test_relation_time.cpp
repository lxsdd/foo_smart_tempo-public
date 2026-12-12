#include "rhythm_relation_receipt.hpp"
#include "rhythm_fusion.hpp"
#include <iostream>
#include <sstream>
#include <locale>
using namespace smart_tempo::rhythm_r3;
unsigned pass=0,fail=0;
void check(bool ok,const char* name){std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';ok?++pass:++fail;}
template<class F> void reject(F f,const char* name){bool caught=false;try{f();}catch(const std::invalid_argument&){caught=true;}check(caught,name);}
std::vector<float> signal(unsigned sr,unsigned mode){
 std::vector<float> pcm(sr*24);
 auto pulse=[&](double time,double hz,double amp){auto at=std::size_t(std::llround(time*sr));for(unsigned j=0;j<100&&at+j<pcm.size();++j)pcm[at+j]+=float(amp*std::exp(-double(j)/40)*std::sin(2*pi*hz*j/sr));};
 // The fixture parameters are used only to generate audio. No reference
 // tempo, class or grid is passed to the extractor or candidate analyzer.
 for(unsigned i=0;i<72;++i){double t=.15+i/3.;if(mode!=2||t<18)pulse(t,240,.42);}
 for(unsigned i=0;i<48;++i){double t=.15+i/2.;if(mode!=1&&(mode!=2||t>=6))pulse(t,730,.42);}
 if(mode==3)for(unsigned i=0;i<144;++i)pulse(.15+i/6.,1500,.1);
 return pcm;
}
const Pulse& source(const ResearchResult& r,Identity id){auto it=std::find_if(r.pulses.begin(),r.pulses.end(),[&](const Pulse& p){return p.id==id;});if(it==r.pulses.end())throw std::logic_error("foreign source");return *it;}
void exact_counts(const RelationEvidence& q,const ResearchResult& g){
 const auto& a=source(g,q.pair.a);const auto& b=source(g,q.pair.b);const auto extent=g.observations.at(0).decoded;
 std::size_t na=0,nb=0,ns=0;Frame next=extent.begin;bool valid=true;
 for(auto w:q.windows){std::size_t aa=0,bb=0,ss=0;for(auto t:a.matched)if(t>=w.span.begin&&t<w.span.end){++aa;ss+=std::binary_search(b.matched.begin(),b.matched.end(),t);}for(auto t:b.matched)if(t>=w.span.begin&&t<w.span.end)++bb;
  valid=valid&&w.span.begin==next&&w.span.end>w.span.begin&&w.span.end<=extent.end&&aa==w.matched_a&&bb==w.matched_b&&ss==w.shared;next=w.span.end;na+=aa;nb+=bb;ns+=ss;
 }
 check(valid&&next==extent.end&&na==a.matched.size()&&nb==b.matched.size()&&q.pair.exclusive_a==1.-double(ns)/na&&q.pair.exclusive_b==1.-double(ns)/nb,"window counts conserve original observed event identities");
}
int main(int argc,char** argv){try{
 const unsigned rate=1200;const Span span{0,24*rate};Pulse a{{1,2},{1,1},180,1,1,1,{}},b{{1,3},{1,1},120,1,1,1,{}};
 for(Frame t=100;t<span.end;t+=400)a.matched.push_back(t);
 for(Frame t=100;t<span.end;t+=600)b.matched.push_back(t);
 auto w=relation_windows(a,b,span,rate);check(w.size()==4&&std::all_of(w.begin(),w.end(),[](auto x){return x.supported_a&&x.supported_b&&x.matched_a==18&&x.matched_b==12&&x.shared==6;}),"complete 3:2 co-occurring support");
 auto x=a,y=b;x.matched.erase(std::lower_bound(x.matched.begin(),x.matched.end(),18*rate),x.matched.end());y.matched.erase(y.matched.begin(),std::lower_bound(y.matched.begin(),y.matched.end(),6*rate));w=relation_windows(x,y,span,rate);check(w.size()==4&&w[0].supported_a&&!w[0].supported_b&&w[1].supported_a&&w[1].supported_b&&w[2].supported_a&&w[2].supported_b&&!w[3].supported_a&&w[3].supported_b,"local coexistence versus separate sections");
 x=a;y=b;x.matched.erase(std::lower_bound(x.matched.begin(),x.matched.end(),12*rate),x.matched.end());y.matched.erase(y.matched.begin(),std::lower_bound(y.matched.begin(),y.matched.end(),12*rate));w=relation_windows(x,y,span,rate);check(std::none_of(w.begin(),w.end(),[](auto q){return q.supported_a&&q.supported_b;}),"alternating sections not joint support");
 w=relation_windows(a,a,span,rate);check(std::none_of(w.begin(),w.end(),[](auto q){return q.supported_a||q.supported_b;}),"identical grid has no exclusive evidence");
 x=a;y=b;x.matched.clear();y.matched.clear();w=relation_windows(x,y,{0,8*rate},rate);check(w.size()==1&&w[0].span.end==8*rate&&!w[0].supported_a&&!w[0].supported_b,"short tail merged and empty observation not evidence");
 w=relation_windows(x,y,{0,9*rate},rate);check(w.size()==2&&w[0].span.end==6*rate&&w[1].span.begin==6*rate&&w[1].span.end==9*rate,"three-second tail retained");
 const Frame max=std::numeric_limits<Frame>::max();w=relation_windows(x,y,{max-8*rate,max},rate);check(w.size()==1&&w.front().span.end==max,"near-maximum frame clock");
 x.matched={0,6*rate};y.matched={0,6*rate};w=relation_windows(x,y,{0,9*rate},rate);check(w[0].shared==1&&w[1].shared==1&&!w[0].supported_a&&!w[1].supported_b,"half-open boundary and insufficient counts");
 reject([&]{relation_windows(a,b,span,0);},"zero sample rate rejected");reject([&]{relation_windows(a,b,{100,100},rate);},"empty extent rejected");x=a;x.bpm=std::numeric_limits<double>::quiet_NaN();reject([&]{relation_windows(x,b,span,rate);},"nonfinite tempo rejected");x=a;std::swap(x.matched[0],x.matched[1]);reject([&]{relation_windows(x,b,span,rate);},"unordered matches rejected");x=a;x.matched[1]=x.matched[0];reject([&]{relation_windows(x,b,span,rate);},"duplicate matches rejected");x=a;x.matched.push_back(span.end);reject([&]{relation_windows(x,b,span,rate);},"exclusive extent end rejected");
 bool bounded=false;try{relation_windows(Pulse{{1,2},{1,1},180,1,1,1,{}},Pulse{{1,3},{1,1},120,1,1,1,{}},{0,Frame(4097)*6*rate},rate);}catch(const std::length_error&){bounded=true;}check(bounded,"bounded time-window allocation");
 // Large disjoint event grids: cancellation must occur in validation,
 // even when one side has no shared events to merge.
 auto large=a,empty=b;large.matched.clear();empty.matched.clear();
 for(Frame i=0;i<4096;++i)large.matched.push_back(i*2);
 const Span extent{0,8192};const auto saved=large.matched;
 auto want=relation_windows(large,empty,extent,rate);unsigned calls=0;
 auto got=relation_windows(large,empty,extent,rate,[&]{++calls;});
 bool equal=want.size()==got.size();
 for(std::size_t j=0;j<want.size()&&equal;++j){const auto& u=want[j];const auto& v=got[j];equal=u.span.begin==v.span.begin&&u.span.end==v.span.end&&u.matched_a==v.matched_a&&u.matched_b==v.matched_b&&u.shared==v.shared&&u.supported_a==v.supported_a&&u.supported_b==v.supported_b;}
 check(equal&&calls>=18,"long one-sided validation is cancellable with exact output");
 struct Cancelled{};
 for(unsigned at:{2u,8u,calls}){
  unsigned seen=0;bool stopped=false;try{(void)relation_windows(large,empty,extent,rate,[&]{if(++seen==at)throw Cancelled{};});}catch(const Cancelled&){stopped=true;}
  check(stopped&&seen==at&&large.matched==saved&&empty.matched.empty(),"cancel preserves relation source grids");
 }
 ResearchResult board{{{{1,1},span}},{a,b},{{}}};std::vector<Frame> events;std::set_union(a.matched.begin(),a.matched.end(),b.matched.begin(),b.matched.end(),std::back_inserter(events));for(auto t:events)board.onsets[0].push_back({t,1.,{}});
 auto rel=relations(board,0,rate);auto ledger=relation_evidence(board,0,rate);check(rel.size()==1&&ledger.size()==1&&same_relation(rel[0],ledger[0].pair)&&!ledger[0].covering_source,"unexplained pair retains original relation");exact_counts(ledger.at(0),board);
 Pulse c{{1,4},{1,1},360,1,1,1,{}};for(Frame t=100;t<span.end;t+=200)c.matched.push_back(t);board.pulses.push_back(c);board.onsets[0].clear();for(auto t:c.matched)board.onsets[0].push_back({t,1.,{}});rel=relations(board,0,rate);ledger=relation_evidence(board,0,rate);check(rel.empty()&&ledger.size()==1&&ledger[0].covering_source==std::optional<Identity>{c.id}&&ledger[0].covering_fraction==1.,"measured covering source explains union without erasing diagnostic");exact_counts(ledger.at(0),board);
 // Same compact topology feeds both uncovered and full covered-ledger queries.
 {
  BoardMeasurements measured(board,0,rate);
  auto plain=relations(board,0,rate,{},&measured);
  auto retained=relation_evidence(board,0,rate,{},&measured);
  check(plain.empty()&&retained.size()==ledger.size()&&same_relation(retained[0].pair,ledger[0].pair)&&
        retained[0].covering_source==ledger[0].covering_source&&retained[0].covering_fraction==ledger[0].covering_fraction,
        "shared topology retains exact covered relation while scalar relation stays empty");
  exact_counts(retained[0],board);
  check(measured.topology_builds()==1&&measured.topology_hits()==1&&measured.computed()==board.pulses.size(),
        "one compact pair scan serves both original consumers");
  const auto& topology=measured.topology();
  check(topology.size()==1&&topology[0].a==&board.pulses[0]&&topology[0].b==&board.pulses[1],
        "topology refers to exact original candidate objects");
  BoardMeasurements baseline(board,0,rate);
  unsigned count=0;(void)baseline.topology([&]{++count;});
  BoardMeasurements aborted(board,0,rate);
  unsigned seen=0;bool stopped=false;
  try{(void)aborted.topology([&]{if(++seen==count)throw Cancelled{};});}catch(const Cancelled&){stopped=true;}
  check(stopped&&aborted.topology_builds()==0,"cancelled compact relation scan never publishes partial topology");
  check(aborted.topology().size()==topology.size()&&aborted.topology_builds()==1,"retry derives complete original topology");
 }
 check(temporal_bin_end(0,9*rate,rate)==6*rate&&temporal_bin_end(6*rate,9*rate,rate)==9*rate&&
       temporal_bin_end(0,8*rate,rate)==8*rate,"shared candidate and relation time-bin schedule");
 check(temporal_count_supported(12,120,{0,6*rate},rate)&&!temporal_count_supported(2,120,{0,6*rate},rate),
       "shared temporal count rule retains insufficient-event distinction");
 auto spectra=board;for(auto& e:spectra.onsets[0]){const bool in_a=std::binary_search(a.matched.begin(),a.matched.end(),e.frame),in_b=std::binary_search(b.matched.begin(),b.matched.end(),e.frame);e.flux={};if(in_a&&!in_b)e.flux[0]=1;if(in_b&&!in_a)e.flux[3]=1;}
 auto covered_layer=layer_relation(spectra,0,ledger[0]);check(covered_layer.sustained&&covered_layer.spectrum.distinct&&std::string(layer_relation_name(covered_layer,true))=="covered_grid_distinct_spectral_layers","distinct exclusive spectra do not erase original covering grid");
 // Structural decision regression with actual original relation engine,
 // not a manufactured class or a mocked decision boolean.
 using namespace smart_tempo::rhythm_r5c;
 Fusion verdict;verdict.status=Track::Status::stable;verdict.source=c.id;verdict.bpm=c.bpm;
 check(apply_covering_layer_conflict(verdict,c,0,spectra,rate)&&verdict.status==Track::Status::ambiguous&&
       !verdict.source&&verdict.bpm==0&&verdict.reason=="spectral_cover_grid_conflict"&&verdict.conflicts.size()==1&&
       verdict.spectral_cover_conflict&&verdict.spectral_cover_conflict->covering==c.id&&
       verdict.spectral_cover_conflict->a==a.id&&verdict.spectral_cover_conflict->b==b.id&&
       verdict.spectral_cover_conflict->proposed_source==c.id,
       "distinct measured layers veto actual common-grid scalar");
 Fusion recovery;check(apply_covering_layer_conflict(recovery,c,3,spectra,rate)&&recovery.spectral_cover_conflict->proposed_view==3&&
       recovery.status==Track::Status::ambiguous&&!recovery.source,"same actual veto for recovery proposal");
 Fusion plain;plain.status=Track::Status::stable;plain.source=c.id;plain.bpm=c.bpm;
 auto uniform=spectra;for(auto& e:uniform.onsets[0])e.flux={1,0,0,0,0,0};
 check(!apply_covering_layer_conflict(plain,c,0,uniform,rate)&&plain.source==c.id&&plain.bpm==c.bpm&&plain.conflicts.empty(),
       "same spectral layer retains original common-grid candidate");
 check(!covering_layer_conflict(a,0,spectra,rate)&&!covering_layer_conflict(b,0,spectra,rate),"constituent pulse not vetoed as a common grid");
 auto phase=c;for(auto& frame:phase.matched)frame+=50;
 check(!covering_layer_conflict(phase,0,spectra,rate),"same BPM but different phase not substituted for covering source");
 auto changed_spectra=spectra;for(auto& e:changed_spectra.onsets[0])if(e.frame>=span.end/2)std::swap(e.flux[0],e.flux[3]);
 check(!covering_layer_conflict(c,0,changed_spectra,rate),"cross-half unstable spectra do not veto");
 auto shifted=c;shifted.bpm=355.;check(!covering_layer_conflict(shifted,0,spectra,rate),"nearby but nonmatching BPM not substituted");
 auto no_cover=spectra;no_cover.pulses.pop_back();check(!covering_layer_conflict(c,0,no_cover,rate),"no observed common grid cannot trigger new veto");
 reject([&]{(void)apply_covering_layer_conflict(verdict,c,0,spectra,rate);},"earlier conflict retains precedence");
 std::vector<RelationEvidence> direct;check(analyze_relations(board,0,rate,&direct).empty()&&direct.size()==1&&direct[0].covering_source==ledger[0].covering_source,"optional ledger does not change relation output");
 auto bad=board;bad.pulses[1].id=bad.pulses[0].id;reject([&]{relation_evidence(bad,0,rate);},"duplicate source identity rejected");bad=board;bad.pulses[1].id.analysis=2;reject([&]{relation_evidence(bad,0,rate);},"foreign source identity rejected");bad=board;bad.pulses[1].matched[1]++;reject([&]{relation_evidence(bad,0,rate);},"unobserved matched frame rejected");bad=board;bad.onsets.clear();reject([&]{relation_evidence(bad,0,rate);},"missing observation events rejected");
 for(unsigned sr:{8000u,16000u})for(unsigned mode=0;mode<4;++mode){
  auto pcm=signal(sr,mode);Extractor ex(sr,1);ex.push(0,pcm.data(),pcm.size());auto g=analyze(ex.finish(),32769);auto rows=relation_evidence(g,0,sr);auto original=relations(g,0,sr);
  std::size_t count=0;bool unchanged=true;for(const auto& row:rows){if(!row.covering_source){unchanged=unchanged&&count<original.size()&&same_relation(row.pair,original[count]);++count;}}
  check(unchanged&&count==original.size(),"diagnostic retains all original unsuppressed relation IDs in order");
  auto target=std::find_if(rows.begin(),rows.end(),[&](const auto& row){return std::abs(source(g,row.pair.a).bpm-180)<1&&std::abs(source(g,row.pair.b).bpm-120)<1;});
  if(mode==1){check(target==rows.end()&&!rows.empty()&&std::all_of(rows.begin(),rows.end(),[](const auto& q){return q.covering_source.has_value();}),"actual single-pulse PCM only explained noninteger candidates");}
  else{check(target!=rows.end()&&!target->covering_source&&target->pair.numerator==3&&target->pair.denominator==2,"actual PCM measured 3:2 pair retained");if(target!=rows.end()){std::vector<int> flags;for(auto q:target->windows)flags.push_back(2*q.supported_a+q.supported_b);check(flags==(mode==2?std::vector<int>{2,3,3,1}:std::vector<int>{3,3,3,3}),"actual PCM full versus localized dual-pulse support");}}
  for(const auto& row:rows)exact_counts(row,g);
  if(target!=rows.end()){
   const auto layer=layer_relation(g,0,*target);
   check(layer.co_supported_frames==Frame(mode==2?12:24)*sr&&layer.sustained==(mode!=2),"actual PCM sustained versus localized measured layer relation");
   check(layer.spectrum.measured,"actual PCM has exclusive spectra in both halves");
   if(mode==0)check(layer.spectrum.distinct&&std::string(layer_relation_name(layer,false))=="sustained_distinct_spectral_layers","actual dual-timbre 3:2 PCM separates spectral layers across halves");
   if(mode==2)check(std::string(layer_relation_name(layer,false))=="localized_or_unresolved","localized dual pulse not claimed as sustained");
  }
  std::ostringstream json;json.imbue(std::locale::classic());relation_view_json(json,g,0,sr,4);check(json.str().find("\"view\":4,\"pairs\":[")!=std::string::npos&&json.str().find("\"spectral_events\":[")!=std::string::npos,"serialize actual source-bound relation ledger and original spectral input");
  if(argc>1)std::cerr<<json.str()<<'\n';
 }
 // Full original eight-view pipeline; the serializer adapter reads only the
 // four raw views, regardless of the tracker status or selected source.
 for(unsigned mode:{0u,1u}){constexpr unsigned sr=8000;auto pcm=signal(sr,mode);Extractor e(sr,1);e.push(0,pcm.data(),pcm.size());auto raw=e.finish();auto robust=smart_tempo::rhythm_r5::suppress_background(raw);std::vector<smart_tempo::rhythm_r5b::View> views;for(unsigned i=0;i<8;++i)views.push_back(smart_tempo::rhythm_r5b::analyze_view(i<4?robust.features:raw,i));
  std::ostringstream o;o.imbue(std::locale::classic());relation_raw_views_json(o,views,sr);auto text=o.str();check(text.find("\"schema\":\"rhythm-noninteger-relations-v2\"")!=std::string::npos&&text.find("\"view\":4")!=std::string::npos&&text.find("\"view\":7")!=std::string::npos&&text.find("\"view\":0")==std::string::npos,"actual eight-view serializer reads raw perspectives only");
  auto fused=fuse(views,sr);validate_fusion(fused,views,sr);
  check(!fused.spectral_cover_conflict,"original un-covered dual-pulse and single-pulse PCM are not new covering-grid vetoes");
  auto rows=relation_evidence(views[4].global,0,sr);check(!rows.empty()&&(mode==0?std::any_of(rows.begin(),rows.end(),[](auto& q){return !q.covering_source;}):std::all_of(rows.begin(),rows.end(),[](auto& q){return q.covering_source.has_value();})),"raw full view preserves positive and negative controls");
  auto changed=views;changed.pop_back();reject([&]{relation_raw_views_json(o,changed,sr);},"incomplete view list rejected");changed=views;changed[5].index=4;reject([&]{relation_raw_views_json(o,changed,sr);},"duplicate raw view rejected");changed=views;changed[6].global.observations[0].id.analysis++;reject([&]{relation_raw_views_json(o,changed,sr);},"foreign view analysis rejected");changed=views;changed[7].global.observations[0].decoded.end--;reject([&]{relation_raw_views_json(o,changed,sr);},"mixed view clock rejected");
  if(argc>1)std::cerr<<text<<'\n';
 }
 (void)argv;std::cout<<"TOTAL "<<pass<<" PASS / "<<fail<<" FAIL\n";return fail?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
