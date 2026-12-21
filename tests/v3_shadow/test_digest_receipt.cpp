#include "fixture_admission.hpp"
#include "rhythm_receipt_buffer.hpp"
#include <iostream>
#include <iomanip>
#include <sstream>
#include <locale>
#include <vector>
using namespace smart_tempo::rhythm_r6b;
using namespace smart_tempo::rhythm_r6c;
unsigned passed=0;
void check(bool v,const char* name){if(!v)throw std::runtime_error(name);++passed;}
template<class F> void reject(F f,const char* name){bool rejected=false;try{f();}catch(const std::exception&){rejected=true;}check(rejected,name);}
int main(){try{
 // Independent SHA-256 reference digests of little-endian binary32 bytes.
 struct Case{std::size_t n;const char* sha;};
 const Case cases[]={
 {0,"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
 {1,"c68830a25204a09f8e77aada6bc5807f607cccaaa0ebb2a7122d317584478a8b"},
 {13,"67b024b147a07a3ca0bec13710db0df2e54055f38a733ce4bd7202f863427e05"},
 {14,"175f0e1628fe67b7b4cbf34100281690a96ab875f8fe170341718cad9c0b47a0"},
 {15,"09a19b42db73aa861906ec233a3d08d47dc686b6bf64e0ffabef24d5e73017d5"},
 {16,"f27d009fe2c6b3a6ce9ab947a625b66c5ba2873f5c397c9fda2b04e5701362ab"},
 {17,"a86abf23a36214dc15a861311a782f221e3a6edacfb03e48403f3cc6a0bee055"},
 {1023,"e2484fdeda96d8d3dd1c03e6f965e946b66c482547d6b7f0710f3ff3988e8be0"},
 {1024,"751be7838511d92462775fccfc75e3027ee1b74a4bd0f323d14d94f3085e3a6a"},
 {1025,"9c5560d9f04e1c81a4f8a7255cfcfe52531183250e7ffb9648af72c6ba30bb69"},
 {4096,"d949380feacc629523217fe14bed95b9f6ee932e750d0d3622302f6cabc02ce6"},
 {32769,"be264081e204eee71230f65322da1ec2cfc1a4aebaabb2fee3e2caec1e0290a5"}};
 for(auto c:cases){std::vector<float> p(c.n);for(std::size_t i=0;i<c.n;++i)p[i]=float(int((i*7919)%65536)-32768)/32768;
  for(std::size_t step:{1u,17u,1024u,4097u,32769u}){Sha256 h;update_pcm(h,nullptr,0);for(std::size_t i=0;i<p.size();){auto n=(std::min)(step,p.size()-i);update_pcm(h,p.data()+i,n);i+=n;}check(h.finish()==c.sha,"independent PCM digest and chunk parity");}
 }
 float special[]={0.f,-0.f,1.f,-1.f,std::numeric_limits<float>::denorm_min()};Sha256 signs;update_pcm(signs,special,5);check(signs.finish()=="10f41cf2533efcf97c209a815762fbc8b6aa57299c67c2790fda1b45e1cb7d85","signed zero and subnormal preserved");
 Sha256 empty;check(empty.finish()==cases[0].sha,"empty SHA");reject([&]{update_pcm(empty,nullptr,0);},"closed PCM digest rejects empty update");
 Sha256 abc;abc.update("a",1);abc.update("bc",2);check(abc.finish()=="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad","raw SHA abc");
 Sha256 million;std::string a(1000000,'a');million.update(a.data(),a.size());check(million.finish()=="cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0","raw SHA million a");
 for(float bad:{2.f,-2.f,std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN()}){Sha256 h;h.update("abc",3);std::vector<float> p(2050,.5f);p.back()=bad;reject([&]{update_pcm(h,p.data(),p.size());},"invalid late PCM sample rejected");check(h.finish()=="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad","invalid entire block leaves existing digest unchanged");}
 Sha256 h;reject([&]{update_pcm(h,special,std::numeric_limits<std::size_t>::max()/4+1);},"PCM byte count overflow before dereference");reject([&]{update_pcm(h,nullptr,1);},"null PCM rejected");check(h.finish()==cases[0].sha,"invalid extents leave digest empty");
 // Real PCM16 carrier input crosses the original 4096-frame admission
 // block boundary. The hashes come from an independent byte-level reference.
 using smart_tempo::rhythm_r8a::FixtureSpec;
 using smart_tempo::rhythm_r8a::admit;
 constexpr unsigned frames=4101,channels=2,rate=16000;
 std::string wav="RIFF";
 auto word=[&](unsigned x,unsigned n){for(unsigned j=0;j<n;++j)wav+=char((x>>(8*j))&255);};
 word(36+frames*channels*2,4);wav+="WAVEfmt ";word(16,4);word(1,2);word(channels,2);word(rate,4);word(rate*channels*2,4);word(channels*2,2);word(16,2);wav+="data";word(frames*channels*2,4);
 for(unsigned i=0;i<frames*channels;++i)word(unsigned(int((i*7919)%65536)-32768),2);
 const FixtureSpec spec{rate,channels,frames,"fdb283e06e1ffb63fb3002b36026ca055b819f366e1de43d2b55b976a6ae4885","99cdd60966a64379ba5f00da34b9ae190a9005e344b407edf025b818d416a2e2"};
 std::istringstream input(wav);auto admitted=admit(input,spec);check(admitted.frames==frames&&admitted.bytes==wav.size()&&admitted.wav_sha256==spec.wav_sha256&&admitted.pcm_sha256==spec.pcm_sha256,"actual stereo PCM16 fixture matches independent carrier and PCM hashes");
 auto changed=wav;changed.back()^=1;std::istringstream mutated(changed);reject([&]{(void)admit(mutated,spec);},"changed last carrier sample rejected");
 std::istringstream truncated(wav.substr(0,wav.size()-1));reject([&]{(void)admit(truncated,spec);},"truncated carrier rejected");
 std::istringstream appended(wav+"x");reject([&]{(void)admit(appended,spec);},"appended carrier rejected");
 std::istringstream cancelled(wav);unsigned admission_checks=0;reject([&]{(void)admit(cancelled,spec,[&]{if(++admission_checks==4)throw std::runtime_error("abort");});},"carrier cancellation remains fail closed");
 // The buffer preserves standard stream formatting, including locale and
 // precision, without depending on the analysis engine or the host SDK.
 auto render=[](std::ostream& o){o.imbue(std::locale::classic());o<<std::setprecision(17)<<"{\"a\":[";for(int i=0;i<20000;++i){if(i)o<<',';o<<double(i)/7;}o<<"]}\n";};
 std::ostringstream ref;render(ref);const auto want=ref.str();unsigned checks=0;
 ReceiptBuffer out(want.size(),[&]{++checks;});render(out.stream());check(out.finish()==want,"formatted JSON byte parity at exact limit");check(checks==(want.size()+65535)/65536+1,"bounded serialization checkpoints");reject([&]{(void)out.finish();},"second finish rejected");
 ReceiptBuffer short_limit(want.size()-1);reject([&]{render(short_limit.stream());},"one-byte budget overrun rejected");short_limit.stream().clear();reject([&]{(void)short_limit.finish();},"clearing stream cannot publish partial result");
 ReceiptBuffer bulk(16);bulk.stream().write("0123456789abcdef",16);check(bulk.finish()=="0123456789abcdef","bulk exact limit");
 ReceiptBuffer too_big(16);reject([&]{too_big.stream().write("0123456789abcdefg",17);},"bulk budget enforced");too_big.stream().clear();reject([&]{(void)too_big.finish();},"overrun poisons bulk stream");
 reject([]{ReceiptBuffer x(0);},"zero budget rejected");reject([]{ReceiptBuffer x(receipt_byte_limit+1);},"cannot enlarge native budget");
 unsigned calls=0;ReceiptBuffer abort(200000,[&]{if(++calls==2)throw std::runtime_error("abort");});std::string data(150000,'a');reject([&]{abort.stream().write(data.data(),static_cast<std::streamsize>(data.size()));},"abort between serialized chunks");abort.stream().clear();reject([&]{(void)abort.finish();},"abort cannot publish a partial receipt");
 calls=0;ReceiptBuffer final_abort(10,[&]{if(++calls==2)throw std::runtime_error("abort");});final_abort.stream()<<"x";reject([&]{(void)final_abort.finish();},"abort before final delivery");reject([&]{(void)final_abort.finish();},"final abort consumes buffer");
 ReceiptBuffer state(10);state.stream()<<"x";try{state.stream().setstate(std::ios::badbit);}catch(const std::exception&){}reject([&]{(void)state.finish();},"bad stream cannot publish");
 std::cout<<"TOTAL "<<passed<<" PASS\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
