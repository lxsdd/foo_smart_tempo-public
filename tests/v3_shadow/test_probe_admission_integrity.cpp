#include "shadow_probe_request.hpp"
#include <iostream>
#include <limits>
#include <type_traits>
using namespace smart_tempo::rhythm_r8b;
using namespace smart_tempo::rhythm_r8c;
int main(){
 unsigned pass=0,fail=0;
 auto check=[&](bool ok,const char* name){ok?++pass:++fail;if(!ok)std::cerr<<"FAIL "<<name<<'\n';};
 auto reject=[&](auto f,const char* name){bool rejected=false;try{f();}catch(const std::invalid_argument&){rejected=true;}check(rejected,name);};
 const std::wstring root=L"C:\\runner\\temp";
 const auto admitted=request(L"true",L"1",root,std::wstring(32,L'a'),L"0",false,1).value();
 for(auto count:{std::size_t(0),std::size_t(1001),std::numeric_limits<std::size_t>::max()}){
  reject([&]{(void)fixture_path(root,0,count);},"invalid manifest at fixture path");
  reject([&]{(void)receipt_path(admitted,count);},"invalid manifest at receipt path");
  reject([&]{(void)ready_path(admitted,count);},"invalid manifest at marker path");
 }
 for(std::size_t i=0;i<1000;++i){
  const auto digits=std::to_wstring(1000+i).substr(1);
  const auto r=request(L"true",L"1",root,std::wstring(32,L'a'),std::to_wstring(i),false,1000).value();
  check(fixture_path(r.root,i,1000)==r.root+L"\\fixture-"+digits+L".wav"&&
        receipt_path(r,1000)==r.root+L"\\receipt-"+digits+L".json"&&
        ready_path(r,1000)==r.root+L"\\receipt-"+digits+L".json.ready","same exact case identity in all paths");
 }
 check(!std::is_copy_constructible_v<OneShot>,"one-shot cannot be copied");
 check(!std::is_copy_assignable_v<OneShot>,"one-shot cannot be reset by copy assignment");
 check(!std::is_move_constructible_v<OneShot>,"one-shot cannot be moved");
 check(!std::is_move_assignable_v<OneShot>,"one-shot cannot be reset by move assignment");
 OneShot once;int work=0,published=0;
 auto nested=[&]{bool rejected=false;try{once.execute([&]{++work;return std::string("nested");},[&](const auto&){++published;});}catch(const std::logic_error&){rejected=true;}check(rejected,"reentrant execution denied");};
 once.execute([&]{++work;nested();return std::string("valid");},[&](const auto&){++published;nested();});
 check(work==1&&published==1,"exactly one execution and publication");
 nested();check(work==1&&published==1,"terminal object remains consumed");
 const std::string longest="C:\\"+std::string(128,'a')+"\\"+std::string(88,'b')+"\\"+std::string(128,'c');
 check(longest.size()==349,"existing maximum lexical path length");
 const std::wstring wide(longest.begin(),longest.end());
 check(sdk_local_path(longest)==wide,"maximum bare path preserved");
 check(sdk_local_path("file://"+longest)==wide,"maximum prefixed path preserved");
 for(auto length:{std::size_t(350),std::size_t(1000000)}){
  const std::string invalid(length,'a');
  for(const auto& prefix:{std::string(),std::string("file://")}){
   bool bounded=false;try{(void)sdk_local_path(prefix+invalid);}catch(const std::invalid_argument& e){bounded=std::string(e.what())=="SDK path budget";}
   check(bounded,"oversize path rejected before wide allocation");
  }
 }
 std::cout<<"TOTAL "<<pass<<" PASS / "<<fail<<" FAIL\n";return fail?1:0;
}
