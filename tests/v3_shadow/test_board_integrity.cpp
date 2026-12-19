#include "rhythm_tracking.hpp"
#include <iostream>
#include <iomanip>
using namespace smart_tempo::rhythm_r3;
unsigned passed=0,failed=0;
void check(bool ok,const char* name){std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';ok?++passed:++failed;}
template<class F> void reject(F fn,const char* name){bool caught=false;try{fn();}catch(const std::invalid_argument&){caught=true;}check(caught,name);}
ResearchResult pulse_board(std::uint64_t analysis,Frame start,std::uint64_t parent=1){
 ResearchResult r{{{{analysis,parent},{start,start+6000}}},{},{{}}};
 Pulse p{{analysis,parent+1},{analysis,parent},120,1,1,1,{}};
 for(Frame t=start+100;t<start+6000;t+=500){p.matched.push_back(t);r.onsets[0].push_back({t,1.,{}});}r.pulses.push_back(p);return r;
}
void dump(const Track& t){std::cerr<<std::hexfloat<<t.observation.analysis<<':'<<t.observation.serial<<' '<<int(t.status)<<' '<<t.coverage<<' ';if(t.stable_source)std::cerr<<t.stable_source->analysis<<':'<<t.stable_source->serial;std::cerr<<' ';if(t.stats){const auto& s=*t.stats;std::cerr<<s.mean_rate_bpm<<' '<<s.median_interval_bpm<<' '<<s.p90_relative_interval_deviation<<' '<<s.covered_interval_fraction<<' '<<s.supported_frames<<' '<<s.interval_count;}for(const auto& c:t.choices){std::cerr<<' '<<c.support.begin<<':'<<c.support.end<<':'<<c.owned.begin<<':'<<c.owned.end<<':'<<c.bpm<<':'<<c.evidence.occupancy<<':'<<c.evidence.event_fraction<<':'<<c.evidence.phase_coherence<<':'<<c.evidence.fourier<<':'<<c.evidence.score;if(c.source)std::cerr<<':'<<c.source->analysis<<':'<<c.source->serial;for(auto b:c.matched)std::cerr<<':'<<b;}for(const auto& s:t.segments){std::cerr<<" segment";for(auto b:s.beats)std::cerr<<':'<<b;}for(auto id:t.alternative_sources)std::cerr<<" alt"<<id.analysis<<':'<<id.serial;for(auto r:t.relations)std::cerr<<" rel"<<r.a.serial<<':'<<r.b.serial<<':'<<r.numerator<<':'<<r.denominator<<':'<<r.exclusive_a<<':'<<r.exclusive_b;std::cerr<<'\n';}
int main(int argc,char** argv){try{
 auto g=pulse_board(1,0),second=pulse_board(1,7000,3);
 g.observations.push_back(second.observations[0]);g.onsets.push_back(second.onsets[0]);g.pulses.push_back(second.pulses[0]);
 std::vector<LocalSlice> l{{{1,1},{0,6000},pulse_board(2,0)},{{1,3},{7000,13000},pulse_board(3,7000)}};
 for(std::size_t i=0;i<2;++i){auto t=track(g,l,i,1000);validate_track(t,g,l,1000);check(t.status==Track::Status::stable&&t.stable_source==std::optional<Identity>{{1,i*2+2}},"valid multi-observation board preserves measured source");if(argc>1)dump(t);}
 check(track(g,{},0,1000).status==Track::Status::insufficient,"valid board without windows remains held");
 auto global_bad=[&](auto edit,const char* name){auto x=g;edit(x);reject([&]{(void)track(x,{},0,1000);},name);};
 global_bad([](auto& x){x.pulses[0].bpm=std::numeric_limits<double>::quiet_NaN();},"unselected global NaN tempo");
 global_bad([](auto& x){x.pulses[1].bpm=std::numeric_limits<double>::denorm_min();},"other parent nonfinite period");
 global_bad([](auto& x){x.pulses[0].matched[1]++;},"unselected global fabricated event");
 global_bad([](auto& x){x.pulses[1].matched[1]=x.pulses[1].matched[0];},"other parent duplicate match");
 global_bad([](auto& x){std::reverse(x.pulses[1].matched.begin(),x.pulses[1].matched.end());},"other parent reversed match");
 global_bad([](auto& x){x.pulses[0].matched.back()=6000;},"unselected match at exclusive end");
 global_bad([](auto& x){x.pulses[1].periodicity=std::numeric_limits<double>::infinity();},"nonfinite unused periodicity");
 global_bad([](auto& x){x.pulses[1].phase_support=-.1;},"negative unused phase support");
 global_bad([](auto& x){x.pulses[0].event_support=1.1;},"out-of-range event support");
 global_bad([](auto& x){x.observations[1].decoded={13000,7000};},"reversed unselected observation");
 global_bad([](auto& x){x.observations[1].decoded.begin=5000;},"overlapping observation extents");
 global_bad([](auto& x){x.onsets[1][0].strength=-1;},"unselected invalid weight");
 global_bad([](auto& x){x.onsets[1][0].flux[5]=-1;},"unselected invalid spectral weight");
 global_bad([](auto& x){x.pulses.clear();x.onsets[1][0].frame=13000;},"no-pulse board still validates event extent");
 global_bad([](auto& x){x.pulses.clear();std::swap(x.onsets[1][0],x.onsets[1][1]);},"no-pulse board still validates chronology");
 global_bad([](auto& x){x.pulses.clear();for(auto& e:x.onsets[0])e.strength=std::numeric_limits<double>::max();},"no-pulse board rejects overflowing total weight");
 auto local_bad=[&](auto edit,const char* name){auto x=l;edit(x);reject([&]{(void)track(g,x,0,1000);},name);};
 local_bad([](auto& x){x[1].parent={1,99};},"foreign unused local parent");
 local_bad([](auto& x){x[1].analysis.observations[0].id.analysis=2;x[1].analysis.pulses[0].id.analysis=2;x[1].analysis.pulses[0].observation.analysis=2;},"analysis ID reused across parents");
 local_bad([](auto& x){x[1].support.begin=6999;},"unused local support outside parent");
 local_bad([](auto& x){x[1].analysis.pulses[0].matched[0]++;},"unused local fabricated event");
 local_bad([](auto& x){x[0].analysis.pulses.clear();x[0].analysis.onsets[0][0].flux[0]=std::numeric_limits<double>::quiet_NaN();},"empty local board rejects invalid flux");
 local_bad([](auto& x){x[0].analysis.onsets[0].push_back({6000,1.,{}});},"unused local event beyond support");
 local_bad([](auto& x){x[1].analysis.observations.clear();},"unused local board missing observation");
 auto malformed=g;malformed.pulses[1].observation={1,999};reject([&]{(void)relation_evidence(malformed,0,1000);},"relation diagnostic rejects orphan pulse outside selected parent");
 malformed=g;malformed.pulses[1].id=malformed.pulses[0].id;reject([&]{(void)relations(malformed,0,1000);},"plain relation call rejects duplicate source across parents");
 malformed=g;malformed.pulses.clear();malformed.onsets[0][0].flux[0]=-1;reject([&]{(void)relation_evidence(malformed,0,1000);},"empty relation board rejects malformed events");
 Features f{1000,1,256,10,12000,{{{0,6000},{}},{{7000,13000},{}}}};malformed=g;malformed.pulses[1].matched[0]++;
 reject([&]{(void)local_pulses(f,malformed);},"reference schedule rejects malformed candidate board");reject([&]{(void)tracking_windows(f,malformed);},"active schedule rejects malformed candidate board");
 // Actual measured candidates, disjoint decoded runs, with no supplied BPM oracle.
 for(unsigned sr:{8000u,16000u})for(unsigned bpm:{90u,120u,150u}){Extractor ex(sr,1);std::vector<float> pcm(sr*6);for(std::size_t t=sr/10;t<pcm.size();t+=60*sr/bpm)for(unsigned j=0;j<100&&t+j<pcm.size();++j)pcm[t+j]=float(.5*std::exp(-double(j)/40)*std::sin(2*pi*730*j/sr));ex.push(0,pcm.data(),pcm.size());ex.push(sr*7,pcm.data(),pcm.size());auto actual=ex.finish();auto board=analyze(actual);auto windows=tracking_windows(actual,board);check(board.observations.size()==2&&windows.size()==2,"actual disjoint PCM board and windows");for(std::size_t i=0;i<2;++i){auto t=track(board,windows,i,sr);validate_track(t,board,windows,sr);check(t.status==Track::Status::stable&&t.stable_source.has_value(),"actual PCM selected source survives admission");if(argc>1)dump(t);}}
 // Real PCM noninteger pairs must still expose the original ordered relation ledger.
 for(unsigned sr:{8000u,16000u}){std::vector<float> pcm(sr*24);auto pulse=[&](double time,double hz){auto at=std::size_t(std::llround(time*sr));for(unsigned j=0;j<100&&at+j<pcm.size();++j)pcm[at+j]+=float(.42*std::exp(-double(j)/40)*std::sin(2*pi*hz*j/sr));};for(unsigned i=0;i<72;++i)pulse(.15+i/3.,240);for(unsigned i=0;i<48;++i)pulse(.15+i/2.,730);Extractor ex(sr,1);ex.push(0,pcm.data(),pcm.size());auto board=analyze(ex.finish());auto plain=relations(board,0,sr);auto detailed=relation_evidence(board,0,sr);std::size_t next=0;bool same=true;for(const auto& row:detailed)if(!row.covering_source){same=same&&next<plain.size()&&same_relation(row.pair,plain[next]);++next;}
  check(same&&next==plain.size()&&std::any_of(plain.begin(),plain.end(),[](auto p){return p.numerator==3&&p.denominator==2;}),"actual dual-pulse relations preserve original 3:2 witnesses");
  if(argc>1){for(const auto& row:detailed){const auto& q=row.pair;std::cerr<<std::hexfloat<<q.a.analysis<<':'<<q.a.serial<<':'<<q.b.analysis<<':'<<q.b.serial<<':'<<q.numerator<<':'<<q.denominator<<':'<<q.exclusive_a<<':'<<q.exclusive_b<<':'<<row.covering_fraction;if(row.covering_source)std::cerr<<':'<<row.covering_source->analysis<<':'<<row.covering_source->serial;for(const auto& w:row.windows)std::cerr<<':'<<w.span.begin<<':'<<w.span.end<<':'<<w.matched_a<<':'<<w.matched_b<<':'<<w.shared<<':'<<w.supported_a<<':'<<w.supported_b;std::cerr<<' ';}std::cerr<<'\n';}
 }
 (void)argv;std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
