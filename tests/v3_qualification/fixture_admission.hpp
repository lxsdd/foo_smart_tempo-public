#pragma once
// Strict synthetic PCM16 carrier admission. No decoder or metadata API.
// A byte stream is not proof of path safety. Native caller must retain a
// read-only file lease and verify the actual SDK handle independently.
#include "pcm_digest.hpp"
#include <algorithm>
#include <istream>
#include <functional>
#include <vector>
#include <utility>
namespace smart_tempo::rhythm_r8a {
using rhythm_r6b::Sha256;
using rhythm_r6b::update_pcm;
struct FixtureSpec {
 unsigned rate, channels; std::uint64_t frames;
 std::string wav_sha256, pcm_sha256;
};
struct Admission {std::uint64_t frames, bytes; std::string wav_sha256, pcm_sha256;};
inline bool hash_ok(const std::string& x){return x.size()==64&&x.find_first_not_of("0123456789abcdef")==std::string::npos;}
inline unsigned u16(const unsigned char* x){return unsigned(x[0])|(unsigned(x[1])<<8);}
inline std::uint32_t u32(const unsigned char* x){return u16(x)|(std::uint32_t(u16(x+2))<<16);}
inline void validate_spec(const FixtureSpec& s){
 // Bounded synthetic admission only; not a production track-length limit.
 if(s.rate<8000||s.rate>192000||s.channels<1||s.channels>8||!s.frames||s.frames>std::uint64_t(s.rate)*600||s.frames>(std::numeric_limits<std::uint32_t>::max()-36u)/(2u*s.channels)||!hash_ok(s.wav_sha256)||!hash_ok(s.pcm_sha256))throw std::invalid_argument("fixture contract");
}
inline Admission admit(std::istream& in,const FixtureSpec& requested,const std::function<void()>& checkpoint={},const std::function<void(const char*)>& diagnostic_stage={},const std::function<void(const float*,std::size_t)>& observe_pcm={}){
 auto stage=[&](const char* value){if(diagnostic_stage)diagnostic_stage(value);};
 stage("admission_spec_validation");validate_spec(requested);const FixtureSpec s=requested;auto check=[&]{if(checkpoint)checkpoint();};stage("admission_initial_checkpoint");check();
 Sha256 file,pcm; unsigned char h[44];
 auto read=[&](unsigned char* p,std::size_t n){check();if(!in.read(reinterpret_cast<char*>(p),static_cast<std::streamsize>(n)))throw std::invalid_argument("fixture truncated or read error");file.update(p,n);};
 stage("admission_header_read");read(h,sizeof h);stage("admission_header_validation");const auto bytes=s.frames*2u*s.channels;
 if(std::memcmp(h,"RIFF",4)||std::memcmp(h+8,"WAVEfmt ",8)||u32(h+16)!=16||u16(h+20)!=1||u16(h+22)!=s.channels||u32(h+24)!=s.rate||u32(h+28)!=s.rate*2u*s.channels||u16(h+32)!=2u*s.channels||u16(h+34)!=16||std::memcmp(h+36,"data",4)||u32(h+40)!=bytes||u32(h+4)!=bytes+36)throw std::invalid_argument("fixture WAV layout/extent");
 std::vector<unsigned char> raw(4096u*2u*s.channels);std::vector<float> converted(4096u*s.channels);
 for(std::uint64_t pos=0;pos<s.frames;){stage("admission_payload_read");auto n=static_cast<std::size_t>(std::min<std::uint64_t>(4096,s.frames-pos));read(raw.data(),n*2*s.channels);for(std::size_t i=0;i<n*s.channels;++i){int v=int(u16(raw.data()+2*i));if(v>=32768)v-=65536;converted[i]=float(v)/32768;}update_pcm(pcm,converted.data(),n*s.channels);if(observe_pcm)observe_pcm(converted.data(),n*s.channels);pos+=n;}
 stage("admission_trailing_data_check");check();if(in.peek()!=std::char_traits<char>::eof()||in.bad()||!in.eof())throw std::invalid_argument("fixture trailing data or read error");
 stage("admission_digest_check");auto fh=file.finish(),ph=pcm.finish();if(fh!=s.wav_sha256||ph!=s.pcm_sha256)throw std::invalid_argument("fixture digest mismatch");check();return {s.frames,bytes+44,std::move(fh),std::move(ph)};
}
// Qualification-only integrity snapshot, never an analyzer input. No arbitrary
// stream seeks: the physical LeaseBuffer supports rewind to zero only.
// Return the collected samples only after the SAME sequential admission pass
// has verified the full WAV and canonical PCM digests and explicit EOF.
struct AdmittedPcm {Admission admission;std::vector<float> samples;};
inline AdmittedPcm admit_pcm(std::istream& in,const FixtureSpec& spec,const std::function<void()>& checkpoint={},const std::function<void(const char*)>& diagnostic_stage={}){
 validate_spec(spec);std::vector<float> samples;
 const auto count=spec.frames*spec.channels;
 if(count>samples.max_size())throw std::invalid_argument("fixture PCM snapshot extent");
 in.clear();in.seekg(0,std::ios::beg);if(!in)throw std::invalid_argument("fixture rewind failed");
 samples.reserve(static_cast<std::size_t>(count));
 auto admitted=admit(in,spec,checkpoint,diagnostic_stage,[&](const float* data,std::size_t size){
  if(size>count-samples.size())throw std::invalid_argument("fixture PCM snapshot overflow");
  samples.insert(samples.end(),data,data+size);
 });
 if(samples.size()!=count)throw std::invalid_argument("fixture PCM snapshot incomplete");
 return {std::move(admitted),std::move(samples)};
}
}
