#include "rhythm_tracking.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r3;
unsigned pass=0;
void check(bool ok,const char* name){if(!ok)throw std::runtime_error(name);++pass;}
ResearchResult pulse_board(std::uint64_t id){
 ResearchResult r;r.observations.push_back({{id,1},{0,6000}});r.onsets.emplace_back();std::vector<Frame> b;
 for(unsigned i=0;i<12;++i){Frame x=100+i*500;b.push_back(x);r.onsets[0].push_back({x,i%3==0?1.:.2,{}});}
 r.pulses.push_back({{id,2},{id,1},120,1,1,1,b});return r;
}
int main(){try{
 auto g=pulse_board(1);auto l=std::vector<LocalSlice>{{{1,1},{0,6000},pulse_board(2)}};
 auto t=track(g,l,0,1000);check(t.status==Track::Status::stable&&t.stats&&t.choices.size()==1,"stable control");validate_track(t,g,l,1000);check(true,"valid replay");
 check(t.gate==TrackGate::stable_global_source&&t.considered_global==t.stable_source&&t.considered_score>=.65,"stable actual global gate");
 auto reject=[&](const char* name,auto edit,const Track& base,const ResearchResult& global,const std::vector<LocalSlice>& local){auto x=base;edit(x);bool caught=false;try{validate_track(x,global,local,1000);}catch(const std::invalid_argument&){caught=true;}check(caught,name);};
 auto bad=[&](const char* name,auto edit){reject(name,edit,t,g,l);};
 bad("invented first gate",[](auto& x){x.gate=TrackGate::competitive_local_sources;});
 bad("invented considered candidate",[](auto& x){x.considered_global=Identity{1,99};});
 bad("invented considered score",[](auto& x){x.considered_score+=.01;});
 bad("coverage",[](auto& x){x.coverage=.75;});bad("NaN coverage",[](auto& x){x.coverage=std::numeric_limits<double>::quiet_NaN();});
 bad("missing stats",[](auto& x){x.stats.reset();});
 bad("mean",[](auto& x){x.stats->mean_rate_bpm+=1;});bad("median",[](auto& x){x.stats->median_interval_bpm+=1;});bad("dispersion",[](auto& x){x.stats->p90_relative_interval_deviation+=1;});bad("interval fraction",[](auto& x){x.stats->covered_interval_fraction+=1;});bad("frames",[](auto& x){++x.stats->supported_frames;});bad("count",[](auto& x){++x.stats->interval_count;});
 bad("occupancy",[](auto& x){x.choices[0].evidence.occupancy+=1;});bad("event fraction",[](auto& x){x.choices[0].evidence.event_fraction+=1;});bad("phase",[](auto& x){x.choices[0].evidence.phase_coherence+=1;});bad("Fourier",[](auto& x){x.choices[0].evidence.fourier+=1;});bad("score",[](auto& x){x.choices[0].evidence.score+=1;});bad("NaN score",[](auto& x){x.choices[0].evidence.score=std::numeric_limits<double>::quiet_NaN();});
 bad("invented alternative",[](auto& x){x.alternative_sources.push_back({2,99});});bad("invented relation",[](auto& x){x.relations.push_back({{1,2},{1,3},3,2,.5,.5});});
 bad("source",[](auto& x){x.choices[0].source=Identity{2,99};});bad("beat",[](auto& x){++x.segments[0].beats[0];});
 // A separate global 3:2 pulse with a different phase is a real competing
 // observation in the supplied board. Local path remains the first pulse.
 auto poly=g;std::vector<Frame> beats;for(Frame f=250;f<6000;f+=333){beats.push_back(f);poly.onsets[0].push_back({f,.5,{}});}std::sort(poly.onsets[0].begin(),poly.onsets[0].end(),[](const Event& a,const Event& b){return a.frame<b.frame;});
 poly.pulses.push_back({{1,3},{1,1},180,1,1,1,beats});auto p=track(poly,l,0,1000);check(p.status==Track::Status::ambiguous&&!p.relations.empty(),"3:2 relation control");validate_track(p,poly,l,1000);check(true,"relation replay");check(p.gate==TrackGate::noninteger_relations&&!p.considered_global,"relation first veto");
 auto pr=[&](const char* name,auto edit){reject(name,edit,p,poly,l);};
 pr("missing relation",[](auto& x){x.relations.clear();});pr("relation source a",[](auto& x){++x.relations[0].a.serial;});pr("relation source b",[](auto& x){++x.relations[0].b.serial;});pr("numerator",[](auto& x){++x.relations[0].numerator;});pr("denominator",[](auto& x){++x.relations[0].denominator;});pr("exclusive a",[](auto& x){x.relations[0].exclusive_a-=.1;});pr("exclusive b",[](auto& x){x.relations[0].exclusive_b-=.1;});
 // A real local alternative must survive replay, including its order/identity.
 auto al=l;auto& ab=al[0].analysis;std::vector<Frame> slow;
 for(Frame f=225;f<6000;f+=545){slow.push_back(f);ab.onsets[0].push_back({f,.5,{}});}
 std::sort(ab.onsets[0].begin(),ab.onsets[0].end(),[](const Event& a,const Event& b){return a.frame<b.frame;});
 ab.pulses.push_back({{2,3},{2,1},110,1,1,1,slow});
 auto at=track(g,al,0,1000);check(at.status==Track::Status::ambiguous&&!at.alternative_sources.empty(),"local alternative control");validate_track(at,g,al,1000);check(true,"alternative replay");check(at.gate==TrackGate::competitive_local_sources&&!at.considered_global,"local alternatives first veto");
 reject("missing real alternative",[](auto& x){x.alternative_sources.clear();},at,g,al);
 reject("swapped real alternative",[](auto& x){++x.alternative_sources[0].serial;},at,g,al);
 auto absent=track(g,{},0,1000);validate_track(absent,g,{},1000);check(true,"no window replay");reject("invented stats on absent",[&](auto& x){x.stats=t.stats;},absent,g,{});
 check(absent.gate==TrackGate::no_windows&&!absent.considered_global,"absent window gate");
 auto no_pulse=l;no_pulse[0].analysis.pulses.clear();no_pulse[0].analysis.onsets[0].clear();
 auto np=track(g,no_pulse,0,1000);check(np.gate==TrackGate::no_observed_intervals&&!np.stats&&!np.considered_global,"no interval gate");
 for(Frame end:{Frame(2000),Frame(4000)}){
  auto short_local=l;short_local[0].support.end=end;
  auto& b=short_local[0].analysis;
  b.onsets[0].erase(std::remove_if(b.onsets[0].begin(),b.onsets[0].end(),[&](const Event& e){return e.frame>=end;}),b.onsets[0].end());
  auto& m=b.pulses[0].matched;m.erase(std::remove_if(m.begin(),m.end(),[&](Frame f){return f>=end;}),m.end());
  auto q=track(g,short_local,0,1000);validate_track(q,g,short_local,1000);
  check(q.gate==(end==2000?TrackGate::insufficient_selected_coverage:TrackGate::partial_selected_coverage)&&q.stats&&!q.considered_global,"selected coverage first gate");
 }
 auto sparse=l;auto& sb=sparse[0].analysis;const std::vector<Frame> pair_beats{100,600,1600,2100,3100,3600,4600,5100};
 sb.pulses[0].matched=pair_beats;sb.onsets[0].erase(std::remove_if(sb.onsets[0].begin(),sb.onsets[0].end(),[&](const Event& e){return !std::binary_search(pair_beats.begin(),pair_beats.end(),e.frame);}),sb.onsets[0].end());
 auto fragmented=track(g,sparse,0,1000);validate_track(fragmented,g,sparse,1000);
 check(fragmented.gate==TrackGate::partial_interval_coverage&&fragmented.coverage==1&&fragmented.stats&&fragmented.stats->covered_interval_fraction<.5&&!fragmented.considered_global,"fragmented observed intervals first gate");
 auto no_global=g;no_global.pulses.clear();auto ng=track(no_global,l,0,1000);validate_track(ng,no_global,l,1000);
 check(ng.gate==TrackGate::global_source_unqualified&&!ng.considered_global&&!ng.stable_source,"no global candidate gate");
 auto weak=g;weak.pulses[0].matched.resize(3);auto wg=track(weak,l,0,1000);validate_track(wg,weak,l,1000);
 check(wg.gate==TrackGate::global_source_unqualified&&wg.considered_global==std::optional<Identity>({1,2})&&wg.considered_score<.65&&!wg.stable_source,"actual weak candidate not terminal");
 // Actual PCM through original feature extraction, autocorrelation, windows,
 // and tracking; these cases are not a musical accuracy corpus.
 for(unsigned rate:{8000u,16000u})for(unsigned bpm:{90u,120u,150u}){
  Extractor e(rate,1);std::vector<float> pcm(rate*12);for(std::size_t i=rate/5;i<pcm.size();i+=60*rate/bpm)for(unsigned j=0;j<100&&i+j<pcm.size();++j)pcm[i+j]=float(.5*std::exp(-double(j)/40)*std::sin(2*pi*730*j/rate));e.push(0,pcm.data(),pcm.size());auto features=e.finish();auto global=analyze(features);auto local=tracking_windows(features,global);auto actual=track(global,local,0,rate);validate_track(actual,global,local,rate);check(!actual.choices.empty(),"actual PCM replay");
 }
 std::cout<<"TOTAL "<<pass<<" PASS\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
