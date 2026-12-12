#pragma once
#include "rhythm_shadow.hpp"
namespace smart_tempo::rhythm_pulse_research {
using namespace rhythm_r5f;
// Isolated descriptive research; neither modifies Fusion nor enables writes.
// One physical event contributes once to a candidate. The same observations
// transformed into different spectral regions are not independent votes.
struct WeightedEvent {Frame frame;double rms;};
struct PulseSupport {Identity source;double bpm;std::array<double,2> score;};
struct LayerPair {Identity a,b;double bpm_a,bpm_b;};
struct Assessment {std::optional<PulseSupport> preference;std::optional<LayerPair> layers;bool unresolved_layers=false;};
// Optional portable diagnostic. Values are recorded at the actual original
// branch; no second scorer or label input. Absent measurement is not zero.
struct CandidateFate {Identity source;double bpm;const char* gate;
 std::optional<Evidence> measured;std::optional<PulseSupport> energy;};
struct ConflictEdge {Identity a,b;unsigned numerator,denominator;bool measured,distinct;};
struct AssessmentTrace {const char* route="not_evaluated";const char* strict="not_evaluated";
 std::optional<Identity> winner;std::vector<CandidateFate> candidates;
 std::vector<ConflictEdge> conflicts;};
inline std::vector<WeightedEvent> weighted_events(const std::vector<Event>& events,
 const FeatureRun& raw,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate)throw std::invalid_argument("pulse energy clock");
 validate_feature_run(raw,0,checkpoint);validate_board_events(events,raw.decoded,checkpoint);
 std::vector<WeightedEvent> out;out.reserve(events.size());
 const Frame radius=Frame(.045*rate);
 for(const auto& e:events){poll.tick();
  const auto peak=feature_detail::observed_rms_peak(raw,e.frame,radius,poll);
  if(peak&&*peak>1e-12)out.push_back({e.frame,*peak});
 }
 poll.check();return out;
}
// Descriptive evidence only. Keep an empty observed bin distinct from an
// observed bin with unmatched events; no missing beat is synthesized.
// The caller admits the exact candidate through its original board.
struct SectionPulse {
 Span span;
 std::size_t observed=0,matched=0,weighted_matched=0;
 double total=0,matched_energy=0,peak=0;
 Frame first=0,last=0;
};
inline std::vector<SectionPulse> section_profile(const Pulse& p,
 const std::vector<WeightedEvent>& weights,Span span,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||span.begin>=span.end||!std::isfinite(p.bpm)||p.bpm<30||p.bpm>360)
  throw std::invalid_argument("section profile clock");
 Frame prev=0;bool first=true;
 for(auto t:p.matched){
  poll.tick();if(t<span.begin||t>=span.end||(!first&&t<=prev))throw std::invalid_argument("section profile matches");
  prev=t;first=false;
 }
 prev=0;first=true;
 for(const auto& e:weights){
  poll.tick();if(e.frame<span.begin||e.frame>=span.end||(!first&&e.frame<=prev)||!std::isfinite(e.rms)||e.rms<=0)
   throw std::invalid_argument("section profile energy");
  prev=e.frame;first=false;
 }
 std::vector<SectionPulse> out;
 auto m=p.matched.begin();auto w=weights.begin();
 for(Frame start=span.begin;start<span.end;){poll.tick();
  if(out.size()>=4096)throw std::length_error("section profile budget");
  const auto end=temporal_bin_end(start,span.end,rate);
  SectionPulse bin{};bin.span={start,end};
  const auto stop=std::lower_bound(m,p.matched.end(),end);
  bin.matched=std::size_t(stop-m);
  if(m!=stop){bin.first=*m;bin.last=*(stop-1);}
  for(;w!=weights.end()&&w->frame<end;++w){poll.tick();
   ++bin.observed;bin.total+=w->rms;bin.peak=std::max(bin.peak,w->rms);
   if(std::binary_search(m,stop,w->frame)){++bin.weighted_matched;bin.matched_energy+=w->rms;}
  }
  if(!std::isfinite(bin.total)||!std::isfinite(bin.matched_energy))
   throw std::invalid_argument("section profile energy sum");
  out.push_back(bin);m=stop;start=end;
 }
 poll.check();return out;
}
// The same energy/expected-cell kernel as the existing two-half support.
// Used for a separate, nonterminal research recommendation only.
inline double energy_cell_score(double total,double matched,double peak,Frame extent,double bpm,unsigned rate){
 const auto expected=double(extent)*bpm/(60.*rate);
 return (matched/total)*std::min(1.,matched/(expected*peak));
}
struct SectionCandidate {Identity source;double bpm;std::vector<SectionPulse> bins;};
struct SectionScore {Identity source;double bpm;std::vector<double> scores;};
inline std::vector<SectionCandidate> collect_section_board(const ShadowResult& r,const FeatureRun& raw,
 GlobalMeasurements& measured,unsigned view,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!r.complete||!r.rate||!measured.bound(r.views,r.rate))throw std::invalid_argument("section capture scope");
 const auto& v=r.views.at(view);const auto span=v.global.observations.at(0).decoded;
 if(span.begin!=raw.decoded.begin||span.end!=raw.decoded.end)throw std::invalid_argument("section capture extent");
 const auto weights=weighted_events(v.global.onsets.at(0),raw,r.rate,checkpoint);
 auto& board=measured.board(view,checkpoint);
 std::vector<SectionCandidate> out;
 for(const auto& p:v.global.pulses){poll.tick();(void)board.get(p,checkpoint);
  out.push_back({p.id,p.bpm,section_profile(p,weights,span,r.rate,checkpoint)});
 }
 poll.check();return out;
}
inline std::vector<SectionScore> section_scores(const std::vector<SectionCandidate>& candidates,
 Identity incumbent,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate)throw std::invalid_argument("section preference clock");
 const SectionCandidate* base=nullptr;
 for(const auto& c:candidates){poll.tick();if(c.source==incumbent){if(base)throw std::invalid_argument("duplicate incumbent");base=&c;}}
 if(!base||!base->source.analysis||!base->source.serial||!std::isfinite(base->bpm)||base->bpm<30||base->bpm>360||base->bins.empty())
  throw std::invalid_argument("section incumbent");
 std::vector<SectionScore> board;
 bool insufficient=false;
 for(const auto& c:candidates){
  poll.tick();if(!c.source.analysis||!c.source.serial||!std::isfinite(c.bpm)||c.bpm<30||c.bpm>360)
   throw std::invalid_argument("section candidate");
  const auto ratio=c.bpm/base->bpm;
  if(!(c.source==incumbent)&&std::abs(std::log(ratio/2))>.008&&std::abs(std::log(ratio*2))>.008)continue;
  if(std::any_of(board.begin(),board.end(),[&](const SectionScore& e){poll.tick();return e.source==c.source;}))
   throw std::invalid_argument("duplicate section candidate");
  if(c.bins.size()!=base->bins.size())throw std::invalid_argument("section candidate geometry");
  SectionScore entry{c.source,c.bpm,{}};
  for(std::size_t i=0;i<c.bins.size();++i){
   poll.tick();const auto& b=c.bins[i];const auto& ref=base->bins[i];
   if(b.span.begin>=b.span.end||b.span.begin!=ref.span.begin||b.span.end!=ref.span.end||
      b.observed!=ref.observed||b.total!=ref.total||b.peak!=ref.peak||
      b.weighted_matched>std::min(b.matched,b.observed)||!std::isfinite(b.total)||
      !std::isfinite(b.matched_energy)||!std::isfinite(b.peak)||b.total<0||
      b.matched_energy<0||b.matched_energy>b.total||b.peak<0||b.peak>b.total)
    throw std::invalid_argument("section candidate evidence");
   // A sparsely observed competitor cannot be removed to manufacture a win.
   if(b.observed<3||b.weighted_matched<3||b.total<=0||b.peak<=0){insufficient=true;entry.scores.push_back(0);continue;}
   entry.scores.push_back(energy_cell_score(b.total,b.matched_energy,b.peak,b.span.end-b.span.begin,c.bpm,rate));
  }
  board.push_back(std::move(entry));
 }
 poll.check();if(insufficient||board.size()<2)return {};return board;
}
inline const SectionScore* section_bin_winner(const std::vector<SectionScore>& board,std::size_t i,WorkPoll& poll){
 const SectionScore* winner=nullptr;
 for(const auto& c:board){poll.tick();if(!winner||c.scores.at(i)>winner->scores.at(i))winner=&c;}
 if(!winner||winner->scores.at(i)<=0)return nullptr;
 for(const auto& c:board){poll.tick();if(&c!=winner&&c.scores.at(i)>=.92*winner->scores.at(i))return nullptr;}
 return winner;
}
inline std::optional<Identity> section_preference(const std::vector<SectionCandidate>& candidates,
 Identity incumbent,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();const auto board=section_scores(candidates,incumbent,rate,checkpoint);
 if(board.empty())return std::nullopt;
 const auto* winner=section_bin_winner(board,0,poll);
 if(!winner)return std::nullopt;
 for(std::size_t i=1;i<winner->scores.size();++i){poll.tick();if(section_bin_winner(board,i,poll)!=winner)return std::nullopt;}
 poll.check();return winner->source==incumbent?std::nullopt:std::optional<Identity>{winner->source};
}
// Exploratory conflict only: two contiguous runs with at least two observed
// bins each and different unique octave winners, one being the proposed
// scalar. Silence, ties, multiple switches and missing rivals are not proof.
struct SectionTransition {Identity early,late;Frame boundary;};
inline std::optional<SectionTransition> section_transition(const std::vector<SectionCandidate>& candidates,
 Identity incumbent,Identity active,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();const auto board=section_scores(candidates,incumbent,rate,checkpoint);
 if(board.empty()||board.front().scores.size()<4)return std::nullopt;
 const auto* early=section_bin_winner(board,0,poll);
 if(!early)return std::nullopt;
 const SectionScore* late=nullptr;std::size_t split=0,n=early->scores.size();
 for(std::size_t i=1;i<n;++i){
  poll.tick();const auto* winner=section_bin_winner(board,i,poll);
  if(!winner)return std::nullopt;
  if(!late&&winner!=early){late=winner;split=i;}
  else if(late&&winner!=late)return std::nullopt;
 }
 if(!late||split<2||n-split<2||(!(early->source==active)&&!(late->source==active)))return std::nullopt;
 const auto ratio=late->bpm/early->bpm;
 if(std::abs(std::log(ratio/2))>.008&&std::abs(std::log(ratio*2))>.008)return std::nullopt;
 const auto it=std::find_if(candidates.begin(),candidates.end(),[&](const SectionCandidate& c){poll.tick();return c.source==incumbent;});
 if(it==candidates.end())throw std::logic_error("transition incumbent");
 poll.check();return SectionTransition{early->source,late->source,it->bins.at(split).span.begin};
}
// Support must persist in every original disjoint six-second bin (last
// short remainder joined), rather than concentrate in one loud passage.
// Missing beat cells are not created or credited.
inline bool sustained_bins(const Pulse& p,Span span,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||span.begin>=span.end||!std::isfinite(p.bpm)||p.bpm<30||p.bpm>360)throw std::invalid_argument("pulse support clock");
 auto first=p.matched.begin();
 for(Frame start=span.begin;start<span.end;){poll.tick();
  const auto end=temporal_bin_end(start,span.end,rate);
  auto lo=std::lower_bound(first,p.matched.end(),start),hi=std::lower_bound(lo,p.matched.end(),end);
  const auto n=std::size_t(hi-lo);if(!temporal_count_supported(n,p.bpm,{start,end},rate))return false;
  first=hi;start=end;
 }
 return true;
}
inline std::optional<PulseSupport> support(const Pulse& p,const std::vector<WeightedEvent>& events,
 Span span,unsigned rate,const Checkpoint& checkpoint={},const char** fate=nullptr){
 WorkPoll poll(checkpoint);poll.check();
 if(!sustained_bins(p,span,rate,checkpoint)){if(fate)*fate="bins";return std::nullopt;}
 const auto mid=span.begin+(span.end-span.begin)/2;
 double total[2]{},peak[2]{},matched[2]{};
 std::size_t count[2]{};
 Frame previous=0;bool first=true;
 for(auto e:events){poll.tick();
  if(e.frame<span.begin||e.frame>=span.end||(!first&&e.frame<=previous)||!std::isfinite(e.rms)||e.rms<=0)
   throw std::invalid_argument("pulse energy event");
  const auto h=unsigned(e.frame>=mid);total[h]+=e.rms;peak[h]=std::max(peak[h],e.rms);
  if(std::binary_search(p.matched.begin(),p.matched.end(),e.frame)){matched[h]+=e.rms;++count[h];}
  previous=e.frame;first=false;
 }
 PulseSupport r{p.id,p.bpm,{}};
 for(unsigned h=0;h<2;++h){
  if(count[h]<6||total[h]<=1e-12||peak[h]<=1e-12||!std::isfinite(total[h])){if(fate)*fate="half_energy";return std::nullopt;}
  const auto extent=h?span.end-mid:mid-span.begin;
  // Joint energy coverage and energy per expected cell; neither a dense
  // grid that explains weak subdivisions nor a sparse loud accent is enough.
  r.score[h]=energy_cell_score(total[h],matched[h],peak[h],extent,p.bpm,rate);
 }
 poll.check();if(fate){*fate="admitted";}
 return r;
}
// Same unique winner in both chronological halves. Reuse the existing .08
// exploratory competition margin, applied relative to winner strength;
// no label-dependent margin or tempo preference.
inline std::optional<PulseSupport> unique_winner(const std::vector<PulseSupport>& board,const char** fate=nullptr){
 if(board.empty()){if(fate)*fate="no_support";return std::nullopt;}
 const PulseSupport* winner[2]{};
 for(unsigned h=0;h<2;++h){
  for(const auto& p:board){
   if(!p.source.analysis||!p.source.serial||!std::isfinite(p.bpm)||p.bpm<30||p.bpm>360||
      !std::isfinite(p.score[h])||p.score[h]<0||p.score[h]>1.00000000001)
    throw std::invalid_argument("pulse support board");
   if(!winner[h]||p.score[h]>winner[h]->score[h])winner[h]=&p;
  }
  if(winner[h]->score[h]<=0){if(fate)*fate="zero_score";return std::nullopt;}
  for(const auto& p:board)if(&p!=winner[h]&&p.score[h]>=.92*winner[h]->score[h]){if(fate)*fate="half_tie";return std::nullopt;}
 }
 if(!(winner[0]->source==winner[1]->source)){if(fate)*fate="half_change";return std::nullopt;}
 if(fate){*fate="unique";}
 return *winner[0];
}
// Exactly the existing post-layer energy branch, shared by the original
// assessment and a separately reported counterfactual. Never changes Fusion.
inline Assessment assess_energy(const ShadowResult& r,const std::vector<WeightedEvent>& weights,
 GlobalMeasurements& measured,const Checkpoint& checkpoint={},AssessmentTrace* trace=nullptr){
 WorkPoll poll(checkpoint);poll.check();Assessment out;
 if(!r.complete||r.decision.source||!r.rate||!measured.bound(r.views,r.rate))throw std::invalid_argument("energy assessment scope");
 const auto& v=r.views.at(4);const auto span=v.global.observations.at(0).decoded;
 auto source=[&](Identity id)->const Pulse&{
  auto it=std::find_if(v.global.pulses.begin(),v.global.pulses.end(),[&](const Pulse& p){poll.tick();return p.id==id;});
  if(it==v.global.pulses.end())throw std::invalid_argument("energy source identity");
  return *it;
 };
 std::vector<PulseSupport> board;
 for(const auto& p:v.global.pulses){poll.tick();
  auto record=[&](const char* gate,std::optional<Evidence> e={},std::optional<PulseSupport> energy={}){
   if(trace)trace->candidates.push_back({p.id,p.bpm,gate,e,energy});
  };
  if(p.bpm<30||p.bpm>360){record("range");continue;}
  const auto e=measured.board(4,checkpoint).get(p,checkpoint);
  if(e.occupancy<.65){record("occupancy",e);continue;}
  if(e.phase_coherence<.8){record("coherence",e);continue;}
  if(e.event_fraction<.20){record("event_fraction",e);continue;}
  const char* fate="not_evaluated";
  auto s=support(p,weights,span,r.rate,checkpoint,trace?&fate:nullptr);
  record(fate,e,s);if(!s)continue;
  // Require actual phase-aligned regional corroboration. Do not remove a
  // competing pulse from the board merely because it lacks corroboration.
  board.push_back(*s);
 }
 auto winner=unique_winner(board,trace?&trace->route:nullptr);if(!winner)return out;
 if(trace){trace->winner=winner->source;trace->route="region_missing";}
 const auto& p=source(winner->source);
 for(unsigned i=5;i<8;++i)for(const auto& q:r.views[i].global.pulses){poll.tick();
  if(!aligned(p,q,r.rate,checkpoint))continue;
  const auto e=measured.board(i,checkpoint).get(q,checkpoint);
  if(e.occupancy>=.65&&e.phase_coherence>=.8&&e.event_fraction>=.20&&sustained_bins(q,span,r.rate,checkpoint)){
   out.preference=winner;if(trace)trace->route="recommended";poll.check();return out;
  }
 }
 poll.check();return out;
}
// Research hypothesis: two candidate IDs can describe nested versions of one
// observed role. A BPM ratio alone, absent spectral measurement or graph
// connectivity never suffices. Require exact event containment and measured
// similarity of the subset to the complementary events in both halves.
inline bool nested_role_alias(const Pulse& larger,const Pulse& smaller,const std::vector<Event>& events,
 Span span,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(larger.id==smaller.id||!(larger.observation==smaller.observation)||
    !std::isfinite(larger.bpm)||!std::isfinite(smaller.bpm)||smaller.bpm<=0||
    larger.matched.size()<=smaller.matched.size()||smaller.matched.empty())return false;
 const auto ratio=larger.bpm/smaller.bpm;
 if(ratio<1.5||ratio>=4.5)return false;
 const auto n=std::lround(ratio);
 if(n<2||n>4||!tempo_log_near(ratio,double(n),.015))return false;
 std::vector<Frame> remainder;auto it=smaller.matched.begin();
 for(auto t:larger.matched){poll.tick();if(it!=smaller.matched.end()&&*it<t)return false;
  if(it!=smaller.matched.end()&&*it==t)++it;else remainder.push_back(t);}
 if(it!=smaller.matched.end())return false;
 const auto s=smart_tempo::rhythm_layers::layer_separation(smaller.matched,remainder,events,span.begin,span.end,checkpoint);
 return s.measured&&s.distance[0]<.20&&s.distance[1]<.20;
}
inline std::optional<LayerPair> unique_role_pair(const std::vector<LayerPair>& pairs,
 const ResearchResult& board,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(pairs.empty())return std::nullopt;
 auto get=[&](Identity id)->const Pulse&{
  auto it=std::find_if(board.pulses.begin(),board.pulses.end(),[&](const Pulse& p){poll.tick();return p.id==id;});
  if(it==board.pulses.end())throw std::invalid_argument("role alias foreign source");
  return *it;
 };
 for(std::size_t i=0;i<pairs.size();++i){
  poll.tick();const auto& p=pairs[i];
  if(p.a==p.b||get(p.a).bpm!=p.bpm_a||get(p.b).bpm!=p.bpm_b||p.bpm_a<=p.bpm_b)
   throw std::invalid_argument("role alias pair identity");
  for(std::size_t j=0;j<i;++j){poll.tick();if(p.a==pairs[j].a&&p.b==pairs[j].b)throw std::invalid_argument("duplicate role explanation");}
 }
 if(pairs.size()==1)return pairs.front();
 const auto span=board.observations.at(0).decoded;const auto& events=board.onsets.at(0);
 auto same_or_alias=[&](Identity a,Identity b){return a==b||nested_role_alias(get(a),get(b),events,span,checkpoint);};
 std::optional<LayerPair> winner;
 for(const auto& p:pairs){
  bool covers_all=true;
  for(const auto& q:pairs){
   poll.tick();
   // Require a direct witness with an identical other role. No transitive
   // collapse, no pair order preference, no synthesis of a new source.
   const bool same=((p.a==q.a||p.b==q.b)&&same_or_alias(p.a,q.a)&&same_or_alias(p.b,q.b))||
                   ((p.a==q.b||p.b==q.a)&&same_or_alias(p.a,q.b)&&same_or_alias(p.b,q.a));
   if(!same){covers_all=false;break;}
  }
  if(covers_all){if(winner)return std::nullopt;winner=p;}
 }
 poll.check();return winner;
}
inline Assessment assess(const ShadowResult& r,const FeatureRun& raw,const Checkpoint& checkpoint={},GlobalMeasurements* shared=nullptr,AssessmentTrace* trace=nullptr){
 WorkPoll poll(checkpoint);poll.check();Assessment out;
 if(trace)*trace=AssessmentTrace{};
 const auto& d=r.decision;
 if(!r.complete||d.source||(d.status!=Track::Status::ambiguous&&d.status!=Track::Status::partial)||
    (d.reason!="base_unchanged"&&d.reason!="recovery_conflict")){
  if(trace)trace->route=d.source?"terminal":"ineligible";
  return out;
 }
 if(!r.rate||r.views.size()!=8)throw std::invalid_argument("pulse research view clock");
 GlobalMeasurements local(r.views,r.rate);auto& measured=shared?*shared:local;
 if(!measured.bound(r.views,r.rate))throw std::invalid_argument("pulse research measurement scope");
 const auto& v=r.views.at(4);const auto span=v.global.observations.at(0).decoded;
 if(span.begin!=raw.decoded.begin||span.end!=raw.decoded.end)throw std::invalid_argument("pulse research extent");
 auto source=[&](Identity id)->const Pulse&{
  auto it=std::find_if(v.global.pulses.begin(),v.global.pulses.end(),[&](const Pulse& p){poll.tick();return p.id==id;});
  if(it==v.global.pulses.end())throw std::invalid_argument("layer source identity");
  return *it;
 };
 // Retain genuine coexistence rather than converting two independently
 // sustained pulses into a single scalar by loudness. A covering faster
 // grid is not proof of two independent pulses.
 unsigned distinct=0;
#ifdef ST3_TRIAL_ROLE_CONTEXT
 std::vector<LayerPair> explanations;
#endif
 for(const auto& row:relation_evidence(v.global,0,r.rate,checkpoint,&measured.board(4,checkpoint))){poll.tick();
  if(row.covering_source)continue;
  const auto layer=layer_relation(v.global,0,row,checkpoint);
  if(!layer.sustained)continue;
  out.unresolved_layers=true;
  if(trace)trace->conflicts.push_back({row.pair.a,row.pair.b,row.pair.numerator,row.pair.denominator,layer.spectrum.measured,layer.spectrum.distinct});
  if(!layer.spectrum.distinct)continue;
  const auto& a=source(row.pair.a);const auto& b=source(row.pair.b);
  if(!sustained_bins(a,span,r.rate,checkpoint)||!sustained_bins(b,span,r.rate,checkpoint))continue;
  ++distinct;if(distinct==1)out.layers=LayerPair{a.id,b.id,a.bpm,b.bpm};else out.layers.reset();
#ifdef ST3_TRIAL_ROLE_CONTEXT
  explanations.push_back({a.id,b.id,a.bpm,b.bpm});
#endif
 }
#ifdef ST3_TRIAL_ROLE_CONTEXT
 if(distinct>1)out.layers=unique_role_pair(explanations,v.global,checkpoint);
#endif
 if(out.unresolved_layers){if(trace)trace->route="layer_conflict";return out;}
 const auto weights=weighted_events(v.global.onsets.at(0),raw,r.rate,checkpoint);
 return assess_energy(r,weights,measured,checkpoint,trace);
}

