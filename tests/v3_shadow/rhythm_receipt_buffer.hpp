#pragma once
#include <algorithm>
#include <cstddef>
#include <functional>
#include <ostream>
#include <stdexcept>
#include <streambuf>
#include <string>
#include <utility>
namespace smart_tempo::rhythm_r6c {
// Same synthetic probe output limit, now enforced while serializing. The
// logical byte limit is not a process memory/RSS bound.
inline constexpr std::size_t receipt_byte_limit=64u*1024u*1024u;
class ReceiptBuffer final:private std::streambuf {
 std::string bytes_;
 std::size_t limit_,until_check_=65536;
 const std::function<void()> checkpoint_;
 bool failed_=false,closed_=false,busy_=false;
 std::ostream stream_{this};
 // A nested callback operation poisons the transaction even if caught.
 void reject_reentry(){if(busy_){failed_=true;throw std::logic_error("receipt buffer reentry");}}
 void check(){if(checkpoint_)checkpoint_();if(failed_||!stream_)throw std::logic_error("receipt buffer failed");}
 void append(const char* p,std::size_t n){
  reject_reentry();
  if(failed_||closed_)throw std::logic_error("receipt buffer closed");
  busy_=true;
  try {
   if(!p&&n)throw std::invalid_argument("receipt null write");
   if(n>limit_-bytes_.size())throw std::length_error("probe receipt size");
   while(n){if(until_check_==65536)check();const auto take=(std::min)(n,until_check_);bytes_.append(p,take);p+=take;n-=take;until_check_-=take;if(!until_check_)until_check_=65536;}
   busy_=false;
  }catch(...){busy_=false;failed_=true;throw;}
 }
 std::streamsize xsputn(const char* p,std::streamsize n)override{
  if(n<0){failed_=true;throw std::invalid_argument("receipt write size");}
  if(n>static_cast<std::streamsize>(limit_)){failed_=true;throw std::length_error("probe receipt size");}
  append(p,static_cast<std::size_t>(n));return n;
 }
 int_type overflow(int_type value)override{
  if(traits_type::eq_int_type(value,traits_type::eof()))return traits_type::not_eof(value);
  const char ch=traits_type::to_char_type(value);append(&ch,1);return value;
 }
public:
 explicit ReceiptBuffer(std::size_t limit=receipt_byte_limit,std::function<void()> checkpoint={}):limit_(limit),checkpoint_(std::move(checkpoint)){
  if(!limit||limit>receipt_byte_limit)throw std::invalid_argument("receipt limit");
  stream_.exceptions(std::ios::badbit|std::ios::failbit);
 }
 ReceiptBuffer(const ReceiptBuffer&)=delete;
 ReceiptBuffer& operator=(const ReceiptBuffer&)=delete;
 std::ostream& stream()noexcept{return stream_;}
 std::string finish(){
  reject_reentry();
  if(closed_||failed_||!stream_)throw std::logic_error("incomplete receipt buffer");
  closed_=true;busy_=true;
  try{check();busy_=false;return std::move(bytes_);}catch(...){busy_=false;failed_=true;throw;}
 }
};
}
