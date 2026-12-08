#pragma once
// Qualification-only binding: the caller holds an admitted physical NTFS
// lease. Do not resolve caller-supplied URIs, aliases or remote paths.
#include "../v3_shadow/fixture_path_policy.hpp"
namespace smart_tempo::rhythm_r8b {
inline std::string sdk_path_for_lease(std::wstring_view leased){
 if(leased.size()>max_directory_chars+1+max_component_chars)throw std::invalid_argument("leased path budget");
 std::string sdk="file://";
 sdk.reserve(sdk.size()+leased.size());
 for(wchar_t c:leased){
  if(c<32||c>126)throw std::invalid_argument("leased path encoding");
  sdk.push_back(static_cast<char>(c));
 }
 const auto local=sdk_local_path(sdk);
 if(!equal_path(local,leased))throw std::invalid_argument("SDK leased path mismatch");
 // The admitted path must be a strict local physical WAV fixture. No URI
 // decoding, slash rewriting, device-prefix stripping or arbitrary mapping.
 if(local.size()<4||!equal_path(std::wstring_view(local).substr(local.size()-4),L".wav"))
  throw std::invalid_argument("SDK fixture suffix");
 return sdk;
}
}
