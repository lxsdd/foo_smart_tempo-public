#pragma once
#include "rhythm_pulse_research.hpp"
#include <ostream>
namespace smart_tempo::rhythm_late_selection {
using namespace rhythm_pulse_research;
// B1a, a standalone same-capture comparison. The raw view is the first
// bounded subproblem; no claim that its chosen role is a product Tactus.
// Local and global IDs are borrowed from different original boards and
// remain distinct. A phase discontinuity splits beat segments, not BPMs.
using Board=std::vector<std::vector<SliceChoice>>;
struct Role {
 Identity source;double bpm;const char* gate="global_unqualified";
 double coverage=0,interval_fraction=0,path_score=0;
 std::size_t phase_splits=0;
 std::vector<std::optional<Identity>> local;
 std::vector<double> section_scores;
};
struct Trial {
 std::vector<Role> roles;std::optional<Identity> source;
 const char* reason="no_unique_role";
};
inline Board conditioned(const Board& board,double bpm,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!std::isfinite(bpm)||bpm<30||bpm>360)throw std::invalid_argument("late candidate rate");
 Board out;out.reserve(board.size());
 for(const auto& row:board){
  poll.check();if(row.empty()||row.front().source)throw std::invalid_argument("late gap row");
  out.push_back({row.front()});
  for(std::size_t k=1;k<row.size();++k){
   poll.tick();const auto& c=row[k];
   if(!c.source)throw std::invalid_argument("late local source");
   if(tempo_log_near(c.bpm,bpm,.04))out.back().push_back(c);
  }
 }
 poll.check();return out;
}
// Preserve the original track's whole-path tempo spread gate as well as
// the candidate-relative window. Two opposite edges of that window must
// not jointly qualify a variable-tempo path as a constant rate.
inline bool stable_rate_path(const Path& path,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 double lo=std::numeric_limits<double>::infinity(),hi=0;
 for(std::size_t j=0;j<path.selected.size();++j){
  poll.tick();const auto& c=path.board.at(j).at(path.selected[j]);
  if(c.source){lo=std::min(lo,c.bpm);hi=std::max(hi,c.bpm);}
 }
 poll.check();return hi>0&&tempo_log_near(lo,hi,.04);
}
// Compare the exact existing section energy/cell score, across ALL roles
// admitted by the same path gates. A missing section of any such rival
// blocks the comparison, never manufactures a win for a different source.
inline std::optional<Identity> choose_sections(const std::vector<Role>& roles,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();std::vector<SectionScore> board;
 for(const auto& r:roles){
  poll.tick();const std::string gate=r.gate;
  if(gate=="section_unqualified")return std::nullopt;
  if(gate!="eligible")continue;
  if(r.section_scores.empty()||(!board.empty()&&r.section_scores.size()!=board.front().scores.size()))
   throw std::invalid_argument("late section extent");
  if(std::any_of(board.begin(),board.end(),[&](const SectionScore& s){poll.tick();return s.source==r.source;}))
   throw std::invalid_argument("late duplicate role");
  for(auto s:r.section_scores)if(!std::isfinite(s)||s<0||s>1.00000000001)throw std::invalid_argument("late section score");
  board.push_back({r.source,r.bpm,r.section_scores});
 }
 if(board.empty())return std::nullopt;
 const auto* winner=section_bin_winner(board,0,poll);
 if(!winner)return std::nullopt;
 for(std::size_t i=1;i<winner->scores.size();++i)
  if(section_bin_winner(board,i,poll)!=winner)return std::nullopt;
 poll.check();return winner->source;
}
inline Trial collect(const ShadowResult& r,const FeatureRun& raw,GlobalMeasurements& measured,
 const ResearchEvidence& prior,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!r.complete||!r.rate||r.views.size()!=8||!measured.bound(r.views,r.rate))
  throw std::invalid_argument("late capture scope");
 const auto& v=r.views.at(4);const auto span=v.global.observations.at(0).decoded;
 if(span.begin!=raw.decoded.begin||span.end!=raw.decoded.end)throw std::invalid_argument("late capture extent");
 const auto board=phase_board(v,r.rate,checkpoint);
 auto& measurements=measured.board(4,checkpoint);
 const auto profiles=collect_section_board(r,raw,measured,4,checkpoint);
 if(profiles.size()!=v.global.pulses.size())throw std::logic_error("late profile board");
 Trial out;out.roles.reserve(profiles.size());
 for(std::size_t i=0;i<profiles.size();++i){
  poll.check();const auto& p=v.global.pulses[i];const auto& profile=profiles[i];
  if(!(profile.source==p.id)||profile.bpm!=p.bpm)throw std::logic_error("late global source");
  Role role{};role.source=p.id;role.bpm=p.bpm;
  const auto global=measurements.get(p,checkpoint);
  if(global.score<.65||!repeated(p,span,r.rate)||!sustained_bins(p,span,r.rate,checkpoint)){
   out.roles.push_back(std::move(role));continue;
  }
  // Same local emissions, transition costs, coverage and interval gates as
  // the existing track. Keep same-rate phase resets as distinct beat paths.
  auto path=solve(conditioned(board,p.bpm,checkpoint),r.rate,span,PhaseTreatment::segment_conflict,checkpoint);
  role.coverage=path.coverage;role.path_score=path.score;
  for(std::size_t j=0;j<path.selected.size();++j){
   poll.tick();role.local.push_back(path.board[j][path.selected[j]].source);
  }
  for(const auto& e:path.links)if((poll.tick(),e.kind==Edge::conflict))++role.phase_splits;
  if(!path.segments.empty()){
   const auto stats=rhythm_r0::detail::tempo_stats_segments(path.segments,coverage({span},span.end),r.rate,checkpoint);
   role.interval_fraction=stats.covered_interval_fraction;
  }
  role.gate="path_unqualified";
  if(role.coverage<.95||role.interval_fraction<.5){out.roles.push_back(std::move(role));continue;}
  if(!stable_rate_path(path,checkpoint)){role.gate="rate_variation";out.roles.push_back(std::move(role));continue;}
  role.gate="section_unqualified";
  bool sufficient=!profile.bins.empty();
  for(const auto& b:profile.bins){
   poll.tick();
   if(b.observed<3||b.weighted_matched<3||b.total<=0||b.peak<=0){sufficient=false;break;}
   role.section_scores.push_back(energy_cell_score(b.total,b.matched_energy,b.peak,b.span.end-b.span.begin,p.bpm,r.rate));
  }
  if(sufficient)role.gate="eligible";else role.section_scores.clear();
  out.roles.push_back(std::move(role));
 }
 // Explicit vetoes retain the known structural and temporal conflicts.
 // The complete candidate ledger remains available even when none may win.
 if(prior.transition||r.decision.status==Track::Status::variable||v.track.status==Track::Status::variable){
  out.reason="tempo_structure_conflict";return out;
 }
 if(prior.strict.unresolved_layers||prior.pulse.unresolved_layers||!r.decision.conflicts.empty()||
    !relations(v.global,0,r.rate,checkpoint,&measurements).empty()){
  out.reason="layer_structure_conflict";return out;
 }
 const auto winner=choose_sections(out.roles,checkpoint);
 if(!winner)return out;
 const auto it=std::find_if(v.global.pulses.begin(),v.global.pulses.end(),[&](const Pulse& p){poll.tick();return p.id==*winner;});
 if(it==v.global.pulses.end())throw std::logic_error("late missing global winner");
 if(covering_layer_conflict(*it,4,v.global,r.rate,checkpoint,&measurements)){
  out.reason="covering_layer_conflict";return out;
 }
 if(section_transition(profiles,it->id,it->id,r.rate,checkpoint)){
  out.reason="tempo_structure_conflict";return out;
 }
 out.source=it->id;out.reason="unique_role";poll.check();return out;
}
// Fixed ASCII test-only rows, not a native receipt or a new production result.
// Each selected local ID was obtained from the admitted original phase board.
inline void write(std::ostream& o,const Trial& t){
 o<<"LATE_HEADER "<<t.reason<<' '<<t.roles.size()<<' ';
 if(t.source)o<<t.source->analysis<<' '<<t.source->serial;else o<<"0 0";
 o<<'\n';
 for(const auto& r:t.roles){
  o<<"LATE_ROLE "<<r.source.analysis<<' '<<r.source.serial<<' '<<r.bpm<<' '<<r.gate
   <<' '<<r.coverage<<' '<<r.interval_fraction<<' '<<r.path_score<<' '<<r.phase_splits
   <<' '<<r.local.size()<<' '<<r.section_scores.size();
  for(const auto& id:r.local){if(id)o<<' '<<id->analysis<<' '<<id->serial;else o<<" 0 0";}
  for(auto s:r.section_scores)o<<' '<<s;
  o<<'\n';
 }
}
} // namespace
