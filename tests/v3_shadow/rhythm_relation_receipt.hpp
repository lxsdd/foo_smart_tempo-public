#pragma once
#include "rhythm_multiview.hpp"
#include "rhythm_layer_relation.hpp"
#include <ostream>
#include <iomanip>
namespace smart_tempo::rhythm_r3 {
// Recompute from original observed candidate objects, rather than accepting a
// mutable copy of a relation ledger. This is diagnostic, not terminal output.
inline void relation_view_json(std::ostream& o,const ResearchResult& r,std::size_t observation,unsigned rate,unsigned view,const Checkpoint& checkpoint={}){
 const auto board=relation_evidence(r,observation,rate,checkpoint);
 auto id=[&](Identity x){o<<'['<<x.analysis<<','<<x.serial<<']';};
 o<<std::setprecision(17)<<"{\"view\":"<<view<<",\"pairs\":[";
 bool sep=false;
 for(const auto& x:board){if(sep)o<<',';sep=true;auto& q=x.pair;
  o<<"{\"source_a\":";id(q.a);o<<",\"source_b\":";id(q.b);o<<",\"numerator\":"<<q.numerator<<",\"denominator\":"<<q.denominator<<",\"exclusive_a\":"<<q.exclusive_a<<",\"exclusive_b\":"<<q.exclusive_b<<",\"covering_source\":";
  if(x.covering_source)id(*x.covering_source);else o<<"null";
  o<<",\"covering_fraction\":";if(x.covering_source)o<<x.covering_fraction;else o<<"null";
  o<<",\"windows\":[";bool ws=false;for(auto w:x.windows){if(ws)o<<',';ws=true;o<<"{\"span\":["<<w.span.begin<<','<<w.span.end<<"],\"matched_a\":"<<w.matched_a<<",\"matched_b\":"<<w.matched_b<<",\"shared\":"<<w.shared<<",\"supported_a\":"<<(w.supported_a?"true":"false")<<",\"supported_b\":"<<(w.supported_b?"true":"false")<<'}';}o<<']';
  // Only the raw full view contains all six original acoustic bands.
  if(view==4){const auto layer=layer_relation(r,observation,x,checkpoint);const auto& s=layer.spectrum;
   o<<",\"spectral_layer\":{\"classification\":\""<<layer_relation_name(layer,bool(x.covering_source))<<"\",\"co_supported_frames\":"<<layer.co_supported_frames<<",\"measured\":"<<(s.measured?"true":"false")<<",\"halves\":[";
   for(unsigned h=0;h<2;++h){if(h)o<<',';o<<"{\"exclusive_counts\":["<<s.count[h][0]<<','<<s.count[h][1]<<"],\"centroid_distance\":";if(s.measured)o<<s.distance[h];else o<<"null";o<<",\"opposite_half_recall\":";if(s.measured)o<<'['<<s.accuracy[h][0]<<','<<s.accuracy[h][1]<<']';else o<<"null";o<<'}';}
   o<<"]}";
  }
  o<<'}';
 }
 o<<']';
 // One original spectral event board for replay, not repeated per pair.
 // Raw frame and spectral flux are observations, not instrument labels.
 if(view==4){WorkPoll poll(checkpoint);o<<",\"spectral_events\":[";bool es=false;
  for(const auto& e:r.onsets.at(observation)){poll.tick();if(es)o<<',';es=true;o<<'['<<e.frame;for(double f:e.flux)o<<','<<f;o<<']';}
  poll.check();o<<']';}
 o<<'}';
}
// Full raw and three raw band views; do not treat correlated views as votes.
inline void relation_raw_views_json(std::ostream& o,const std::vector<rhythm_r5b::View>& views,unsigned rate,const Checkpoint& checkpoint={}){
 if(!rate||views.size()!=8||views[0].global.observations.size()!=1)throw std::invalid_argument("relation evidence view count");
 const auto extent=views[0].global.observations[0].decoded;
 for(unsigned i=4;i<8;++i){const auto& v=views[i];if(v.index!=i||v.global.observations.size()!=1||v.global.observations[0].id.analysis!=1+8192ULL*i||v.global.observations[0].decoded.begin!=extent.begin||v.global.observations[0].decoded.end!=extent.end)throw std::invalid_argument("relation evidence view identity");}
 o<<"{\"schema\":\"rhythm-noninteger-relations-v2\",\"views\":[";
 for(unsigned i=4;i<8;++i){if(i!=4)o<<',';relation_view_json(o,views[i].global,0,rate,i,checkpoint);}o<<"]}";
}
} // namespace
