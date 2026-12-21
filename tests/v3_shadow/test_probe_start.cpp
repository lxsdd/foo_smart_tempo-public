#include "shadow_probe_request.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r8c;
int main(){
 unsigned pass=0;
 auto check=[&](bool ok,const char* name){if(!ok)throw std::runtime_error(name);++pass;};
 const auto m=ProbePath::missing,r=ProbePath::regular,x=ProbePath::invalid;
 for(auto marker:{m,r,x})for(auto final:{m,r,x})for(auto partial:{m,r,x}){
  bool started=false,rejected=false;int decoded=0,published=0;
  try{if(probe_start(marker,final,partial)){started=true;OneShot once;once.execute([&]{++decoded;return std::string("receipt");},[&](const auto&){++published;});}}
  catch(const std::invalid_argument&){rejected=true;}
  const bool safe=marker!=x&&final==m&&partial==m;
  const bool run=safe&&marker==r;
  check(rejected==!safe&&started==run&&decoded==int(run)&&published==int(run),"marker/output state matrix");
 }
 for(auto state:{static_cast<ProbePath>(-1),static_cast<ProbePath>(3)}){
  for(int field=0;field<3;++field){bool rejected=false;try{(void)probe_start(field==0?state:r,field==1?state:m,field==2?state:m);}catch(const std::invalid_argument&){rejected=true;}check(rejected,"unknown path state");}
 }
 const std::wstring root=L"C:\\runner\\temp", token(32,L'a');
 auto make=[&](std::size_t count,std::wstring_view index){return request(L"true",L"1",root,token,index,false,count);};
 check(make(1,L"0")->index==0,"single fixture");check(make(1000,L"999")->index==999,"largest supported manifest");
 for(auto n:{std::size_t(0),std::size_t(1001),std::size_t(-1)}){bool rejected=false;try{(void)make(n,L"0");}catch(const std::invalid_argument&){rejected=true;}check(rejected,"invalid manifest count");}
 check(!request(L"false",L"",L"",L"",L"",false,0),"opt-out remains inert");
 std::cout<<"TOTAL "<<pass<<"/"<<pass<<'\n';
}
