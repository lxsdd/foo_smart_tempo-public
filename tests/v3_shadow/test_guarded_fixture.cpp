#include "fixture_guarded_capture.hpp"
#include <iostream>
#include <sstream>
using namespace smart_tempo::rhythm_r8a;
namespace r6=smart_tempo::rhythm_r6b;
int main(){unsigned n=0;auto ck=[&](bool v,const char* s){if(!v)throw std::runtime_error(s);++n;std::cout<<"PASS "<<s<<'\n';};auto reject=[&](auto f,const char* s){bool failed=false;try{f();}catch(const std::exception&){failed=true;}ck(failed,s);};
 std::vector<float> pcm(48000,0.f);for(std::size_t i=1600;i<pcm.size();i+=4000)pcm[i]=.5f;
 std::string wav="RIFF";auto w32=[&](unsigned x){for(unsigned j=0;j<4;++j)wav+=char((x>>(j*8))&255);};auto w16=[&](unsigned x){for(unsigned j=0;j<2;++j)wav+=char((x>>(j*8))&255);};w32(36+pcm.size()*2);wav+="WAVEfmt ";w32(16);w16(1);w16(1);w32(8000);w32(16000);w16(2);w16(16);wav+="data";w32(pcm.size()*2);for(auto x:pcm)w16(unsigned(x*32768));Sha256 h,p;h.update(wav.data(),wav.size());update_pcm(p,pcm.data(),pcm.size());FixtureSpec spec{8000,1,pcm.size(),h.finish(),p.finish()};
 std::stringstream carrier(wav);unsigned opened=0;auto capture=[&](const CaptureContract& c,const std::function<void()>& check){++opened;std::size_t pos=0;return r6::capture([&]()->r6::Block<float>{if(pos==pcm.size())return {r6::PullKind::eof,{},nullptr,0};auto k=std::min<std::size_t>(997,pcm.size()-pos);auto ptr=pcm.data()+pos;pos+=k;return {r6::PullKind::data,c.format,ptr,k};},c,check);};
 auto output=guarded_receipt(carrier,spec,4,capture);ck(opened==1&&!output.empty()&&output.find(spec.pcm_sha256)!=std::string::npos,"actual capture and serialization");ck(guarded_receipt(carrier,spec,4,capture)==output&&opened==2,"rewind and identical result");
 auto bad=spec;bad.wav_sha256=std::string(64,'0');reject([&]{guarded_receipt(carrier,bad,4,capture);},"wrong carrier digest");ck(opened==2,"no decoder opened on failed admission");bad=spec;bad.pcm_sha256=std::string(64,'0');reject([&]{guarded_receipt(carrier,bad,4,capture);},"wrong PCM digest before decode");ck(opened==2,"no decoder opened on failed PCM");reject([&]{guarded_receipt(carrier,spec,0,capture);},"unknown channel mask rejected");reject([&]{guarded_receipt(carrier,spec,3,capture);},"invalid channel mask rejected");ck(opened==2,"no decoder opened with invalid channel mask");
 reject([&]{guarded_receipt(carrier,spec,4,capture,[]{throw std::runtime_error("abort");});},"cancel before admission");ck(opened==2,"no decoder opened after cancellation");
 reject([&]{guarded_receipt(carrier,spec,4,[&](const auto&,const auto&)->CapturedShadow{throw std::runtime_error("decode");});},"decoder failure yields no record");
 reject([&]{guarded_receipt(carrier,spec,4,[&](const auto& c,const auto& check){auto x=capture(c,check);auto consumed=std::move(x);(void)consumed;return x;});},"moved-from capture cannot be published");
 reject([&]{guarded_receipt(carrier,spec,4,[&](const auto& c,const auto& check){auto other=c;other.format.channel_mask=1;return capture(other,check);});},"capture format substitution rejected");
 reject([&]{guarded_receipt(carrier,spec,4,[&](const auto& c,const auto& check){auto other=c;auto changed=pcm;changed[0]=.25f;Sha256 hash;update_pcm(hash,changed.data(),changed.size());other.expected_pcm_sha256=hash.finish();bool sent=false;return r6::capture([&]()->r6::Block<float>{if(sent)return {r6::PullKind::eof,{},nullptr,0};sent=true;return {r6::PullKind::data,other.format,changed.data(),changed.size()};},other,check);});},"capture PCM substitution rejected");
 reject([&]{guarded_receipt(carrier,spec,4,[&](const auto& c,const auto& check){auto x=capture(c,check);auto mutated=wav;mutated[44]^=1;carrier.str(mutated);return x;});},"same size carrier mutation after decoder rejected");carrier.str(wav);
 reject([&]{guarded_receipt(carrier,spec,4,[&](const auto& c,const auto& check){auto x=capture(c,check);carrier.str(wav+"x");return x;});},"appended carrier after decoder rejected");carrier.str(wav);
 bool done=false;reject([&]{guarded_receipt(carrier,spec,4,[&](const auto& c,const auto& check){auto x=capture(c,check);done=true;return x;},[&]{if(done)throw std::runtime_error("abort");});},"abort after capture before publication");
 // Freeze the whole guarded transaction before the first callback.
 const unsigned before=opened;
 for(bool pcm_hash:{false,true}){auto requested=spec;if(pcm_hash)requested.pcm_sha256=std::string(64,'0');else requested.wav_sha256=std::string(64,'0');
  reject([&]{(void)guarded_receipt(carrier,requested,4,capture,[&]{requested=spec;});},"guard callback cannot replace original mismatching digest");
 }
 ck(opened==before,"no capture after attempted admission rebind");
 auto malformed=spec;malformed.channels=0;unsigned callbacks=0;
 reject([&]{(void)guarded_receipt(carrier,malformed,4,capture,[&]{++callbacks;malformed=spec;});},"malformed admission cannot be repaired by callback");
 ck(callbacks==0&&opened==before,"malformed admission rejected before external code");
 auto requested=spec;
 auto pinned=guarded_receipt(carrier,requested,4,capture,[&]{requested.wav_sha256=std::string(64,'f');requested.pcm_sha256=std::string(64,'f');});
 ck(pinned==output&&opened==before+1,"original valid contract survives callback edits");
 requested=spec;
 auto late=guarded_receipt(carrier,requested,4,[&](const auto& c,const auto& check){auto x=capture(c,check);requested.frames++;return x;});
 ck(late==output&&opened==before+2,"second carrier check retains original admitted extent");
 std::cout<<"TOTAL "<<n<<"/"<<n<<'\n';}
