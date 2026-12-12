#include "fixture_path_policy.hpp"
#include <iostream>
#include <limits>
using namespace smart_tempo::rhythm_r8b;
int main(){unsigned n=0;auto ck=[&](bool v,const char* s){if(!v)throw std::runtime_error(s);++n;std::cout<<"PASS "<<s<<'\n';};auto reject=[&](auto f,const char* s){bool failed=false;try{f();}catch(const std::invalid_argument&){failed=true;}ck(failed,s);};
 const std::wstring root=L"C:\\Runner Temp\\smart-tempo-v3";const auto expected=fixture_path(root,42,99);ck(expected==root+L"\\fixture-042.wav","canonical numeric filename");ck(fixture_path(root,0,99)==root+L"\\fixture-000.wav","zero index");ck(fixture_path(root,98,99)==root+L"\\fixture-098.wav","last index");ck(fixture_path(root,999,1000)==root+L"\\fixture-999.wav","three digits");ck(directory_chain(root)==std::vector<std::wstring>{L"C:\\Runner Temp",root},"ancestor enumeration");
 reject([&]{fixture_path(root,99,99);},"outside frozen manifest");reject([&]{fixture_path(root,1000,1001);},"outside numeric name range");reject([&]{fixture_path(root,std::numeric_limits<std::size_t>::max(),99);},"overflow index");
 for(auto path:{L"C:relative",L"C:\\",L"C:\\a\\..\\b",L"C:\\a\\.\\b",L"C:\\a\\\\b",L"C:\\a\\",L"C:\\a.",L"C:\\a ",L"C:\\ a",L"C:\\a:stream",L"C:/a",L"\\\\server\\share",L"\\\\?\\C:\\a",L"\\\\.\\C:\\a",L"C:\\PROGRA~1",L"C:\\NUL.txt",L"C:\\COM1",L"C:\\lpt9.foo",L"C:\\AUX .foo",L"C:\\a?",L"C:\\a*",L"C:\\a%20b",L"C:\\ä"})reject([&]{directory_chain(path);},"unsupported root form");
 reject([]{directory_chain(L"C:\\"+std::wstring(129,L'a'));},"component budget");reject([]{directory_chain(L"C:\\"+std::wstring(120,L'a')+L"\\"+std::wstring(120,L'b'));},"path budget");
 const std::string sdk="file://C:\\Runner Temp\\smart-tempo-v3\\fixture-042.wav";ck(sdk_local_path(sdk)==expected,"local SDK path");ck(sdk_local_path(sdk.substr(7))==expected,"bare local SDK path");ck(equal_path(expected,L"c:\\runner temp\\SMART-tempo-v3\\fixture-042.WAV"),"ASCII case comparison");
 for(auto path:{"http://C:\\a\\b.wav","file://server\\a.wav","file:///C:\\a\\b.wav","file://C:\\a\\b.wav:stream","file://C:\\a\\..\\b.wav","file://C:\\a\\b.wav%00","file://C:\\a\\b.wav ","file://C:\\a\\NUL.wav","file://C:\\a\\b.wav|1"})reject([&]{sdk_local_path(path);},"unsupported SDK form");
 reject([]{sdk_local_path(std::string("C:\\a\\b.wav\0bad",15));},"embedded NUL");
 // Use actual enumeration order: rejected cardinality must not query an
 // out-of-range index; a nonzero identifier is not a physical zero subsong.
 struct MockDecoder{unsigned count,id,calls=0;unsigned get_subsong_count(){return count;}unsigned get_subsong(unsigned i){if(i!=0)throw std::logic_error("wrong index");++calls;return id;}};
 MockDecoder physical{1,0};const auto admitted=admit_decoder_subsong(physical);ck(admitted.count==1&&admitted.id==0&&physical.calls==1,"actual decoder single physical subsong");
 for(unsigned count:{0u,2u,std::numeric_limits<unsigned>::max()}){MockDecoder invalid{count,0};reject([&]{(void)admit_decoder_subsong(invalid);},"reject decoder cardinality");ck(invalid.calls==0,"no subsong access after invalid cardinality");}
 MockDecoder virtual_track{1,7};reject([&]{(void)admit_decoder_subsong(virtual_track);},"reject actual nonzero decoder identifier");ck(virtual_track.calls==1,"inspect actual identifier exactly once");
 physical.id=2;reject([&]{(void)admit_decoder_subsong(physical);},"reject changed decoder enumeration after capture");
 Identity orig{7,55,1234,1,false,false,true};verify_binding(expected,sdk,1,0,orig,orig);ck(true,"exact SDK physical identity");
 reject([&]{verify_binding(expected,sdk,0,0,orig,orig);},"missing handle");reject([&]{verify_binding(expected,sdk,2,0,orig,orig);},"multiple handles");reject([&]{verify_binding(expected,sdk,1,1,orig,orig);},"virtual subsong");reject([&]{verify_binding(expected,"C:\\Runner Temp\\smart-tempo-v3\\fixture-041.wav",1,0,orig,orig);},"different fixture path");
 for(unsigned k=0;k<8;++k){auto changed=orig;switch(k){case 0:changed.volume++;break;case 1:changed.index++;break;case 2:changed.bytes++;break;case 3:changed.links=2;break;case 4:changed.directory=true;break;case 5:changed.reparse=true;break;case 6:changed.disk=false;break;case 7:changed.index=0;break;}reject([&]{verify_binding(expected,sdk,1,0,orig,changed);},"physical identity mutation");}
 auto bad=orig;bad.links=2;reject([&]{verify_binding(expected,sdk,1,0,bad,bad);},"hardlink even when both identities agree");bad=orig;bad.reparse=true;reject([&]{verify_binding(expected,sdk,1,0,bad,bad);},"reparse even when identities agree");
 Identity dir{7,56,0,1,true,false,true};validate_identity(dir,true);ck(true,"physical directory");dir.reparse=true;reject([&]{validate_identity(dir,true);},"directory reparse rejected");
 std::cout<<"TOTAL "<<n<<"/"<<n<<'\n';}
