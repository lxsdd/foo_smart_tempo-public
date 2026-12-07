#include "rhythm_receipt_buffer.hpp"
#include <iostream>
#include <stdexcept>
#include <string>
using smart_tempo::rhythm_r6c::ReceiptBuffer;
int main(){unsigned pass=0,fail=0;auto ck=[&](bool v,const char* s){(v?++pass:++fail);std::cout<<(v?"PASS ":"FAIL ")<<s<<'\n';};
 auto denied=[](auto&& f){try{f();return false;}catch(const std::exception&){return true;}};
 // A callback must never invalidate a checked budget or publish a partial
 // receipt. Even if the callback catches reentry, the transaction is failed.
 for(unsigned mode=0;mode<4;++mode)for(unsigned at:{1u,2u}){
  const std::string payload(at==1?4:65540,'a');ReceiptBuffer* self=nullptr;unsigned calls=0;bool nested_denied=false,attempted=false;std::string premature;
  ReceiptBuffer b(payload.size(),[&]{if(++calls!=at)return;attempted=true;
   nested_denied=denied([&]{switch(mode){case 0:self->stream().write("1234",4);break;case 1:premature=self->finish();break;case 2:self->stream().put('!');break;default:self->stream().rdbuf()->sputn("bad",3);break;}});
  });self=&b;
  bool aborted=denied([&]{b.stream().write(payload.data(),static_cast<std::streamsize>(payload.size()));});
  b.stream().clear();std::string final;bool refused=denied([&]{final=b.finish();});
  ck(attempted&&nested_denied,"nested operation rejected at entry or second chunk");ck(premature.empty(),"no premature result bytes");ck(aborted,"caught reentry aborts outer write");ck(refused&&final.empty(),"cleared stream cannot publish failed receipt");
 }
 for(bool finish:{false,true}){ReceiptBuffer* self=nullptr;bool entered=false;ReceiptBuffer b(8,[&]{if(entered)return;entered=true;if(finish)(void)self->finish();else self->stream().write("bad",3);});self=&b;ck(denied([&]{b.stream().write("abc",3);}),"propagated reentry aborts outer write");b.stream().clear();ck(denied([&]{(void)b.finish();}),"failed transaction cannot publish");}
 for(bool finish:{false,true}){ReceiptBuffer* self=nullptr;unsigned calls=0;bool rejected=false;ReceiptBuffer b(4,[&]{if(++calls==2){if(finish)rejected=denied([&]{(void)self->finish();});else rejected=denied([&]{self->stream().put('!');});}});self=&b;b.stream().write("abcd",4);std::string final;bool refused=denied([&]{final=b.finish();});ck(rejected,"final callback cannot reenter");ck(refused&&final.empty(),"final callback reentry prevents publication");b.stream().clear();ck(denied([&]{(void)b.finish();}),"failed seal cannot be retried");}
 // The ordinary synchronous path still has the original checkpoint count
 // and preserves exact bytes across the 64 KiB boundary.
 unsigned calls=0;const std::string payload(131073,'x');ReceiptBuffer valid(payload.size(),[&]{++calls;});valid.stream().write(payload.data(),static_cast<std::streamsize>(payload.size()));ck(valid.finish()==payload&&calls==4,"valid multi-chunk receipt exact bytes and checkpoint count");
 ReceiptBuffer over(4);ck(denied([&]{over.stream().write("12345",5);}),"original byte limit enforced");over.stream().clear();ck(denied([&]{(void)over.finish();}),"overflow cannot publish");
 calls=0;ReceiptBuffer cancel(4,[&]{if(++calls==2)throw std::runtime_error("abort");});cancel.stream()<<"abcd";ck(denied([&]{(void)cancel.finish();}),"original final cancellation");ck(denied([&]{(void)cancel.finish();}),"cancelled seal cannot be retried");
 std::cout<<"TOTAL "<<pass<<" PASS / "<<fail<<" FAIL\n";return fail?1:0;}
