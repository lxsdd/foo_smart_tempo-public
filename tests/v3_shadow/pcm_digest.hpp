#pragma once
// Portable SHA-256, canonical normalized float32 PCM fingerprint. No metadata.
#include <array>
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <stdexcept>
#include <string>
#include <cmath>
namespace smart_tempo::rhythm_r6b {
class Sha256 {
 using U=std::uint32_t;
 std::array<U,8> h_{0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
 std::array<unsigned char,64> b_{}; std::size_t used_=0; std::uint64_t total_=0; bool closed_=false;
 static U rotr(U x,unsigned n){return (x>>n)|(x<<(32-n));}
 void block(){
  static constexpr U k[]={0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
  U w[64]{};for(unsigned i=0;i<16;++i)for(unsigned j=0;j<4;++j)w[i]=(w[i]<<8)|b_[4*i+j];
  for(unsigned i=16;i<64;++i){U a=w[i-15],b=w[i-2];w[i]=w[i-16]+(rotr(a,7)^rotr(a,18)^(a>>3))+w[i-7]+(rotr(b,17)^rotr(b,19)^(b>>10));}
  U a=h_[0],b=h_[1],c=h_[2],d=h_[3],e=h_[4],f=h_[5],g=h_[6],h=h_[7];
  for(unsigned i=0;i<64;++i){U t1=h+(rotr(e,6)^rotr(e,11)^rotr(e,25))+((e&f)^(~e&g))+k[i]+w[i];U t2=(rotr(a,2)^rotr(a,13)^rotr(a,22))+((a&b)^(a&c)^(b&c));h=g;g=f;f=e;e=d+t1;d=c;c=b;b=a;a=t1+t2;}
  h_[0]+=a;h_[1]+=b;h_[2]+=c;h_[3]+=d;h_[4]+=e;h_[5]+=f;h_[6]+=g;h_[7]+=h;
 }
 void put(unsigned char v){b_[used_++]=v;if(used_==64){block();used_=0;}}
public:
 void check_update_size(std::size_t n)const{if(closed_||n>std::numeric_limits<std::uint64_t>::max()/8-total_)throw std::invalid_argument("digest input");}
 void update(const void* data,std::size_t n){check_update_size(n);if(!data&&n)throw std::invalid_argument("digest input");auto p=static_cast<const unsigned char*>(data);total_+=n;
  while(n){const auto take=(std::min)(n,b_.size()-used_);std::memcpy(b_.data()+used_,p,take);used_+=take;p+=take;n-=take;if(used_==b_.size()){block();used_=0;}}
 }
 std::string finish(){if(closed_)throw std::logic_error("digest closed");closed_=true;auto bits=total_*8;put(0x80);while(used_!=56)put(0);for(int i=7;i>=0;--i)put(static_cast<unsigned char>(bits>>(i*8)));std::string s;const char* hex="0123456789abcdef";for(auto u:h_)for(int i=7;i>=0;--i)s+=hex[(u>>(4*i))&15];return s;}
};
// Digest only IEEE-754 binary32 little-endian interleaved sample bytes.
// Signed zero preserved; input is validated *before* rounding from SDK double.
inline void update_pcm(Sha256& hash,const float* p,std::size_t n){
 static_assert(sizeof(float)==4&&std::numeric_limits<float>::is_iec559,"binary32 required");
 if((!p&&n)||n>std::numeric_limits<std::size_t>::max()/4)throw std::invalid_argument("PCM digest extent");
 hash.check_update_size(n*4);
 // Validate the entire supplied block before changing the digest. The caller
 // owns immutable sample memory throughout this synchronous operation.
 for(std::size_t i=0;i<n;++i)if(!std::isfinite(p[i])||std::abs(p[i])>1)throw std::invalid_argument("PCM digest sample");
 std::array<unsigned char,4096> bytes{};
 for(std::size_t pos=0;pos<n;){const auto count=(std::min)(n-pos,bytes.size()/4);for(std::size_t i=0;i<count;++i){std::uint32_t v;std::memcpy(&v,p+pos+i,4);for(unsigned j=0;j<4;++j)bytes[4*i+j]=static_cast<unsigned char>(v>>(8*j));}hash.update(bytes.data(),4*count);pos+=count;}
}
}
