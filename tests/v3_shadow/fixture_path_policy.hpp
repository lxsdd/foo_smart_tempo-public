#pragma once
// Deliberately narrow Windows synthetic-fixture path contract. Not a general
// Windows path resolver. Actual identity/permissions must be verified by OS.
#include <cstdint>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>
namespace smart_tempo::rhythm_r8b {
inline constexpr std::size_t max_component_chars=128, max_directory_chars=220, max_fixture_count=1000;
inline void validate_fixture_count(std::size_t count){if(!count||count>max_fixture_count)throw std::invalid_argument("probe fixture count");}
inline wchar_t lower_ascii(wchar_t c) { return c>=L'A'&&c<=L'Z'?wchar_t(c+L'a'-L'A'):c; }
inline bool equal_path(std::wstring_view a,std::wstring_view b){if(a.size()!=b.size())return false;for(std::size_t i=0;i<a.size();++i)if(lower_ascii(a[i])!=lower_ascii(b[i]))return false;return true;}
inline bool ascii_letter(wchar_t c){c=lower_ascii(c);return c>=L'a'&&c<=L'z';}
inline bool ascii_digit(wchar_t c){return c>=L'0'&&c<=L'9';}
inline void validate_component(std::wstring_view x){
 if(x.empty()||x.size()>max_component_chars||x.front()==L' '||x.back()==L' '||x.back()==L'.')throw std::invalid_argument("path component");
 for(auto c:x)if(!ascii_letter(c)&&!ascii_digit(c)&&c!=L'_'&&c!=L'-'&&c!=L'.'&&c!=L' ')throw std::invalid_argument("path character");
 auto stem=x.substr(0,x.find(L'.'));while(!stem.empty()&&stem.back()==L' ')stem.remove_suffix(1);
 for(auto name:{L"con",L"prn",L"aux",L"nul",L"clock$"})if(equal_path(stem,name))throw std::invalid_argument("device name");
 if(stem.size()==4&&(equal_path(stem.substr(0,3),L"com")||equal_path(stem.substr(0,3),L"lpt"))&&ascii_digit(stem[3]))throw std::invalid_argument("device name");
}
inline std::vector<std::wstring> directory_chain(std::wstring_view root){
 if(root.size()<4||root.size()>max_directory_chars||!ascii_letter(root[0])||root[1]!=L':'||root[2]!=L'\\')throw std::invalid_argument("local absolute directory required");
 std::vector<std::wstring> paths;std::size_t pos=3;
 for(;;){auto end=root.find(L'\\',pos);if(end==std::wstring_view::npos)end=root.size();validate_component(root.substr(pos,end-pos));paths.emplace_back(root.substr(0,end));if(end==root.size())break;pos=end+1;}
 return paths;
}
inline std::wstring fixture_path(std::wstring_view root,std::size_t index,std::size_t count){
 validate_fixture_count(count);if(index>=count)throw std::invalid_argument("fixture index");(void)directory_chain(root);
 std::wstring leaf=L"fixture-000.wav";for(int j=10;j>=8;--j){leaf[static_cast<std::size_t>(j)]=wchar_t(L'0'+index%10);index/=10;}return std::wstring(root)+L"\\"+leaf;
}
inline std::wstring sdk_local_path(std::string_view path){
 constexpr std::string_view prefix="file://";if(path.substr(0,prefix.size())==prefix)path.remove_prefix(prefix.size());
 if(path.size()>max_directory_chars+1+max_component_chars)throw std::invalid_argument("SDK path budget");
 std::wstring wide;wide.reserve(path.size());for(unsigned char c:path){if(c<32||c>126)throw std::invalid_argument("SDK path encoding");wide.push_back(wchar_t(c));}
 auto slash=wide.rfind(L'\\');if(slash==std::wstring::npos)throw std::invalid_argument("SDK local path");(void)directory_chain(std::wstring_view(wide).substr(0,slash));validate_component(std::wstring_view(wide).substr(slash+1));return wide;
}
// Read the actual decoder enumeration; never infer a single physical
// subsong from the filename or from a caller-supplied zero index.
struct DecoderSubsong {std::size_t count;unsigned id;};
template<class Decoder> DecoderSubsong admit_decoder_subsong(Decoder& decoder){
 const auto count=decoder.get_subsong_count();
 if(count!=1)throw std::invalid_argument("single physical decoder subsong required");
 const auto id=decoder.get_subsong(0);
 if(id!=0)throw std::invalid_argument("physical decoder subsong zero required");
 return {count,id};
}
struct Identity {std::uint64_t volume,index,bytes;std::uint32_t links;bool directory,reparse,disk;};
inline void validate_identity(const Identity& i,bool directory,std::uint64_t bytes=0){if(!i.disk||i.reparse||i.directory!=directory||!i.index||(!directory&&(i.links!=1||i.bytes!=bytes)))throw std::invalid_argument("physical identity/extent");}
inline bool same_identity(const Identity& a,const Identity& b){return a.volume==b.volume&&a.index==b.index&&a.bytes==b.bytes&&a.links==b.links&&a.directory==b.directory&&a.reparse==b.reparse&&a.disk==b.disk;}
inline void verify_binding(std::wstring_view expected,std::string_view sdk_path,std::size_t handle_count,unsigned subsong,const Identity& original,const Identity& resolved){
 if(handle_count!=1||subsong!=0||!equal_path(expected,sdk_local_path(sdk_path)))throw std::invalid_argument("SDK physical track mismatch");
 validate_identity(original,false,original.bytes);validate_identity(resolved,false,original.bytes);if(!same_identity(original,resolved))throw std::invalid_argument("SDK file identity mismatch");
}
}
