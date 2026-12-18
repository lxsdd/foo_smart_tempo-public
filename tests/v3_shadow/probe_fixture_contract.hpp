#pragma once
// Qualification supplies the immutable input-only table at build time.
// No label, reference BPM or filename enters the analysis contract.
#include "fixture_guarded_capture.hpp"
namespace smart_tempo::rhythm_r8c {
struct ProbeFixture { rhythm_r8a::FixtureSpec carrier; std::uint64_t channel_mask; };
inline std::uint64_t fixture_bytes(const ProbeFixture& f){
 const auto& s=f.carrier;rhythm_r8a::validate_spec(s);
 if(!f.channel_mask)throw std::invalid_argument("verified channel mask required");
 rhythm_r6b::check_contract({{s.rate,s.channels,f.channel_mask},s.frames,s.pcm_sha256});
 return 44u+s.frames*2u*s.channels;
}
}
