#pragma once
#include "rhythm_section_evidence.hpp"
#include "rhythm_tempo_regions.hpp"
#include "rhythm_region_edges.hpp"
#include <ostream>
#include <iomanip>
namespace smart_tempo::rhythm_r5e {
// Descriptive evidence on the existing selected local path; not a new scalar
// candidate, a learned structural classifier or a tempo-change decision.
struct SectionInterval {Identity first_source,last_source;double first_bpm,last_bpm;Frame first,last;};
struct SectionRate {std::vector<SectionInterval> intervals;Frame supported=0;double low=0,high=0;bool sufficient=false;std::size_t first_index=0;};
inline std::vector<SectionInterval> section_intervals(const View& v,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 validate_track(v.track,v.global,v.local,rate,checkpoint);
 std::vector<SectionInterval> out;std::size_t owner=0;
 auto source_at=[&](Frame t)->const SliceChoice&{
  while(owner<v.track.choices.size()&&t>=v.track.choices[owner].owned.end){poll.tick();++owner;}
  if(owner==v.track.choices.size())throw std::invalid_argument("section beat ownership");
  const auto& c=v.track.choices[owner];
  if(t<c.owned.begin||!c.source||!std::isfinite(c.bpm)||c.bpm<=0||!std::binary_search(c.matched.begin(),c.matched.end(),t))throw std::invalid_argument("section beat source");
  return c;
 };
 // Only bridge owners when the already-replayed observed segment actually
 // contains both endpoints. Never join separate segments across a gap.
 for(const auto& segment:v.track.segments){const SliceChoice* previous=nullptr;Frame last=0;
  for(auto t:segment.beats){poll.tick();const auto& c=source_at(t);
   if(previous&&tempo_log_near(previous->bpm,c.bpm,.04)){
    const auto supports=[&](double bpm){return std::abs(double(t-last)/(60.*rate/bpm)-1.)<=.10;};
    if(supports(previous->bpm)&&supports(c.bpm))out.push_back({*previous->source,*c.source,previous->bpm,c.bpm,last,t});
   }
   previous=&c;last=t;
  }
 }
 poll.check();return out;
}
namespace section_context_detail {
// A section references a contiguous range in the already-owned, replayed
// interval board. The receipt needs only this summary, not copied witnesses.
struct SectionRateSummary {Frame supported=0;double low=0,high=0;bool sufficient=false;std::size_t first_index=0,count=0;};
inline SectionRateSummary section_rate_summary(const std::vector<SectionInterval>& intervals,Span s,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(s.begin>=s.end)throw std::invalid_argument("section context");
 SectionRateSummary r;auto it=std::lower_bound(intervals.begin(),intervals.end(),s.begin,[](const SectionInterval& a,Frame b){return a.first<b;});
 r.first_index=std::size_t(it-intervals.begin());
 bool consecutive=false;const SectionInterval* previous=nullptr;
 for(;it!=intervals.end()&&it->first<s.end&&it->last<s.end;++it){
  poll.tick();r.supported=checked_add(r.supported,it->last-it->first);const double low=std::min(it->first_bpm,it->last_bpm),high=std::max(it->first_bpm,it->last_bpm);
  r.low=r.count?std::min(r.low,low):low;r.high=std::max(r.high,high);
  if(previous&&previous->last_source==it->first_source&&previous->last==it->first)consecutive=true;
  previous=&*it;++r.count;
 }
 // Same two consecutive-interval, 50 percent coverage and four percent
 // rate predicates, including the original strict right endpoint.
 r.sufficient=consecutive&&r.supported>=double(s.end-s.begin)*.5&&tempo_log_near(r.low,r.high,.04);
 poll.check();return r;
}
}
inline SectionRate section_rate(const std::vector<SectionInterval>& intervals,Span s,const Checkpoint& checkpoint={}){
 const auto r=section_context_detail::section_rate_summary(intervals,s,checkpoint);
 SectionRate out{{},r.supported,r.low,r.high,r.sufficient,r.first_index};
 // Preserve the existing owning research API; only callers needing the
 // individual witnesses pay for the copy.
 WorkPoll poll(checkpoint);out.intervals.reserve(r.count);
 for(std::size_t i=0;i<r.count;++i){poll.tick();out.intervals.push_back(intervals[r.first_index+i]);}
 poll.check();return out;
}
enum class SectionRateRelation {unresolved,similar,integer_related,distinct};
namespace section_context_detail {
template<class Rate> inline SectionRateRelation section_rate_relation_impl(const Rate& a,const Rate& b){
 if(!a.sufficient||!b.sufficient)return SectionRateRelation::unresolved;
 const double lo=std::min(a.low,b.low),hi=std::max(a.high,b.high);
 if(tempo_log_near(lo,hi,.04))return SectionRateRelation::similar;
 const auto& fast=a.low>b.low?a:b;const auto& slow=a.low>b.low?b:a;
 for(unsigned n=2;n<=4;++n)if(tempo_log_near(fast.low/slow.high,double(n),.015)&&tempo_log_near(fast.high/slow.low,double(n),.015))return SectionRateRelation::integer_related;
 if(!tempo_log_near(fast.low,slow.high,.15))return SectionRateRelation::distinct;
 return SectionRateRelation::unresolved;
}
}
inline SectionRateRelation section_rate_relation(const SectionRate& a,const SectionRate& b){return section_context_detail::section_rate_relation_impl(a,b);}
inline const char* section_rate_name(SectionRateRelation r){switch(r){case SectionRateRelation::similar:return "similar_selected_rate";case SectionRateRelation::integer_related:return "integer_related_selected_rate";case SectionRateRelation::distinct:return "distinct_selected_rate";default:return "unresolved";}}
inline void section_context_json(std::ostream& o,const std::vector<SectionEvidence>& sections,const View& v,unsigned rate,const Checkpoint& checkpoint={}){
 WorkPoll poll(checkpoint);poll.check();
 if(!rate||v.index!=4||v.global.observations.size()!=1||v.global.observations[0].id.analysis!=32769)throw std::invalid_argument("section raw view identity");
 const auto extent=v.global.observations[0].decoded;const auto clock=section_clock(rate);const Frame width=clock.width,step=clock.step,rhythm_width=Frame(rate)*6;
 const auto intervals=section_intervals(v,rate,checkpoint);Frame previous=0;bool first=true;
 // One interval board, with half-open index ranges per context. Do not
 // duplicate the same source witnesses across overlapping analysis rows.
 o<<std::setprecision(17)<<"{\"schema\":\"rhythm-section-context-v3\",\"view\":4,\"track_status\":\""<<status_name(v.track.status)<<"\",\"intervals\":[";
 bool sep=false;for(const auto& x:intervals){poll.tick();if(sep)o<<',';sep=true;o<<"{\"first_source\":["<<x.first_source.analysis<<','<<x.first_source.serial<<"],\"last_source\":["<<x.last_source.analysis<<','<<x.last_source.serial<<"],\"first_candidate_bpm\":"<<x.first_bpm<<",\"last_candidate_bpm\":"<<x.last_bpm<<",\"frames\":["<<x.first<<','<<x.last<<"]}";}
 o<<"],\"sections\":[";
 auto span=[&](Span s){o<<'['<<s.begin<<','<<s.end<<']';};
 auto context=[&](const std::optional<section_context_detail::SectionRateSummary>& value,Span s){if(!value){o<<"null";return;}const auto& r=*value;o<<"{\"span\":";span(s);o<<",\"supported_frames\":"<<r.supported<<",\"sufficient\":"<<(r.sufficient?"true":"false")<<",\"interval_range\":["<<r.first_index<<','<<r.first_index+r.count<<"]}";};
 for(const auto& e:sections){poll.tick();if(e.left.begin<extent.begin||e.right.end>extent.end||e.left.begin>=e.left.end||e.right.begin>=e.right.end||e.left.end!=e.right.begin||e.left.end-e.left.begin!=width||e.right.end-e.right.begin!=width||(e.left.begin-extent.begin)%step||(!first&&e.left.end<=previous)||!e.nleft||!e.nright||!std::isfinite(e.level_log_ratio)||!std::isfinite(e.flux_log_ratio)||!std::isfinite(e.spectral_distance)||e.spectral_distance<0||e.spectral_distance>1.00000000001||(!e.spectrum_available&&e.spectral_distance!=0))throw std::invalid_argument("section evidence shape");
  // Longer, separate rhythmic contexts are necessary for slower rates.
  // Do not infer the transition point from the acoustic boundary grid.
  const auto t=e.left.end;Span left{},right{};std::optional<section_context_detail::SectionRateSummary> a,b;
  if(t-extent.begin>=rhythm_width){left={t-rhythm_width,t};a=section_context_detail::section_rate_summary(intervals,left,checkpoint);}
  if(extent.end-t>=rhythm_width){right={t,t+rhythm_width};b=section_context_detail::section_rate_summary(intervals,right,checkpoint);}
  if(!first)o<<',';
  first=false;previous=t;
  o<<"{\"left\":";span(e.left);o<<",\"right\":";span(e.right);o<<",\"nleft\":"<<e.nleft<<",\"nright\":"<<e.nright<<",\"level_log_ratio\":"<<e.level_log_ratio<<",\"flux_log_ratio\":"<<e.flux_log_ratio<<",\"spectral_distance\":";if(e.spectrum_available)o<<e.spectral_distance;else o<<"null";
  o<<",\"rate_relation\":\""<<section_rate_name(a&&b?section_context_detail::section_rate_relation_impl(*a,*b):SectionRateRelation::unresolved)<<"\",\"left_rate\":";context(a,left);o<<",\"right_rate\":";context(b,right);o<<'}';
 }
 // A separate bounded measured region summary; no global tempo override.
 // The interval board above is the sole source of all referenced endpoints.
 const auto regions=smart_tempo::rhythm_regions::tempo_regions(intervals,rate,checkpoint);
 o<<"],\"tempo_regions\":[";
 sep=false;for(const auto& region:regions){poll.tick();if(sep)o<<',';sep=true;
  const auto& witness=intervals.at(region.source_interval);
  const auto id=region.source_last_endpoint?witness.last_source:witness.first_source;
  o<<"{\"observed_span\":["<<region.first<<','<<region.last<<"],\"interval_range\":["<<region.first_interval<<','<<region.first_interval+region.interval_count
   <<"],\"source_interval\":"<<region.source_interval<<",\"source_endpoint\":\""<<(region.source_last_endpoint?"last":"first")
   <<"\",\"source\":["<<id.analysis<<','<<id.serial<<"],\"candidate_bpm\":"<<region.candidate_bpm<<",\"observed_rate_bpm\":"<<region.observed_rate_bpm
   <<",\"candidate_range\":["<<region.min_bpm<<','<<region.max_bpm<<"]}";
 }
 // Additional support is distinct from the original selected interval spans.
 // Raw global onsets need not coincide with local anchors; missing anchors
 // remain unresolved rather than manufacturing a new beat.
 const auto edges=smart_tempo::rhythm_regions::region_edges(regions,v.global.onsets.at(0),rate,checkpoint);
 o<<"],\"region_edge_support\":[";
 for(std::size_t i=0;i<edges.size();++i){poll.tick();if(i)o<<',';
  const auto& edge=edges[i];o<<"{\"region_index\":"<<i<<",\"left_frames\":[";
  bool comma=false;for(auto frame:edge.left){if(comma)o<<',';comma=true;o<<frame;}
  o<<"],\"right_frames\":[";comma=false;for(auto frame:edge.right){if(comma)o<<',';comma=true;o<<frame;}o<<"]}";
 }
 poll.check();o<<"]}";
}
} // namespace
