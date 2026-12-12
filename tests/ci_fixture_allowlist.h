#pragma once
// Shared ephemeral-only public synthetic identity gate; production builds
// never include this header. Neither observer accepts arbitrary owner files.
#include <cwchar>
#include <string>

namespace smart_tempo::ci_fixture {
inline bool permitted(const std::wstring& fixture,
                      const std::wstring& runner_temp) {
  if (fixture.empty() || runner_temp.empty()) return false;
  std::wstring root = runner_temp;
  if (root.back() != L'\\') root.push_back(L'\\');
  if (fixture.size() <= root.size() ||
      _wcsnicmp(fixture.c_str(), root.c_str(), root.size()) != 0)
    return false;
  constexpr const wchar_t* suffixes[] = {
      L"\\synthetic-oracle\\pulse_60.wav",
      L"\\synthetic-oracle\\pulse_128.wav",
      L"\\synthetic-oracle\\raw_route_multitempo.wav",
      L"\\synthetic-oracle\\pulse_120_sparse.wav",
      L"\\synthetic-oracle\\silence.wav",
      // Prospectively frozen public synthetic generalization cohort; no owner audio.
      L"\\synthetic-oracle\\probe_72_regular.wav",
      L"\\synthetic-oracle\\probe_104_offbeat.wav",
      L"\\synthetic-oracle\\probe_132_swing.wav",
      L"\\synthetic-oracle\\probe_156_half_pulse.wav",
      L"\\synthetic-oracle\\probe_90_polyrhythm.wav",
      L"\\synthetic-oracle\\probe_150_sparse.wav",
      // Separate route-coverage-only composite stimulus, with no BPM oracle.
      L"\\synthetic-oracle\\low_continuous_overlay.wav",
      L"\\synthetic-oracle\\low_continuous_unreached.wav",
      L"\\synthetic-oracle\\low_continuous_jittered_unreached.wav",
      L"\\synthetic-oracle\\supplemental_policy_pair.wav",
      // Only generated temporary CUEs: normal foobar genre routing controls.
      L"\\synthetic-oracle\\pulse_60_chill.cue",
      L"\\synthetic-oracle\\low_continuous_overlay_chill.cue",
      L"\\synthetic-oracle\\low_continuous_unreached_chill.cue",
      L"\\synthetic-oracle\\low_continuous_jittered_unreached_chill.cue",
      L"\\synthetic-oracle\\supplemental_policy_chill.cue",
      L"\\synthetic-oracle\\supplemental_policy_unmatched.cue",
      L"\\synthetic-oracle\\supplemental_policy_high.cue",
      L"\\synthetic-oracle\\raw_route_multitempo_chill_acapella.cue",
      L"\\synthetic-oracle\\raw_route_readmission_chill_acapella.cue",
      L"\\synthetic-oracle\\raw_route_multitempo_hardcore.cue",
      L"\\synthetic-oracle\\raw_route_multitempo_acapella_unmatched.cue",
  };
  for (const wchar_t* suffix : suffixes) {
    const std::size_t n = std::wcslen(suffix);
    if (fixture.size() >= n &&
        _wcsicmp(fixture.c_str() + fixture.size() - n, suffix) == 0)
      return true;
  }
  return false;
}
}  // namespace smart_tempo::ci_fixture
