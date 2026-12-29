#pragma once
#include "rhythm_pulse_research.hpp"
#include <ostream>
namespace smart_tempo::rhythm_pause_trial {
using namespace rhythm_pulse_research;
// B1b: candidate-independent, positively observed quiet interior only.
// New, deliberately conservative research hypothesis: at least two seconds
// of feature-observed energy <= one tenth of BOTH bounding event peaks.
// The physical decoder extent and all original candidate IDs stay intact.
struct Gap { Frame before,after; Span quiet; double peak,left,right; bool contextual=false; };
struct Role { Identity source;double bpm;const char* gate="active_unqualified";
 std::vector<double> scores; bool local=false; };
struct Trial { std::vector<Gap> gaps;std::vector<Role> roles;
 std::optional<Identity> proposed,source;const char* reason="no_observed_pause"; };
// Context alternative: use the middle of the three strongest disjoint
// observed attack windows in a bounded neighboring phrase. A single loud
// attack, an overlapping measurement or an inferred beat cannot establish
// the reference. The original quiet-interior ratio and duration stay fixed.
inline std::optional<double> context_reference(const FeatureRun& raw,const std::vector<Event>& events,
 Frame lo,Frame hi,Frame radius,WorkPoll& poll){
 std::vector<std::pair<double,Frame>> peaks;
 auto it=std::lower_bound(events.begin(),events.end(),lo,[](const Event& e,Frame f){return e.frame<f;});
 for(;it!=events.end()&&it->frame<=hi;++it){
  poll.tick();const auto p=feature_detail::observed_rms_peak(raw,it->frame,radius,poll);
  if(p&&*p>1e-12)peaks.emplace_back(*p,it->frame);
 }
 std::sort(peaks.begin(),peaks.end(),[&](const auto& a,const auto& b){
  poll.tick();return a.first==b.first?a.second<b.second:a.first>b.first;
 });
 std::vector<std::pair<double,Frame>> selected;
 for(const auto& p:peaks){
  poll.tick();
  if(std::any_of(selected.begin(),selected.end(),[&](const auto& q){
     return std::max(p.second,q.second)-std::min(p.second,q.second)<=2*radius;
  }))continue;
  selected.push_back(p);
  if(selected.size()==3)return selected[1].first;
 }
 return std::nullopt;
}
inline std::vector<Gap> find_gaps(const FeatureRun& raw,const std::vector<Event>& events,unsigned rate,
 const Checkpoint& checkpoint={},bool allow_contextual=false){
 WorkPoll poll(checkpoint);poll.check();
 const auto geo=feature_geometry(rate);
 validate_feature_run(raw,geo.hop,checkpoint);validate_board_events(events,raw.decoded,checkpoint);
 const auto length=raw.decoded.end-raw.decoded.begin;
 if(raw.frames.size()!=complete_feature_count(length,geo)||
    (!raw.frames.empty()&&raw.frames.front().center!=raw.decoded.begin+geo.fft_size/2))
  throw std::invalid_argument("pause incomplete feature observation");
 std::vector<Gap> out,contextual;
 const Frame radius=Frame(.045*rate),guard=2*radius,min_quiet=Frame(rate)*2;
 for(std::size_t i=1;i<events.size();++i){
  poll.tick();const auto a=events[i-1].frame,b=events[i].frame;
  if(b-a<min_quiet+2*guard)continue;
  const Span quiet{a+guard,b-guard};
  const auto left=feature_detail::observed_rms_peak(raw,a,radius,poll);
  const auto right=feature_detail::observed_rms_peak(raw,b,radius,poll);
  if(!left||!right||*left<=1e-12||*right<=1e-12)continue;
  auto it=std::lower_bound(raw.frames.begin(),raw.frames.end(),quiet.begin,[](const Feature& f,Frame t){return f.center<t;});
  if(it==raw.frames.end()||it->center>=quiet.end)continue;
  double peak=0;
  for(;it!=raw.frames.end()&&it->center<quiet.end;++it){poll.tick();peak=std::max(peak,it->rms);}
  if(peak<=.1*std::min(*left,*right))out.push_back({a,b,quiet,peak,*left,*right});
  else if(allow_contextual){
   const Frame width=Frame(rate)*2;
   const auto before=context_reference(raw,events,a-std::min(width,a-raw.decoded.begin),a,radius,poll);
   const auto after=context_reference(raw,events,b,b+std::min(width,raw.decoded.end-b),radius,poll);
   if(before&&after&&peak<=.1*std::min(*before,*after))
    contextual.push_back({a,b,quiet,peak,*before,*after,true});
  }
 }
 // Never replace, mix or change a previously admitted strict gap ledger.
 poll.check();return out.empty()?contextual:out;
}
inline std::vector<Span> active_spans(Span extent,const std::vector<Gap>& gaps,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||extent.begin>=extent.end||gaps.empty())return {};
 std::vector<Span> out;Frame begin=extent.begin,covered=0;
 for(const auto& g:gaps){
  poll.tick();if(g.quiet.begin<=begin||g.quiet.end<=g.quiet.begin||g.quiet.end>=extent.end)
   throw std::invalid_argument("pause extent");
  if(g.quiet.begin-begin<Frame(rate)*3)return {};
  out.push_back({begin,g.quiet.begin});covered=checked_add(covered,g.quiet.begin-begin);begin=g.quiet.end;
 }
 if(extent.end-begin<Frame(rate)*3)return {};
 out.push_back({begin,extent.end});covered=checked_add(covered,extent.end-begin);
 poll.check();if(covered<(extent.end-extent.begin)/2)return {};
 return out;
}
inline Pulse restrict_matches(const Pulse& p,Span s){
 // A scoped measurement of the same original candidate, not a new board
 // element. No changed BPM, additional events or candidate publication.
 Pulse q=p;auto lo=std::lower_bound(p.matched.begin(),p.matched.end(),s.begin);
 auto hi=std::lower_bound(lo,p.matched.end(),s.end);q.matched.assign(lo,hi);return q;
}
inline bool qualified(const Evidence& e){
 return e.occupancy>=.65&&e.phase_coherence>=.8&&e.event_fraction>=.20;
}
// Same local rate and observed-frame corroboration as the strict arm,
// but restricted to the intersection of an existing local window and an
// independently witnessed active region. Never bridge the quiet interval.
inline bool region_local(const Pulse& p,const View& v,Span active,unsigned rate,const Checkpoint& checkpoint={},Identity* witness=nullptr){
 WorkPoll poll(checkpoint);poll.check();
 for(const auto& w:v.local){
  poll.tick();const Span overlap{std::max(active.begin,w.support.begin),std::min(active.end,w.support.end)};
  if(overlap.end<=overlap.begin||overlap.end-overlap.begin<Frame(rate)*3)continue;
  const auto orig=restrict_matches(p,overlap);
  if(orig.matched.size()<3)continue;
  for(const auto& q:w.analysis.pulses){
   poll.tick();if(!tempo_log_near(p.bpm,q.bpm,.008))continue;
   const auto clip=restrict_matches(q,overlap);
   if(!qualified(measure(clip,w.analysis.onsets.at(0),overlap,rate,checkpoint)))continue;
   const auto tol=Frame(std::min(.025*rate,.10*60.*rate/p.bpm));
   const auto shared=match_frames(orig.matched.begin(),orig.matched.end(),clip.matched.begin(),clip.matched.end(),tol,checkpoint);
   if(shared>=.70*std::max(orig.matched.size(),clip.matched.size())){if(witness)*witness=q.id;return true;}
  }
 }
 poll.check();return false;
}
inline std::optional<Identity> choose(const std::vector<Role>& roles,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();std::vector<SectionScore> board;
 for(const auto& r:roles){
  poll.tick();if(std::string(r.gate)!="eligible")continue;
  if(r.scores.empty()||(!board.empty()&&r.scores.size()!=board.front().scores.size()))throw std::invalid_argument("pause score extent");
  board.push_back({r.source,r.bpm,r.scores});
 }
 // A missing local witness does not remove a competing global role.
 if(board.empty())return std::nullopt;
 const auto* best=section_bin_winner(board,0,poll);if(!best)return std::nullopt;
 for(std::size_t i=1;i<best->scores.size();++i)if(section_bin_winner(board,i,poll)!=best)return std::nullopt;
 poll.check();return best->source;
}
inline Trial collect(const ShadowResult& r,const FeatureRun& raw,GlobalMeasurements& measured,
 const ResearchEvidence& prior,const Checkpoint& checkpoint={},bool allow_contextual=false){
 WorkPoll poll(checkpoint);poll.check();
 if(!r.complete||!r.rate||r.views.size()!=8||!measured.bound(r.views,r.rate))throw std::invalid_argument("pause capture scope");
 const auto& v=r.views.at(4);const auto extent=v.global.observations.at(0).decoded;
 if(extent.begin!=raw.decoded.begin||extent.end!=raw.decoded.end)throw std::invalid_argument("pause capture extent");
 const auto& events=v.global.onsets.at(0);
 // Contextual admission is an additive proof for an otherwise unselected
 // partial baseline. It cannot change any incumbent, metric, strict pulse
 // or unresolved layer decision, or the pre-existing gap inventory.
 const bool context=allow_contextual&&r.decision.status==Track::Status::partial&&
  !r.decision.source&&r.decision.reason=="base_unchanged"&&
  !(r.tactus&&r.tactus->preference)&&!prior.strict.preference&&
  !prior.strict.unresolved_layers&&!prior.pulse.unresolved_layers;
 Trial out;out.gaps=find_gaps(raw,events,r.rate,checkpoint,context);
 if(out.gaps.empty())return out;
 const auto active=active_spans(extent,out.gaps,r.rate,checkpoint);
 if(active.empty()){out.reason="insufficient_active";return out;}
 const auto weights=weighted_events(events,raw,r.rate,checkpoint);
 for(const auto& p:v.global.pulses){
  poll.check();Role role{p.id,p.bpm,"active_unqualified",{},false};
  bool valid=true,local=true;
  for(auto span:active){
   poll.tick();const auto q=restrict_matches(p,span);
   if(!qualified(measure(q,events,span,r.rate,checkpoint))||!sustained_bins(q,span,r.rate,checkpoint)){valid=false;break;}
   const auto first=std::lower_bound(weights.begin(),weights.end(),span.begin,[](const WeightedEvent& e,Frame f){return e.frame<f;});
   const auto last=std::lower_bound(first,weights.end(),span.end,[](const WeightedEvent& e,Frame f){return e.frame<f;});
   const std::vector<WeightedEvent> part(first,last);
   for(const auto& b:section_profile(q,part,span,r.rate,checkpoint)){
    poll.tick();if(b.weighted_matched<3||b.observed<3||b.total<=0||b.peak<=0){valid=false;break;}
    role.scores.push_back(energy_cell_score(b.total,b.matched_energy,b.peak,b.span.end-b.span.begin,p.bpm,r.rate));
   }
   if(!valid)break;
   local=region_local(p,v,span,r.rate,checkpoint)&&local;
  }
  if(valid){role.gate="eligible";role.local=local;}else role.scores.clear();
  out.roles.push_back(std::move(role));
 }
 out.proposed=choose(out.roles,checkpoint);out.reason="no_unique_role";
 if(!out.proposed)return out;
 const auto role=std::find_if(out.roles.begin(),out.roles.end(),[&](const Role& x){return x.source==*out.proposed;});
 if(role==out.roles.end())throw std::logic_error("pause proposed source missing");
 if(!role->local){out.reason="local_missing";return out;}
 // First ablation changes pause accounting only. Preserve every earlier
 // structural veto; log the pre-veto proposal separately to learn whether
 // layer conflicts, not active coverage, now limit the result.
 if(prior.transition||r.decision.status==Track::Status::variable||v.track.status==Track::Status::variable){out.reason="tempo_structure_conflict";return out;}
 auto& measurements=measured.board(4,checkpoint);
 if(prior.strict.unresolved_layers||prior.pulse.unresolved_layers||!r.decision.conflicts.empty()||
    !relations(v.global,0,r.rate,checkpoint,&measurements).empty()){out.reason="layer_structure_conflict";return out;}
 const auto p=std::find_if(v.global.pulses.begin(),v.global.pulses.end(),[&](const Pulse& q){return q.id==*out.proposed;});
 if(p==v.global.pulses.end())throw std::logic_error("pause foreign source");
 if(covering_layer_conflict(*p,4,v.global,r.rate,checkpoint,&measurements)){out.reason="covering_layer_conflict";return out;}
 const auto profiles=collect_section_board(r,raw,measured,4,checkpoint);
 if(section_transition(profiles,p->id,p->id,r.rate,checkpoint)){out.reason="tempo_structure_conflict";return out;}
 out.source=p->id;out.reason="unique_role";poll.check();return out;
}
inline void write(std::ostream& o,const Trial& t,const std::vector<Event>& events){
 auto id=[&](const auto& v){if(v)o<<v->analysis<<' '<<v->serial;else o<<"0 0";};
 o<<"PAUSE_HEADER "<<t.reason<<' '<<t.gaps.size()<<' '<<t.roles.size()<<' ';id(t.proposed);o<<' ';id(t.source);o<<'\n';
 // Bind the gap inventory to the actual captured raw event clock, even on Hold.
 o<<"PAUSE_EVENTS "<<events.size();for(const auto& e:events)o<<' '<<e.frame;o<<'\n';
 for(const auto& g:t.gaps)o<<(g.contextual?"PAUSE_CONTEXT_GAP ":"PAUSE_GAP ")<<g.before<<' '<<g.after<<' '<<g.quiet.begin<<' '<<g.quiet.end<<' '<<g.peak<<' '<<g.left<<' '<<g.right<<'\n';
 for(const auto& r:t.roles){o<<"PAUSE_ROLE "<<r.source.analysis<<' '<<r.source.serial<<' '<<r.bpm<<' '<<r.gate<<' '<<r.local<<' '<<r.scores.size();for(auto s:r.scores)o<<' '<<s;o<<'\n';}
}
} // namespace
