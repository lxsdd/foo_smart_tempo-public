#pragma once
// Synthetic admission and capture boundary. The owner of the stream must
// keep the same read-only file lease alive through both checks and capture.
// This code does not establish a native filesystem lease or handle identity.
#include "fixture_admission.hpp"
#include "rhythm_host_receipt.hpp"
namespace smart_tempo::rhythm_r8a {
using rhythm_r6b::CaptureContract;
using rhythm_r6b::CapturedShadow;
using rhythm_r6b::check_contract;
inline void rewind_carrier(std::istream& in){in.clear();in.seekg(0,std::ios::beg);if(!in)throw std::invalid_argument("fixture is not seekable");}
// Callback runs only after successful admission. It must open the original
// verified carrier and execute the real decoder/capture, never an oracle.
// Do not publish any output inside the callback. A returned string is the
// only result, after second byte verification and complete serialization.
template<class CaptureFn>
std::string guarded_receipt(std::istream& carrier,const FixtureSpec& requested,std::uint64_t channel_mask,CaptureFn&& run,const std::function<void()>& checkpoint={}){
 validate_spec(requested);const FixtureSpec spec=requested;
 auto check=[&]{if(checkpoint)checkpoint();};check();
 if(!channel_mask)throw std::invalid_argument("verified channel mask required");
 CaptureContract c{{spec.rate,spec.channels,channel_mask},spec.frames,spec.pcm_sha256};check_contract(c);
 rewind_carrier(carrier);auto before=admit(carrier,spec,checkpoint);check();
 CapturedShadow result=run(c,checkpoint);check();const auto data=result.snapshot();
 if(!data->eof_observed||data->frames!=before.frames||data->pcm_sha256!=before.pcm_sha256||!rhythm_r6b::same_format(data->format,c.format))throw std::invalid_argument("capture identity mismatch");
 rewind_carrier(carrier);auto after=admit(carrier,spec,checkpoint);check();
 if(before.frames!=after.frames||before.bytes!=after.bytes||before.wav_sha256!=after.wav_sha256||before.pcm_sha256!=after.pcm_sha256)throw std::invalid_argument("fixture changed during capture");
 auto output=rhythm_r6c::host_result_json(result,checkpoint);check();return output;
}
}
