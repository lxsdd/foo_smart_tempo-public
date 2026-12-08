#pragma once
// Isolated synthetic read-only SDK decoder; no ordinary analyzer/menu/writer.
// The caller has already admitted a leased physical PCM carrier.
#if !defined(SMART_TEMPO_CI_ORACLE_PROBE) || !defined(SMART_TEMPO_V3_SYNTHETIC_SHADOW)
#error "Synthetic read-only host probe only"
#endif
#include "rhythm_native_capture.hpp"
#include "fixture_path_policy.hpp"
#include "foobar2000/SDK/foobar2000.h"
namespace smart_tempo::rhythm_r6b {
// Use the original SDK decoder directly. input_helper's default info hook
// calls metadb_io::hint_reader; playlist_loader's simple callback also
// submits hints. Neither belongs in a database-no-write probe.
template<class Verify>
CapturedShadow capture_synthetic_host_path(const char* canonical_path,
    const CaptureContract& requested,abort_callback& abort,Verify&& verify,
    std::function<void()> pause_checkpoint={},std::function<void(const char*)> diagnostic_stage={}) {
 if(!canonical_path||!*canonical_path)throw std::invalid_argument("missing synthetic decoder path");
 check_contract(requested);const CaptureContract contract=requested;
 auto checkpoint=[&]{if(abort.is_aborting())throw std::runtime_error("shadow aborted");if(pause_checkpoint)pause_checkpoint();if(abort.is_aborting())throw std::runtime_error("shadow aborted");};
 auto stage=[&](const char* value){if(diagnostic_stage)diagnostic_stage(value);};
 checkpoint();stage("decoder_open");
 service_ptr_t<file> file_service;service_ptr_t<input_decoder> decoder;
 input_entry::g_open_for_decoding(decoder,file_service,canonical_path,abort,false);
 if(!decoder.is_valid())throw std::runtime_error("shadow decoder open failed");
 auto verify_decoder=[&](const char* stage_name){
  checkpoint();stage(stage_name);const auto sub=rhythm_r8b::admit_decoder_subsong(*decoder.get_ptr());
  verify(canonical_path,sub.count,sub.id);checkpoint();
 };
 verify_decoder("decoder_subsong_before");
 stage("decoder_initialize");decoder->initialize(0,0,abort);checkpoint();
 audio_chunk_impl chunk;
 auto pull=[&]()->Block<audio_sample>{
  if(!decoder->run(chunk,abort))return {PullKind::eof,{},nullptr,0};
  return {PullKind::data,{chunk.get_srate(),chunk.get_channels(),chunk.get_channel_config()},chunk.get_data(),chunk.get_sample_count()};
 };
 stage("pcm_capture");auto result=capture(pull,contract,checkpoint);
 verify_decoder("decoder_subsong_after");return result;
}
}
