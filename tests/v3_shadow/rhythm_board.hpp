#pragma once
#include "rhythm_periodicity.hpp"
#include <unordered_map>
namespace smart_tempo::rhythm_r1 {
// Structural admission of every observed event and candidate, including
// unselected ones. This is not a replay of the discarded acoustic features.
inline void validate_board_events(const std::vector<Event>& events,Span support,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(support.begin>=support.end)throw std::invalid_argument("board support");
 Frame previous=0;bool first=true;double total=0;
 for(const auto& e:events){poll.tick();
  if(e.frame<support.begin||e.frame>=support.end||(!first&&e.frame<=previous)||!std::isfinite(e.strength)||e.strength<0)throw std::invalid_argument("board event clock/strength");
  for(double value:e.flux)if(!std::isfinite(value)||value<0)throw std::invalid_argument("board event flux");
  total+=e.strength;previous=e.frame;first=false;
 }
 if(!std::isfinite(total))throw std::invalid_argument("board event weight overflow");
}
inline void validate_research_board(const ResearchResult& r,unsigned rate,std::optional<Span> support={},const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||r.observations.size()!=r.onsets.size()||(support&&r.observations.size()!=1))throw std::invalid_argument("board clock/count");
 if(r.observations.empty()){if(!r.pulses.empty())throw std::invalid_argument("orphan board pulses");return;}
 const auto analysis=r.observations.front().id.analysis;
 std::unordered_set<std::uint64_t> ids;
 auto register_id=[&](Identity id){if(!analysis||id.analysis!=analysis||!id.serial||!ids.insert(id.serial).second)throw std::invalid_argument("board identity");};
 std::unordered_map<std::uint64_t,std::size_t> parents;
 Frame end=0;bool first=true;
 for(std::size_t i=0;i<r.observations.size();++i){const auto& o=r.observations[i];register_id(o.id);
  if(o.decoded.begin>=o.decoded.end||(!first&&o.decoded.begin<end))throw std::invalid_argument("board observation order/extent");
  if(support&&(support->begin<o.decoded.begin||support->end>o.decoded.end))throw std::invalid_argument("board support outside observation");
  validate_board_events(r.onsets[i],support.value_or(o.decoded),checkpoint);parents.emplace(o.id.serial,i);end=o.decoded.end;first=false;
 }
 for(const auto& p:r.pulses){poll.tick();register_id(p.id);auto parent=parents.find(p.observation.serial);
  if(p.observation.analysis!=analysis||parent==parents.end())throw std::invalid_argument("board pulse parent");
  if(!std::isfinite(p.bpm)||p.bpm<=0)throw std::invalid_argument("board pulse tempo");
  const double period=60.*rate/p.bpm;
  if(!std::isfinite(period)||period<=0)throw std::invalid_argument("board pulse period");
  for(double value:{p.periodicity,p.phase_support,p.event_support})if(!std::isfinite(value)||value<0||value>1)throw std::invalid_argument("board pulse support");
  const auto i=parent->second;const auto span=support.value_or(r.observations[i].decoded);const auto& events=r.onsets[i];auto it=events.begin();Frame previous=0;bool first_match=true;
  for(auto t:p.matched){poll.tick();if(t<span.begin||t>=span.end||(!first_match&&t<=previous))throw std::invalid_argument("board match clock");
   while(it!=events.end()&&it->frame<t){poll.tick();++it;}
   if(it==events.end()||it->frame!=t)throw std::invalid_argument("board unobserved match");
   previous=t;first_match=false;
  }
 }
}
} // namespace
