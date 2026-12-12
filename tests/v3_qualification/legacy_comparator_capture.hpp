#pragma once
#include "legacy_comparator_input.hpp"
#include "../../src/foo_smart_tempo/modern_bpm_analyzer.h"
#include <iomanip>
#include <locale>
#include <sstream>
namespace smart_tempo::legacy_comparator {
inline std::string capture(rhythm_r8b::FixtureLease& lease,const rhythm_r8c::ProbeFixture& fixture,
 abort_callback& abort,const std::function<void()>& checkpoint,
 const std::function<void(const char*)>& diagnostic){
 Context ctx(lease,fixture,checkpoint,diagnostic);Scope scope(ctx);
 ctx.stage("legacy_analyze");
 ModernBpmAnalyzer analyzer;threaded_process_status status;
 const double bpm=analyzer.analyze(metadb_handle_ptr{},status,abort,0.0,0.0,"synthetic",nullptr,true);
 ctx.stage("legacy_trace_capture");
 const auto& d=analyzer.get_diagnostics();
 if(!ctx.finished||!ctx.policy_observed||ctx.reject_line||ctx.trace.empty()||abort.is_aborting()||
    !std::isfinite(bpm)||bpm<0||bpm>220||!std::isfinite(d.confidence)||d.confidence<0||d.confidence>100)
  throw std::invalid_argument("legacy original trace or terminal result missing");
 const bool held=d.suppress_write||bpm<=0;
 if(held&&bpm!=0)throw std::invalid_argument("legacy held numeric output");
 rhythm_r8a::rewind_carrier(lease.stream());
 const auto after=rhythm_r8a::admit(lease.stream(),fixture.carrier,checkpoint);
 lease.verify_current();ctx.check();
 std::ostringstream o;o.imbue(std::locale::classic());o<<std::setprecision(17);
 o<<"{\"schema\":\"smart_tempo_v3_legacy_probe_receipt_v1\",\"decoded\":"<<ctx.decoded
  <<",\"seek_count\":"<<ctx.seeks<<",\"carrier_pcm_sha256\":\""<<after.pcm_sha256
  <<"\",\"wav_sha256\":\""<<after.wav_sha256<<"\",\"write_enabled\":false,\"held\":"<<(held?"true":"false")
  <<",\"bpm\":";
 if(held)o<<"null";else o<<bpm;
 o<<",\"confidence\":"<<d.confidence/100.0<<",\"sdk_windows\":[";
 bool first_window=true;
 for(const auto& w:ctx.windows){ctx.check();if(!first_window)o<<',';first_window=false;
  o<<"{\"start_frame\":"<<w.start_frame<<",\"returned_frames\":"<<w.returned_frames<<",\"blocks\":"<<w.blocks<<'}';}
 o<<"],\"terminal_policy_pointer\":{\"kind\":"<<ctx.policy_kind<<",\"index\":"<<ctx.policy_index
  <<",\"bpm\":"<<ctx.policy_bpm<<"},\"trace\":[";
 std::istringstream lines(ctx.trace);std::string line;bool first=true;
 while(std::getline(lines,line)){ctx.check();if(line.empty())throw std::invalid_argument("legacy empty trace row");if(!first)o<<',';o<<line;first=false;}
 if(first)throw std::invalid_argument("legacy empty trace");
 o<<"]}";ctx.check();return o.str();
}
}
