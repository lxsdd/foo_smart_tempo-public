#include "rhythm_section_context.hpp"
#include <iostream>
#include <sstream>
#include <locale>
#include <random>
using namespace smart_tempo::rhythm_r5e;
unsigned passed=0,failed=0;
void check(bool v,const char* s){std::cout<<(v?"PASS ":"FAIL ")<<s<<'\n';v?++passed:++failed;}
template<class F> void reject(F fn,const char* s){bool caught=false;try{fn();}catch(const std::invalid_argument&){caught=true;}check(caught,s);}
const SectionEvidence* boundary(const std::vector<SectionEvidence>& v,Frame t){auto it=std::find_if(v.begin(),v.end(),[&](const auto& e){return e.left.end==t;});return it==v.end()?nullptr:&*it;}
Features features(){Features f{1000,1,256,10,8000,{{{0,8000},{}}}};for(Frame t=5;t<8000;t+=10){Feature q{};q.center=t;q.rms=.1;q.flux[t<4000?0:4]=.1;f.runs[0].frames.push_back(q);}return f;}
std::vector<float> signal(unsigned sr,unsigned mode){std::vector<float> pcm(sr*24);double t=.2;while(t<24){auto p=std::size_t(std::llround(t*sr));double hz=mode==1&&t>=12?2200:240;double amp=mode==2&&t>=12?.15:.6;for(unsigned j=0;j<100&&p+j<pcm.size();++j)pcm[p+j]=float(amp*std::exp(-double(j)/40)*std::sin(2*pi*hz*j/sr));t+=mode==3&&t>=12?1./3:mode==4&&t>=12?1.:.5;}return pcm;}
// Independent pre-G8 owning scan and second-pass consecutive predicate.
SectionRate reference_rate(const std::vector<SectionInterval>& intervals,Span s){
 if(s.begin>=s.end)throw std::invalid_argument("section context");
 SectionRate r;auto it=std::lower_bound(intervals.begin(),intervals.end(),s.begin,[](const SectionInterval& a,Frame b){return a.first<b;});
 r.first_index=std::size_t(it-intervals.begin());
 for(;it!=intervals.end()&&it->first<s.end&&it->last<s.end;++it){
  r.supported=checked_add(r.supported,it->last-it->first);const double low=std::min(it->first_bpm,it->last_bpm),high=std::max(it->first_bpm,it->last_bpm);r.low=r.intervals.empty()?low:std::min(r.low,low);r.high=std::max(r.high,high);r.intervals.push_back(*it);
 }
 bool consecutive=false;for(std::size_t i=1;i<r.intervals.size();++i)if(r.intervals[i-1].last_source==r.intervals[i].first_source&&r.intervals[i-1].last==r.intervals[i].first)consecutive=true;
 r.sufficient=consecutive&&r.supported>=double(s.end-s.begin)*.5&&tempo_log_near(r.low,r.high,.04);return r;
}
bool same_interval(const SectionInterval& a,const SectionInterval& b){return a.first_source==b.first_source&&a.last_source==b.last_source&&a.first_bpm==b.first_bpm&&a.last_bpm==b.last_bpm&&a.first==b.first&&a.last==b.last;}
bool same_rate(const SectionRate& a,const SectionRate& b){return a.supported==b.supported&&a.low==b.low&&a.high==b.high&&a.sufficient==b.sufficient&&a.first_index==b.first_index&&a.intervals.size()==b.intervals.size()&&std::equal(a.intervals.begin(),a.intervals.end(),b.intervals.begin(),same_interval);}
bool same_summary(const SectionRate& a,const smart_tempo::rhythm_r5e::section_context_detail::SectionRateSummary& b){return a.supported==b.supported&&a.low==b.low&&a.high==b.high&&a.sufficient==b.sufficient&&a.first_index==b.first_index&&a.intervals.size()==b.count;}
int main(int argc,char** argv){try{
 auto f=features();auto rows=section_evidence(f);check(rows.size()==17&&boundary(rows,4000),"complete context retained");
 auto gap=f;gap.runs[0].frames.erase(gap.runs[0].frames.begin()+350,gap.runs[0].frames.begin()+370);rows=section_evidence(gap);check(!boundary(rows,4000)&&boundary(rows,6000),"missing interior frames excluded despite 90 percent count");
 gap=f;gap.runs[0].frames.erase(gap.runs[0].frames.begin()+400);check(!boundary(section_evidence(gap),4000),"missing boundary center excluded");
 gap=f;gap.runs[0].frames.erase(gap.runs[0].frames.begin()+200,gap.runs[0].frames.begin()+210);check(!boundary(section_evidence(gap),4000),"truncated interior context excluded");
 gap=f;gap.runs[0].frames.erase(gap.runs[0].frames.begin(),gap.runs[0].frames.begin()+10);check(boundary(section_evidence(gap),2000)!=nullptr,"valid FFT edge margin retained");
 gap=f;gap.runs[0].frames.erase(gap.runs[0].frames.begin(),gap.runs[0].frames.begin()+20);check(!boundary(section_evidence(gap),2000),"excessive edge loss not a full context");
 auto bad=f;bad.runs[0].frames[100].center++;reject([&]{section_evidence(bad);},"off-grid feature clock");bad=f;bad.runs[0].frames[100].center=bad.runs[0].frames[99].center;reject([&]{section_evidence(bad);},"duplicate feature center");bad=f;bad.runs[0].frames.back().center=8000;reject([&]{section_evidence(bad);},"exclusive extent end");
 bad=f;bad.runs[0].frames[0].rms=std::numeric_limits<double>::max();reject([&]{section_evidence(bad);},"finite RMS square overflow");bad=f;for(auto& x:bad.runs[0].frames)x.flux[0]=std::numeric_limits<double>::max();reject([&]{section_evidence(bad);},"finite flux prefix overflow");
 bad=f;bad.runs[0].decoded.end=1000;bad.runs[0].frames.resize(10);bad.runs[0].frames.front().rms=-1;reject([&]{section_evidence(bad);},"invalid short run not ignored");bad=f;bad.runs.push_back(bad.runs.front());reject([&]{section_evidence(bad);},"overlapping run extents rejected");
 bad=f;bad.hop=0;reject([&]{section_evidence(bad);},"missing hop rejected");bad=f;bad.fft_size=0;reject([&]{section_evidence(bad);},"missing FFT extent rejected");bad=f;bad.runs[0].decoded.end=std::numeric_limits<Frame>::max();bool bounded=false;try{section_evidence(bad);}catch(const std::length_error&){bounded=true;}check(bounded,"huge sparse extent bounded");
 auto max=f;const Frame offset=std::numeric_limits<Frame>::max()-8000;max.runs[0].decoded={offset,offset+8000};for(auto& x:max.runs[0].frames)x.center+=offset;check(boundary(section_evidence(max),offset+4000)!=nullptr,"near-maximum clock does not overflow");
 // This constructed control checks the rate relation only; it is not an audio
 // measurement. The real PCM tests below use the original measured candidates.
 SectionRate a{{},3000,120,120,true},b{{},3000,60,60,true};check(section_rate_relation(a,b)==SectionRateRelation::integer_related&&section_rate_relation(b,a)==SectionRateRelation::integer_related,"integer relation symmetric, not a claimed tempo change");b.low=b.high=180;check(section_rate_relation(a,b)==SectionRateRelation::distinct,"distinct measured-rate diagnostic");b.low=b.high=123;check(section_rate_relation(a,b)==SectionRateRelation::similar,"near rates similar");b.low=b.high=130;check(section_rate_relation(a,b)==SectionRateRelation::unresolved,"intermediate drift not a forced label");b.sufficient=false;check(section_rate_relation(a,b)==SectionRateRelation::unresolved,"missing support cannot classify a change");
 std::vector<SectionInterval> lone{{{2,2},{2,2},120,120,0,500},{{2,2},{2,2},120,120,1000,1500},{{2,2},{2,2},120,120,2000,2500}};check(!section_rate(lone,{0,3000}).sufficient,"disconnected intervals do not establish local support");
 std::vector<SectionInterval> half{{{2,2},{2,2},120,120,0,500},{{2,2},{2,2},120,120,500,1000},{{2,2},{2,2},120,120,1000,1500},{{2,2},{2,2},120,120,1500,2000}};auto r=section_rate(half,{0,4000});check(r.sufficient&&r.supported==2000,"inclusive half-context support");check(section_rate(half,{0,2000}).intervals.size()==3,"exclusive right boundary");
 // Compare original owning semantics and borrowed summaries on variable
 // chronological supports including gaps, source changes and empty ranges.
 std::mt19937 rng(20261207);std::vector<SectionInterval> many;Frame cursor=0;
 for(unsigned i=0;i<4096;++i){const Identity id{1,1+i/11};const auto bpm=60.+double(i%4)*30;const Frame end=cursor+1+rng()%80;many.push_back({id,id,bpm,bpm,cursor,end});cursor=end+(i%13==0?7:0);}
 for(unsigned i=0;i<1000;++i){const Frame left=rng()%(cursor+100),right=left+1+rng()%20000;const Span span{left,right};
  auto ref=reference_rate(many,span);unsigned calls=0;auto summary=smart_tempo::rhythm_r5e::section_context_detail::section_rate_summary(many,span,[&]{++calls;});
  auto owned=section_rate(many,span);
  check(calls>=2&&same_summary(ref,summary)&&same_rate(ref,owned),"owning oracle and borrowed summary agree");
  const Span other{right,right+1+rng()%20000};auto ref2=reference_rate(many,other);auto summary2=smart_tempo::rhythm_r5e::section_context_detail::section_rate_summary(many,other);
  check(section_rate_relation(ref,ref2)==smart_tempo::rhythm_r5e::section_context_detail::section_rate_relation_impl(summary,summary2),"rate classification preserved");
 }
 const auto saved=many;unsigned calls=0;const Span whole{0,cursor+1};auto ref=reference_rate(many,whole);
 check(same_summary(ref,smart_tempo::rhythm_r5e::section_context_detail::section_rate_summary(many,whole,[&]{++calls;}))&&calls>16,"large summary polls original intervals");
 struct Cancelled{};
 for(unsigned at:{1u,2u,8u,calls}){unsigned seen=0;bool stopped=false;try{(void)smart_tempo::rhythm_r5e::section_context_detail::section_rate_summary(many,whole,[&]{if(++seen==at)throw Cancelled{};});}catch(const Cancelled&){stopped=true;}check(stopped&&seen==at&&std::equal(many.begin(),many.end(),saved.begin(),same_interval),"cancel summary preserves witnesses");}
 reject([&]{(void)smart_tempo::rhythm_r5e::section_context_detail::section_rate_summary(many,{10,10});},"empty summary extent rejected");
 for(unsigned sr:{8000u,16000u})for(unsigned mode=0;mode<5;++mode){auto pcm=signal(sr,mode);Extractor e(sr,1);e.push(0,pcm.data(),pcm.size());auto raw=e.finish();auto v=analyze_view(raw,4);auto sections=section_evidence(raw);const auto* mid=boundary(sections,12*sr);check(sections.size()==81&&mid&&mid->spectrum_available,"actual PCM feature contexts complete");if(!mid)continue;
  auto intervals=section_intervals(v,sr);auto left=section_rate(intervals,{6*sr,12*sr}),right=section_rate(intervals,{12*sr,18*sr});auto rel=section_rate_relation(left,right);
  bool witnessed=true;std::size_t bridges=0;for(const auto& x:intervals){auto endpoint=[&](Identity id,double bpm,Frame t){return std::any_of(v.track.choices.begin(),v.track.choices.end(),[&](const auto& c){return c.source&&*c.source==id&&c.bpm==bpm&&t>=c.owned.begin&&t<c.owned.end&&std::binary_search(c.matched.begin(),c.matched.end(),t);});};bool segment=std::any_of(v.track.segments.begin(),v.track.segments.end(),[&](const auto& seg){auto it=std::lower_bound(seg.beats.begin(),seg.beats.end(),x.first);return it!=seg.beats.end()&&*it==x.first&&it+1!=seg.beats.end()&&*(it+1)==x.last;});witnessed=witnessed&&endpoint(x.first_source,x.first_bpm,x.first)&&endpoint(x.last_source,x.last_bpm,x.last)&&segment;bridges+=!(x.first_source==x.last_source);}
  check(witnessed&&!intervals.empty(),"both interval endpoints retain original local source and observed segment");check(bridges>0,"phase-coherent segments retain observed cross-owner intervals");
  if(mode==0)check(mid->spectral_distance<.01&&std::abs(mid->level_log_ratio)<.01&&rel==SectionRateRelation::similar,"stationary PCM unchanged");
  if(mode==1)check(mid->spectral_distance>.45&&std::abs(mid->level_log_ratio)<.1&&rel==SectionRateRelation::similar,"instrumentation proxy changes without selected tempo change");
  if(mode==2)check(mid->spectral_distance<.1&&mid->level_log_ratio<-1.2&&rel==SectionRateRelation::similar,"intensity changes without selected tempo change");
  if(mode==3)check(mid->spectral_distance<.1&&rel==SectionRateRelation::distinct&&std::abs(left.low-120)<1&&std::abs(right.low-180)<1,"actual PCM distinct selected rates without spectral change");
  if(mode==4)check(rel==SectionRateRelation::integer_related&&std::abs(left.low-120)<1&&std::abs(right.low-60)<1,"actual PCM slow transition retains measured integer-related rates");
  const auto regions=smart_tempo::rhythm_regions::tempo_regions(intervals,sr);
  bool valid=!regions.empty();Frame previous=0;
  for(const auto& region:regions){const auto& w=intervals.at(region.source_interval);
   valid=valid&&region.first>=previous&&region.last>region.first&&region.interval_count>=2&&region.source_interval>=region.first_interval&&region.source_interval-region.first_interval<region.interval_count&&region.candidate_bpm==(region.source_last_endpoint?w.last_bpm:w.first_bpm);
   previous=region.last;
  }
  check(valid,"actual PCM regions retain original measured source and nonoverlapping extents");
  const auto edges=smart_tempo::rhythm_regions::region_edges(regions,v.global.onsets.at(0),sr);
  bool witnessed_edges=edges.size()==regions.size();Frame edge_previous=0;
  const auto& events=v.global.onsets.at(0);
  auto event_at=[&](Frame f){auto it=std::lower_bound(events.begin(),events.end(),f,[](const auto& e,Frame n){return e.frame<n;});return it!=events.end()&&it->frame==f;};
  for(std::size_t i=0;i<edges.size();++i){const auto& q=regions[i];const auto& x=edges[i];
   witnessed_edges=witnessed_edges&&x.left.size()<=2&&x.right.size()<=2;
   if(!x.left.empty())witnessed_edges=witnessed_edges&&event_at(q.first);
   if(!x.right.empty())witnessed_edges=witnessed_edges&&event_at(q.last);
   Frame lo=x.left.empty()?q.first:x.left.front(),hi=x.right.empty()?q.last:x.right.back();
   witnessed_edges=witnessed_edges&&lo>=edge_previous&&hi<=pcm.size();edge_previous=hi;
   auto interval_ok=[&](Frame a,Frame b){return event_at(a)&&event_at(b)&&a<b&&std::abs(double(b-a)/(60.*sr/q.candidate_bpm)-1.)<=.10;};
   Frame endpoint=q.first;for(auto it=x.left.rbegin();it!=x.left.rend();++it){witnessed_edges=witnessed_edges&&interval_ok(*it,endpoint);endpoint=*it;}
   endpoint=q.last;for(auto frame:x.right){witnessed_edges=witnessed_edges&&interval_ok(endpoint,frame);endpoint=frame;}
  }
  check(witnessed_edges,"actual PCM additional edge evidence stays on observed consecutive rate support and does not overlap");
  if(mode<3)check(std::any_of(regions.begin(),regions.end(),[&](const auto& r){return std::abs(r.candidate_bpm-120)<1&&r.last-r.first>=6*sr;}),"actual constant-rate PCM yields sustained measured region");
  if(mode>=3){const double expected=mode==3?180:60;
   const auto has=[&](double bpm,bool second){return std::any_of(regions.begin(),regions.end(),[&](const auto& r){return std::abs(r.candidate_bpm-bpm)<1&&(second?r.last>12*sr:r.first<12*sr);});};
   check(has(120,false)&&has(expected,true),"actual changing-rate PCM yields both observed tempo regions");
  }
  std::ostringstream json;json.imbue(std::locale::classic());section_context_json(json,sections,v,sr);check(json.str().find("\"schema\":\"rhythm-section-context-v3\"")!=std::string::npos&&json.str().find("\"left_rate\":null")!=std::string::npos&&json.str().find("\"right_rate\":null")!=std::string::npos,"actual receipt explicit unavailable edge contexts");
  std::ostringstream checked;checked.imbue(std::locale::classic());unsigned checkpoints=0;section_context_json(checked,sections,v,sr,[&]{++checkpoints;});check(checkpoints>2&&checked.str()==json.str(),"checkpointed real PCM receipt byte parity");
  if(argc>1)std::cerr<<json.str()<<'\n';
  if(mode==0&&sr==8000){auto altered=v;altered.index=0;reject([&]{section_context_json(json,sections,altered,sr);},"wrong raw view rejected");altered=v;altered.track.choices[0].bpm+=1;reject([&]{section_context_json(json,sections,altered,sr);},"changed local source rate rejected");altered=v;altered.track.choices[0].source=Identity{9,9};reject([&]{section_context_json(json,sections,altered,sr);},"foreign local source rejected");auto s=sections;s[0].right.begin++;reject([&]{section_context_json(json,s,v,sr);},"nonadjacent acoustic contexts rejected");s=sections;s[0].spectral_distance=std::numeric_limits<double>::quiet_NaN();reject([&]{section_context_json(json,s,v,sr);},"nonfinite acoustic evidence rejected");s=sections;s[0].spectrum_available=false;s[0].spectral_distance=.5;reject([&]{section_context_json(json,s,v,sr);},"missing spectrum not a numeric distance");s=sections;s.insert(s.begin()+1,s.front());reject([&]{section_context_json(json,s,v,sr);},"duplicate acoustic boundary rejected");}
 }
 // The selected path is allowed to be partial. A break in an observed
 // segment must never turn into an inferred bridging interval.
 for(unsigned mode:{0u,1u}){constexpr unsigned sr=8000;std::vector<float> pcm(sr*24);for(unsigned n=0;n<48;++n){if(mode==1&&n>=20&&n<28)continue;const auto at=sr/5+n*sr/2+(mode==0&&n>=24?sr/10:0);for(unsigned j=0;j<100&&at+j<pcm.size();++j)pcm[at+j]=float(.5*std::exp(-double(j)/40)*std::sin(2*pi*730*j/sr));}Extractor e(sr,1);e.push(0,pcm.data(),pcm.size());auto raw=e.finish();auto v=analyze_view(raw,4);auto intervals=section_intervals(v,sr);check(v.track.segments.size()>=2,"actual phase reset or silence splits observed segments");bool bridged=false;for(std::size_t i=1;i<v.track.segments.size();++i){auto a=v.track.segments[i-1].beats.back(),b=v.track.segments[i].beats.front();for(const auto& x:intervals)if(x.first<=a&&x.last>=b)bridged=true;}check(!bridged&&!intervals.empty(),"no section interval across actual observed segment break");}
 // Check silence explicitly: no spectral distance and no selected intervals.
 constexpr unsigned sr=8000;std::vector<float> pcm(sr*12);Extractor e(sr,1);e.push(0,pcm.data(),pcm.size());auto raw=e.finish();auto v=analyze_view(raw,4);auto rows_silent=section_evidence(raw);check(!rows_silent.empty()&&std::none_of(rows_silent.begin(),rows_silent.end(),[](auto q){return q.spectrum_available;})&&section_intervals(v,sr).empty(),"silence supplies no spectral or rhythmic claim");std::ostringstream o;section_context_json(o,rows_silent,v,sr);check(o.str().find("\"spectral_distance\":null")!=std::string::npos&&o.str().find("\"rate_relation\":\"unresolved\"")!=std::string::npos&&o.str().find("\"tempo_regions\":[]")!=std::string::npos&&o.str().find("\"region_edge_support\":[]")!=std::string::npos,"silence receipt null spectrum and unresolved rhythm");
 (void)argv;std::cout<<"TOTAL "<<passed<<" PASS / "<<failed<<" FAIL\n";return failed?1:0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<'\n';return 2;}}
