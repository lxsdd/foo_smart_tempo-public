#pragma once
#include "rhythm_local.hpp"
namespace smart_tempo::rhythm_r3 {
using namespace rhythm_r1;
// Same-view, exact observed event identities. Local counts describe support
// within a time bin, not independently estimated tempi or perceived meter.
struct RelationWindow {
 Span span;
 std::size_t matched_a,matched_b,shared;
 bool supported_a,supported_b;
};
// One disjoint temporal schedule for candidate and relation support. The
// original six-second bin and short-tail policy are not changed.
inline Frame temporal_bin_end(Frame start,Frame end,unsigned rate){
 if(!rate||start>=end)throw std::invalid_argument("temporal bin clock");
 const Frame width=Frame(rate)*6,tail=Frame(rate)*3;
 const Frame remaining=end-start;
 return start+(remaining<width+tail?remaining:width);
}
inline bool temporal_count_supported(std::size_t count,double bpm,Span bin,unsigned rate){
 return count>=3&&count>=.65*double(bin.end-bin.begin)*bpm/(60.*rate);
}
inline std::vector<RelationWindow> relation_windows(const Pulse& a,const Pulse& b,Span span,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||span.begin>=span.end||!std::isfinite(a.bpm)||!std::isfinite(b.bpm)||a.bpm<=0||b.bpm<=0)throw std::invalid_argument("relation window clock");
 // One strict chronological scan also checks extent and polls cancellation.
 auto valid=[&](const std::vector<Frame>& x){Frame previous=0;bool first=true;for(Frame v:x){poll.tick();if(v<span.begin||v>=span.end||(!first&&v<=previous))return false;previous=v;first=false;}return true;};
 if(!valid(a.matched)||!valid(b.matched))throw std::invalid_argument("relation window frames");
 std::vector<RelationWindow> out;
 auto ai=a.matched.begin(),bi=b.matched.begin();
 for(Frame start=span.begin;start<span.end;){poll.tick();
  if(out.size()>=4096)throw std::length_error("relation window budget");
  const Frame end=temporal_bin_end(start,span.end,rate);
  auto ae=std::lower_bound(ai,a.matched.end(),end),be=std::lower_bound(bi,b.matched.end(),end);
  const auto na=std::size_t(ae-ai),nb=std::size_t(be-bi);
  std::size_t shared=0;
  while(ai!=ae&&bi!=be){poll.tick();if(*ai==*bi){++shared;++ai;++bi;}else if(*ai<*bi)++ai;else ++bi;}
  // Reuse the existing exploratory sustained-support and exclusivity points.
  // A local bin with fewer than three observed beats is not a witness.
  auto supported=[&](std::size_t n,double bpm){return temporal_count_supported(n,bpm,{start,end},rate)&&1.-double(shared)/n>=.35;};
  out.push_back({{start,end},na,nb,shared,supported(na,a.bpm),supported(nb,b.bpm)});
  ai=ae;bi=be;start=end;
 }
 poll.check();return out;
}
} // namespace
