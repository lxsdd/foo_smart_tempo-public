#pragma once
// Synthetic host adapter. The caller owns a verified lease until publication.
// No ordinary menu, analyzer factory, or writer registration.
#if !defined(_WIN32) || !defined(SMART_TEMPO_CI_ORACLE_PROBE) || !defined(SMART_TEMPO_V3_SYNTHETIC_SHADOW)
#error "Windows synthetic CI capture only"
#endif
#include "windows_fixture_lease.hpp"
#include "probe_fixture_contract.hpp"
#include "foobar_shadow_capture_candidate.hpp"
#include "foobar2000/SDK/playlist_loader.h"
namespace smart_tempo::rhythm_r8b {
inline std::string capture_leased_fixture(FixtureLease& lease,const rhythm_r8c::ProbeFixture& requested,
 abort_callback& abort,std::function<void()> checkpoint={}) {
 (void)rhythm_r8c::fixture_bytes(requested);const rhythm_r8c::ProbeFixture fixture=requested;
 auto check=[&]{if(abort.is_aborting())throw std::runtime_error("shadow aborted");if(checkpoint)checkpoint();if(abort.is_aborting())throw std::runtime_error("shadow aborted");};
 check();lease.verify_current();metadb_handle_ptr resolved;
 auto receipt=rhythm_r8a::guarded_receipt(lease.stream(),fixture.carrier,fixture.channel_mask,[&](const rhythm_r6b::CaptureContract& c,const std::function<void()>& guard){
  guard();lease.verify_current();
  pfc::stringcvt::string_utf8_from_wide path(lease.path().c_str());metadb_handle_list tracks;
  playlist_loader::g_path_to_handles_simple(path.get_ptr(),tracks,abort);
  if(tracks.get_count()!=1||!tracks[0].is_valid())throw std::invalid_argument("single physical fixture required");
  resolved=tracks[0];lease.verify_sdk(resolved->get_path(),tracks.get_count(),resolved->get_subsong_index());guard();
  return rhythm_r6b::capture_synthetic_host_track(resolved,c,abort,guard);
 },check);
 check();if(!resolved.is_valid())throw std::runtime_error("missing decoder source");lease.verify_sdk(resolved->get_path(),1,resolved->get_subsong_index());check();return receipt;
}
}
