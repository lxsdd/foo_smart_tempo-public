// Isolated synthetic CI source; native SDK/MSVC qualification still required.
// Qualification owns the generated, input-only fixture table and runner.
// Never link this initquit into a normal or Legacy diagnostic build.
#if !defined(_WIN32) || !defined(SMART_TEMPO_CI_ORACLE_PROBE) || !defined(SMART_TEMPO_V3_SYNTHETIC_SHADOW)
#error "isolated synthetic v3 host probe only"
#endif
#if defined(SMART_TEMPO_V3_LEGACY_COMPARATOR)
#if defined(ST3_TRIAL_PHASE) || defined(ST3_PREVIEW_REFINED_CLOCK) || defined(ST3_TRIAL_ONSETS) || defined(ST3_TRIAL_LATE)
#error "Legacy comparator must not compile research front-end flags"
#endif
#else
#if !defined(ST3_TRIAL_PHASE) || ST3_TRIAL_PHASE != 1 || !defined(ST3_PREVIEW_REFINED_CLOCK) || ST3_PREVIEW_REFINED_CLOCK != 1
#error "R01 native preview requires the product phase and refined clock switches"
#endif
#if defined(ST3_TRIAL_ONSETS) || defined(ST3_TRIAL_LATE) || defined(ST3_TRIAL_ROLE_CONTEXT)
#error "R01 native preview forbids experimental onset, late and role overrides"
#endif
#endif
#include "../../src/foo_smart_tempo/stdafx.h"
// Winsock2 must precede the fixture lease's windows.h and all foobar SDK headers.
#include <winsock2.h>
#include "foobar_leased_shadow_candidate.hpp"
#include "shadow_probe_request.hpp"
#include "qualification_fixture_specs.hpp"
#if defined(SMART_TEMPO_V3_LEGACY_COMPARATOR)
#include "../v3_qualification/legacy_comparator_capture.hpp"
#endif
#include <chrono>
#include <optional>
#include <limits>
#include <cstring>
namespace {
using namespace smart_tempo::rhythm_r8c;
namespace qual=smart_tempo::rhythm_v3_qualification;
static_assert(qual::fixture_count>0&&qual::fixture_count<=1000,"synthetic case count");
std::optional<Request> g_request;
UINT_PTR g_timer=0;
OneShot g_once;
std::wstring env(const wchar_t* key){
 wchar_t b[1024]{};auto n=::GetEnvironmentVariableW(key,b,1024);
 if(n>=1024)throw std::invalid_argument("probe environment length");
 return std::wstring(b,n);
}
bool env_present(const wchar_t* key){::SetLastError(ERROR_SUCCESS);wchar_t b[2]{};return ::GetEnvironmentVariableW(key,b,2)!=0||::GetLastError()!=ERROR_ENVVAR_NOT_FOUND;}
// Only the dedicated private runner-created directory is an output target.
// No replacement of an existing result. Runner checks ACL, process identity,
// unexpected files, timeouts and final digest, and owns cleanup.
void publish_at(const std::wstring& final,const std::string& data){
 const auto temporary=final+L".partial";
 if(data.size()>smart_tempo::rhythm_r6c::receipt_byte_limit)throw std::runtime_error("probe receipt size");
 HANDLE h=::CreateFileW(temporary.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
 if(h==INVALID_HANDLE_VALUE)throw std::runtime_error("probe output create");
 bool ok=true;std::size_t offset=0;
 while(offset<data.size()){
  const auto remaining=data.size()-offset;const auto want=static_cast<DWORD>((std::min)(remaining,std::size_t(65536)));
  DWORD written=0;if(!::WriteFile(h,data.data()+offset,want,&written,nullptr)||written!=want){ok=false;break;}offset+=written;
 }
 if(ok&&!::FlushFileBuffers(h))ok=false;
 if(!::CloseHandle(h))ok=false;
 if(ok&&::MoveFileExW(temporary.c_str(),final.c_str(),MOVEFILE_WRITE_THROUGH))return;
 (void)::DeleteFileW(temporary.c_str());throw std::runtime_error("probe output commit");
}
ProbePath path_state(const std::wstring& path){
 const auto attrs=::GetFileAttributesW(path.c_str());
 if(attrs==INVALID_FILE_ATTRIBUTES){
  const auto error=::GetLastError();
  return error==ERROR_FILE_NOT_FOUND?ProbePath::missing:ProbePath::invalid;
 }
 return attrs&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DEVICE)?ProbePath::invalid:ProbePath::regular;
}
// Failure evidence shares the atomic no-replace publisher and the admitted lease.
void publish_failure(const Request& r,smart_tempo::rhythm_r8b::FixtureLease& lease,const char* code)noexcept{
 try{
  lease.verify_current();
  const auto final=receipt_path(r,qual::fixture_count);
  const auto failed=final+L".failed";
  if(path_state(ready_path(r,qual::fixture_count))!=ProbePath::regular||
     path_state(final)!=ProbePath::missing||path_state(final+L".partial")!=ProbePath::missing||
     path_state(failed)!=ProbePath::missing||path_state(failed+L".partial")!=ProbePath::missing)return;
  publish_at(failed,code);
 }catch(...){}
}
void stop_timer()noexcept{if(g_timer){const auto timer=g_timer;g_timer=0;::KillTimer(nullptr,timer);}}
void CALLBACK run(HWND,UINT,UINT_PTR timer,DWORD){
 if(!g_request||!g_timer||timer!=g_timer)return;
 std::optional<Request> failure_request;
 std::optional<smart_tempo::rhythm_r8b::FixtureLease> lease;
 const char* failure_code="fixture_capture_failed";
 auto set_stage=[&](const char* value){
  static constexpr const char* allowed[]={"fixture_spec","fixture_lease_open","fixture_validate","lease_verify_initial","lease_verify_initial_complete","receipt_guard_before_canonicalize","lease_verify_before_canonicalize_complete","lease_verify_before_decoder_complete","receipt_guard_before_decoder","guarded_receipt_entry","admission_spec_validation","admission_initial_checkpoint","admission_header_read","admission_header_validation","admission_payload_read","admission_trailing_data_check","admission_digest_check","receipt_spec_validation","receipt_initial_checkpoint","receipt_channel_mask","receipt_contract_validation","receipt_rewind_before_admission","receipt_admission_before","receipt_admission_before_complete","receipt_capture_callback","receipt_capture_completed","receipt_snapshot","receipt_rewind_after_capture","receipt_admission_after","receipt_admission_after_complete","receipt_identity_check","receipt_fixture_stability_check","receipt_serialize","receipt_serialize_complete", "receipt_final_source_verification","receipt_final_source_verified",
   "lease_verify_before_canonicalize","lease_directory_identity","lease_directory_final_path","leased_file_identity",
   "leased_file_final_path","reopen_leased_path","reopened_file_final_path","reopened_file_identity",
   "reopened_file_identity_read","reopened_volume_compare","reopened_file_index_compare","reopened_file_size_compare","reopened_link_count_compare","reopened_directory_flag_compare","reopened_reparse_flag_compare","reopened_device_flag_compare","reopened_file_type_compare","reopened_device_attribute_compare","reopened_full_identity_guard", "sdk_path_canonicalize","sdk_path_local_construct","sdk_path_local_provider","decoder_file_open","decoder_file_identity","sdk_path_admission","sdk_path_parse","sdk_path_compare","sdk_path_admission_complete","lease_verify_before_decoder",
   "decoder_open","decoder_subsong_before","decoder_source_identity","decoder_initialize","pcm_capture",
   "decoder_subsong_after","receipt_source_revalidation","receipt_publication_failed","legacy_carrier_admission","legacy_decoder_open","legacy_decoder_seek","legacy_decoder_pcm","legacy_decoder_finish","legacy_analyze","legacy_trace_capture"};
  for(const auto* item:allowed)if(std::strcmp(value,item)==0){failure_code=item;return;}
  failure_code="fixture_capture_failed";
 };
 try {
  const auto final=receipt_path(*g_request,qual::fixture_count);
  const auto marker=ready_path(*g_request,qual::fixture_count);
  if(path_state(final+L".failed")!=ProbePath::missing||path_state(final+L".failed.partial")!=ProbePath::missing)throw std::invalid_argument("probe diagnostic output not fresh");
  if(!probe_start(path_state(marker),path_state(final),path_state(final+L".partial")))return;
  stop_timer();
  failure_request=*g_request;
  const auto& r=*failure_request;g_request.reset();
  const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(90);
  auto checkpoint=[&]{if(std::chrono::steady_clock::now()>=deadline)throw std::runtime_error("probe deadline");};
  set_stage("fixture_spec");const ProbeFixture fixture=qual::fixture_spec(r.index);
  checkpoint();set_stage("fixture_lease_open");lease.emplace(r.root,r.index,qual::fixture_count,fixture_bytes(fixture));
  // The actual carrier and directory handles remain held across publication.
  g_once.execute([&]{
   set_stage("fixture_validate");
#if defined(SMART_TEMPO_V3_LEGACY_COMPARATOR)
   return smart_tempo::legacy_comparator::capture(*lease,fixture,fb2k::noAbort,checkpoint,set_stage);
#else
   // The generated input-only fixture table reserves indices 0..11 for
   // the frozen original protocol. Research is limited to the music slots.
   const auto research=r.index>=12?smart_tempo::rhythm_r6b::ResearchCapture::enabled:smart_tempo::rhythm_r6b::ResearchCapture::disabled;
   return smart_tempo::rhythm_r8b::capture_leased_fixture(*lease,fixture,fb2k::noAbort,checkpoint,set_stage,research);
#endif
  },[&](const std::string& complete){
   set_stage("receipt_publication_failed");lease->verify_current();checkpoint();
#if defined(SMART_TEMPO_V3_LEGACY_COMPARATOR)
   publish_at(final,complete);
#else
   // The actual compiled probe, not the runner's command-line label,
   // attests the front-end of this immutable synthetic capture.
   if(complete.size()<3||complete.front()!='{'||complete[complete.size()-2]!='}'||complete.back()!='\n')
    throw std::invalid_argument("R01 host receipt object");
   std::string tagged="{\"frontend_arm\":\"R01_REFINED_CLOCK\",";
   tagged.append(complete,1,std::string::npos);
   publish_at(final,tagged);
#endif
  });
  FB2K_console_formatter()<<"SMART_TEMPO_V3_PROBE_RECEIPT_WRITTEN";
 }catch(const std::exception& e){
  stop_timer();g_request.reset();
  const char* safe_code=std::strcmp(e.what(),"probe deadline")==0?"analysis_budget_exhausted":failure_code;
  if(failure_request&&lease)publish_failure(*failure_request,*lease,safe_code);
  FB2K_console_formatter()<<"SMART_TEMPO_V3_PROBE_FAILED";
 }catch(...){stop_timer();g_request.reset();if(failure_request&&lease)publish_failure(*failure_request,*lease,failure_code);FB2K_console_formatter()<<"SMART_TEMPO_V3_PROBE_FAILED";}
}
class v3_shadow_probe:public initquit {
public:
 void on_init()override{
  try {
   auto opt=env(L"SMART_TEMPO_V3_PROBE");if(opt.empty())return;
   g_request=request(env(L"GITHUB_ACTIONS"),opt,env(L"RUNNER_TEMP"),env(L"SMART_TEMPO_V3_TOKEN"),env(L"SMART_TEMPO_V3_INDEX"),env_present(L"SMART_TEMPO_CI_FIXTURE"),qual::fixture_count);
   if(!g_request)return;
   g_timer=::SetTimer(nullptr,0,750,&run);
   if(!g_timer){g_request.reset();throw std::runtime_error("probe timer");}
  }catch(...){FB2K_console_formatter()<<"SMART_TEMPO_V3_PROBE_FAILED";}
 }
 void on_quit()override{stop_timer();g_request.reset();}
};
static initquit_factory_t<v3_shadow_probe> g_v3_shadow_probe;
}
