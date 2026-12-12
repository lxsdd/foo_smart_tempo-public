#pragma once
#ifndef SMART_TEMPO_CI_ORACLE_PROBE
#error "Only the ephemeral CI host probe may include this result observer"
#endif

// Diagnostic values ONLY; no change to MIR selection and NO media/tag writes.
// The observer is compiled out of every personal/distributable component.
#include <Windows.h>
#include "ci_fixture_allowlist.h"
#include <cmath>
#include <cwchar>
#include <cstring>
#include <string>
#include <vector>
#include <cstdint>

namespace smart_tempo::ci_oracle {
inline std::wstring read_env(const wchar_t* key) {
  wchar_t data[32768] = {};
  const DWORD n = GetEnvironmentVariableW(key, data, 32768);
  return n > 0 && n < 32768 ? std::wstring(data, n) : L"";
}

inline bool record(const std::vector<double>& bpm,
                   const std::vector<uint8_t>& withheld) {
  if (read_env(L"GITHUB_ACTIONS") != L"true" ||
      bpm.size() != 1 || withheld.size() != 1) return false;

  std::wstring root = read_env(L"RUNNER_TEMP");
  const std::wstring fixture = read_env(L"SMART_TEMPO_CI_FIXTURE");
  if (root.empty() || fixture.empty()) return false;
  if (!smart_tempo::ci_fixture::permitted(fixture, root)) return false;
  const std::wstring report = fixture + L".results.csv";
  const double numeric = std::isfinite(bpm[0]) && bpm[0] > 0.0
                             ? bpm[0] : 0.0;
  std::string csv = "index,bpm,held\n0,";
  csv += std::to_string(numeric);
  csv += ",";
  csv += withheld[0] ? "1\n" : "0\n";
  HANDLE handle = CreateFileW(report.c_str(), GENERIC_WRITE, 0, nullptr,
                              CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
  if (handle == INVALID_HANDLE_VALUE) return false;
  DWORD count = 0;
  const BOOL wrote = WriteFile(handle, csv.data(),
                               static_cast<DWORD>(csv.size()), &count,
                               nullptr);
  CloseHandle(handle);
  if (!wrote || count != csv.size()) {
    DeleteFileW(report.c_str());
    return false;
  }
  return true;
}
// Separate preview receipt: never written to the original comparator CSV.
template<class Methods>
inline bool record_v3_preview(const std::vector<double>& bpm,
                              const std::vector<uint8_t>& suppressed,
                              const Methods& method) {
  if (read_env(L"GITHUB_ACTIONS") != L"true" ||
      read_env(L"SMART_TEMPO_CI_PREVIEW") != L"1" ||
      bpm.empty() || bpm.size()>2 || suppressed.size()!=bpm.size() ||
      method.size()!=bpm.size()) return false;
  const auto root=read_env(L"RUNNER_TEMP"), fixture=read_env(L"SMART_TEMPO_CI_FIXTURE");
  if (!smart_tempo::ci_fixture::permitted(fixture,root)) return false;
  const std::wstring report=fixture+L".v3-preview.csv";
  std::string csv="index,bpm,write_suppressed,method\n";
  for(std::size_t i=0;i<bpm.size();++i){
    if(!std::isfinite(bpm[i])||bpm[i]<0.||suppressed[i]!=1) return false;
    const std::string name=method[i].get_ptr();
    if(name.size()>128||name.empty()||name.find_first_not_of(
      "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 _|:")!=std::string::npos) return false;
    csv+=std::to_string(i)+","+std::to_string(bpm[i])+",1,"+name+"\n";
  }
  HANDLE handle=CreateFileW(report.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
  if(handle==INVALID_HANDLE_VALUE)return false;
  DWORD count=0;const BOOL wrote=WriteFile(handle,csv.data(),static_cast<DWORD>(csv.size()),&count,nullptr);
  CloseHandle(handle);
  if(!wrote||count!=csv.size()){DeleteFileW(report.c_str());return false;}
  return true;
}
}  // namespace smart_tempo::ci_oracle
