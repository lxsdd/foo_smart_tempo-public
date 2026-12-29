#include "shadow_probe_request.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r8c;
int main(){unsigned pass=0,fail=0;auto test=[&](const char* n,bool ok){std::cout<<(ok?"PASS ":"FAIL ")<<n<<'\n';ok?++pass:++fail;};
 const std::wstring root=L"C:\\runner\\temp",token(32,L'a');
 auto make=[&](std::wstring ci=L"true",std::wstring flag=L"1",std::wstring idx=L"0",bool legacy=false){return request(ci,flag,root,token,idx,legacy,99);};
 auto r=make();test("valid",r&&r->index==0&&r->root==root+L"\\smart-tempo-v3-"+token);test("receipt leaf",receipt_path(*r,99)==r->root+L"\\receipt-000.json");test("ready leaf",ready_path(*r,99)==r->root+L"\\receipt-000.json.ready");test("upper index",make(L"true",L"1",L"98")->index==98);test("absent opt-in",!make(L"false",L""));
 auto reject=[&](const char* n,auto fn){bool caught=false;try{fn();}catch(const std::invalid_argument&){caught=true;}test(n,caught);};
 reject("not CI",[&]{make(L"false");});reject("wrong flag",[&]{make(L"true",L"true");});reject("legacy conflict",[&]{make(L"true",L"1",L"0",true);});
 for(auto s:{L"",L"99",L"-1",L"01",L"+1",L"1 ",L"0000",L"abc"})reject("bad index",[&]{make(L"true",L"1",s);});
 for(auto s:{L"",L"ABCDEFABCDEFABCDEFABCDEFABCDEFAB",L"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/",L"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaag"})reject("bad token",[&]{request(L"true",L"1",root,s,L"1",false,99);});
 reject("unsafe root",[&]{request(L"true",L"1",L"C:\\temp\\..",token,L"1",false,99);});
 int work=0,published=0;OneShot once;once.execute([&]{++work;return std::string("receipt");},[&](const auto& data){if(data=="receipt")++published;});test("one valid publish",work==1&&published==1);
 try{once.execute([&]{++work;return std::string("second");},[&](const auto&){++published;});}catch(const std::logic_error&){}test("no second execution",work==1&&published==1);
 OneShot bad;try{bad.execute([]()->std::string{throw std::runtime_error("fail");},[&](const auto&){++published;});}catch(const std::runtime_error&){}test("capture failure not published",published==1);
 try{bad.execute([&]{++work;return std::string("retry");},[&](const auto&){++published;});}catch(const std::logic_error&){}test("failure consumes run",work==1&&published==1);
 OneShot empty;try{empty.execute([]{return std::string();},[&](const auto&){++published;});}catch(const std::runtime_error&){}test("empty not published",published==1);
 OneShot denied;try{denied.execute([]{return std::string("valid");},[](const auto&){throw std::runtime_error("commit fail");});}catch(const std::runtime_error&){}try{denied.execute([&]{++work;return std::string("retry");},[&](const auto&){++published;});}catch(const std::logic_error&){}test("commit failure consumes run",work==1&&published==1);
 std::cout<<pass<<" PASS "<<fail<<" FAIL\n";return fail?1:0;}
