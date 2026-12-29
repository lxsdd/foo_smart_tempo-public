#include "probe_fixture_contract.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r8c;
int main(){unsigned n=0;auto ck=[&](bool v,const char* s){if(!v)throw std::runtime_error(s);++n;std::cout<<"PASS "<<s<<'\n';};
 const std::string hash(64,'a');const ProbeFixture a{{16000,1,16000,hash,hash},4};
 ck(fixture_bytes(a)==32044,"mono extent");auto b=a;b.carrier.channels=2;b.channel_mask=3;ck(fixture_bytes(b)==64044,"stereo extent");
 auto reject=[&](ProbeFixture x,const char* s){bool failed=false;try{(void)fixture_bytes(x);}catch(const std::invalid_argument&){failed=true;}ck(failed,s);};
 b=a;b.channel_mask=0;reject(b,"unknown layout");b=a;b.channel_mask=3;reject(b,"layout cardinality");b=a;b.carrier.channels=2;reject(b,"channel mismatch");b=a;b.carrier.frames=0;reject(b,"empty carrier");b=a;b.carrier.frames=std::numeric_limits<std::uint64_t>::max();reject(b,"overflow extent");b=a;b.carrier.rate=7999;reject(b,"unsupported rate");b=a;b.carrier.wav_sha256="bad";reject(b,"bad WAV digest");b=a;b.carrier.pcm_sha256=std::string(64,'A');reject(b,"bad PCM digest");b=a;b.carrier.frames=16000ull*600+1;reject(b,"fixture length budget");
 std::cout<<"TOTAL "<<n<<"/"<<n<<'\n';}
