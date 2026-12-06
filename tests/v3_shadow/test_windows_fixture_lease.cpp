// Native test candidate, NOT executed in the portable environment.
// Run only on a fresh, empty, dedicated CI-owned NTFS directory. The test
// creates disposable non-audio files; never use a real media directory.
#include "windows_fixture_lease.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r8b;
namespace {
void require(bool b,const char* msg){if(!b)throw std::runtime_error(msg);}
template<class F> void reject(F&& f,const char* msg){bool rejected=false;try{f();}catch(const std::exception&){rejected=true;}require(rejected,msg);}
void create_new(const std::wstring& path){WinHandle file(::CreateFileW(path.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr));DWORD n=0;require(::WriteFile(file.get(),"abc",3,&n,nullptr)&&n==3,"fixture write");}
void denied_open(const std::wstring& path,DWORD access){HANDLE h=::CreateFileW(path.c_str(),access,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);const auto err=::GetLastError();if(h!=INVALID_HANDLE_VALUE){::CloseHandle(h);throw std::runtime_error("unexpected writable/deletable handle");}require(err==ERROR_SHARING_VIOLATION,"expected sharing violation");}
}
int wmain(int argc,wchar_t** argv){try{
 require(argc==2,"dedicated fresh CI root required");const std::wstring root=argv[1];const auto a=fixture_path(root,0,99),b=fixture_path(root,1,99),c=fixture_path(root,2,99);
 // CREATE_NEW means this test will not overwrite a preexisting file.
 create_new(a);create_new(b);require(::CreateHardLinkW(c.c_str(),b.c_str(),nullptr)!=0,"hardlink setup");
 {FixtureLease lease(root,0,99,3);lease.verify_current();char read[3]{};require(bool(lease.stream().read(read,3))&&std::string(read,3)=="abc","read actual bytes");require(lease.stream().peek()==std::char_traits<char>::eof(),"actual EOF");lease.stream().clear();lease.stream().seekg(0);require(lease.stream().get()=='a',"rewind actual lease");std::cout<<"PASS actual stream and rewind\n";
  denied_open(a,GENERIC_WRITE);denied_open(a,DELETE);std::cout<<"PASS ordinary write and delete opens denied\n";
  std::string sdk="file://";for(auto ch:a)sdk+=static_cast<char>(ch);lease.verify_sdk(sdk,1,0);reject([&]{lease.verify_sdk(sdk,2,0);},"multiple handles accepted");reject([&]{lease.verify_sdk(sdk,1,1);},"subsong accepted");std::string wrong="file://";for(auto ch:b)wrong+=static_cast<char>(ch);reject([&]{lease.verify_sdk(wrong,1,0);},"foreign file accepted");std::cout<<"PASS binding identity negatives\n";
  lease.verify_current();}
 reject([&]{FixtureLease x(root,0,99,4);},"wrong extent accepted");reject([&]{FixtureLease x(root,1,99,3);},"hardlink accepted");reject([&]{FixtureLease x(root,2,99,3);},"hardlink alias accepted");std::cout<<"PASS extent and hardlink negatives\n";
 // Only the files created above in the disposable root are cleaned up.
 require(::DeleteFileW(c.c_str())&&::DeleteFileW(b.c_str())&&::DeleteFileW(a.c_str()),"cleanup after lease release");std::cout<<"PASS lease released\nWINDOWS_LEASE_TEST_PASS\n";return 0;
 }catch(const std::exception& e){std::cerr<<"WINDOWS_LEASE_TEST_FAIL: "<<e.what()<<'\n';return 1;}}
