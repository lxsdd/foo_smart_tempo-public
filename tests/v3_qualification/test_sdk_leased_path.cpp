// Execute against actual original path admission and real NTFS lease.
#include "../v3_shadow/windows_fixture_lease.hpp"
#include "sdk_leased_path.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r8b;
namespace {
void require(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
template<class F> void reject(F&& f,const char* msg){bool rejected=false;try{f();}catch(const std::invalid_argument&){rejected=true;}require(rejected,msg);}
}
int wmain(int argc,wchar_t** argv){
 try{
  require(argc==2,"fresh dedicated CI directory required");
  const std::wstring root=argv[1];const auto path=fixture_path(root,0,1);
  {WinHandle h(::CreateFileW(path.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr));
   DWORD written=0;require(::WriteFile(h.get(),"abc",3,&written,nullptr)&&written==3,"create disposable fixture");}
  {
   FixtureLease lease(root,0,1,3);
   const auto sdk=sdk_path_for_lease(lease.path());
   require(sdk.substr(0,7)=="file://"&&sdk_local_path(sdk)==path,"lossless SDK local binding");
   lease.verify_sdk(sdk,1,0);
   reject([&]{(void)sdk_path_for_lease(L"file://C:\\a\\fixture-000.wav");},"URI input accepted");
   reject([&]{(void)sdk_path_for_lease(L"C:/a/fixture-000.wav");},"slash rewriting accepted");
   reject([&]{(void)sdk_path_for_lease(L"\\\\?\\C:\\a\\fixture-000.wav");},"device namespace accepted");
   reject([&]{(void)sdk_path_for_lease(L"\\\\server\\share\\fixture-000.wav");},"UNC accepted");
   reject([&]{(void)sdk_path_for_lease(L"C:\\a\\..\\fixture-000.wav");},"traversal accepted");
   reject([&]{(void)sdk_path_for_lease(L"C:\\a\\fixture-000.wav:stream");},"alternate stream accepted");
   reject([&]{(void)sdk_path_for_lease(L"C:\\a\\fixture-000.cue");},"CUE accepted");
   reject([&]{(void)sdk_path_for_lease(L"C:\\a\\NUL.wav");},"device name accepted");
   reject([&]{(void)sdk_path_for_lease(L"C:\\a\\fi%78ture-000.wav");},"escaped path accepted");
   reject([&]{(void)sdk_path_for_lease(L"C:\\a\\\u00e4.wav");},"non-ASCII accepted");
   auto nul=path;nul.push_back(L'\0');reject([&]{(void)sdk_path_for_lease(nul);},"NUL accepted");
   reject([&]{lease.verify_sdk(sdk_path_for_lease(fixture_path(root,1,2)),1,0);},"foreign fixture accepted");
   reject([&]{lease.verify_sdk(sdk,2,0);},"multiple subsongs accepted");
   reject([&]{lease.verify_sdk(sdk,1,1);},"nonzero subsong accepted");
   lease.verify_current();
  }
  require(::DeleteFileW(path.c_str())!=0,"cleanup after release");
  std::cout<<"SDK_LEASED_PATH_TEST_PASS\n";return 0;
 }catch(const std::exception&){std::cerr<<"SDK_LEASED_PATH_TEST_FAIL\n";return 1;}
}
