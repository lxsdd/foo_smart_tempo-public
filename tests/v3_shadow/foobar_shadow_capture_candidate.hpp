#pragma once
// STAGED SDK adapter candidate, NOT compiled against the foobar2000 SDK here.
// Integrate only into a separately authorized synthetic CI probe TU. Do not
// include from the ordinary AnalyzerFactory, menu, or writer.
#if !defined(SMART_TEMPO_CI_ORACLE_PROBE) || !defined(SMART_TEMPO_V3_SYNTHETIC_SHADOW)
#error "Synthetic read-only host probe only"
#endif
#include "rhythm_native_capture.hpp"
#include "foobar2000/SDK/foobar2000.h"
#include "foobar2000/helpers/helpers.h"
namespace smart_tempo::rhythm_r6b {
// Caller supplies a handle for a disposable independently generated physical
// PCM fixture, and verifies its membership in the approved fixture set.
// Subsong zero is necessary, NOT sufficient to prove a physical carrier.
// No arbitrary production/library handles. No CUE, compressed files or live streams.
inline CapturedShadow capture_synthetic_host_track(metadb_handle_ptr track,
    const CaptureContract& requested, abort_callback& abort,
    std::function<void()> pause_checkpoint={}) {
 if(!track.is_valid()||track->get_subsong_index()!=0)throw std::invalid_argument("unsupported synthetic track handle");
 check_contract(requested);const CaptureContract contract=requested;
 auto checkpoint=[&]{if(abort.is_aborting())throw std::runtime_error("shadow aborted");if(pause_checkpoint)pause_checkpoint();if(abort.is_aborting())throw std::runtime_error("shadow aborted");};
 checkpoint();input_helper input;service_ptr_t<file> file_service;
 // Same original SDK open signature as ModernBpmAnalyzer, fresh decoder.
 input.open(file_service,track,0,abort,false,false);
 if(!input.is_open())throw std::runtime_error("shadow decoder open failed");
 audio_chunk_impl chunk;
 auto pull=[&]()->Block<audio_sample>{
  if(!input.run(chunk,abort))return {PullKind::eof,{},nullptr,0};
  return {PullKind::data,{chunk.get_srate(),chunk.get_channels(),chunk.get_channel_config()},chunk.get_data(),chunk.get_sample_count()};
 };
 return capture(pull,contract,checkpoint);
}
}
