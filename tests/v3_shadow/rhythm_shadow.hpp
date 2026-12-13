#pragma once
#include "rhythm_phase_path.hpp"
#include "rhythm_slower_metric.hpp"
#include "rhythm_section_evidence.hpp"
#include "rhythm_tactus_research.hpp"
#include <functional>
namespace smart_tempo::rhythm_r5f {
using namespace rhythm_r5e;
// Research-only candidate conflict witnesses. Do not select or dispatch tags.
enum class WarningKind {raw_noninteger_conflict,raw_nested_faster_grid,raw_faster_tempo_phase_unproven};
inline const char* warning_name(WarningKind kind){
 switch(kind){case WarningKind::raw_noninteger_conflict:return "raw_noninteger_conflict";case WarningKind::raw_nested_faster_grid:return "raw_nested_faster_grid";case WarningKind::raw_faster_tempo_phase_unproven:return "raw_faster_tempo_phase_unproven";}
 throw std::invalid_argument("unknown warning kind");
}
struct Warning { Identity incumbent, alternative, corroborator; unsigned view; WarningKind kind; };
// Derive from the original candidate boards at consumption, rather than keep
// a separately mutable copy in ShadowResult. No independent vote or override.
inline std::vector<Warning> warnings(const Fusion& f,const std::vector<View>& vs,unsigned rate,const std::function<void()>& checkpoint={}){
 auto check=[&]{if(checkpoint)checkpoint();};check();
 if(!rate||vs.size()!=8||f.view>=8)throw std::invalid_argument("warning views/clock");
 std::vector<Warning> out; if(!f.source)return out;
 auto base=selected(vs.at(f.view)); if(!base||!(base->id==*f.source))throw std::invalid_argument("incumbent identity");
 // The existing relation predicate uses occupancy, phase and event share, not
 // the aggregate admission threshold. Retain its observations even below .58.
 for(unsigned i=4;i<8;++i){check();auto& v=vs[i];auto span=v.global.observations.at(0).decoded;
  for(auto q:relations(v.global,0,rate,checkpoint)){
   const Pulse *a=nullptr,*b=nullptr;for(auto& p:v.global.pulses){if(p.id==q.a)a=&p;if(p.id==q.b)b=&p;}
   if(!a||!b)throw std::logic_error("relation identity");
   if(!repeated(*a,span,rate)||!repeated(*b,span,rate))continue;
   if(aligned(*a,*base,rate,checkpoint))out.push_back({base->id,b->id,a->id,i,WarningKind::raw_noninteger_conflict});
   else if(aligned(*b,*base,rate,checkpoint))out.push_back({base->id,a->id,b->id,i,WarningKind::raw_noninteger_conflict});
  }
 }
 // Detect stronger event density on two different original spectral regions.
 // A nested grid is not proof of tactus; report it as a warning only.
 for(unsigned i=5;i<8;++i)for(unsigned j=i+1;j<8;++j){check();auto& a=vs[i];auto& b=vs[j];auto span=a.global.observations.at(0).decoded;
  for(auto& p:a.global.pulses){check();auto ep=measure(p,a.global.onsets[0],span,rate,checkpoint);const auto ratio=p.bpm/base->bpm;if(!std::isfinite(ratio)||ratio<1.5||ratio>=4.5)continue;auto n=std::lround(ratio);
   if(n<2||n>4||!tempo_log_near(p.bpm/base->bpm,double(n),.015)||ep.occupancy<.75||ep.phase_coherence<.8||ep.event_fraction<.20||!repeated(p,span,rate))continue;
   auto tol=Frame(std::min(.025*rate,.10*60.*rate/p.bpm));if(matching(base->matched,p.matched,tol,checkpoint)<.85*base->matched.size())continue;
   for(auto& q:b.global.pulses){check();auto eq=measure(q,b.global.onsets[0],span,rate,checkpoint);
    if(eq.occupancy<.75||eq.phase_coherence<.8||eq.event_fraction<.20||!repeated(q,span,rate)||!tempo_log_near(p.bpm,q.bpm,.008))continue;
    const bool phase=aligned(p,q,rate,checkpoint)&&matching(base->matched,q.matched,tol,checkpoint)>=.85*base->matched.size();
    out.push_back({base->id,p.id,q.id,i,phase?WarningKind::raw_nested_faster_grid:WarningKind::raw_faster_tempo_phase_unproven});
   }
  }
 }
 check();return out;
}
struct ShadowResult {
 unsigned rate=0,channels=0;Frame expected=0,decoded=0; bool complete=false;
 std::vector<View> views; Fusion decision;std::optional<MetricAssessment> metric{};std::vector<SlowerMetric> slower{};std::vector<SectionEvidence> sections{};std::optional<smart_tempo::rhythm_tactus_research::Assessment> tactus{};
 // A shadow result is intentionally not an IBpmAnalyzer return value. No
 // implicit double conversion, confidence calibration, writer or tag handle.
};
// One track-relative, complete, fixed-rate PCM stream. Caller owns decode,
// pause and cancellation. Aborts/errors poison the session. No result from
// partial/overlapping/foreign input. No synthetic padding or clamping.
class ShadowSession {
 unsigned rate_,channels_;Frame expected_,next_=0;Extractor ex_;bool closed_=false,pushing_=false,eof_extent_=false;
 std::function<void()> checkpoint_;
 void check(){if(checkpoint_)checkpoint_();}
public:
 ShadowSession(unsigned rate,unsigned channels,Frame expected,std::function<void()> checkpoint={},std::size_t feature_budget=360000):rate_(rate),channels_(channels),expected_(expected),ex_(rate,channels,admit_complete_feature_budget(rate,expected,feature_budget)),checkpoint_(std::move(checkpoint)){}
 // Bounded one-pass decoder mode. The upper bound is not a claimed
 // track duration; the caller must observe actual decoder EOF.
 struct DecoderEofExtent {Frame maximum_frames;};
 ShadowSession(unsigned rate,unsigned channels,DecoderEofExtent bound,std::function<void()> checkpoint={},std::size_t feature_budget=360000)
  :ShadowSession(rate,channels,bound.maximum_frames,std::move(checkpoint),feature_budget){eof_extent_=true;}
 ShadowSession(const ShadowSession&)=delete;ShadowSession& operator=(const ShadowSession&)=delete;
 void push(Frame first,const float* pcm,std::size_t count){if(closed_||pushing_)throw std::logic_error("closed or busy shadow");pushing_=true;try{if(first!=next_||!count||!pcm||count>expected_-next_||count>std::numeric_limits<std::size_t>::max()/channels_)throw std::invalid_argument("non-contiguous or out-of-track PCM");for(std::size_t offset=0;offset<count;){check();auto n=std::min<std::size_t>(4096,count-offset);ex_.push(next_,pcm+offset*channels_,n,checkpoint_);next_+=n;offset+=n;}check();pushing_=false;}catch(...){pushing_=false;closed_=true;throw;}}
 // Research consumers may inspect the original feature run synchronously
 // while it is still owned by finish. Do not retain references.
 // Normal native capture calls finish() without a hook.
 using ResearchObserver=std::function<void(const ShadowResult&,const FeatureRun&,GlobalMeasurements&,const Checkpoint&)>;
 ShadowResult finish(const ResearchObserver& observe={}){return finish_impl(false,observe);}
 ShadowResult finish_decoder_eof(const ResearchObserver& observe={}){return finish_impl(true,observe);}
private:
 ShadowResult finish_impl(bool decoder_eof,const ResearchObserver& observe){if(closed_||pushing_)throw std::logic_error("closed or busy shadow");closed_=true;check();if(decoder_eof!=eof_extent_||!next_||(!decoder_eof&&next_!=expected_))throw std::invalid_argument("incomplete decode or wrong extent contract");if(decoder_eof)expected_=next_;auto raw=ex_.finish();if(raw.runs.size()!=1||raw.read_frames!=expected_||raw.runs[0].decoded.begin!=0||raw.runs[0].decoded.end!=expected_)throw std::logic_error("decode extent mismatch");auto robust=suppress_background(raw,checkpoint_);ShadowResult r; r.rate=rate_;r.channels=channels_;r.expected=expected_;r.decoded=raw.read_frames;for(unsigned i=0;i<8;++i){check();r.views.push_back(analyze_view(i<4?robust.features:raw,i,checkpoint_));}check();GlobalMeasurements measured(r.views,rate_);r.decision=fuse(r.views,rate_,checkpoint_,&measured);validate_fusion(r.decision,r.views,rate_,checkpoint_);check();r.metric=assess_metric(r.decision,raw.runs[0],rate_,checkpoint_);validate_metric_assessment(r.metric,r.decision,rate_);check();r.slower=slower_metric(r.decision,r.views,raw.runs[0],rate_,checkpoint_,&measured);validate_slower_metric(r.slower,r.decision,r.views,rate_);check();r.sections=section_evidence(raw,checkpoint_);check();r.tactus=smart_tempo::rhythm_tactus_research::assess(r.decision,r.views,rate_,raw.runs[0],checkpoint_,&measured);smart_tempo::rhythm_tactus_research::validate_assessment(r.tactus,r.decision,r.views,rate_,checkpoint_);check();r.complete=true;if(observe){observe(r,raw.runs[0],measured,checkpoint_);check();}return r;}
};
} // namespace
