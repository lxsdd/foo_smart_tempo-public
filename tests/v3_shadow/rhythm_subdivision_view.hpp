#pragma once
#include "rhythm_fusion.hpp"
#include "rhythm_subdivision.hpp"
namespace smart_tempo::rhythm_subdivision {
using namespace rhythm_r5c;
struct SourceProfile {std::size_t index;Identity id;double bpm;Profile timing;};
// The original raw full-view board is the only input. Require sustained
// measured pulses, not a few convenient cells in a short fill. Do not rank
// or remove candidates. A held global result may still carry this evidence.
inline std::vector<SourceProfile> subdivision_profiles(const View& v,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(v.index!=4||v.global.observations.size()!=1||v.global.onsets.size()!=1||!rate)throw std::invalid_argument("subdivision raw view");
 const auto& obs=v.global.observations[0];if(!(obs.id==Identity{32769,1})||obs.decoded.begin>=obs.decoded.end)throw std::invalid_argument("subdivision observation identity");
 const auto& events=v.global.onsets[0];
 std::vector<SourceProfile> out;
 for(std::size_t i=0;i<v.global.pulses.size();++i){poll.tick();const auto& p=v.global.pulses[i];
  if(!(p.observation==obs.id)||p.id.analysis!=obs.id.analysis||!p.id.serial)throw std::invalid_argument("subdivision candidate identity");
  if(p.matched.size()<9||!repeated(p,obs.decoded,rate))continue;
  auto profile=measure_subdivision(p.matched,events,p.bpm,rate,checkpoint);
  // A sparse pulse can have recurring interior timing in a small subset;
  // report those counts, but do not classify it as a sustained subdivision.
  if(profile.eligible[0]+profile.eligible[1]<.6*double(obs.decoded.end-obs.decoded.begin)*p.bpm/(60.*rate))profile.shape=Shape::unresolved;
  out.push_back({i,p.id,p.bpm,profile});
 }
 poll.check();return out;
}
}
