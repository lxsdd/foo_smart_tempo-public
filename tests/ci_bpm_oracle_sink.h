#pragma once
#ifndef SMART_TEMPO_CI_ORACLE_PROBE
#error "Only the ephemeral CI host probe may include this result observer"
#endif

// Diagnostic values ONLY; no change to MIR selection and NO media/tag writes.
// The observer is compiled out of every personal/distributable component.
#include <Windows.h>
#include "ci_fixture_allowlist.h"
#include "../src/foo_smart_tempo/v3_native_input.h"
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
                              const Methods& method, metadb_handle_list_cref tracks,
                              const Methods& explanations) {
  if (read_env(L"GITHUB_ACTIONS") != L"true" ||
      read_env(L"SMART_TEMPO_CI_PREVIEW") != L"1" ||
      bpm.empty() || tracks.get_count()!=bpm.size() || suppressed.size()!=bpm.size() ||
      method.size()!=bpm.size() || explanations.size()!=bpm.size()) return false;
  const auto root=read_env(L"RUNNER_TEMP"), fixture=read_env(L"SMART_TEMPO_CI_FIXTURE");
  if (!smart_tempo::ci_fixture::permitted(fixture,root)) return false;
  const bool batch=smart_tempo::ci_fixture::balanced_first(fixture);
  if (batch ? bpm.size()!=40 : bpm.size()>2) return false;
  const std::wstring report=fixture+L".v3-preview.csv";
  std::string csv="index,bpm,write_suppressed,method\n";
  for(std::size_t i=0;i<bpm.size();++i){
    if(!std::isfinite(bpm[i])||bpm[i]<0.||suppressed[i]!=1) return false;
    // Re-admit the actual post-worker selection in order. A swapped,
    // removed or duplicate handle must not inherit another row's result.
    if (batch) {
      const auto expected=smart_tempo::ci_fixture::balanced_slot(fixture,i);
      smart_tempo::v3::NativeInput selected;
      if (!tracks[i].is_valid() || tracks[i]->get_subsong_index()!=0 ||
          !smart_tempo::ci_fixture::permitted(expected,root) ||
          selected.admit(tracks[i]->get_path(),fb2k::noAbort) ||
          !selected.matches(expected.c_str())) return false;
    }
    std::string name=method[i].get_ptr();
    if(name.size()>128||name.empty()||name.find_first_not_of(
      "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 _|:")!=std::string::npos) return false;
    // Paired decisions carry zero scalar BPM. Check both numbers actually
    // returned to the dialog, without exporting arbitrary diagnostic text.
    if (batch && name.starts_with("V3 preview | layers ")) {
      const std::string note=explanations[i].get_ptr();
      const std::string lead="Two simultaneous pulses at ", middle=" and ", tail=" BPM";
      const auto split=note.find(middle,lead.size());
      if (bpm[i]!=0. || !note.starts_with(lead) || !note.ends_with(tail) ||
          split==std::string::npos || split+middle.size()>=note.size()-tail.size()) return false;
      const auto a=note.substr(lead.size(),split-lead.size());
      const auto b=note.substr(split+middle.size(),note.size()-tail.size()-split-middle.size());
      for (const auto* value : {&a,&b}) {
        if (value->empty() || value->size()>6 ||
            value->find_first_not_of("0123456789.")!=std::string::npos) return false;
      }
      name+=" | bpm "+a+" "+b;
    }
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
