#pragma once
// Staged Windows implementation. Requires native compile and runtime review.
#if !defined(_WIN32) || !defined(SMART_TEMPO_CI_ORACLE_PROBE) || !defined(SMART_TEMPO_V3_SYNTHETIC_SHADOW)
#error "Windows synthetic CI fixture lease only"
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <array>
#include <istream>
#include <streambuf>
#include <utility>
#include "fixture_path_policy.hpp"
namespace smart_tempo::rhythm_r8b {
class WinHandle {
 HANDLE h_=INVALID_HANDLE_VALUE;
public:
 explicit WinHandle(HANDLE h):h_(h){if(h_==INVALID_HANDLE_VALUE)throw std::runtime_error("fixture lease open failed");}
 ~WinHandle(){if(h_!=INVALID_HANDLE_VALUE)::CloseHandle(h_);}
 WinHandle(const WinHandle&)=delete;WinHandle& operator=(const WinHandle&)=delete;
 WinHandle(WinHandle&& other) noexcept:h_(std::exchange(other.h_,INVALID_HANDLE_VALUE)){}
 HANDLE get()const noexcept{return h_;}
};
inline Identity identity(HANDLE h){BY_HANDLE_FILE_INFORMATION b{};if(!::GetFileInformationByHandle(h,&b))throw std::runtime_error("fixture identity failed");return {b.dwVolumeSerialNumber,(std::uint64_t(b.nFileIndexHigh)<<32)|b.nFileIndexLow,(std::uint64_t(b.nFileSizeHigh)<<32)|b.nFileSizeLow,b.nNumberOfLinks,(b.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY)!=0,(b.dwFileAttributes&FILE_ATTRIBUTE_REPARSE_POINT)!=0,::GetFileType(h)==FILE_TYPE_DISK&&(b.dwFileAttributes&FILE_ATTRIBUTE_DEVICE)==0};}
struct HandleTypeIdentity{DWORD file_type;bool device_attribute;};
inline HandleTypeIdentity handle_type_identity(HANDLE h){BY_HANDLE_FILE_INFORMATION b{};if(!::GetFileInformationByHandle(h,&b))throw std::runtime_error("fixture identity failed");return {::GetFileType(h),(b.dwFileAttributes&FILE_ATTRIBUTE_DEVICE)!=0};}
inline void verify_final_path(HANDLE h,const std::wstring& expected){std::array<wchar_t,512> result{};auto n=::GetFinalPathNameByHandleW(h,result.data(),static_cast<DWORD>(result.size()),FILE_NAME_NORMALIZED|VOLUME_NAME_DOS);if(!n||n>=result.size()||!equal_path(std::wstring_view(result.data(),n),L"\\\\?\\"+expected))throw std::runtime_error("fixture canonical path mismatch");}
inline WinHandle open_path(const std::wstring& path,bool dir){return WinHandle(::CreateFileW(path.c_str(),dir?FILE_READ_ATTRIBUTES:GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT|(dir?FILE_FLAG_BACKUP_SEMANTICS:FILE_FLAG_SEQUENTIAL_SCAN),nullptr));}
class LeaseBuffer:public std::streambuf{
 HANDLE h_;std::array<char,65536> buf_{};
protected:
 int_type underflow()override{if(gptr()&&gptr()<egptr())return traits_type::to_int_type(*gptr());DWORD n=0;if(!::ReadFile(h_,buf_.data(),static_cast<DWORD>(buf_.size()),&n,nullptr))throw std::runtime_error("fixture read failed");setg(buf_.data(),buf_.data(),buf_.data()+n);return n?traits_type::to_int_type(*gptr()):traits_type::eof();}
 pos_type seekoff(off_type off,std::ios_base::seekdir dir,std::ios_base::openmode mode)override{if(off!=0||dir!=std::ios::beg||mode!=std::ios::in)return pos_type(off_type(-1));LARGE_INTEGER zero{};if(!::SetFilePointerEx(h_,zero,nullptr,FILE_BEGIN))return pos_type(off_type(-1));setg(nullptr,nullptr,nullptr);return pos_type(0);}
 pos_type seekpos(pos_type pos,std::ios_base::openmode mode)override{return seekoff(static_cast<off_type>(pos),std::ios::beg,mode);}
public:explicit LeaseBuffer(HANDLE h):h_(h){}
};
class FixtureLease{
 std::wstring path_;std::vector<std::wstring> directories_;std::vector<WinHandle> guards_;std::vector<Identity> directory_ids_;
 // Member declaration order keeps handles alive longer than stream and buffer.
 WinHandle file_;Identity original_;HandleTypeIdentity original_type_;LeaseBuffer buffer_;std::istream stream_;
 static WinHandle open_file_after_directories(const std::wstring& path,const std::vector<std::wstring>& directories,std::vector<WinHandle>& guards,std::vector<Identity>& ids){
  auto drive=path.substr(0,3);if(::GetDriveTypeW(drive.c_str())!=DRIVE_FIXED)throw std::invalid_argument("fixed local drive required");std::array<wchar_t,32> fs{};if(!::GetVolumeInformationW(drive.c_str(),nullptr,0,nullptr,nullptr,nullptr,fs.data(),static_cast<DWORD>(fs.size()))||!equal_path(fs.data(),L"NTFS"))throw std::invalid_argument("NTFS required for identity contract");
  for(const auto& dir:directories){auto h=open_path(dir,true);auto id=identity(h.get());validate_identity(id,true);verify_final_path(h.get(),dir);ids.push_back(id);guards.push_back(std::move(h));}
  return open_path(path,false);
 }
public:
 FixtureLease(const std::wstring& trusted_root,std::size_t index,std::size_t count,std::uint64_t expected_bytes):path_(fixture_path(trusted_root,index,count)),directories_(directory_chain(trusted_root)),file_(open_file_after_directories(path_,directories_,guards_,directory_ids_)),original_(identity(file_.get())),original_type_(handle_type_identity(file_.get())),buffer_(file_.get()),stream_(&buffer_){validate_identity(original_,false,expected_bytes);verify_final_path(file_.get(),path_);if(original_.volume!=directory_ids_.back().volume)throw std::invalid_argument("volume mismatch");}
 FixtureLease(const FixtureLease&)=delete;FixtureLease& operator=(const FixtureLease&)=delete;
 const std::wstring& path()const noexcept{return path_;}
 std::istream& stream()noexcept{return stream_;}
 template<class Diagnostic>
 void verify_current(Diagnostic&& diagnostic)const{
  for(std::size_t i=0;i<guards_.size();++i){
   diagnostic("lease_directory_identity");auto id=identity(guards_[i].get());validate_identity(id,true);
   if(id.volume!=directory_ids_[i].volume||id.index!=directory_ids_[i].index)throw std::runtime_error("directory identity changed");
   diagnostic("lease_directory_final_path");verify_final_path(guards_[i].get(),directories_[i]);
  }
  diagnostic("leased_file_identity");auto current=identity(file_.get());validate_identity(current,false,original_.bytes);
  if(!same_identity(original_,current))throw std::runtime_error("lease identity changed");
  diagnostic("leased_file_final_path");verify_final_path(file_.get(),path_);
  diagnostic("reopen_leased_path");auto reopened=open_path(path_,false);
  diagnostic("reopened_file_final_path");verify_final_path(reopened.get(),path_);
  diagnostic("reopened_file_identity");
  diagnostic("reopened_file_identity_read");auto reopened_identity=identity(reopened.get());
  diagnostic("reopened_volume_compare");if(original_.volume!=reopened_identity.volume)throw std::runtime_error("path now names different file");
  diagnostic("reopened_file_index_compare");if(original_.index!=reopened_identity.index)throw std::runtime_error("path now names different file");
  diagnostic("reopened_file_size_compare");if(original_.bytes!=reopened_identity.bytes)throw std::runtime_error("path now names different file");
  diagnostic("reopened_link_count_compare");if(original_.links!=reopened_identity.links)throw std::runtime_error("path now names different file");
  diagnostic("reopened_directory_flag_compare");if(original_.directory!=reopened_identity.directory)throw std::runtime_error("path now names different file");
  diagnostic("reopened_reparse_flag_compare");if(original_.reparse!=reopened_identity.reparse)throw std::runtime_error("path now names different file");
  const auto reopened_type=handle_type_identity(reopened.get());
  diagnostic("reopened_file_type_compare");if(original_type_.file_type!=reopened_type.file_type)throw std::runtime_error("path now names different file");
  diagnostic("reopened_device_attribute_compare");if(original_type_.device_attribute!=reopened_type.device_attribute)throw std::runtime_error("path now names different file");
  diagnostic("reopened_device_flag_compare");if(original_.disk!=reopened_identity.disk)throw std::runtime_error("path now names different file");
  diagnostic("reopened_full_identity_guard");if(!same_identity(original_,reopened_identity))throw std::runtime_error("path now names different file");
 }
 void verify_current()const{verify_current([](const char*){});}
 void verify_sdk(std::string_view sdk_path,std::size_t count,unsigned subsong)const{verify_current();auto local=sdk_local_path(sdk_path);if(!equal_path(local,path_))throw std::invalid_argument("SDK path mismatch");auto resolved=open_path(local,false);verify_final_path(resolved.get(),path_);verify_binding(path_,sdk_path,count,subsong,original_,identity(resolved.get()));}
};
}
