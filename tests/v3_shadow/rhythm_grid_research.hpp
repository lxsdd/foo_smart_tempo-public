#pragma once
// Shared nonterminal single-grid research, using the same actual capture and
// original measured candidate identities in portable and native consumers.
#include "rhythm_pulse_research_receipt.hpp"
#include "rhythm_single_grid_role.hpp"
namespace smart_tempo::rhythm_grid_research {
using namespace smart_tempo::rhythm_r5f;
namespace research=smart_tempo::rhythm_pulse_research;
struct GridEvidence {
 research::AssessmentTrace trace;
 std::optional<research::LayerTrial> trial;
 struct Witness {Identity rival;unsigned proposed_regions,rival_regions;};
 std::vector<Witness> witnesses;
 struct GridRole {Identity source;smart_tempo::rhythm_single_grid_role::Profile scores;bool changed;};
 std::vector<GridRole> grid_roles, reselect_roles;
 std::vector<Witness> reselect_witnesses;
 std::optional<Identity> reselect_proposal, reselect_qualified, grid_native;
};
// The caller's original P4/P6 assessment and trace are retained; no second
// capture, no reference labels, and no mutation of the terminal decision.
inline GridEvidence collect(const ShadowResult& captured,const FeatureRun& raw,
 GlobalMeasurements& measured,const research::ResearchEvidence& evidence,
 research::AssessmentTrace original,const Checkpoint& checkpoint={}){
 GridEvidence grid;grid.trace=std::move(original);
 auto& trace=grid.trace;
 auto& trial=grid.trial;
 auto& witnesses=grid.witnesses;
 auto& grid_roles=grid.grid_roles;
 auto& reselect_roles=grid.reselect_roles;
 auto& reselect_witnesses=grid.reselect_witnesses;
 auto& reselect_proposal=grid.reselect_proposal;
 auto& reselect_qualified=grid.reselect_qualified;
 auto& grid_native=grid.grid_native;
 using Witness=GridEvidence::Witness;
 using GridRole=GridEvidence::GridRole;
  trial=smart_tempo::rhythm_pulse_research::resolve_conflicts(captured,raw,measured,evidence.pulse,evidence.strict,trace,checkpoint);
  if(trial&&trial->strict){
   namespace research=smart_tempo::rhythm_pulse_research;
   WorkPoll poll(checkpoint);poll.check();
   const auto& board=captured.views.at(4).global.pulses;
   const auto proposed=std::find_if(board.begin(),board.end(),[&](const Pulse& q){poll.tick();return q.id==trial->strict->source;});
   if(proposed==board.end())throw std::logic_error("missing proposed witness source");
   // Share actual frame witnesses and phase-local scores for either source.
   // No candidate ID, tempo, or match is synthesized by this counterfactual.
   auto endpoint=[&](Identity id){
    return std::any_of(trial->edges.begin(),trial->edges.end(),[&](const research::EdgeTrial& x){poll.tick();return x.edge.a==id||x.edge.b==id;});
   };
   auto admitted=[&](Identity id){
    return std::find_if(trial->trace.candidates.begin(),trial->trace.candidates.end(),
                       [&](const research::CandidateFate& f){poll.tick();return f.source==id&&bool(f.energy);});
   };
   auto collect_witnesses=[&](const Pulse& candidate,std::vector<Witness>& out){
    for(const auto& q:board){
     poll.tick();if(q.id==candidate.id||!endpoint(q.id))continue;
     const auto direct=std::find_if(trial->edges.begin(),trial->edges.end(),[&](const research::EdgeTrial& x){
      poll.tick();return (x.edge.a==candidate.id&&x.edge.b==q.id)||(x.edge.b==candidate.id&&x.edge.a==q.id);
     });
     if(direct!=trial->edges.end()){
      if(!direct->regions)throw std::logic_error("missing direct edge regions");
      const bool forward=direct->edge.a==candidate.id;
      out.push_back({q.id,forward?direct->regions->first:direct->regions->second,
                         forward?direct->regions->second:direct->regions->first});
     }else{
      const auto a=research::witnessed_regions(candidate,research::exclusive_matches(candidate,q,checkpoint),captured,checkpoint,&measured);
      const auto b=research::witnessed_regions(q,research::exclusive_matches(q,candidate,checkpoint),captured,checkpoint,&measured);
      out.push_back({q.id,a,b});
     }
    }
   };
   namespace roles=smart_tempo::rhythm_single_grid_role;
   const auto& view=captured.views.at(4);
   const auto span=view.global.observations.at(0).decoded;
   const auto weights=research::weighted_events(view.global.onsets.at(0),raw,captured.rate,checkpoint);
   std::vector<std::pair<Identity,roles::Profile>> cache;
   auto profile=[&](const Pulse& q)->roles::Profile{
    const auto it=std::find_if(cache.begin(),cache.end(),[&](const auto& x){poll.tick();return x.first==q.id;});
    if(it!=cache.end())return it->second;
    const auto scores=roles::profile(weights,span.begin,span.end,q.bpm,captured.rate,poll,research::energy_cell_score);
    cache.emplace_back(q.id,scores);return scores;
   };
   auto octave=[](double candidate,double incumbent){
    const auto ratio=candidate/incumbent;
    return std::abs(std::log(ratio/2))<=.008||std::abs(std::log(ratio*2))<=.008;
   };
   auto collect_roles=[&](const Pulse& candidate,std::vector<GridRole>& out){
    const auto base=profile(candidate);
    for(const auto& q:board){
     poll.tick();const bool same=q.id==candidate.id;
     const bool related=!same&&octave(q.bpm,candidate.bpm);
     if(!same&&!related&&!endpoint(q.id)&&admitted(q.id)==trial->trace.candidates.end())continue;
     const auto scores=profile(q);
     out.push_back({q.id,scores,related&&roles::changes(base,scores)});
    }
   };
   collect_witnesses(*proposed,witnesses);
   collect_roles(*proposed,grid_roles);
   // Execute the previously Python-only guarded grid decision on the
   // original C++ capture. The independent Python replay must agree before
   // scoring. This remains a nonterminal research recommendation.
   if(!evidence.strict.layers&&!trial->edges.empty()&&!witnesses.empty()&&
      std::all_of(trial->edges.begin(),trial->edges.end(),[&](const research::EdgeTrial& e){poll.tick();return e.edge.measured&&!e.edge.distinct;})&&
      std::none_of(grid_roles.begin(),grid_roles.end(),[&](const GridRole& row){poll.tick();return row.changed;})){
    bool accept=true;
    for(const auto& w:witnesses){
     poll.tick();
     const auto q=std::find_if(board.begin(),board.end(),[&](const Pulse& p){poll.tick();return p.id==w.rival;});
     if(q==board.end())throw std::logic_error("grid native rival source");
     const bool dominates=roles::observed_dominance(view.global.onsets.at(0),proposed->matched,q->matched,span.begin,span.end,poll);
     accept=accept&&w.proposed_regions!=0&&w.rival_regions==0&&dominates;
    }
    if(accept)grid_native=proposed->id;
   }
   // Independent alternative: the complete measured competitor inventory
   // must agree on one phase-local winner in both halves. Use the existing
   // relative margin and require the winner to be an admitted octave rival.
   if(!evidence.strict.layers&&std::all_of(trial->edges.begin(),trial->edges.end(),[&](const research::EdgeTrial& e){poll.tick();return e.edge.measured&&!e.edge.distinct;})){
    std::vector<research::PulseSupport> competitors;
    for(const auto& row:grid_roles){
     poll.tick();
     const auto q=std::find_if(board.begin(),board.end(),[&](const Pulse& x){poll.tick();return x.id==row.source;});
     if(q==board.end())throw std::logic_error("grid profile source");
     competitors.push_back({q->id,q->bpm,{(row.scores[0]+row.scores[1])*.5,(row.scores[2]+row.scores[3])*.5}});
    }
    const auto winner=research::unique_winner(competitors);
    if(winner&&!(winner->source==proposed->id)&&octave(winner->bpm,proposed->bpm)){
     const auto fate=admitted(winner->source);
     if(fate!=trial->trace.candidates.end()){
      reselect_proposal=winner->source;
      const auto q=std::find_if(board.begin(),board.end(),[&](const Pulse& x){poll.tick();return x.id==winner->source;});
      if(q==board.end()||q->bpm!=fate->bpm)throw std::logic_error("reselection source");
      research::Assessment alternative;
      alternative.preference=fate->energy;
      // Original strict qualification is performed for the alternate ID,
      // not inherited from the rejected incumbent.
      const auto strict=research::qualify(alternative,captured,checkpoint,&measured);
      if(strict.preference){
       if(!(strict.preference->source==q->id)||strict.preference->bpm!=q->bpm)
        throw std::logic_error("reselection qualification source");
       reselect_qualified=q->id;
       collect_witnesses(*q,reselect_witnesses);
       collect_roles(*q,reselect_roles);
      }
     }
    }
   }
   poll.check();
  }
 return grid;
}
inline void write_grid_rows(std::ostream& o,const ShadowResult& r,const GridEvidence& grid){
 const auto& trace=grid.trace;
 const auto& trial=grid.trial;
 const auto& witnesses=grid.witnesses;
 const auto& grid_roles=grid.grid_roles;
 const auto& reselect_roles=grid.reselect_roles;
 const auto& reselect_witnesses=grid.reselect_witnesses;
 const auto& reselect_proposal=grid.reselect_proposal;
 const auto& reselect_qualified=grid.reselect_qualified;
 const auto& grid_native=grid.grid_native;
 using Witness=GridEvidence::Witness;
 using GridRole=GridEvidence::GridRole;
 o.imbue(std::locale::classic());o<<std::setprecision(17);
 auto write_trace=[&](const auto& t,const char* prefix){
 o<<prefix<<"FATE_ROUTE "<<t.route<<' '<<t.strict<<' ';
 if(t.winner)o<<t.winner->analysis<<' '<<t.winner->serial;else o<<"NONE";
 o<<'\n';
 for(const auto& f:t.candidates){
  o<<prefix<<"FATE 4 "<<f.source.analysis<<' '<<f.source.serial<<' '<<f.bpm<<' '<<f.gate;
  if(f.measured)o<<' '<<f.measured->occupancy<<' '<<f.measured->phase_coherence<<' '<<f.measured->event_fraction;else o<<" - - -";
  if(f.energy)o<<' '<<f.energy->score[0]<<' '<<f.energy->score[1];else o<<" - -";
  o<<'\n';
 }
 };
 write_trace(trace,"");
 if(!trial)o<<"LAYER_TRIAL NONE\n";
 else{
  auto id=[&o](const auto& p){if(p)o<<p->source.analysis<<' '<<p->source.serial;else o<<"0 0";};
  o<<"LAYER_TRIAL ";id(trial->energy);o<<' ';id(trial->strict);o<<' ';id(trial->guarded);o<<' '<<trace.conflicts.size()<<'\n';
  write_trace(trial->trace,"TRY_");
  for(const auto& x:trial->edges){
   const auto& e=x.edge;
   o<<"LAYER_EDGE "<<e.a.analysis<<' '<<e.a.serial<<' '<<e.b.analysis<<' '<<e.b.serial<<' '<<e.numerator<<' '<<e.denominator
    <<' '<<e.measured<<' '<<e.distinct;
   if(x.regions)o<<' '<<x.regions->first<<' '<<x.regions->second;else o<<" - -";
   o<<' '<<x.scores.size();
   for(const auto& q:x.scores)o<<' '<<q.first<<' '<<q.second;
   o<<'\n';
  }
 }
 auto write_witness=[&](std::optional<Identity> id,const std::vector<Witness>& comparisons){
  if(!id){o<<"LAYER_WITNESS NONE\n";return;}
  const auto& v=r.views.at(4);
  const auto source=*id;
  const auto& events=v.global.onsets.at(0);
  o<<"LAYER_WITNESS "<<source.analysis<<' '<<source.serial<<' '<<events.size();
  for(const auto& e:events)o<<' '<<e.frame;
  o<<'\n';
  for(const auto& q:v.global.pulses){
   if(!(q.id==source)&&!std::any_of(comparisons.begin(),comparisons.end(),[&](const Witness& w){return q.id==w.rival;}))continue;
   o<<"WITNESS_SOURCE "<<q.id.analysis<<' '<<q.id.serial<<' '<<q.matched.size();
   for(auto frame:q.matched)o<<' '<<frame;
   o<<'\n';
  }
  for(const auto& w:comparisons)o<<"WITNESS_REGIONS "<<w.rival.analysis<<' '<<w.rival.serial<<' '<<w.proposed_regions<<' '<<w.rival_regions<<'\n';
 };
 auto write_roles=[&](std::optional<Identity> id,const std::vector<GridRole>& profiles){
  if(!id){o<<"GRID_ROLES NONE\n";return;}
  const auto source=*id;
  o<<"GRID_ROLES "<<source.analysis<<' '<<source.serial<<' '<<profiles.size()<<'\n';
  for(const auto& role:profiles){
   o<<"GRID_ROLE_SCORE "<<role.source.analysis<<' '<<role.source.serial;
   for(double score:role.scores)o<<' '<<score;
   o<<' '<<role.changed<<'\n';
  }
 };
 const auto original_source=trial&&trial->strict?std::optional<Identity>(trial->strict->source):std::nullopt;
 write_witness(original_source,witnesses);
 write_roles(original_source,grid_roles);
 o<<"GRID_NATIVE ";
 if(grid_native)o<<4<<' '<<grid_native->analysis<<' '<<grid_native->serial;
 else o<<"NONE";
 o<<'\n';
 if(!reselect_proposal)o<<"GRID_RESELECT NONE\n";
 else{
  o<<"GRID_RESELECT "<<reselect_proposal->analysis<<' '<<reselect_proposal->serial<<' '<<bool(reselect_qualified)<<'\n';
  if(reselect_qualified){
   write_witness(reselect_qualified,reselect_witnesses);
   write_roles(reselect_qualified,reselect_roles);
  }
 }
}
}
