// Execute against actual original path admission and real NTFS lease.
#include "../v3_shadow/windows_fixture_lease.hpp"
#include "sdk_leased_path.hpp"
#include "../v3_shadow/fixture_admission.hpp"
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
  // A real rewind-only NTFS LeaseBuffer, not an istringstream that permits
  // arbitrary seekg. The sample vector and hashes have independent constants.
  const unsigned char wav[]={0x52,0x49,0x46,0x46,0x2c,0x00,0x00,0x00,0x57,0x41,0x56,0x45,0x66,0x6d,0x74,0x20,0x10,0x00,0x00,0x00,0x01,0x00,0x01,0x00,0x80,0x3e,0x00,0x00,0x00,0x7d,0x00,0x00,0x02,0x00,0x10,0x00,0x64,0x61,0x74,0x61,0x08,0x00,0x00,0x00,0x00,0x00,0xff,0x7f,0x00,0x80,0xff,0xff};
  const smart_tempo::rhythm_r8a::FixtureSpec spec{16000,1,4,
   "118acaafd2b5f1542a1773d7a1571c8fa849f369257c5583f575e8a59ae7e74b",
   "972c2bf5e208d462b750b5d8cb896648e34c3d7ebc48cc683d0b1c99ee00b7ce"};
  auto write_fixture=[&](DWORD size){
   WinHandle h(::CreateFileW(path.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr));
   DWORD written=0;require(::WriteFile(h.get(),wav,size,&written,nullptr)&&written==size,"write PCM fixture");
  };
  write_fixture(static_cast<DWORD>(sizeof wav));
  {
   FixtureLease lease(root,0,1,sizeof wav);
   auto& stream=lease.stream();
   stream.seekg(44,std::ios::beg);
   require(stream.fail(),"old nonzero seek must remain rejected");
   const auto admitted=smart_tempo::rhythm_r8a::admit_pcm(stream,spec);
   const std::vector<float> expected{0.0f,32767.0f/32768.0f,-1.0f,-1.0f/32768.0f};
   require(admitted.samples==expected,"single-pass physical PCM sample identity");
   require(admitted.admission.bytes==sizeof wav&&admitted.admission.frames==4&&
           admitted.admission.wav_sha256==spec.wav_sha256&&admitted.admission.pcm_sha256==spec.pcm_sha256,
           "single-pass physical WAV and PCM hashes");
   require(stream.eof()&&!stream.bad(),"explicit physical EOF");
   require(smart_tempo::rhythm_r8a::admit_pcm(stream,spec).samples==expected,"repeat rewind after EOF");
   auto bad=spec;bad.pcm_sha256=std::string(64,'0');
   reject([&]{(void)smart_tempo::rhythm_r8a::admit_pcm(stream,bad);},"wrong PCM hash accepted");
   bad=spec;bad.wav_sha256=std::string(64,'0');
   reject([&]{(void)smart_tempo::rhythm_r8a::admit_pcm(stream,bad);},"wrong WAV hash accepted");
   unsigned checkpoints=0;
   reject([&]{(void)smart_tempo::rhythm_r8a::admit_pcm(stream,spec,[&]{if(++checkpoints==3)throw std::invalid_argument("cancel");});},"cancelled snapshot accepted");
   require(smart_tempo::rhythm_r8a::admit_pcm(stream,spec).samples==expected,"recovery after rejected admission");
   lease.verify_current();
  }
  require(::DeleteFileW(path.c_str())!=0,"cleanup PCM fixture");
  write_fixture(static_cast<DWORD>(sizeof wav-1));
  {
   FixtureLease lease(root,0,1,sizeof wav-1);
   reject([&]{(void)smart_tempo::rhythm_r8a::admit_pcm(lease.stream(),spec);},"truncated physical PCM accepted");
   lease.verify_current();
  }
  require(::DeleteFileW(path.c_str())!=0,"cleanup truncated fixture");
  std::cout<<"LEGACY_REWIND_ONLY_PCM_TEST_PASS\n";
  std::cout<<"SDK_LEASED_PATH_TEST_PASS\n";return 0;
 }catch(const std::exception&){std::cerr<<"SDK_LEASED_PATH_TEST_FAIL\n";return 1;}
}
