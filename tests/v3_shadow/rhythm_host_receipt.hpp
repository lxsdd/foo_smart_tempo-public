#pragma once
// Shared portable/native synthetic read-only evidence writer. No host access,
// no file/tag writer and no oracle. Consumes the actual captured result.
#include "rhythm_native_capture.hpp"
#include "rhythm_pulse_research_receipt.hpp"
#include "rhythm_relation_receipt.hpp"
#include "rhythm_section_context.hpp"
#include "rhythm_subdivision_view.hpp"
#include "rhythm_receipt_buffer.hpp"
#include <ostream>
#include <sstream>
#include <iomanip>
#include <locale>
namespace smart_tempo::rhythm_r6c {
using namespace rhythm_r6b;
inline void id_json(std::ostream& o,Identity id){o<<'['<<id.analysis<<','<<id.serial<<']';}
inline void frames_json(std::ostream& o,const std::vector<Frame>& b){o<<'[';bool sep=false;for(auto x:b){if(sep)o<<',';sep=true;o<<x;}o<<']';}
inline void span_json(std::ostream& o,Span s){o<<'['<<s.begin<<','<<s.end<<']';}
inline void pulse_json(std::ostream& o,const Pulse& p,std::size_t index){o<<"{\"index\":"<<index<<",\"id\":";id_json(o,p.id);o<<",\"bpm\":"<<p.bpm<<",\"matched\":";frames_json(o,p.matched);o<<'}';}
inline std::size_t source_index(const std::vector<Pulse>& board,Identity id){for(std::size_t i=0;i<board.size();++i)if(board[i].id==id)return i;throw std::invalid_argument("source outside original board");}
inline void validate_receipt(const CapturedShadowData& c,const Checkpoint& checkpoint={}){
 validate_capture_envelope(c,checkpoint);
 validate_fusion(c.rhythm.decision,c.rhythm.views,c.rhythm.rate,checkpoint); // same-engine replay, not an independent oracle
 smart_tempo::rhythm_tactus_research::validate_assessment(c.rhythm.tactus,c.rhythm.decision,c.rhythm.views,c.rhythm.rate,checkpoint);
}
namespace detail {
// Only callers that already validated the complete receipt may use this body.
inline void write_receipt_json(std::ostream& o,const CapturedShadowData& c){
 const auto& r=c.rhythm;const auto& f=r.decision;
 o.imbue(std::locale::classic());o<<std::setprecision(17);
 o<<"{\"schema\":\"rhythm-capture-receipt-v1\",\"pcm_sha256\":\""<<c.pcm_sha256<<"\",\"frames\":"<<c.frames<<",\"rate\":"<<r.rate<<",\"channels\":"<<r.channels<<",\"channel_mask\":"<<c.format.channel_mask<<",\"data_blocks\":"<<c.data_blocks<<",\"eof\":true,\"complete\":true,\"terminal_view\":"<<f.view<<",\"terminal_index\":";
 if(f.source){auto& v=r.views.at(f.view);const auto* p=selected(v);if(!p||!(p->id==*f.source)||p->bpm!=f.bpm)throw std::invalid_argument("terminal source not selected object");o<<std::size_t(p-v.global.pulses.data());}else o<<"null";
 o<<",\"terminal_source\":";if(f.source)id_json(o,*f.source);else o<<"null";
 o<<",\"terminal_bpm\":";if(f.source)o<<f.bpm;else o<<"null";
 o<<",\"status\":\""<<status_name(f.status)<<"\",\"views\":[";
 for(std::size_t i=0;i<r.views.size();++i){auto& v=r.views[i];if(i)o<<',';o<<"{\"view\":"<<v.index<<",\"selected_index\":";auto p=selected(v);if(p)o<<std::size_t(p-v.global.pulses.data());else o<<"null";o<<",\"board\":[";for(std::size_t j=0;j<v.global.pulses.size();++j){if(j)o<<',';pulse_json(o,v.global.pulses[j],j);}o<<"]}";}
 auto& v=r.views.at(f.view);auto& t=v.track;if(t.choices.size()!=v.local.size())throw std::invalid_argument("local board cardinality");
 o<<"],\"coverage\":"<<t.coverage<<",\"windows\":[";
 for(std::size_t j=0;j<v.local.size();++j){auto& w=v.local[j];auto& s=t.choices[j];if(j)o<<',';o<<"{\"support\":";span_json(o,s.support);o<<",\"owned\":";span_json(o,s.owned);o<<",\"selected_index\":";if(s.source){auto ix=source_index(w.analysis.pulses,*s.source);auto& p=w.analysis.pulses[ix];if(p.bpm!=s.bpm||p.matched!=s.matched)throw std::invalid_argument("local object mismatch");o<<ix;}else o<<"null";o<<",\"selected_source\":";if(s.source)id_json(o,*s.source);else o<<"null";o<<",\"board\":[";for(std::size_t k=0;k<w.analysis.pulses.size();++k){if(k)o<<',';pulse_json(o,w.analysis.pulses[k],k);}o<<"]}";}
 o<<"],\"segments\":[";for(std::size_t j=0;j<t.segments.size();++j){if(j)o<<',';frames_json(o,t.segments[j].beats);}o<<"]}";
}
} // namespace detail
// The public entry accepts only a capture-owned immutable record.
inline void receipt_json(std::ostream& o,const CapturedShadow& c){const auto data=c.snapshot();validate_receipt(*data);detail::write_receipt_json(o,*data);}
// Additional synthetic CI evidence. Capture the original observations from
// all eight views, including nonselected windows; no reference BPM or labels.
inline void decision_events_json(std::ostream& o,const std::vector<Event>& events){
 o<<'[';bool sep=false;for(const auto& e:events){if(sep)o<<',';sep=true;if(!std::isfinite(e.strength)||e.strength<0)throw std::invalid_argument("invalid onset strength");o<<'['<<e.frame<<','<<e.strength<<']';}o<<']';
}
// Diagnostic fields retain the actual first decisive tracking gate and
// original scores. No fallback BPM, calibration or writer authorization.
inline void tracking_score_json(std::ostream& o,const Evidence& e){
 o<<"{\"occupancy\":"<<e.occupancy<<",\"event_fraction\":"<<e.event_fraction
  <<",\"phase_coherence\":"<<e.phase_coherence<<",\"fourier\":"<<e.fourier<<",\"score\":"<<e.score<<'}';
}
inline void tracking_diagnostics_json(std::ostream& o,const View& v){
 const auto& t=v.track;
 o<<"{\"schema\":\"rhythm-tracking-gate-v1\",\"gate\":\""<<track_gate_name(t.gate)
  <<"\",\"selected_coverage\":"<<t.coverage<<",\"stats\":";
 if(!t.stats)o<<"null";else {const auto& s=*t.stats;
  o<<"{\"mean_rate_bpm\":"<<s.mean_rate_bpm<<",\"median_interval_bpm\":"<<s.median_interval_bpm
   <<",\"p90_relative_interval_deviation\":"<<s.p90_relative_interval_deviation
   <<",\"covered_interval_fraction\":"<<s.covered_interval_fraction
   <<",\"supported_frames\":"<<s.supported_frames<<",\"interval_count\":"<<s.interval_count<<'}';}
 o<<",\"considered_global\":";
 if(!t.considered_global)o<<"null";else {const auto ix=source_index(v.global.pulses,*t.considered_global);
  o<<"{\"index\":"<<ix<<",\"id\":";id_json(o,*t.considered_global);
  o<<",\"bpm\":"<<v.global.pulses[ix].bpm<<",\"score\":"<<t.considered_score<<'}';}
 o<<",\"alternative_sources\":[";bool sep=false;
 for(auto id:t.alternative_sources){if(sep)o<<',';sep=true;id_json(o,id);}
 o<<"],\"relations\":[";sep=false;
 for(const auto& rel:t.relations){if(sep)o<<',';sep=true;o<<"{\"a\":";id_json(o,rel.a);o<<",\"b\":";id_json(o,rel.b);
  o<<",\"numerator\":"<<rel.numerator<<",\"denominator\":"<<rel.denominator
   <<",\"exclusive_a\":"<<rel.exclusive_a<<",\"exclusive_b\":"<<rel.exclusive_b<<'}';}
 o<<"]}";
}
inline void decision_evidence_json(std::ostream& o,const CapturedShadowData& c){
 const auto& r=c.rhythm;
 o<<std::setprecision(17)<<"{\"schema\":\"rhythm-decision-evidence-v1\",\"views\":[";
 for(std::size_t i=0;i<r.views.size();++i){const auto& v=r.views[i];if(i)o<<',';
  if(v.local.size()!=v.track.choices.size())throw std::invalid_argument("decision evidence windows");
  o<<"{\"view\":"<<v.index<<",\"status\":\""<<status_name(v.track.status)<<"\",\"events\":";decision_events_json(o,v.global.onsets.at(0));o<<",\"tracking_diagnostics\":";tracking_diagnostics_json(o,v);o<<",\"windows\":[";
  for(std::size_t j=0;j<v.local.size();++j){const auto& w=v.local[j];const auto& s=v.track.choices[j];if(j)o<<',';
   o<<"{\"support\":";span_json(o,w.support);o<<",\"owned\":";span_json(o,s.owned);o<<",\"selected_index\":";if(s.source)o<<source_index(w.analysis.pulses,*s.source);else o<<"null";
   o<<",\"selected_evidence\":";if(s.source)tracking_score_json(o,s.evidence);else o<<"null";
   o<<",\"events\":";decision_events_json(o,w.analysis.onsets.at(0));o<<",\"board\":[";for(std::size_t k=0;k<w.analysis.pulses.size();++k){if(k)o<<',';pulse_json(o,w.analysis.pulses[k],k);}o<<"]}";
  }o<<"]}";
 }o<<"]}";
}
// Versioned, non-terminal diagnostic. Flat observations have neither a
// predictive R2 nor an accent phase; JSON null is not numerical zero.
inline void metric_evidence_json(std::ostream& o,const std::optional<MetricAssessment>& value,const Fusion& f,unsigned rate){
 validate_metric_assessment(value,f,rate);if(!value){o<<"null";return;}
 const auto& a=*value;const auto& p=a.preference;
 o<<std::setprecision(17)<<"{\"schema\":\"rhythm-metric-evidence-v1\",\"witnesses\":[";
 for(std::size_t i=0;i<a.witnesses.size();++i){if(i)o<<',';id_json(o,a.witnesses[i]);}o<<"],\"profiles\":[";
 for(std::size_t i=0;i<a.profiles.size();++i){const auto& x=a.profiles[i];if(i)o<<',';o<<"{\"source\":";id_json(o,x.source);o<<",\"cycle\":"<<x.cycle<<",\"cycles\":"<<x.cycles<<",\"observed_flat\":"<<(x.observed_flat?"true":"false")<<",\"phase\":";if(x.observed_flat)o<<"null";else o<<x.phase;o<<",\"r2\":";if(x.observed_flat)o<<"null";else o<<x.r2;o<<",\"contrast\":";if(x.observed_flat)o<<"null";else o<<x.contrast;o<<",\"cycle_starts\":";frames_json(o,x.cycle_starts);o<<",\"accents\":";frames_json(o,x.accents);o<<'}';}
 o<<"],\"preference_source\":";if(p.source)id_json(o,*p.source);else o<<"null";o<<",\"preference_bpm\":";if(p.source)o<<p.bpm;else o<<"null";o<<",\"reason\":\""<<p.reason<<"\"}";
}
// Separate diagnostic only; not a terminal candidate or a calibrated score.
inline void slower_metric_json(std::ostream& o,const ShadowResult& r){
 validate_slower_metric(r.slower,r.decision,r.views,r.rate);
 o<<std::setprecision(17)<<"{\"schema\":\"rhythm-slower-metric-v1\",\"witnesses\":[";
 for(std::size_t i=0;i<r.slower.size();++i){const auto& x=r.slower[i];const auto& a=x.profile;if(i)o<<',';o<<"{\"incumbent\":";id_json(o,x.incumbent);o<<",\"alternative\":";id_json(o,x.alternative);o<<",\"ratio\":"<<x.ratio<<",\"shared_grid\":"<<x.shared_grid<<",\"shared_accents\":"<<x.shared_accents<<",\"shorter_pattern\":"<<(x.shorter_pattern?"true":"false")<<",\"phase\":"<<a.phase<<",\"r2\":"<<a.r2<<",\"contrast\":"<<a.contrast<<",\"cycle_starts\":";frames_json(o,a.cycle_starts);o<<",\"accents\":";frames_json(o,a.accents);o<<'}';}o<<"]}";
}
// The new experimental decision veto is bound to the exact proposed and
// raw covering candidate identities. validate_fusion replays this before
// serialization; the receiver can independently verify the raw v2 ledger.
inline void spectral_cover_conflict_json(std::ostream& o,const Fusion& f){
 if(!f.spectral_cover_conflict){o<<"null";return;}
 const auto& w=*f.spectral_cover_conflict;
 o<<"{\"schema\":\"rhythm-spectral-cover-conflict-v1\",\"proposed_view\":"<<w.proposed_view<<",\"proposed_source\":";id_json(o,w.proposed_source);
 o<<",\"raw_view\":4,\"source_a\":";id_json(o,w.a);o<<",\"source_b\":";id_json(o,w.b);o<<",\"covering_source\":";id_json(o,w.covering);o<<'}';
}
// Separate audio-only subdivision analysis, derived at consumption from
// the admitted raw events and exact candidate indices. No label input.
inline void subdivision_json(std::ostream& o,const ShadowResult& r,const Checkpoint& checkpoint={}){
 const auto rows=smart_tempo::rhythm_subdivision::subdivision_profiles(r.views.at(4),r.rate,checkpoint);
 o<<std::setprecision(17)<<"{\"schema\":\"rhythm-subdivision-evidence-v1\",\"view\":4,\"profiles\":[";
 bool sep=false;for(const auto& row:rows){if(checkpoint)checkpoint();if(sep)o<<',';sep=true;const auto& p=row.timing;
  o<<"{\"index\":"<<row.index<<",\"source\":";id_json(o,row.id);o<<",\"candidate_bpm\":"<<row.bpm<<",\"shape\":\""<<smart_tempo::rhythm_subdivision::shape_name(p.shape)<<"\",\"halves\":[";
  const bool predicted=p.observed[0]>=4&&p.observed[1]>=4&&double(p.observed[0])>=.6*p.eligible[0]&&double(p.observed[1])>=.6*p.eligible[1];
  for(unsigned h=0;h<2;++h){if(h)o<<',';o<<"{\"eligible\":"<<p.eligible[h]<<",\"observed\":"<<p.observed[h]<<",\"multiple\":"<<p.multiple[h]<<",\"median_phase\":";if(p.observed[h])o<<p.phase[h];else o<<"null";o<<",\"prediction_error\":";if(predicted)o<<p.prediction_error[h];else o<<"null";o<<'}';}
  o<<"]}";
 }
 o<<"]}";
}
// Separate measured recommendation, never the terminal scalar/selected index.
inline void tactus_phase_json(std::ostream& o,const ShadowResult& r,const Checkpoint& checkpoint={}){
 if(!r.tactus){o<<"null";return;}
 const auto& a=*r.tactus;
 o<<std::setprecision(17)<<"{\"schema\":\"rhythm-tactus-phase-v1\",\"rejected_view\":"<<a.rejected_view<<",\"rejected_source\":";
 id_json(o,a.rejected);o<<",\"pairs\":[";
 bool sep=false;for(const auto& q:a.pairs){if(checkpoint)checkpoint();if(sep)o<<',';sep=true;o<<'['<<q.a<<','<<q.b<<','<<q.x<<','<<q.y<<']';}
 o<<"],\"preference\":";
 if(!a.preference)o<<"null";else{
  const auto& p=*a.preference;const auto& e=p.evidence;
  o<<"{\"view\":"<<p.view<<",\"index\":"<<source_index(r.views.at(p.view).global.pulses,p.source)<<",\"source\":";
  id_json(o,p.source);o<<",\"bpm\":"<<p.bpm<<",\"phase\":"<<e.phase<<",\"halves\":[";
  for(unsigned i=0;i<2;++i){if(i)o<<',';o<<"{\"pairs\":"<<e.pairs[i]<<",\"contrast\":"<<e.contrast[i]<<",\"agreement\":"<<e.agreement[i]<<'}';}
  o<<"],\"events\":";frames_json(o,e.events);o<<'}';
 }
 o<<'}';
}
// Internal structural serializer, also exercised with deliberate corruptions
// in regression tests. It cannot confer capture ownership on research data.
namespace detail {
inline std::string host_result_data_json(const CapturedShadowData& captured,const std::function<void()>& checkpoint={},std::size_t limit=receipt_byte_limit){
 auto check=[&]{if(checkpoint)checkpoint();};check();
 validate_receipt(captured,checkpoint);check();
 ReceiptBuffer output(limit,check);auto& o=output.stream();o.imbue(std::locale::classic());
 auto& r=captured.rhythm;auto& f=r.decision;const auto diagnostic=warnings(f,r.views,r.rate,checkpoint);check();auto id=[&o](Identity v){o<<'['<<v.analysis<<','<<v.serial<<']';};
 o<<std::setprecision(17)<<"{\"rate\":"<<captured.format.rate<<",\"decoded\":"<<r.decoded<<",\"complete\":true,\"status\":\""<<status_name(f.status)<<"\",\"source\":";if(f.source)id(*f.source);else o<<"null";o<<",\"bpm\":";if(f.source)o<<f.bpm;else o<<"null";o<<",\"reason\":\""<<f.reason<<"\",\"warnings\":[";
 bool sep=false;for(const auto& w:diagnostic){if(sep)o<<',';sep=true;o<<"{\"kind\":\""<<warning_name(w.kind)<<"\",\"incumbent\":";id(w.incumbent);o<<",\"alternative\":";id(w.alternative);o<<",\"corroborator\":";id(w.corroborator);o<<",\"view\":"<<w.view<<'}';}
 o<<"],\"sources\":[";sep=false;for(auto& v:r.views)for(auto& p:v.global.pulses){if(sep)o<<',';sep=true;o<<"{\"id\":";id(p.id);o<<",\"bpm\":"<<p.bpm<<",\"view\":"<<v.index<<",\"matched\":[";bool ms=false;for(auto t:p.matched){if(ms)o<<',';ms=true;o<<t;}o<<"]}";}
 o<<"],\"write_enabled\":false,\"confidence\":null,\"pcm_sha256\":\""<<captured.pcm_sha256<<"\",\"data_blocks\":"<<captured.data_blocks<<",\"eof_observed\":true,\"receipt\":";check();detail::write_receipt_json(o,captured);o<<",\"decision_evidence\":";check();decision_evidence_json(o,captured);o<<",\"metric_evidence\":";check();metric_evidence_json(o,r.metric,f,r.rate);o<<",\"slower_metric_evidence\":";check();slower_metric_json(o,r);o<<",\"noninteger_relation_evidence\":";check();smart_tempo::rhythm_r3::relation_raw_views_json(o,r.views,r.rate,checkpoint);o<<",\"section_context_evidence\":";check();section_context_json(o,r.sections,r.views.at(4),r.rate,checkpoint);o<<",\"subdivision_evidence\":";check();subdivision_json(o,r,checkpoint);o<<",\"spectral_cover_conflict_evidence\":";check();spectral_cover_conflict_json(o,f);o<<",\"tactus_phase_evidence\":";check();tactus_phase_json(o,r,checkpoint);
 if(captured.pulse_research){check();o<<",\"pulse_research_evidence\":{\"schema\":\"rhythm-pulse-research-rows-v1\",\"rows\":";
  smart_tempo::rhythm_pulse_research::write_research_rows(o,r,*captured.pulse_research,true,checkpoint);o<<'}';}
 if(captured.terminal_grid_trial.has_value()!=captured.grid_research.has_value())
  throw std::invalid_argument("terminal grid capture inventory");
 if(captured.grid_research){
  check();
  if(!captured.pulse_research||r.rate!=16000||r.channels!=1||r.decoded!=384000)throw std::invalid_argument("grid research capture scope");
  ReceiptBuffer grid_rows(limit,check);
  smart_tempo::rhythm_grid_research::write_grid_rows(grid_rows.stream(),r,*captured.grid_research);
  const auto rows=grid_rows.finish();
  o<<",\"grid_research_evidence\":{\"schema\":\"rhythm-grid-research-rows-v1\",\"rows\":\"";
  // Canonical fixed-token rows. Reject any unexpected non-ASCII or JSON
  // metacharacter instead of serializing an untrusted free-form string.
  for(unsigned char ch:rows){
   if(ch=='\n')o<<"\\n";
   else if(ch<32||ch>126||ch=='"'||ch=='\\')throw std::invalid_argument("grid research row character");
   else o<<static_cast<char>(ch);
  }
  o<<"\"}";
  // The opt-in experiment is separate from the original terminal and grid
  // fields. Preserve exact candidate identity and the complete section board
  // while the actual decoder-owned capture is still pinned.
  const auto& terminal=*captured.terminal_grid_trial;
  if(!(terminal.proposed==captured.grid_research->grid_native))
   throw std::invalid_argument("terminal grid proposal identity");
  if(terminal.proposed){
   const auto& board=r.views.at(4).global.pulses;
   const auto& p=board.at(source_index(board,*terminal.proposed));
   if(p.bpm!=terminal.bpm||terminal.profile.size()!=board.size()||
      terminal.veto!=smart_tempo::rhythm_grid_terminal_trial::section_veto(terminal.profile,*terminal.proposed,r.rate,checkpoint))
    throw std::invalid_argument("terminal grid decision evidence");
  }else if(terminal.bpm!=0||terminal.veto||!terminal.profile.empty())
   throw std::invalid_argument("terminal grid unexpected base evidence");
  ReceiptBuffer terminal_rows(limit,check);
  terminal_rows.stream().imbue(std::locale::classic());
  terminal_rows.stream()<<std::setprecision(17);
  smart_tempo::rhythm_grid_terminal_trial::write(terminal_rows.stream(),terminal);
  const auto terminal_text=terminal_rows.finish();
  o<<",\"terminal_grid_trial_evidence\":{\"schema\":\"rhythm-grid-terminal-trial-rows-v1\",\"rows\":\"";
  for(unsigned char ch:terminal_text){
   if(ch=='\n')o<<"\\n";
   else if(ch<32||ch>126||ch=='"'||ch=='\\')throw std::invalid_argument("terminal grid row character");
   else o<<static_cast<char>(ch);
  }
  o<<"\"}";
 }else if(captured.pulse_research&&r.rate==16000&&r.channels==1&&r.decoded==384000)
  throw std::invalid_argument("missing grid research capture");
 o<<"}\n";
 return output.finish();
}
} // namespace detail
// Native publication consumes only a real, complete, immutable capture.
inline std::string host_result_json(const CapturedShadow& captured,const std::function<void()>& checkpoint={},std::size_t limit=receipt_byte_limit){
 const auto data=captured.snapshot();return detail::host_result_data_json(*data,checkpoint,limit);
}

}
