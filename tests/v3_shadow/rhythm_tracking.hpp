#pragma once
#include "rhythm_local.hpp"
#include "rhythm_relation_time.hpp"
#include <numeric>
namespace smart_tempo::rhythm_r3 {
using namespace rhythm_r1;
// Research parameters, predeclared for development evaluation; NOT calibrated
// confidence, production thresholds, or authorisation to write metadata.
struct Evidence { double occupancy=0, event_fraction=0, phase_coherence=0, fourier=0, score=0; };
inline Evidence measure(const Pulse& p,const std::vector<Event>& ev,Span span,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||span.begin>=span.end||!std::isfinite(p.bpm)||p.bpm<=0)throw std::invalid_argument("invalid pulse evidence");
 const double period=60.*rate/p.bpm; if(!std::isfinite(period)||period<=0)throw std::invalid_argument("invalid pulse period"); std::complex<double> all{},matched{}; double total=0;std::size_t n=0,m=0;Frame previous=0;bool first=true;
 for(auto& e:ev){poll.tick();if(!first&&e.frame<=previous)throw std::invalid_argument("unordered events");previous=e.frame;first=false;if(e.frame<span.begin||e.frame>=span.end)continue;if(!std::isfinite(e.strength)||e.strength<0)throw std::invalid_argument("invalid event weight");++n;total+=e.strength;all+=std::polar(e.strength,2*pi*std::fmod(double(e.frame-span.begin),period)/period);}
 if(!std::isfinite(total)||!std::isfinite(std::abs(all)))throw std::invalid_argument("pulse weight overflow");
 previous=0;first=true;auto it=ev.begin();
 for(auto b:p.matched){poll.tick();if(!first&&b<=previous)throw std::invalid_argument("unordered matches");previous=b;first=false;if(b<span.begin||b>=span.end)throw std::invalid_argument("match outside support");while(it!=ev.end()&&it->frame<b){poll.tick();++it;}if(it==ev.end()||it->frame!=b)throw std::invalid_argument("unobserved match");++m;matched+=std::polar(1.,2*pi*std::fmod(double(b-span.begin),period)/period);}
 if(m<3||!n||total<=0)return {};
 Evidence e; e.occupancy=std::min(1.,m/std::max(1.,double(span.end-span.begin)/period));e.event_fraction=double(m)/n;e.phase_coherence=std::min(1.,std::abs(matched)/m);e.fourier=std::min(1.,std::abs(all)/total);
 // Joint support, not a sum of correlated FFT/autocorrelation scores.
 e.score=std::sqrt(e.occupancy*e.event_fraction)*e.phase_coherence;return e;
}
struct Node {const Pulse* pulse=nullptr;Evidence evidence;};
struct SliceChoice {Span support,owned;std::optional<Identity> source;double bpm=0;Evidence evidence;std::vector<Frame> matched;};
struct Relation {Identity a,b;unsigned numerator,denominator;double exclusive_a,exclusive_b;};
// First decisive original branch, descriptive only. No new selection rule.
enum class TrackGate {no_windows,no_observed_intervals,insufficient_selected_coverage,competitive_local_sources,partial_selected_coverage,partial_interval_coverage,local_tempo_variation,noninteger_relations,global_source_unqualified,stable_global_source};
struct Track { Identity observation;std::vector<SliceChoice> choices;std::vector<BeatSegment> segments;std::vector<Relation> relations;std::vector<Identity> alternative_sources;double coverage=0;std::optional<TempoStats> stats;enum class Status{insufficient,ambiguous,stable,variable,partial} status=Status::insufficient;std::optional<Identity> stable_source;TrackGate gate=TrackGate::no_windows;std::optional<Identity> considered_global;double considered_score=0;};
inline bool tempo_log_near(double a,double b,double tol){return std::abs(std::log(a/b))<=tol;}
// Retain the original decision predicate and optionally expose its covering
// source and local evidence. No change to decision thresholds or Hold.
struct RelationEvidence {Relation pair;std::optional<Identity> covering_source;double covering_fraction;std::vector<RelationWindow> windows;};
// Compact topology retains exact original objects and rational/covering
// witnesses, not duplicated event grids or eagerly materialized windows.
struct RelationTopology {Relation pair;const Pulse* a;const Pulse* b;std::optional<Identity> covering_source;double covering_fraction;};
// Pass-local measurements of original, immutable candidate objects.
// The board must outlive the context and must not be modified, including by
// checkpoint callbacks. No cache in a receipt, no global or cross-track state.
// Identity equality or BPM equality alone never authorizes reuse.
class BoardMeasurements {
 const ResearchResult& board_;std::size_t observation_;unsigned rate_;
 std::unordered_map<const Pulse*,std::optional<Evidence>> values_;
 std::optional<std::vector<RelationTopology>> topology_;
 std::size_t computed_=0,hits_=0,topology_builds_=0,topology_hits_=0;
public:
 BoardMeasurements(const ResearchResult& board,std::size_t observation,unsigned rate,const Checkpoint& checkpoint={}):
  board_(board),observation_(observation),rate_(rate){
  WorkPoll poll(checkpoint);poll.check();
  validate_research_board(board_,rate_,{},checkpoint);
  const auto& parent=board_.observations.at(observation_);
  for(const auto& p:board_.pulses){poll.tick();if(p.observation==parent.id)values_.emplace(&p,std::nullopt);}
  poll.check();
 }
 BoardMeasurements(const BoardMeasurements&)=delete;BoardMeasurements& operator=(const BoardMeasurements&)=delete;
 bool bound(const ResearchResult& b,std::size_t i,unsigned rate)const{return &b==&board_&&i==observation_&&rate==rate_;}
 Evidence get(const Pulse& p,const Checkpoint& checkpoint={}){
  WorkPoll poll(checkpoint);poll.check();
  auto it=values_.find(&p);
  if(it==values_.end())throw std::invalid_argument("measurement source outside original board");
  if(it->second){poll.check();++hits_;return *it->second;}
  const auto value=measure(p,board_.onsets.at(observation_),board_.observations.at(observation_).decoded,rate_,checkpoint);
  poll.check();it->second=value;++computed_;return value;
 }
 const std::vector<RelationTopology>& topology(const Checkpoint& checkpoint={});
 std::size_t topology_builds()const{return topology_builds_;}
 std::size_t topology_hits()const{return topology_hits_;}
 std::size_t computed()const{return computed_;}
 std::size_t hits()const{return hits_;}
};
namespace detail {
// Only the count is needed. Avoid materializing intersection vectors.
inline std::size_t exact_shared(const std::vector<Frame>& a,const std::vector<Frame>& b,WorkPoll& poll){
 auto i=a.begin(),j=b.begin();std::size_t n=0;
 while(i!=a.end()&&j!=b.end()){poll.tick();if(*i==*j){++n;++i;++j;}else if(*i<*j)++i;else ++j;}
 return n;
}
// Reuse one sorted union buffer across pairs; every merge step is cancellable.
inline void merge_relation_frames(const std::vector<Frame>& a,const std::vector<Frame>& b,std::vector<Frame>& out,WorkPoll& poll){
 out.clear();auto i=a.begin(),j=b.begin();
 while(i!=a.end()||j!=b.end()){poll.tick();if(j==b.end()||(i!=a.end()&&*i<*j))out.push_back(*i++);else if(i==a.end()||*j<*i)out.push_back(*j++);else{out.push_back(*i);++i;++j;}}
}
inline std::vector<RelationTopology> build_relation_topology(const ResearchResult& r,std::size_t i,unsigned rate,bool include_covered,const Checkpoint& checkpoint={},BoardMeasurements* measured=nullptr){
 WorkPoll poll(checkpoint);poll.check();
 if(measured&&!measured->bound(r,i,rate))throw std::invalid_argument("relation measurement scope");
 std::vector<RelationTopology> out;auto span=r.observations.at(i).decoded;auto& ev=r.onsets.at(i);std::vector<const Pulse*> eligible;
 for(auto& p:r.pulses)if(p.observation==r.observations[i].id){auto e=measured?measured->get(p,checkpoint):measure(p,ev,span,rate,checkpoint);if(e.occupancy>=.75&&e.phase_coherence>=.8&&e.event_fraction>=.20)eligible.push_back(&p);}
 std::vector<Frame> combined;
 for(auto a:eligible)for(auto b:eligible){poll.tick();if(a->bpm<=b->bpm)continue;double ratio=a->bpm/b->bpm;unsigned num=0,den=0;double err=.015;
 for(unsigned n=3;n<=5;++n)for(unsigned d=2;d<n;++d)if(std::gcd(n,d)==1){double delta=std::abs(std::log(ratio/(double(n)/d)));if(delta<err){err=delta;num=n;den=d;}}
 if(!num)continue;
 // A pair of subdivisions of one better-supported pulse is not evidence
 // of two independent rhythms. Require unexplained union events.
 merge_relation_frames(a->matched,b->matched,combined,poll);
 const Pulse* covering=nullptr;double covering_fraction=0;for(auto c:eligible){poll.tick();if(c==a||c==b||c->matched.size()<std::max(a->matched.size(),b->matched.size()))continue;const double fraction=double(exact_shared(combined,c->matched,poll))/combined.size();if(fraction>=.90){covering=c;covering_fraction=fraction;break;}}
 if(covering&&!include_covered)continue;
 const auto common=exact_shared(a->matched,b->matched,poll);double ea=1.-double(common)/a->matched.size(),eb=1.-double(common)/b->matched.size();
 if(ea>=.35&&eb>=.35)out.push_back({{a->id,b->id,num,den,ea,eb},a,b,
  covering?std::optional<Identity>{covering->id}:std::nullopt,covering_fraction});}
 poll.check();return out;
}
} // namespace detail
inline const std::vector<RelationTopology>& BoardMeasurements::topology(const Checkpoint& checkpoint){
 WorkPoll poll(checkpoint);poll.check();
 if(topology_){poll.check();++topology_hits_;return *topology_;}
 auto rows=detail::build_relation_topology(board_,observation_,rate_,true,checkpoint,this);
 poll.check();topology_.emplace(std::move(rows));++topology_builds_;return *topology_;
}
namespace detail {
inline std::vector<Relation> analyze_valid_relations(const ResearchResult& r,std::size_t i,unsigned rate,std::vector<RelationEvidence>* ledger,const Checkpoint& checkpoint={},BoardMeasurements* measured=nullptr){
 WorkPoll poll(checkpoint);poll.check();
 if(measured&&!measured->bound(r,i,rate))throw std::invalid_argument("relation measurement scope");
 // With a pass context retain covered AND uncovered topology once. Without
 // one retain the original cheap covered-pair skip for a scalar-only query.
 std::vector<RelationTopology> temporary;
 const std::vector<RelationTopology>* rows=nullptr;
 if(measured)rows=&measured->topology(checkpoint);
 else{temporary=build_relation_topology(r,i,rate,ledger!=nullptr,checkpoint);rows=&temporary;}
 std::vector<Relation> out;const auto span=r.observations.at(i).decoded;
 for(const auto& row:*rows){poll.tick();
  if(!row.covering_source)out.push_back(row.pair);
  // Only a ledger consumer needs the detailed disjoint-window witnesses.
  if(ledger)ledger->push_back({row.pair,row.covering_source,row.covering_fraction,
    relation_windows(*row.a,*row.b,span,rate,checkpoint)});
 }
 poll.check();return out;
}
} // namespace detail
inline std::vector<Relation> analyze_relations(const ResearchResult& r,std::size_t i,unsigned rate,std::vector<RelationEvidence>* ledger,const Checkpoint& checkpoint={},BoardMeasurements* measured=nullptr){
 validate_research_board(r,rate,{},checkpoint);
 if(!ledger)return detail::analyze_valid_relations(r,i,rate,nullptr,checkpoint,measured);
 // No partial public ledger if a cooperative cancellation interrupts a pair.
 std::vector<RelationEvidence> pending;auto out=detail::analyze_valid_relations(r,i,rate,&pending,checkpoint,measured);
 if(ledger->empty())ledger->swap(pending);else ledger->insert(ledger->end(),std::make_move_iterator(pending.begin()),std::make_move_iterator(pending.end()));
 return out;
}
inline std::vector<Relation> relations(const ResearchResult& r,std::size_t i,unsigned rate,const Checkpoint& checkpoint={},BoardMeasurements* measured=nullptr){return analyze_relations(r,i,rate,nullptr,checkpoint,measured);}
inline std::vector<RelationEvidence> relation_evidence(const ResearchResult& r,std::size_t i,unsigned rate,const Checkpoint& checkpoint={},BoardMeasurements* measured=nullptr){
 std::vector<RelationEvidence> out;(void)analyze_relations(r,i,rate,&out,checkpoint,measured);return out;
}
inline double transition_cost(bool a,bool b,double bpm_a,double bpm_b){if(!a&&!b)return 0;if(!a||!b)return .04;return .10*std::min(2.,std::abs(std::log(bpm_a/bpm_b)))+(tempo_log_near(bpm_a,bpm_b,.15)?0:.08);}
inline double transition(const Node& a,const Node& b){return transition_cost(a.pulse!=nullptr,b.pulse!=nullptr,a.pulse?a.pulse->bpm:0,b.pulse?b.pulse->bpm:0);}
// Tail-anchored context avoids starving slow pulses in the last short window.
// This changes only the research tracker, not the frozen R1 availability probe.
inline std::vector<Span> tracking_supports(Span extent,unsigned rate,std::size_t budget=4096){
 if(!rate||extent.begin>=extent.end)throw std::invalid_argument("window clock");
 std::vector<Span> out;const Frame len=Frame(rate)*6,stride=Frame(rate)*3;
 if(extent.end-extent.begin<stride)return out;
 for(Frame start=extent.begin;;){if(out.size()>=budget)throw std::length_error("window budget");const Frame end=start+std::min(len,extent.end-start);
  out.push_back({start,end});if(end==extent.end)break;start=std::min(checked_add(start,stride),extent.end-len);
 }
 return out;
}
inline std::vector<LocalSlice> tracking_windows(const Features& f,const ResearchResult& g,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();validate_local_parents(f,g,checkpoint);
 std::vector<LocalSlice> out;
 for(std::size_t i=0;i<f.runs.size();++i){auto& r=f.runs[i];auto& o=g.observations[i];
 for(auto support:tracking_supports(r.decoded,f.rate,4096-out.size())){poll.check();
 auto local=periodicity_detail::analyze_valid_window(r,support,f.rate,f.hop,checked_add(o.id.analysis,out.size()+1),checkpoint);out.push_back({o.id,support,std::move(local)});
 }}return out;
}
// The selected tempo and the continuity of its beat phase are distinct.
// A plausible interval at the ownership boundary alone cannot prove that
// the two local candidates describe the same observed beat grid. Reuse the
// exploratory phase-path overlap operating point; never interpolate matches.
inline bool valid_phase_clock(const SliceChoice& a,const SliceChoice& b,unsigned rate){
 return rate&&std::isfinite(a.bpm)&&std::isfinite(b.bpm)&&a.bpm>0&&b.bpm>0;
}
// All phase callers share one chronological, one-to-one matcher. Inputs
// originate in the validated candidate boards; no interpolated events.
template<class Iterator> inline std::size_t match_frames(Iterator i,Iterator ie,Iterator j,Iterator je,Frame tolerance,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();std::size_t shared=0;
 while(i!=ie&&j!=je){poll.tick();auto x=*i,y=*j;if((x>y?x-y:y-x)<=tolerance){++shared;++i;++j;}else if(x<y)++i;else ++j;}
 poll.check();return shared;
}
enum class PhaseEdge { gap, no_overlap, tempo_change, insufficient, coherent, conflict };
struct PhaseOverlap {PhaseEdge kind;std::size_t a=0,b=0,shared=0;Frame tolerance=0;};
inline PhaseOverlap phase_overlap(const SliceChoice& a,const SliceChoice& b,unsigned rate,const Checkpoint& checkpoint={}){
 if(!rate)throw std::invalid_argument("clock");
 if(!a.source||!b.source)return {PhaseEdge::gap};
 if(!valid_phase_clock(a,b,rate))throw std::invalid_argument("phase tempo");
 const Span overlap{std::max(a.support.begin,b.support.begin),std::min(a.support.end,b.support.end)};
 if(overlap.begin>=overlap.end)return {PhaseEdge::no_overlap};
 if(!tempo_log_near(a.bpm,b.bpm,.04))return {PhaseEdge::tempo_change};
 auto i=std::lower_bound(a.matched.begin(),a.matched.end(),overlap.begin),ie=std::lower_bound(i,a.matched.end(),overlap.end);
 auto j=std::lower_bound(b.matched.begin(),b.matched.end(),overlap.begin),je=std::lower_bound(j,b.matched.end(),overlap.end);
 PhaseOverlap l{PhaseEdge::insufficient,std::size_t(ie-i),std::size_t(je-j),0,Frame(std::min(.025*rate,.10*60.*rate/std::max(a.bpm,b.bpm)))};
 l.shared=match_frames(i,ie,j,je,l.tolerance,checkpoint);
 if(std::min(l.a,l.b)>=2)l.kind=l.shared>=.7*std::max(l.a,l.b)?PhaseEdge::coherent:PhaseEdge::conflict;
 return l;
}
inline bool coherent_overlap(const SliceChoice& a,const SliceChoice& b,unsigned rate,const Checkpoint& checkpoint={}){
 return a.source&&b.source&&a.owned.end==b.owned.begin&&valid_phase_clock(a,b,rate)&&phase_overlap(a,b,rate,checkpoint).kind==PhaseEdge::coherent;
}
// A tracking call may select one observation, but all supplied windows must
// belong to this board. Never let a foreign or malformed unused window hide
// behind a gap, Hold, or another observation's selected path.
inline void validate_tracking_boards(const ResearchResult& global,const std::vector<LocalSlice>& local,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();validate_research_board(global,rate,{},checkpoint);
 if(local.size()>4096)throw std::length_error("window budget");
 std::unordered_map<std::uint64_t,const Observation*> parents;
 for(const auto& o:global.observations)parents.emplace(o.id.serial,&o);
 std::unordered_set<std::uint64_t> analyses;
 std::unordered_map<std::uint64_t,Span> previous;
 const auto midpoint=[](Span s){return s.begin+(s.end-s.begin)/2;};
 for(const auto& w:local){poll.tick();auto parent=parents.find(w.parent.serial);
  if(parent==parents.end()||!(w.parent==parent->second->id))throw std::invalid_argument("foreign local parent");
  const auto extent=parent->second->decoded;
  if(w.support.begin<extent.begin||w.support.end>extent.end||w.support.begin>=w.support.end)throw std::invalid_argument("invalid local support");
  auto before=previous.find(w.parent.serial);
  if(before!=previous.end()&&(w.support.begin<=before->second.begin||midpoint(w.support)<=midpoint(before->second)))throw std::invalid_argument("invalid local order");
  previous[w.parent.serial]=w.support;
  if(w.analysis.observations.size()!=1)throw std::invalid_argument("invalid window source");
  const auto& o=w.analysis.observations.front();
  if(o.decoded.begin!=extent.begin||o.decoded.end!=extent.end||o.id.analysis==w.parent.analysis||!analyses.insert(o.id.analysis).second)throw std::invalid_argument("invalid window parent");
  validate_research_board(w.analysis,rate,w.support,checkpoint);
 }
}
inline Track track(const ResearchResult& global,const std::vector<LocalSlice>& local,std::size_t i,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();validate_tracking_boards(global,local,rate,checkpoint);
 auto& obs=global.observations.at(i);Track out{};out.observation=obs.id;
 std::vector<const LocalSlice*> windows;for(auto& l:local)if(l.parent==obs.id)windows.push_back(&l);
 std::vector<std::vector<Node>> nodes;std::vector<Span> owned;std::vector<std::vector<double>> dp;std::vector<std::vector<std::size_t>> back;
 const auto midpoint=[](Span s){return s.begin+(s.end-s.begin)/2;};
 for(std::size_t j=0;j<windows.size();++j){poll.check();auto& w=*windows[j];
 Frame left=j?midpoint({midpoint(windows[j-1]->support),midpoint(w.support)}):obs.decoded.begin;
 Frame right=j+1<windows.size()?midpoint({midpoint(w.support),midpoint(windows[j+1]->support)}):obs.decoded.end;
 owned.push_back({std::max(left,w.support.begin),std::min(right,w.support.end)});if(owned.back().begin>=owned.back().end)throw std::invalid_argument("empty ownership");
 nodes.push_back({Node{}});for(auto& p:w.analysis.pulses){auto e=measure(p,w.analysis.onsets.at(0),w.support,rate,checkpoint);if(e.score>=.58)nodes.back().push_back({&p,e});}
 dp.emplace_back(nodes.back().size(),-1e100);back.emplace_back(nodes.back().size(),0);double weight=double(owned.back().end-owned.back().begin)/(3.*rate);
 for(std::size_t k=0;k<nodes[j].size();++k){double emission=weight*(nodes[j][k].pulse?nodes[j][k].evidence.score-.58:0);if(!j){dp[j][k]=emission;continue;}for(std::size_t h=0;h<nodes[j-1].size();++h){poll.tick();double v=dp[j-1][h]+emission-transition(nodes[j-1][h],nodes[j][k]);if(v>dp[j][k]){dp[j][k]=v;back[j][k]=h;}}}
 }
 if(nodes.empty())return out;
 std::vector<std::size_t> chosen(nodes.size());chosen.back()=std::max_element(dp.back().begin(),dp.back().end())-dp.back().begin();for(std::size_t j=nodes.size()-1;j>0;--j)chosen[j-1]=back[j][chosen[j]];
 Frame covered_frames=0;std::vector<Frame> segment;auto flush=[&]{if(segment.size()>=2)out.segments.push_back({segment});segment.clear();};
 for(std::size_t j=0;j<nodes.size();++j){poll.check();auto& n=nodes[j][chosen[j]];SliceChoice c{windows[j]->support,owned[j],std::nullopt,0,n.evidence,{}};if(!n.pulse){flush();out.choices.push_back(c);continue;}c.source=n.pulse->id;c.bpm=n.pulse->bpm;c.matched=n.pulse->matched;covered_frames=checked_add(covered_frames,c.owned.end-c.owned.begin);if(j&&!coherent_overlap(out.choices.back(),c,rate,checkpoint))flush();
 for(auto b:n.pulse->matched)if(b>=c.owned.begin&&b<c.owned.end){if(!segment.empty()){if(b<=segment.back())throw std::invalid_argument("nonmonotonic selected beat");double interval=double(b-segment.back()), expected=60.*rate/c.bpm;if(interval<.65*expected||interval>1.35*expected)flush();}segment.push_back(b);}
 out.choices.push_back(c);
 for(auto& alt:nodes[j])if(alt.pulse&&!(alt.pulse->id==n.pulse->id)&&alt.evidence.score>=n.evidence.score-.08&&!tempo_log_near(alt.pulse->bpm,c.bpm,.08))out.alternative_sources.push_back(alt.pulse->id);
 }flush();out.coverage=double(covered_frames)/(obs.decoded.end-obs.decoded.begin);
 if(!out.segments.empty())out.stats=rhythm_r0::detail::tempo_stats_segments(out.segments,coverage({obs.decoded},obs.decoded.end),rate,checkpoint);
 if(!out.stats){out.gate=TrackGate::no_observed_intervals;return out;}
 if(out.coverage<.5){out.gate=TrackGate::insufficient_selected_coverage;return out;}
 if(!out.alternative_sources.empty()){out.status=Track::Status::ambiguous;out.gate=TrackGate::competitive_local_sources;return out;}
 if(out.coverage<.95){out.status=Track::Status::partial;out.gate=TrackGate::partial_selected_coverage;return out;}
 if(out.stats->covered_interval_fraction<.5){out.status=Track::Status::partial;out.gate=TrackGate::partial_interval_coverage;return out;}
 double lo=1e100,hi=0;for(auto& c:out.choices)if(c.source){lo=std::min(lo,c.bpm);hi=std::max(hi,c.bpm);}
 if(!tempo_log_near(lo,hi,.04)){out.status=Track::Status::variable;out.gate=TrackGate::local_tempo_variation;return out;}
 BoardMeasurements measured(global,i,rate,checkpoint);
 out.relations=detail::analyze_valid_relations(global,i,rate,nullptr,checkpoint,&measured);if(!out.relations.empty()){out.status=Track::Status::ambiguous;out.gate=TrackGate::noninteger_relations;return out;}
 const Pulse* winner=nullptr;double score=0;for(auto& p:global.pulses)if(p.observation==obs.id&&tempo_log_near(p.bpm,(lo+hi)/2,.04)){auto e=measured.get(p,checkpoint);if(e.score>score){winner=&p;score=e.score;}}
 if(winner){out.considered_global=winner->id;out.considered_score=score;}
 if(winner&&score>=.65){out.stable_source=winner->id;out.status=Track::Status::stable;out.gate=TrackGate::stable_global_source;}else {out.status=Track::Status::partial;out.gate=TrackGate::global_source_unqualified;}
 return out;
}
// Replay all derived decision evidence, not merely the terminal BPM and IDs.
// This is an in-process consistency check, not an independent audio oracle.
inline bool same_evidence(const Evidence& a,const Evidence& b){
 return a.occupancy==b.occupancy&&a.event_fraction==b.event_fraction&&a.phase_coherence==b.phase_coherence&&a.fourier==b.fourier&&a.score==b.score;
}
inline bool same_tempo_stats(const std::optional<TempoStats>& a,const std::optional<TempoStats>& b){
 if(bool(a)!=bool(b))return false;
 return !a||(a->mean_rate_bpm==b->mean_rate_bpm&&a->median_interval_bpm==b->median_interval_bpm&&a->p90_relative_interval_deviation==b->p90_relative_interval_deviation&&a->covered_interval_fraction==b->covered_interval_fraction&&a->supported_frames==b->supported_frames&&a->interval_count==b->interval_count);
}
inline bool same_relation(const Relation& a,const Relation& b){
 return a.a==b.a&&a.b==b.b&&a.numerator==b.numerator&&a.denominator==b.denominator&&a.exclusive_a==b.exclusive_a&&a.exclusive_b==b.exclusive_b;
}
inline void validate_track(const Track& t,const ResearchResult& g,const std::vector<LocalSlice>& local,unsigned rate,const Checkpoint& checkpoint={}){
 auto o=std::find_if(g.observations.begin(),g.observations.end(),[&](const Observation& x){return x.id==t.observation;});if(o==g.observations.end())throw std::invalid_argument("foreign observation");
 auto expected=track(g,local,std::size_t(o-g.observations.begin()),rate,checkpoint);
 if(t.status!=expected.status||!(t.stable_source==expected.stable_source)||t.choices.size()!=expected.choices.size()||t.segments.size()!=expected.segments.size())throw std::invalid_argument("terminal/source mismatch");
 if(t.gate!=expected.gate||!(t.considered_global==expected.considered_global)||t.considered_score!=expected.considered_score)throw std::invalid_argument("tracking first decisive gate mismatch");
 if(t.coverage!=expected.coverage||!same_tempo_stats(t.stats,expected.stats)||t.alternative_sources!=expected.alternative_sources||t.relations.size()!=expected.relations.size())throw std::invalid_argument("track evidence mismatch");
 for(std::size_t i=0;i<t.relations.size();++i)if(!same_relation(t.relations[i],expected.relations[i]))throw std::invalid_argument("relation witness mismatch");
 for(std::size_t i=0;i<t.choices.size();++i){auto& a=t.choices[i];auto& b=expected.choices[i];if(!same_evidence(a.evidence,b.evidence)||!(a.source==b.source)||a.bpm!=b.bpm||a.matched!=b.matched||a.support.begin!=b.support.begin||a.support.end!=b.support.end||a.owned.begin!=b.owned.begin||a.owned.end!=b.owned.end)throw std::invalid_argument("path source mismatch");}
 for(std::size_t i=0;i<t.segments.size();++i)if(t.segments[i].beats!=expected.segments[i].beats)throw std::invalid_argument("beat witness mismatch");
}
inline const char* track_gate_name(TrackGate gate){
 switch(gate){
 case TrackGate::no_windows:return "no_windows";
 case TrackGate::no_observed_intervals:return "no_observed_intervals";
 case TrackGate::insufficient_selected_coverage:return "insufficient_selected_coverage";
 case TrackGate::competitive_local_sources:return "competitive_local_sources";
 case TrackGate::partial_selected_coverage:return "partial_selected_coverage";
 case TrackGate::partial_interval_coverage:return "partial_interval_coverage";
 case TrackGate::local_tempo_variation:return "local_tempo_variation";
 case TrackGate::noninteger_relations:return "noninteger_relations";
 case TrackGate::global_source_unqualified:return "global_source_unqualified";
 case TrackGate::stable_global_source:return "stable_global_source";
 }
 throw std::invalid_argument("unknown tracking gate");
}
inline const char* status_name(Track::Status s){switch(s){case Track::Status::stable:return "stable_research";case Track::Status::variable:return "variable_research";case Track::Status::ambiguous:return "ambiguous";case Track::Status::partial:return "partial";default:return "insufficient";}}
} // namespace