// Second, stricter research arm. A global candidate must have its own
// measured local counterpart in every original tracking window. This is
// independent temporal corroboration, not another weighted view vote.
inline bool local_corroboration(const Pulse& p,const View& v,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(v.local.empty())return false;
 for(const auto& w:v.local){
  poll.tick();const auto& span=w.support;
  auto lo=std::lower_bound(p.matched.begin(),p.matched.end(),span.begin);
  auto hi=std::lower_bound(lo,p.matched.end(),span.end);
  if(std::size_t(hi-lo)<3)return false;
  const auto tol=Frame(std::min(.025*rate,.10*60.*rate/p.bpm));
  bool found=false;
  for(const auto& q:w.analysis.pulses){
   poll.tick();if(!tempo_log_near(p.bpm,q.bpm,.008))continue;
   const auto e=measure(q,w.analysis.onsets.at(0),span,rate,checkpoint);
   if(e.occupancy<.65||e.phase_coherence<.8||e.event_fraction<.20)continue;
   const auto shared=match_frames(lo,hi,q.matched.begin(),q.matched.end(),tol,checkpoint);
   if(shared>=.70*std::max(std::size_t(hi-lo),q.matched.size())){found=true;break;}
  }
  if(!found)return false;
 }
 poll.check();return true;
}
inline std::vector<Frame> exclusive_matches(const Pulse& a,const Pulse& b,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);std::vector<Frame> out;
 for(auto t:a.matched){poll.tick();if(!std::binary_search(b.matched.begin(),b.matched.end(),t))out.push_back(t);}
 poll.check();return out;
}
inline unsigned witnessed_regions(const Pulse& p,const std::vector<Frame>& exclusive,const ShadowResult& r,const Checkpoint& checkpoint={},GlobalMeasurements* measured=nullptr){
 WorkPoll poll(checkpoint);poll.check();
 if(exclusive.size()<6)return 0;
 unsigned mask=0;const auto span=r.views.at(4).global.observations.at(0).decoded;
 const auto tol=Frame(std::min(.025*r.rate,.10*60.*r.rate/p.bpm));
 for(unsigned i=5;i<8;++i){
  const auto& v=r.views.at(i);
  for(const auto& q:v.global.pulses){
   poll.tick();if(!aligned(p,q,r.rate,checkpoint))continue;
   const auto e=global_measure(r.views,i,q,r.rate,checkpoint,measured);
   if(e.occupancy<.65||e.phase_coherence<.8||e.event_fraction<.20||
      !sustained_bins(q,span,r.rate,checkpoint)||
      matching(exclusive,q.matched,tol,checkpoint)<.70*exclusive.size()||
      !local_corroboration(q,v,r.rate,checkpoint))continue;
   mask|=1u<<(i-5);break;
  }
 }
 poll.check();return mask;
}
inline bool separate_regions(unsigned a,unsigned b){
 for(unsigned i=0;i<3;++i)for(unsigned j=0;j<3;++j)if(i!=j&&(a&(1u<<i))&&(b&(1u<<j)))return true;
 return false;
}
inline Assessment qualify(const Assessment& original,const ShadowResult& r,const Checkpoint& checkpoint={},GlobalMeasurements* shared=nullptr,AssessmentTrace* trace=nullptr){
 WorkPoll poll(checkpoint);poll.check();Assessment out;out.unresolved_layers=original.unresolved_layers;
 if(trace)trace->strict="not_applicable";
 if(!original.preference&&!original.layers)return out;
 if(!r.complete||!r.rate||r.views.size()!=8||r.decision.source)throw std::invalid_argument("strict research capture");
 GlobalMeasurements local(r.views,r.rate);auto& measured=shared?*shared:local;
 if(!measured.bound(r.views,r.rate))throw std::invalid_argument("strict research measurement scope");
 const auto& v=r.views.at(4);
 auto source=[&](Identity id)->const Pulse&{
  auto it=std::find_if(v.global.pulses.begin(),v.global.pulses.end(),[&](const Pulse& p){poll.tick();return p.id==id;});
  if(it==v.global.pulses.end())throw std::invalid_argument("strict research source");
  return *it;
 };
 if(original.layers){
  const auto& a=source(original.layers->a);const auto& b=source(original.layers->b);
  if(a.bpm!=original.layers->bpm_a||b.bpm!=original.layers->bpm_b)throw std::invalid_argument("strict layer BPM");
  const auto ra=witnessed_regions(a,exclusive_matches(a,b,checkpoint),r,checkpoint,&measured);
  const auto rb=witnessed_regions(b,exclusive_matches(b,a,checkpoint),r,checkpoint,&measured);
  if(separate_regions(ra,rb)){out.layers=original.layers;if(trace)trace->strict="layer_qualified";}
  else if(trace)trace->strict="layer_rejected";
 }else if(original.preference&&!original.unresolved_layers){
  const auto& p=source(original.preference->source);
  if(p.bpm!=original.preference->bpm)throw std::invalid_argument("strict pulse BPM");
  if(!local_corroboration(p,v,r.rate,checkpoint)){if(trace)trace->strict="local_missing";}
  else if(!witnessed_regions(p,p.matched,r,checkpoint,&measured)){if(trace)trace->strict="region_missing";}
  else{out.preference=original.preference;if(trace)trace->strict="qualified";}
 }
 poll.check();return out;
}
// Separate research only: the original conflict remains intact, including
// all original pair decisions. Missing independent support is not proof of
// absence. Require positive exclusive support for the proposed scalar and
// sustained energy dominance against EVERY observed sustained conflict.
struct EdgeTrial {
 ConflictEdge edge;
 std::optional<std::pair<unsigned,unsigned>> regions;
 std::vector<std::pair<double,double>> scores; // A,B, actual chronological bins
};
struct LayerTrial {
 AssessmentTrace trace;
 std::optional<PulseSupport> energy,strict,guarded;
 std::vector<EdgeTrial> edges;
};
inline std::vector<std::pair<double,double>> conflict_scores(const SectionCandidate& a,const SectionCandidate& b,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||a.source==b.source||a.bins.size()!=b.bins.size()||a.bins.empty()||
    !std::isfinite(a.bpm)||!std::isfinite(b.bpm)||a.bpm<30||a.bpm>360||b.bpm<30||b.bpm>360)
  throw std::invalid_argument("conflict score identity/clock");
 std::vector<std::pair<double,double>> scores;
 for(std::size_t i=0;i<a.bins.size();++i){
  poll.tick();const auto& x=a.bins[i];const auto& y=b.bins[i];
  if(x.span.begin!=y.span.begin||x.span.end!=y.span.end||x.span.begin>=x.span.end||
     x.observed!=y.observed||x.total!=y.total||x.peak!=y.peak||
     !std::isfinite(x.total)||!std::isfinite(x.peak)||x.total<0||x.peak<0||x.peak>x.total||
     !std::isfinite(x.matched_energy)||!std::isfinite(y.matched_energy)||
     x.matched_energy<0||y.matched_energy<0||x.matched_energy>x.total||y.matched_energy>x.total||
     x.weighted_matched>std::min(x.matched,x.observed)||y.weighted_matched>std::min(y.matched,y.observed))
   throw std::invalid_argument("conflict shared section evidence");
  if(x.observed<3||x.weighted_matched<3||y.weighted_matched<3||x.total<=0||x.peak<=0)return {};
  const auto n=x.span.end-x.span.begin;
  scores.emplace_back(energy_cell_score(x.total,x.matched_energy,x.peak,n,a.bpm,rate),
                      energy_cell_score(y.total,y.matched_energy,y.peak,n,b.bpm,rate));
 }
 poll.check();return scores;
}
inline bool guard_conflict(Identity proposed,const EdgeTrial& e,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 const bool a=e.edge.a==proposed,b=e.edge.b==proposed;
 if(a==b||!e.regions||e.scores.empty())return false;
 const auto own=a?e.regions->first:e.regions->second;
 const auto rival=a?e.regions->second:e.regions->first;
 if(!own||rival||own>7||rival>7)return false;
 for(const auto& row:e.scores){poll.tick();
  const double x=a?row.first:row.second,y=a?row.second:row.first;
  if(!std::isfinite(x)||!std::isfinite(y)||x<=0||y<0||x>1.00000000001||y>1.00000000001||y>=.92*x)return false;
 }
 poll.check();return true;
}
inline std::optional<LayerTrial> resolve_conflicts(const ShadowResult& r,const FeatureRun& raw,
 GlobalMeasurements& measured,const Assessment& original,const Assessment& strict,
 const AssessmentTrace& trace,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!original.unresolved_layers){if(!trace.conflicts.empty())throw std::logic_error("unexpected conflict trace");return std::nullopt;}
 if(trace.conflicts.empty()||!r.complete||r.decision.source||!measured.bound(r.views,r.rate))
  throw std::invalid_argument("conflict research scope");
 LayerTrial out;
 const auto& v=r.views.at(4);const auto span=v.global.observations.at(0).decoded;
 if(span.begin!=raw.decoded.begin||span.end!=raw.decoded.end)throw std::invalid_argument("conflict research extent");
 const auto weights=weighted_events(v.global.onsets.at(0),raw,r.rate,checkpoint);
 const auto alternative=assess_energy(r,weights,measured,checkpoint,&out.trace);
 out.energy=alternative.preference;
 out.strict=qualify(alternative,r,checkpoint,&measured,&out.trace).preference;
 auto source=[&](Identity id)->const Pulse&{
  auto it=std::find_if(v.global.pulses.begin(),v.global.pulses.end(),[&](const Pulse& p){poll.tick();return p.id==id;});
  if(it==v.global.pulses.end())throw std::invalid_argument("conflict source");
  return *it;
 };
 std::vector<SectionCandidate> profiles;
 if(out.strict)for(const auto& p:v.global.pulses){
  poll.tick();
  if(std::any_of(trace.conflicts.begin(),trace.conflicts.end(),[&](const ConflictEdge& e){poll.tick();return e.a==p.id||e.b==p.id;}))
   profiles.push_back({p.id,p.bpm,section_profile(p,weights,span,r.rate,checkpoint)});
 }
 auto profile=[&](Identity id)->const SectionCandidate&{
  auto it=std::find_if(profiles.begin(),profiles.end(),[&](const SectionCandidate& c){poll.tick();return c.source==id;});
  if(it==profiles.end())throw std::logic_error("missing conflict profile");
  return *it;
 };
 bool accepted=bool(out.strict)&&!strict.layers;
 for(const auto& edge:trace.conflicts){
  poll.tick();EdgeTrial row{edge,std::nullopt,{}};
  if(out.strict){
   const auto& a=source(edge.a);const auto& b=source(edge.b);
   row.regions=std::make_pair(witnessed_regions(a,exclusive_matches(a,b,checkpoint),r,checkpoint,&measured),
                              witnessed_regions(b,exclusive_matches(b,a,checkpoint),r,checkpoint,&measured));
   row.scores=conflict_scores(profile(edge.a),profile(edge.b),r.rate,checkpoint);
   accepted=accepted&&guard_conflict(out.strict->source,row,checkpoint);
  }
  out.edges.push_back(std::move(row));
 }
 if(accepted)out.guarded=out.strict;
 poll.check();return out;
}
// One value-owned observation from the original capture. The portable and
// native research consumers share this function; neither can select a BPM
// for the terminal Fusion or keep references to the transient feature run.
struct ResearchEvidence {
 Assessment pulse,strict;
 std::vector<SectionCandidate> sections,research_sections;
 std::optional<Identity> section_choice;
 std::optional<SectionTransition> transition;
 unsigned research_view=0,transition_view=0;
};
inline ResearchEvidence collect_research(const ShadowResult& r,const FeatureRun& raw,
 GlobalMeasurements& measured,const Checkpoint& checkpoint={},AssessmentTrace* trace=nullptr){
 WorkPoll poll(checkpoint);poll.check();
 if(!r.complete||!r.rate||!measured.bound(r.views,r.rate))throw std::invalid_argument("research capture scope");
 ResearchEvidence out;
 out.pulse=assess(r,raw,checkpoint,&measured,trace);
 out.strict=qualify(out.pulse,r,checkpoint,&measured,trace);
 const auto& d=r.decision;
 if(d.source){
  out.sections=collect_section_board(r,raw,measured,d.view,checkpoint);
  out.section_choice=section_preference(out.sections,*d.source,r.rate,checkpoint);
  out.transition_view=d.view;
  out.transition=section_transition(out.sections,*d.source,out.section_choice.value_or(*d.source),r.rate,checkpoint);
 }else{
  const auto pref=r.tactus?r.tactus->preference:std::nullopt;
  std::optional<Identity> source;
  if(out.strict.preference){source=out.strict.preference->source;out.research_view=4;}
  else if(pref){source=pref->source;out.research_view=pref->view;}
  if(source){
   out.research_sections=collect_section_board(r,raw,measured,out.research_view,checkpoint);
   out.transition_view=out.research_view;
   out.transition=section_transition(out.research_sections,*source,*source,r.rate,checkpoint);
  }
 }
 poll.check();return out;
}
} // namespace
