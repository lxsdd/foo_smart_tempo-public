#pragma once
// Qualification-only adapter. No metadb handle, playlist loader or input helper.
// The active physical lease owns the admitted carrier until atomic publication.
#if !defined(_WIN32) || !defined(SMART_TEMPO_CI_ORACLE_PROBE) || !defined(SMART_TEMPO_V3_SYNTHETIC_SHADOW) || !defined(SMART_TEMPO_V3_LEGACY_COMPARATOR)
#error "isolated legacy comparator only"
#endif
#include "../v3_shadow/windows_fixture_lease.hpp"
#include "../v3_shadow/probe_fixture_contract.hpp"
#include "sdk_leased_path.hpp"
#include "foobar2000/SDK/foobar2000.h"
#include <cmath>
#include <functional>
#include <limits>
#include <vector>
namespace smart_tempo::legacy_comparator {
struct SdkWindow {std::uint64_t start_frame,returned_frames=0,blocks=0;};
struct Context {
 rhythm_r8b::FixtureLease& lease;
 const rhythm_r8c::ProbeFixture fixture;
 const std::function<void()> checkpoint;
 const std::function<void(const char*)> diagnostic;
 std::vector<float> pcm;
 std::string trace;
 std::uint64_t decoded=0, seeks=0;
 std::vector<SdkWindow> windows;
 unsigned reject_line=0;
 bool opened=false,finished=false;
 void check()const{if(checkpoint)checkpoint();}
 void stage(const char* code)const{if(diagnostic)diagnostic(code);check();}
 Context(rhythm_r8b::FixtureLease& l,const rhythm_r8c::ProbeFixture& f,
         std::function<void()> cp,std::function<void(const char*)> diag)
   :lease(l),fixture(f),checkpoint(std::move(cp)),diagnostic(std::move(diag)) {
  stage("legacy_carrier_admission");lease.verify_current();
  auto& in=lease.stream();
  rhythm_r8a::rewind_carrier(in);
  const auto admitted=rhythm_r8a::admit(in,fixture.carrier,checkpoint);
  if(admitted.bytes!=rhythm_r8c::fixture_bytes(fixture))throw std::invalid_argument("legacy carrier extent");
  // Actual verified carrier samples, used ONLY as a decoder integrity check.
  // Never passed to the analyzer, candidate logic or scorecard as an oracle.
  rhythm_r8a::rewind_carrier(in);in.seekg(44,std::ios::beg);
  const auto n=fixture.carrier.frames*fixture.carrier.channels;
  pcm.resize(static_cast<std::size_t>(n));
  std::vector<unsigned char> bytes(8192);
  for(std::size_t pos=0;pos<pcm.size();){
   check();const auto count=(std::min)(std::size_t(4096),pcm.size()-pos);
   if(!in.read(reinterpret_cast<char*>(bytes.data()),static_cast<std::streamsize>(count*2)))throw std::invalid_argument("legacy carrier sample read");
   for(std::size_t i=0;i<count;++i){int v=int(rhythm_r8a::u16(bytes.data()+2*i));if(v>=32768)v-=65536;pcm[pos+i]=float(v)/32768.0f;}
   pos+=count;
  }
  lease.verify_current();check();
 }
};
inline thread_local Context* active=nullptr;
class Scope final {
public:
 explicit Scope(Context& c){if(active)throw std::logic_error("nested legacy comparator");active=&c;}
 ~Scope(){active=nullptr;}
 Scope(const Scope&)=delete;Scope& operator=(const Scope&)=delete;
};
inline Context& current(){if(!active)throw std::logic_error("legacy comparator not admitted");return *active;}
inline std::wstring permitted_fixture(){
 if(!active)return {};
 active->check();active->lease.verify_current();return active->lease.path();
}
inline bool reject_trace(const std::wstring& path,unsigned line){
 if(active&&path==active->lease.path()){active->reject_line=line;active->trace.clear();}
 return false;
}
inline bool store_trace(const std::wstring& path,std::string data){
 if(!active||path!=active->lease.path()||active->reject_line||!active->trace.empty()||
    data.empty()||data.size()>2*1024*1024||data.back()!='\n')return false;
 active->lease.verify_current();active->check();active->trace=std::move(data);return true;
}
class ReadOnlyInput final {
 service_ptr_t<input_decoder> decoder_;
 std::string path_;
 std::uint64_t pos_=0;
 double length_=0;
 Context* ctx_=nullptr;
 void verify(){
  if(!ctx_||!decoder_.is_valid())throw std::logic_error("legacy decoder missing");
  const auto subsong=rhythm_r8b::admit_decoder_subsong(*decoder_.get_ptr());
  ctx_->lease.verify_sdk(path_,subsong.count,subsong.id);
 }
public:
 void open(abort_callback& abort){
  auto& ctx=current();if(ctx.opened)throw std::logic_error("legacy decoder already opened");
  ctx_=&ctx;ctx.stage("legacy_decoder_open");ctx.lease.verify_current();
  path_=rhythm_r8b::sdk_path_for_lease(ctx.lease.path());
  auto local=filesystem::getLocalFS();auto selected=filesystem::get(path_.c_str());
  pfc::string8 native;
  if(!local.is_valid()||!selected.is_valid()||local.get_ptr()!=selected.get_ptr()||
     !local->is_our_path(path_.c_str())||
     !foobar2000_io::extract_native_path(path_.c_str(),native)||
     !rhythm_r8b::equal_path(rhythm_r8b::sdk_local_path(path_),rhythm_r8b::sdk_local_path(native.get_ptr())))
   throw std::invalid_argument("legacy local provider mismatch");
  service_ptr_t<file> source;
  local->open(source,path_.c_str(),filesystem::open_mode_read,abort);
  if(!source.is_valid()||source->is_remote()||
     source->get_size(abort)!=rhythm_r8c::fixture_bytes(ctx.fixture)||source->get_position(abort)!=0)
   throw std::invalid_argument("legacy SDK carrier extent");
  input_entry::g_open_for_decoding(decoder_,source,path_.c_str(),abort,false);
  verify();
  file_info_impl info;decoder_->get_info(0,info,abort);length_=info.get_length();
  const double expected=double(ctx.fixture.carrier.frames)/ctx.fixture.carrier.rate;
  if(!std::isfinite(length_)||std::abs(length_-expected)>1.0/ctx.fixture.carrier.rate)
   throw std::invalid_argument("legacy SDK duration mismatch");
  // Identical initialize flags to frozen input_helper caller.
  decoder_->initialize(0,0,abort);verify();ctx.opened=true;ctx.check();
 }
 bool is_open()const{return decoder_.is_valid()&&ctx_&&ctx_->opened;}
 double length()const{if(!is_open())throw std::logic_error("legacy decoder not open");return length_;}
 bool can_seek(){return is_open()&&decoder_->can_seek();}
 void seek(double seconds,abort_callback& abort){
  ctx_->stage("legacy_decoder_seek");
  if(!std::isfinite(seconds)||seconds<0||seconds>length_||!can_seek()||ctx_->seeks>=128)
   throw std::invalid_argument("legacy seek contract");
  const auto frame=std::llround(seconds*ctx_->fixture.carrier.rate);
  if(frame<0||static_cast<std::uint64_t>(frame)>ctx_->fixture.carrier.frames)throw std::invalid_argument("legacy seek extent");
  if((!ctx_->windows.empty()&&!ctx_->windows.back().blocks)||ctx_->windows.size()>=128)
   throw std::invalid_argument("legacy SDK empty or excessive window");
  decoder_->seek(seconds,abort);pos_=static_cast<std::uint64_t>(frame);++ctx_->seeks;
  ctx_->windows.push_back({pos_,0,0});ctx_->check();
 }
 bool run(audio_chunk& chunk,abort_callback& abort){
  ctx_->stage("legacy_decoder_pcm");
  const auto& spec=ctx_->fixture.carrier;
  if(!decoder_->run(chunk,abort)){if(pos_!=spec.frames)throw std::invalid_argument("legacy premature EOF");return false;}
  const auto n=chunk.get_sample_count();
  if(!n||!chunk.get_data()||chunk.get_srate()!=spec.rate||chunk.get_channels()!=spec.channels||
     chunk.get_channel_config()!=ctx_->fixture.channel_mask||n>spec.frames-pos_||
     ctx_->decoded>128u*spec.frames-n)throw std::invalid_argument("legacy SDK PCM extent or format");
  for(std::size_t i=0;i<n*spec.channels;++i){
   if((i&4095u)==0)ctx_->check();
   if(static_cast<double>(chunk.get_data()[i])!=static_cast<double>(ctx_->pcm[static_cast<std::size_t>(pos_*spec.channels)+i]))
    throw std::invalid_argument("legacy SDK PCM sample/seek mismatch");
  }
  if(ctx_->windows.empty())ctx_->windows.push_back({pos_,0,0});
  auto& w=ctx_->windows.back();w.returned_frames+=n;++w.blocks;
  pos_+=n;ctx_->decoded+=n;ctx_->check();return true;
 }
 void finish(){
  ctx_->stage("legacy_decoder_finish");verify();
  if(!ctx_->decoded||!ctx_->opened||ctx_->finished||ctx_->windows.empty()||!ctx_->windows.back().blocks)
   throw std::invalid_argument("legacy decode incomplete");
  ctx_->finished=true;ctx_->check();
 }
};
}
