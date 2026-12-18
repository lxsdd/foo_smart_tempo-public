#pragma once
// Synthetic host adapter. The caller owns a verified lease until publication.
// No ordinary menu, analyzer factory, or writer registration.
#if !defined(_WIN32) || !defined(SMART_TEMPO_CI_ORACLE_PROBE) || !defined(SMART_TEMPO_V3_SYNTHETIC_SHADOW)
#error "Windows synthetic CI capture only"
#endif
#include "windows_fixture_lease.hpp"
#include "probe_fixture_contract.hpp"
#include "foobar_shadow_capture_candidate.hpp"
#include "../v3_qualification/sdk_leased_path.hpp"
namespace smart_tempo::rhythm_r8b {
inline std::string capture_leased_fixture(FixtureLease& lease,const rhythm_r8c::ProbeFixture& requested,
 abort_callback& abort,std::function<void()> checkpoint={},
 std::function<void(const char*)> diagnostic_stage={},
 rhythm_r6b::ResearchCapture research=rhythm_r6b::ResearchCapture::disabled) {
 auto stage=[&](const char* value){if(diagnostic_stage)diagnostic_stage(value);};
 stage("fixture_validate");(void)rhythm_r8c::fixture_bytes(requested);const rhythm_r8c::ProbeFixture fixture=requested;
 auto check=[&]{if(abort.is_aborting())throw std::runtime_error("shadow aborted");if(checkpoint)checkpoint();if(abort.is_aborting())throw std::runtime_error("shadow aborted");};
 check();stage("lease_verify_initial");lease.verify_current(stage);stage("lease_verify_initial_complete");
 std::string canonical;
 bool resolved=false;std::size_t count=0;unsigned subsong=0;
 stage("guarded_receipt_entry");auto receipt=rhythm_r8a::guarded_receipt(lease.stream(),fixture.carrier,fixture.channel_mask,[&](const rhythm_r6b::CaptureContract& c,const std::function<void()>& guard){
  stage("receipt_guard_before_canonicalize");guard();stage("lease_verify_before_canonicalize");lease.verify_current(stage);stage("lease_verify_before_canonicalize_complete");
  // The actual physical path is already canonicalized and held by the OS
  // lease. Construct the SDK local protocol spelling without allowing a
  // global filesystem canonicalizer to select another filesystem or alias.
  stage("sdk_path_local_construct");canonical=sdk_path_for_lease(lease.path());
  stage("sdk_path_parse");const auto sdk_local=sdk_local_path(canonical);
  stage("sdk_path_compare");if(!equal_path(lease.path(),sdk_local))throw std::invalid_argument("SDK canonical path mismatch");
  stage("sdk_path_admission_complete");
  stage("lease_verify_before_decoder");lease.verify_current(stage);stage("lease_verify_before_decoder_complete");stage("receipt_guard_before_decoder");guard();
  return rhythm_r6b::capture_synthetic_host_path(canonical.c_str(),c,rhythm_r8c::fixture_bytes(fixture),abort,
   [&](const char* sdk_path,std::size_t actual_count,unsigned actual_subsong){
    stage("decoder_source_identity");lease.verify_sdk(sdk_path,actual_count,actual_subsong);
    resolved=true;count=actual_count;subsong=actual_subsong;
   },guard,diagnostic_stage,research);
 },check,diagnostic_stage);
 stage("receipt_source_revalidation");check();if(!resolved)throw std::runtime_error("missing decoder source");
 stage("receipt_final_source_verification");lease.verify_sdk(canonical,count,subsong);stage("receipt_final_source_verified");check();return receipt;
}
}
