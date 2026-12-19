#pragma once
#include "rhythm_tracking.hpp"
#include "rhythm_layer_signature.hpp"
namespace smart_tempo::rhythm_r3 {
// Separate classification of the acoustic relationship between two measured
// candidates. A covering faster grid is retained even if distinct exclusive
// spectra are observed; neither classification resolves perceptual tactus.
struct LayerRelation {
 smart_tempo::rhythm_layers::Separation spectrum;
 Frame co_supported_frames=0;
 bool sustained=false;
};
inline LayerRelation layer_relation(const ResearchResult& r,std::size_t observation,const RelationEvidence& pair,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 const auto& o=r.observations.at(observation);
 auto source=[&](Identity id)->const Pulse&{
  auto it=std::find_if(r.pulses.begin(),r.pulses.end(),[&](const auto& p){poll.tick();return p.id==id;});
  if(it==r.pulses.end()||!(it->observation==o.id))throw std::invalid_argument("layer source identity");
  return *it;
 };
 const auto& a=source(pair.pair.a);const auto& b=source(pair.pair.b);
 if(a.id==b.id||o.decoded.begin>=o.decoded.end)throw std::invalid_argument("layer relation extent");
 LayerRelation out;
 for(const auto& w:pair.windows){poll.tick();if(w.supported_a&&w.supported_b)out.co_supported_frames=checked_add(out.co_supported_frames,w.span.end-w.span.begin);}
 out.spectrum=smart_tempo::rhythm_layers::layer_separation(a.matched,b.matched,r.onsets.at(observation),o.decoded.begin,o.decoded.end,checkpoint);
 out.sustained=out.co_supported_frames>=.65*double(o.decoded.end-o.decoded.begin);
 poll.check();return out;
}
inline const char* layer_relation_name(const LayerRelation& value,bool covered){
 if(value.sustained&&value.spectrum.distinct)return covered?"covered_grid_distinct_spectral_layers":"sustained_distinct_spectral_layers";
 if(covered)return "covered_grid";
 return value.sustained?"joint_pulses_unresolved_spectrum":"localized_or_unresolved";
}
} // namespace
