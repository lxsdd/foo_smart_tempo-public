# Smart Tempo 3.0 — isolated research source import 01

This is the first bounded, byte-identical source block from the locally developed
R6c research package. It is not linked into the ordinary component or native
probe, and cannot authorize metadata writes. Legacy PR44 and the original
source workflow are untouched. Frozen comparison commit: 6b7c5445225707848b1fb42bd0bcb89bc04f4e33.
Controller PR20 authorizes separate CHAT PR45 and AGENT PR46.
The historical Legacy native CI failed; this import is not Legacy or v3
native qualification.

Provenance: R6c ZIP SHA256
90737c0e3438a4d94b1ffd3d9b665e85ae09122b5aa597e5eb72ce5792337add.
Archive integrity and all 262 listed SHA256 entries checked locally.
Six first-party research source/test files reviewed and imported by exact
Git blob identity; no archive, audio, private source, reference manifest,
raw results, binaries or external dependencies imported. Synthetic constants
in unit tests are not engine inputs. Source block is original work in the
current Smart Tempo research conversation, not copied from the historical
private repository.

Scope: frame/read coverage and source identity, six-band spectral flux with
per-channel power, observed-onset lag candidates and local window analysis.
No final selection/fusion, confidence calibration, native host or Legacy
comparison yet. Keep this explicit research boundary until later reviewed
blocks are integrated.

Local verification on the exact imported bytes (2026-12-05):
31/31 contract and 23/23 feature/local tests under GCC and Clang ASan/UBSan.
For reproduction from this directory:

    g++ -std=c++17 -Wall -Wextra -Wpedantic -Werror -O2 test_contract.cpp -o /tmp/stv3-contract
    /tmp/stv3-contract
    g++ -std=c++17 -Wall -Wextra -Wpedantic -Werror -O2 test_features.cpp -o /tmp/stv3-features
    /tmp/stv3-features
    clang++ -std=c++17 -Wall -Wextra -Wpedantic -Werror -fsanitize=address,undefined -g test_contract.cpp -o /tmp/stv3-contract-san
    /tmp/stv3-contract-san
    clang++ -std=c++17 -Wall -Wextra -Wpedantic -Werror -fsanitize=address,undefined -g test_features.cpp -o /tmp/stv3-features-san
    /tmp/stv3-features-san

Review limitations: the R0 witness is structural, not a reconstruction of
the causal selection; Coverage is a public aggregate and direct callers
must supply validated spans; external feature boards are not a hardened
untrusted-input interface. No claim of production performance or musical
accuracy. Next import the reviewed tracking/multiview/fusion/capture blocks,
then review R8e native ingress and independent evidence replay; keep
AGENT qualification on its own branch and pin an actual reviewed engine
commit/tree, not this incomplete import as a complete candidate. The separate
native v3 CI remains NOT_RUN until its actual workflow/job is registered.


## Source import 02 — tracking, structure, acoustic views and fusion

Ten additional R6c C++ source/test files are imported by exact reviewed blob
identity. The original source archive and all 262 checksum entries were
rechecked. No audio, reference corpus, raw research reports, archives,
binaries or private source were imported. All 16 C++ files remain in the
isolated research path; no normal component, SDK probe, legacy algorithm,
writer, or workflow change.

The tracking layer chooses observed local pulses across six-second windows,
assigns non-overlapping ownership, and returns observed beat segments and
stable/variable/partial/ambiguous/insufficient status. Structure diagnostics
estimate recurring accent cycles and bound tempo transitions; they do not
assert final meter or downbeats. Background suppression retains the raw
input and timing. Eight correlated full/low/mid/high raw/robust views support
phase-based grouping and conservative fusion; candidates are not counted as
independent likelihoods. The selected scalar remains a measured source.
Experimental TSI and gap estimates are diagnostic, not calibrated confidence
or invented observed beats.

Exact-source local regression (2026-12-05): six suites, 131 assertions per
compiler. GCC C++17 -O2 and Clang C++17 ASan/UBSan (-O1 for the two inherited
suites, -O0 for the four new suites). The first combined run hit a tool
timeout; all remaining Clang suites were separately compiled and run.

| Suite | GCC | Clang |
|---|---:|---:|
| contract | 31 | 31 |
| features | 23 | 23 |
| tracking | 21 | 21 |
| quality | 18 | 18 |
| multiview | 17 | 17 |
| fusion | 21 | 21 |

From this directory, compile each test_{contract,features,tracking,quality,multiview,fusion}.cpp
as its own executable with C++17, -Wall -Wextra -Wpedantic -Werror, then run.
The fusion regression generates PCM and rejects a different source with
exactly equal BPM. Additional negative tests reject mutated local source,
parent, phase witness, score and view identity. DFT recurrence parity is
checked; microbenchmark timings are not whole-engine performance evidence.

The inherited source workflow run 47561003950 at f26b8d15b5895f1c3d8389706b1d3c76847cabd5
failed at the same frozen Legacy Win32 supplemental-positive diagnostic
gate as run 47539797001. Win32/x64 SDK builds and normal host loads passed,
x64 diagnostic and joined follow-up gates skipped, zero uploaded artifacts.
The inherited workflow did not exercise the isolated v3 import. No gate
was weakened or relabeled. Separate v3 native CI is NOT_RUN pending the
registered qualification workflow on PR46.

Remaining: review/import hierarchy, phase-path and isolated streaming
capture, then R8e guarded SDK adapter/receipts and independent qualification.
This is a portable research selection path, not native integration,
calibrated confidence, musical superiority or product acceptance.


## Source import 03 — metric diagnostics, PCM capture and complete evidence

Eleven R6c C++ files and four R8e headers are imported byte-identically.
The R6c 262-entry SHA256 manifest and R8e 82-entry SHA256 manifest were
reverified locally. R8e compact ZIP SHA256:
582e36892a7090348830eec048497f85627949f91829b2be4ddec41b0aecd0bb.
All 16 inherited source/test blobs match the reviewed local sources; common
R6c/R8e source bytes match. No internal include dependency is missing.
First-party research source only; no ZIP, audio, binaries, private source,
raw research measurements, reference BPM or private library data imported.

- Hierarchy: cycle lengths 2–7, cross-validated recurring accent models,
  observed nesting, exact-source accent preference. The preference is
  diagnostic, not terminal; an ambiguous result stays ambiguous.
- Alternative phase path: retain candidates, disallow incompatible overlap
  edges, split on unproven continuity. Not promoted over existing fusion.
- Structure evidence: separate observed level, flux and spectral changes,
  not a qualified section/downbeat detector.
- ShadowSession: contiguous known-length PCM, fixed format, bounded sample
  chunks and feature budget, cooperative cancellation, eight perspectives.
  Diagnostic raw-pulse conflicts do not change the existing decision.
- CaptureContract: independent expected PCM SHA256, explicit EOF, exact frame
  count and channel layout, no seek/resample/pad/clamp. Validates float/double
  samples before conversion. SHA256 is checked against standard test vectors.
- R8e receipt: actual all-view onset/candidate boards and selected source/
  index, terminal/segment evidence; complete string before publication.
  The C++ replay uses the same implementation; this is not independent
  verification or proof of native origin.
- Strict PCM16 WAV carrier admission and before/after digest checks. No
  decoder callback before successful admission; failed capture or mutation
  yields no record. The test_guarded_fixture.cpp is an explicitly adapted
  R8e test (removed the fixed manifest include and three membership checks,
  leaving all 18 generic capture/admission checks). Qualification owns its
  own frozen independent corpus. No existing safety condition in the actual
  engine/capture code was changed.
- foobar_shadow_capture_candidate.hpp is the exact staged low-level SDK
  decoder adapter. Both CI macros required. NOT compiled under SDK/MSVC and
  MUST NOT be called without separately verified physical-path and fixture
  membership guards. Do not register in the normal analyzer, menu, factory
  or writer. Windows lease, verified SDK resolution, isolated host entry
  and independent external runner/decision replay still pending.

Current-turn exact-source regression results: GCC C++17 -O2 and Clang
C++17 -O0 with ASan/UBSan, -Wall -Wextra -Wpedantic -Werror.

| New suite | GCC | Clang |
|---|---:|---:|
| hierarchy | 16 | 16 |
| phase_path | 17 | 17 |
| section | 7 | 7 |
| shadow | 21 | 21 |
| native_capture | 28 | 28 |
| guarded_fixture (generic) | 18 | 18 |
| total | 107 | 107 |

Six unchanged earlier suites have 131/131 historical local assertions per
compiler; not re-executed in this import. Combined cumulative 238 assertions
per compiler across 12 suites, not a new whole-corpus run. The original
R8e 21/21 guarded test was also run locally before the generic adaptation,
but its three frozen-table assertions are not part of this source import.
Compile/run each new test separately as in the earlier instructions.

Inherited source CI #47564308793 on 357953b4940fa7676e3c4040c84afef3862c7edb: actual Win32/x64 SDK builds and
normal host loads PASS, legacy Win32 diagnostic fails with "Decoded host did
not prove a selected supplemental source through the indexed terminal writer";
x64 diagnostic/joined gates skipped, zero artifacts. Same frozen Legacy
failure, v3 tests are not part of inherited workflow. No modification,
downgrade or bypass of Legacy gates. Independent v3 native CI remains NOT_RUN.

Next: complete guarded Windows physical-file binding and isolated SDK entry,
review source-only no-write handoff to PR46. The separate v3 native
qualification workflow, independent input/decision replay and actual host
results belong to AGENT, not this CHAT-only engine route. No confidence
calibration, musical superiority, real media or release authorization.


## Source import 04 — guarded native host entry and qualification boundary

Six R8e path/lease/request source and test files imported byte-identically.
The R8e archive SHA256 remains
582e36892a7090348830eec048497f85627949f91829b2be4ddec41b0aecd0bb;
82/82 manifest entries verified. Four new/adapted C++ files connect the
native lease, generic input-only fixture contract and isolated host entry.
The lease is retained across receipt publication, unlike the earlier R8e
prototype. The original research fixture table is deliberately NOT imported.
No engine selection, production writer, existing Legacy probe, test gate,
or workflow is changed.

Qualification integration contract (PR46 owns the independent generator,
table, CI, supervisor, scorer and acceptance):
Generate tests/v3_shadow/qualification_fixture_specs.hpp before building
with /p:SmartTempoV3SyntheticShadow=true. It must include
probe_fixture_contract.hpp and provide, in namespace
smart_tempo::rhythm_v3_qualification:
- inline constexpr std::size_t fixture_count (1..1000).
- inline rhythm_r8c::ProbeFixture fixture_spec(std::size_t index), rejecting
  out-of-range indices. Each result contains only sample rate, channel
  count, frame count, expected WAV and normalized PCM SHA256, and independently
  specified nonzero channel mask. No reference BPM, labels, music paths or
  selection hints. Count/index and hashes must be independently frozen.

The native entry is excluded from normal and Legacy builds; the explicit
MSBuild option rejects simultaneous Legacy and v3 probe properties, and
requires the generated header. Ordinary project content is otherwise
unchanged. No separate workflow is authored or run by CHAT.
The isolated runner must establish a fresh trusted local NTFS directory,
verify DLL/process identity, set GITHUB_ACTIONS=true, SMART_TEMPO_V3_PROBE=1,
RUNNER_TEMP, SMART_TEMPO_V3_TOKEN (32 lowercase hex) and
SMART_TEMPO_V3_INDEX (canonical decimal); no SMART_TEMPO_CI_FIXTURE.
The request derives smart-tempo-v3-<token>/fixture-NNN.wav. The runner must
create receipt-NNN.json.ready only after actual host readiness, impose an
external hard timeout, verify byte/metadata identity and inspect the
complete receipt-NNN.json. The 90s cooperative deadline does not bound a
blocked decoder. No result file overwrite; temporary output may remain on
process kill and must fail qualification. No public raw output/artifacts.

Portable current-turn exact-source tests (GCC C++17 -O2 and Clang C++17
-O1 ASan/UBSan, warnings as errors): path policy 63/63, request/one-shot
27/27, generic fixture contract 11/11 per compiler, 101/101 total.
Previous 238/238 per compiler retained as historical local evidence, not
rerun. Native lease test source provided, NOT_RUN on Windows. The native
adapter and project switch have not been compiled with MSVC or the SDK.
The strict path/NTFS/format restrictions apply only to synthetic CI.
Actual Windows sharing, hardlink/reparse behavior, SDK reported path,
decoder's internal file handle, layout, result publication, cancellation
and no-write behavior must be established by independent native tests.
No hostile concurrent-process/ACL security proof or musical superiority.
No generated fixture header is shipped by CHAT, so this is not yet a
standalone runnable v3 qualification build.

Use this source commit/tree as the candidate for independent review and
pinning on PR46. The separate v3 native CI remains NOT_RUN until the actual
workflow/job is registered. Legacy source CI is separate and retains its
known failure, not a basis for a v3 PASS.


## Source development 05 — exact-arithmetic feature extraction optimization

The isolated feature extractor now caches its per-instance FFT bit reversal,
twiddle recurrence and bin-to-band map. It reuses FFT and magnitude buffers
across windows/channels. The reference direct FFT remains unchanged and is
used by the regression. No shared mutable cache or new dependency. No change
to analysis geometry, arithmetic accumulation order, thresholds, tie breaks,
candidate/source identities, fusion, warnings, holds or writer paths.
The extra per-instance scratch/plan memory is O(FFT size), bounded at 8192
points for the existing supported rates. Whole-process peak RSS and parallel
resource behavior are not yet qualified. Native MSVC parity remains required.

Current-turn local exact-source verification, GCC C++17 -O2 and Clang C++17
-O1 ASan/UBSan, -Wall -Wextra -Wpedantic -Werror:
- test_fft_plan.cpp: 74/74 per compiler. Bitwise complex FFT parity (8 sizes,
  3 inputs); independent direct-window feature comparison at 7 sample rates
  (8–192 kHz), 1/2/8 channels, irregular PCM blocks, discontinuity reset,
  invalid plan size/extent and exhausted feature budget.
- Existing features 23/23, native_capture 28/28, fusion 21/21 per compiler
  re-executed, total 146 current-turn assertions per compiler.
- 99/99 complete portable R8e fixture receipts byte-identical to frozen
  per-compiler prior output, on EACH compiler (198 actual decodes; checked
  before/after carrier hash). This includes all original candidates, local
  boards, Source-IDs, indices, beat segments and replay observations.
  No native decoder, independent holdout or accuracy improvement claim.
  Existing local disposable synthetic inputs/receipts were reused; no
  research fixture files, raw receipts, labels or archives added to Git.

Reproduction of the new regression: compile test_fft_plan.cpp separately
with the same options as the other portable C++ tests and execute it.
Local GCC exploratory timing, alternating old/new, one warmup each,
median of three timed runs per configuration, same PCM and frame count:
| Rate / channels / seconds | Old ms | New ms |
|---|---:|---:|
| 16000 / 1 / 6 | 24.884 | 16.282 |
| 44100 / 2 / 6 | 158.662 | 98.091 |
| 48000 / 2 / 6 | 159.028 | 103.770 |
| 96000 / 2 / 3 | 176.422 | 100.779 |
| 192000 / 8 / 2 | 910.402 | 550.654 |

This is extraction including plan setup and PCM pushes, not native
end-to-end performance. Six existing portable guarded-receipt cases timed
with the same alternating method (whole subprocess including admission,
decode, analysis, serialization and output capture) showed old/new median
ratios 1.137–1.892 with byte-identical results. Small local samples, not
a qualified resource scorecard or speed guarantee.

The previous exact-SHA inherited CI #47567671438 built both architectures
and loaded both ordinary hosts successfully, then failed at the existing
Legacy Win32 diagnostic/no-write gate; x64/joined gates skipped, zero
artifacts. No Legacy source/gate change. The isolated v3 native path is
NOT_RUN until independent qualification registers and runs its workflow.
PR46 may pin this commit or the earlier import-04 commit after review;
do not silently change a pinned comparison baseline. Reuse the same
inputs and report actual native resource costs and source identity.


## Source development 06 — fail-closed native probe startup

The isolated v3 host callback now distinguishes a genuinely missing ready
marker from denied or invalid attribute lookups. Only ERROR_FILE_NOT_FOUND
permits waiting; directories, reparse points, device objects, and other
lookup failures reject the case. Existing final or partial receipt objects
also reject before fixture admission/decoder work, including while waiting.
Stale timer callbacks are ignored, and rejected requests stop the timer and
clear the pending request. The no-replace publication guard remains in place
to reject a later collision; no stale output is deleted by startup.
The portable request entry also rejects fixture counts outside 1..1000.

Local exact-source C++17 GCC -O2 and Clang -O1 ASan/UBSan, warnings as errors:
test_probe_start.cpp 39/39 and original test_shadow_probe_request.cpp 27/27
per compiler. The new suite exhaustively tests 27 combinations of marker,
final and partial path status, unknown states and manifest count bounds.
Five independently compiled GCC mutations (accept stale final, accept stale
partial, accept invalid marker, start before readiness, accept oversized
manifest) were all detected. Native Win32/x64 adapter compilation and actual
filesystem error/marker/timer/no-write behavior remain NOT_RUN here.
Qualification should exercise denied lookup, missing parent, directory/reparse
marker, stale final/partial, late output collision and a valid ready transition
in its disposable runner environment. Path attributes are not proof of
hostile-process isolation; existing lease, atomic publication, runner ACL and
external timeout requirements are unchanged.

No change to the BPM algorithm, measured source identity, confidence, writer,
normal host entry or frozen Legacy diagnostic. Inherited source workflow
47569578891 at b4972c912cc94b197babfaf2e901b7a4b847d154 built and loaded both
normal hosts but failed the existing Win32 supplemental-positive diagnostic;
x64 diagnostic/joined gates skipped, zero uploaded artifacts. This inherited
workflow does not qualify the v3 probe. The independent v3 native path still
requires its own registered qualification workflow and actual execution.


## Source development 07–08 — coverage integrity and complete track replay

Reject malformed coverage summaries (including a forged denominator yielding
200 percent), nonfinite quantile input or result, and unknown terminal enum
values. Complete the existing tracker replay checks for derived coverage,
all six tempo-statistics fields, all five local evidence fields, alternative
source identity/order, and the complete relation ledger (identity, ratio,
exclusive support). This does not change the valid path-selection algorithm,
thresholds, source ordering, receipt schema, native adapter, or writer.
Same-implementation replay verifies internal consistency, not independent
musical truth or authenticity of the input board.

Current-turn C++17 GCC -O2 and Clang -O1 ASan/UBSan, warnings as errors:
test_contract 31/31, test_contract_integrity 30/30, test_tracking 21/21,
test_tracking_integrity 42/42, totaling 124 assertions per compiler.
The unchanged source dependencies and original test sources were verified
against their original Git blob SHAs. The new tracking test fails on the
original validator (forged coverage), then passes on the cumulative candidate.
It includes six actual synthetic PCM extraction/tracking/replay cases and
separate deliberately constructed board controls for competing 3:2 pulses
and local alternatives; the latter are not native audio accuracy evidence.
Six separately compiled mutations of the new replay checks were detected:
coverage, statistics, alternatives, relation count (bounded traversal),
relation fields, and local scores. The earlier block-07 local parity harness
was rerun: 1000 tempo-statistic and 5000 quantile cases bitwise identical on
each compiler, compared with the original implementation. That local
harness is not a new checked-in independent corpus. The complete portable
eight-view receipt corpus was not rerun in this block.

Reproduce the four checked-in suites by compiling each separately with
C++17 and -Wall -Wextra -Wpedantic -Werror. No calibrated confidence or
analytical superiority claim. Native qualification belongs to PR46.

Inherited CI #47570917915 on 53fc2d0f22c149df8cf2f60cdedd26a4005884af:
both native SDK builds, normal host loads and diagnostic dispatcher builds
PASS. Existing Legacy Win32 supplemental-positive diagnostic FAIL at
tests/diagnostic_live_host_smoke.ps1:547; x64 diagnostic and joined gates
skipped, zero uploaded artifacts. This is the known frozen Legacy failure,
not a v3 result. No changes to its source, tests or gates. New v3 native
qualification remains NOT_RUN until separately registered and executed.


## Source development 09 — phase-supported beat-segment continuity

The primary research tracker previously joined adjacent locally selected
pulses whenever a boundary interval was plausible and the BPMs were close.
Equal tempo does not establish a shared phase. Require actual overlap,
adjacent ownership, at least two observed matches per side, one-to-one
matching within min(25 ms, 10 percent of the faster period), and support
of at least 70 percent of the larger overlap board. Reuse the existing
exploratory phase-path tempo similarity (.04 log ratio) and phase operating
point. Split at unproven continuity, tempo transitions or gaps; do not
interpolate a missing beat or replace an observed candidate.

This is an isolated research algorithm change, not just validation. The DP
candidate path and its scoring, exact local sources and measured BPMs are
unchanged. Segment membership and interval statistics may change; downstream
coverage-related research status and fusion may consequently change.
The separate experimental phase-path implementation is unchanged; shared
implementation consolidation and broader comparative evaluation remain open.
No production writer, metadata prior, Legacy code or gate is changed.

Exact local source, C++17 GCC -O2 and Clang -O1 ASan/UBSan, warnings as errors:
test_track_phase_continuity 71/71; previous contract 31/31, contract_integrity
30/30, tracking 21/21, tracking_integrity 42/42; 195 assertions per compiler.
The pre-fix tracker failed four of nine constructed segment-control cases:
26 ms and 100 ms phase displacement at equal BPM, touching supports without
overlap and an overlap containing only one observed beat. The boundary
control used 120 BPM with the 25 ms tolerance inclusive. Six independently
compiled GCC mutations were detected: missing bridge guard, expanded
tolerance, one-event admission, smaller denominator, weaker shared fraction
and ignored ownership gap.

Ten actual synthetic PCM inputs (8/16 kHz, five phase shifts, 24 seconds)
were analyzed using the original extractor, periodicity and tracking
pipeline on each compiler. Stable versus partial status, observed segment
provenance and local window count passed. A separate local comparison of
the original and new trackers returned identical source IDs, BPMs, matched
frames, segment frames, status, coverage and hexfloat tempo statistics for
all ten inputs per compiler. These are development controls, not evidence
of improved musical accuracy or a held-out independent corpus. The old
tracker already handles the larger phase shifts in those PCM controls.
Full eight-view receipt parity, Win32/x64 SDK analysis, native resources
and independent superiority comparison remain NOT_RUN for this change.

Inherited CI #47572203178 at 4f8fef942b476badea8d40b05b22d23698e207e4:
both normal native builds and host loads PASS; known Legacy supplemental
selection diagnostic fails at tests/diagnostic_live_host_smoke.ps1:547,
zero uploaded artifacts. This is separate from the isolated v3 algorithm
and must not be interpreted as a native v3 test or be downgraded.


## Source development 10 — distinguish missing acoustic context from zero accents

Move the existing spectral accent-profile calculation into a directly
testable header rhythm_accent.hpp; the existing hierarchy Member overload
delegates using the exact candidate identity, BPM and matched frames.
A beat whose raw feature neighborhood is absent no longer becomes a zero
accent. Exclude its incomplete cycles instead. Actual observed zero flux
remains a valid observation. Validate raw feature extent, chronological
order, finite/nonnegative flux and all matched positions even for short
sources. Bound cell conversion before rounding and clip the feature search
to the observed extent without unsigned overflow. Enumerate potential
complete cycles from actual occupied cell starts, rather than scanning
empty cell ranges. The existing alternating-complete-cycle fit, operating
points and scalar fusion decision are unchanged. This is research metric
evidence, not new terminal meter/tactus selection, confidence or a native
receipt schema change.

Exact original hierarchy blob 8897b6667490ad15d5f99dd468740c2522839120
was verified locally. For the before/after unit test the exact original
accent function and struct were extracted, using a Member adapter matching
the source fields. The original implementation failed six of 33 controls:
incomplete cycle admission, false periodic accent evidence from missing
contexts, unordered/duplicate/out-of-extent feature clocks and a foreign
short source. The new actual header passed 33/33 under GCC -O2 and Clang
-O1 ASan/UBSan with warnings as errors, including six generated PCM inputs
at 8/16 kHz, with measured candidate selection for the test only and
2/3/4-beat accent motifs and exact source witnesses. The 120 BPM proximity
is used by the test to inspect a measured candidate, not by the engine
to decide a BPM. These controls are not an independent accuracy corpus.

GCC previous five suites passed 195/195, giving 228/228 in this block.
Clang previous contract, contract-integrity, tracking and tracking-integrity
suites passed 124/124, plus the 33 new controls, giving 157/157 completed.
The longer Clang phase-continuity rerun timed out (not PASS this turn).
The full hierarchy wrapper and eight-view native integration were not
compiled/tested locally in this block; the wrapper is a direct delegation
and requires downstream qualification. No new mutation-suite result or
resource benchmark claimed. No production writer or Legacy changes.

Inherited CI #47573740700 at c6327542a48c5cf36c5572442d2931a985326326:
both SDK builds and normal host loads PASS, existing Legacy Win32
supplemental-selection diagnostic FAIL at diagnostic_live_host_smoke.ps1:547,
zero artifacts. Separate v3 native qualification remains NOT_RUN.


## Source development 11 — observed-flat metric evidence and isolated capture

Distinguish a nonzero, observed flat accent profile from missing or silent
evidence. The new opt-in flat profile is emitted only if every complete
cycle within the measured candidate's grid from its first to last matched
cell is present and the existing zero-baseline/mean thresholds are met.
This is not proof of entire-track acoustic coverage. It has no defined
predictive R2 or accent phase. Existing nonflat-only accent_profiles calls
remain compatible; hierarchy explicitly requests the additional evidence.
Retain actual cycle start frames for flat and nonflat profiles. A flat
profile is never a positive accent witness.

The original 1:2:4 metric preference can now distinguish missing negative
evidence from observed absence of contrast. Do not change its exploratory
decision thresholds, fusion, terminal BPM, Hold or writer. Evaluate this
separate preference in ShadowSession only for the existing unresolved
metric-hierarchy gate, using the original three decision witnesses and raw
features before disposal. At most four diagnostic profiles are retained.
Other outcomes, including noninteger conflict, do not enter this gate.
Reject duplicated or foreign witness identities, malformed profile shapes,
nonfinite values, non-observed cycle/phase frames, incomplete source cycles,
and mismatched preference replay. The structural/replay check cannot
independently authenticate spectral scores after raw features are discarded.

host_result_json adds the separate top-level metric_evidence field: null
when the gate is not applicable, otherwise rhythm-metric-evidence-v1 with
ordered witnesses, profiles, cycle starts, observed accents, exact measured
preference_source/BPM (or null) and reason. Flat profiles expose phase,
R2 and contrast as null, not an invented number. The existing nested
rhythm-capture-receipt-v1 and rhythm-decision-evidence-v1 formats are
unchanged. Native scorecard compatibility and independent score
interpretation belong to PR46; this is not a native qualification result.
No new metadata/owner input, no terminal override and no write eligibility.

Exact source dependencies and original test sources checked against Git blob
IDs. C++17 GCC -O2 and Clang -O1 ASan/UBSan, warnings as errors:
test_hierarchy 16/16, test_accent_context 33/33, test_shadow 21/21,
test_native_capture 28/28, test_metric_observed_flat 44/44; 142 assertions
per compiler. The new suite includes thirteen deliberately altered ledger
rejection cases, two actual PCM inputs at 8/16 kHz through full eight-view
fusion and complete portable capture/serialization (stable unchanged
result, metric field null), and a constructed 60/120/240 candidate/feature
board control. An exact-source original/new comparison of that constructed
control returns no preference on the original and the measured 120 BPM
source on the new implementation; terminal Hold remains unchanged.
This is not an audio-derived positive metric-gate result. Six additional
exploratory layered 60/120/240 PCM signals all returned stable 240 BPM
with no metric gate. No threshold tuning or claims of correctness from
these results. Positive metric-gate reachability from actual decoded PCM,
broader rhythm quality, resource overhead, native Win32/x64 integration,
no-write and independent comparative superiority remain to be qualified.
No new compiled-code mutation suite or complete receipt-corpus parity
claimed.

Inherited CI #47575521187 at 7a8b7a523a356f441a777ac3c8ec34b81a1b9394:
both SDK builds and ordinary host loads PASS, existing frozen Legacy
Win32 supplemental diagnostic FAIL at diagnostic_live_host_smoke.ps1:547,
zero artifacts. Separate v3 native qualification NOT_RUN.


## Source development 12 — detect slower accented grids under a stable incumbent

A stable fast pulse can mask a slower rhythmic level even without the
existing unresolved-metric-hierarchy gate. The new isolated diagnostic
examines the exact measured incumbent and candidates from original full
raw view 4, for integer ratios 2, 3 and 4. Require the existing sustained
pulse evidence, phase alignment and a cross-validated spectral accent
profile at that ratio. Require matching observed accent frames, not only
a matching numeric tempo. Reuse the exploratory occupancy (.75), coherence
(.8), event fraction (.20), repetition and accent (R2 .70, contrast .25,
six cycles) thresholds; phase tolerance min(25 ms, 10 percent of the
incumbent period), 85 percent matched support. Compute profiles lazily
after the first eligible nested candidate. Out-of-range research candidates
are skipped. A larger ratio containing an already evidenced shorter
pattern is marked correlated, not an independent vote. This does not prove
that a slower level is the perceived tactus, or that its absence proves
the incumbent is correct. Do not select or halve the terminal BPM.

Add rhythm-slower-metric-v1 as separate top-level slower_metric_evidence
with ordered source identities, ratio, observed cycle starts/accents,
shared grid/accents, profile metrics and shorter_pattern flag. Existing
terminal and receipt schemas remain unchanged. Validate exact candidate
identity/order, support, observed cell/phase membership, cycle shape,
counts and correlation marker before serialization. This validates
structure and candidate support, not independent replay of spectral
scores or completeness after discarding raw features.

Actual C++17 portable capture tests, GCC -O2 and Clang -O1 ASan/UBSan
with warnings as errors: test_slower_metric 68/68, test_hierarchy 16/16,
test_accent_context 33/33, test_shadow 21/21, test_native_capture 28/28,
test_metric_observed_flat 44/44, total 210 per compiler. Fifteen modified
ledger cases rejected; no new compiled-code mutation suite claimed.
Eight synthetic PCM controls (8/16 kHz, 20 s, 240 pulse/minute, cycles
1/2/3/4) used the complete original extraction, eight-view analysis,
fusion, PCM fingerprint/EOF and host-result serialization path. Both
rates show no diagnostic for flat pulses; a measured 120 BPM alternative
for alternating accents plus a correlated fourfold candidate, a measured
80 BPM alternative for triple accents and a measured 60 BPM alternative
for fourfold accents. The stable incumbent remains 240 BPM in each case.
Weak accents produce no witness; a counterfactual opposite phase using
actual observed onsets is rejected. Diagnostic is invariant to capture
chunking in the tested case. Eight GCC original/new receipts were parsed
and were byte-identical after removing only the newly added final
slower_metric_evidence field. These are development controls, not blind
accuracy or native qualification. Existing diagnostic is read-only and
the experiment does not override Hold or adjust confidence.

Native scorecard must explicitly interpret this field and distinguish
correlated metric levels from evidence of distinct concurrent rhythms.
No native CPU/wall/RSS overhead measured yet. Native source and no-write
qualification, broader music evidence and paired superiority still open.
Inherited CI #47577232885 at 7fe65a329e2450d283a610efbe752267618c941e:
Win32/x64 ordinary SDK builds and host loads PASS, existing frozen Legacy
Win32 supplemental diagnostic FAIL at diagnostic_live_host_smoke.ps1:547,
zero artifacts. Separate v3 native qualification NOT_RUN.


## Source development 13 — temporal support of noninteger pulse relations

Keep the existing noninteger relation decision predicate, including its
global eligibility, ratio fit, exclusive-event fraction and covering-grid
suppression. An optional diagnostic ledger retains eligible pairs passing
the existing exclusivity requirement even when a third measured pulse
explains at least 90 percent of their union. Record the first covering
source in original board order and its measured coverage, not a fabricated
tempo or a proof of musical meter. Both normal and diagnostic calls return
the same unsuppressed relation list.

Partition each pair's observed extent into disjoint six-second bins,
merging a final tail shorter than three seconds. Count the two sources'
observed matched frames and their exact same-view intersection. Each local
support flag requires three observed beats, at least 65 percent of the
expected count and at least 35 percent exclusive events. These are research
support flags, reusing existing exploratory criteria, not newly calibrated
confidence or a local tempo reestimation. Joint support in a bin does not
prove that two independent musical voices coexist throughout the bin.
The existing global eligibility can omit short-lived relations. No inferred
beats, metadata, terminal change, Hold override or production writer.

The separate noninteger_relation_evidence field uses schema
rhythm-noninteger-relations-v1 and the four original raw perspectives
4 through 7, irrespective of selected source or tracking status. It
recomputes directly from the actual candidate/event boards when serializing.
Include exact source identities, ratio, global exclusivity, optional
covering source and coverage, and time bins with observed counts. Validate
the view/observation clock and source identities. Correlated perspectives
are not independent votes. Window allocation is bounded at 4096 per pair;
the diagnostic's overall resource overhead remains unmeasured.

Local exact Git-blob verified source closure: original contract, features,
periodicity, local, tracking, structure, robust, quality and multiview
headers and test_tracking.cpp. GCC C++17 -O2 and Clang -O1 ASan/UBSan,
warnings as errors: test_relation_time 102/102 and original test_tracking
21/21 per compiler. Eight synthetic 24-second PCM controls at 8 and
16 kHz, with measured 180/120 candidates, showed joint support in all
four windows for a continuous pair and only the middle two for a partial
overlap. The uniform pulse control yielded only explained noninteger pairs.
A weak third pulse control retained the measured pair; constructed
covering-grid and purely alternating time-bin controls passed. Exact
event counts conserved across half-open bins. Two additional executions
of the full eight-view extraction/tracking pipeline exercised the actual
raw-view serialization adapter, with malformed view identity/extent
rejected. Ten serialized JSON records parsed locally.

An original/new parity harness used the exact prior tracking header with
only its namespace renamed; 208/208 per compiler (eight actual PCM with
local tracking and 200 deterministic constructed boards without local
windows). Exact prior relation list, tracker status/source, coverage,
statistics, choices, alternatives, segments and replay preserved. Six
compiled GCC mutations detected: missing exclusivity, inclusive window
boundary, missing tail merge, discarded covering ledger, changed
optional-ledger relation result and duplicate source admission. The
optional-ledger output mutation initially survived and was detected
after adding the explicit combined-output control. Parity and mutation
harnesses are local evidence, not additional published test files.
The original host_result_json header receives only a new include and
one call to the locally compiled/tested serialization adapter. The
complete ShadowSession/Capture/host_result_json translation unit and
native foobar hosts were not compiled or run locally in this block.
Independent music accuracy, resource measurements, scorecard compatibility
and native parity remain NOT_RUN. No accuracy superiority inferred.

Inherited CI #47579891757 at 6933d5d71b2e4b8732550b1683c0799a9afc71d4:
both SDK builds and ordinary Win32/x64 host loads PASS, existing frozen
Legacy Win32 supplemental diagnostic FAIL at diagnostic_live_host_smoke.ps1:547.
Separate native v3 qualification NOT_RUN.


## Source development 14 — acoustic structure and selected local-rate context

Harden section_evidence before using it in the full isolated capture.
Check decoded run order, all finite/nonnegative features even in short
runs, regular hop lattice, finite prefix sums, and continuity throughout
the two adjacent acoustic contexts. A feature count alone cannot prove
continuity. Permit the existing FFT edge margin only at actual run
boundaries. Retain the existing two-second contexts, quarter-second
boundary grid, 80 percent count floor, novelty-band distance, level and
flux ratios. Compute log differences instead of overflowing ratios.
Bound candidate window scans at 65536 across runs; no fill-in.

While raw features are available in ShadowSession, collect those
descriptive acoustic summaries. At serialization join them with separate
six-second rhythmic contexts from the actual full raw view 4. Replay its
original tracker and use only consecutive observed beats inside its
already connected segments. Resolve both endpoints to their exact local
selected source, ownership and observed matched frames. Allow a cross-
owner interval only within the same replayed segment and with both
measured candidate rates within the existing .04 log-distance and 10
percent interval residual criteria. No inferred beats across phase or
silence breaks. Two consecutive intervals, at least half the context
duration and coherent rate support are needed to compare contexts.
Report similar, integer-related, distinct or unresolved selected rate,
using exploratory .04/.15 distance and .015 integer ratio tolerances.
These are descriptions of the selected path, not proof of perceived
tactus, a unique tempo change, exact transition time, or a learned music
structure classifier. Track status remains explicit; do not override Hold.

New top-level section_context_evidence uses rhythm-section-context-v1.
Store one chronological interval board with exact identities, candidate
BPMs and observed endpoint frames; each available rhythmic context
references a half-open index range. Unavailable edge contexts and
unavailable spectral distance are null. No duplicated interval payload
per overlapping acoustic row. Validate local replay and acoustic shape
before completing the receipt. Acoustic summary values are produced
before feature disposal and cannot be independently replayed afterward.
No terminal fusion, confidence, writer, or previous receipt-field change.

Actual local original/candidate C++17 closure verified by Git blob IDs.
The original function admitted an interior gap, a missing boundary
center, off-grid centers and malformed short runs, and produced
nonfinite output on finite extreme RMS. Five original failure controls
reproduced. GCC -O2 with warnings as errors: test_section_context 88/88,
test_section_capture 46/46, original test_section 7/7, total 141/141.
Clang -O1 ASan/UBSan with warnings as errors: context 88/88 and original
section 7/7 complete, total 95/95 completed. Full capture sanitizer
translation unit compiled and first two PCM records (8 assertions)
passed, but the complete longer execution hit the tool timeout, so
the capture suite is INCOMPLETE, not PASS for Clang. No new compiled-code
mutation-suite result claimed.

Ten 24-second focused PCM cases (8/16 kHz, five patterns) and two
additional phase-reset/silence-gap controls plus silence show stationary
pulse, instrumentation-frequency proxy change with similar 120 BPM,
level change with similar 120 BPM, distinct selected 120/180 BPM,
integer-related selected 120/60 BPM, and no inferred bridge over actual
segment breaks. Reusing the observed coherent cross-owner interval
allows the 120/60 control to attain sufficient right context support.
Twelve full portable eight-view capture cases at both rates include
the five patterns and silence, PCM SHA256/explicit EOF and real
host_result_json serialization, plus chunk invariance and invalid
summary rejection. Exact prior and new GCC receipts for the same twelve
inputs were byte-identical after removing only the final new field.
An additional local parser verified 972 new acoustic rows, interval
ranges, supported frame sums and both endpoint identities/BPM/ownership
against the original raw local selected candidate boards. No native
foobar host/SDK execution, independent musical accuracy, native resource
cost or scorecard compatibility inferred. These are development controls,
not a blind corpus. Resource overhead is still unmeasured.

Inherited CI #47588994346 at d75725264e0c98b989a2b386b9948c558fddeb36:
ordinary Win32/x64 SDK builds and host loads PASS, existing frozen Legacy
Win32 supplemental diagnostic FAIL at diagnostic_live_host_smoke.ps1:547,
zero artifacts. Separate native v3 qualification remains NOT_RUN.


## Full engine review and consolidation — tranche A

Owner-approved review starts from source development 14, exact commit
6410ebd21ff2aa67043fa00606da058f5afe12d6. See
[FULL_ENGINE_REVIEW.md](FULL_ENGINE_REVIEW.md) for architecture, findings,
verified corrections and remaining review register. No new analysis
features or decision thresholds. The consolidated phase/transition
kernel and DFT preprocessing, finite arithmetic and chronological
candidate matching, and eliminated redundant quality replay are tested.
The previous quality regression was stale against the stricter provenance
validator and now correctly requires rejection.

17/27 portable suites (1581 checks per compiler) passed under GCC and
Clang ASan/UBSan, including the new independent matching oracle. Exact
original/new GCC parity: 2024 valid calculation cases and 12 complete
PCM receipts, byte-identical. Full suite and native review remain open.
The new run_portable_tests.py is a portable development runner, not the
independent qualification workflow. No PASS for missing tests or native
execution. Inherited CI #47590718780 passed both ordinary SDK builds
and original-host loads, failed the known frozen Legacy diagnostic at
diagnostic_live_host_smoke.ps1:547, zero artifacts. Separate v3 native
qualification remains NOT_RUN.


## Full engine review and consolidation — tranche B

Central feature/layout/parent admission, separate contiguous-hop
requirement for event detection, finite robust floor, and validation
before masking or window slicing. Retain the distinct research
diagnostic clock policies and all valid selection arithmetic.
test_feature_contract 36/36 per compiler; exact original tranche-A
control 10 PASS / 26 FAIL, six compiled check-removal mutants detected.
All previously missing portable tests materialized and Git-blob verified.
Full portable runner 28/28 suites, 2036/2036 assertions under GCC and
Clang ASan/UBSan, both exit zero. Twelve complete PCM receipts remain
byte-identical to tranche A. See FULL_ENGINE_REVIEW.md for the superseding
gate and still-open register. Native Win32/x64 v3 qualification and
resource/accuracy comparison NOT_RUN; no production writer or release.


## Full engine review — tranche C

Digest block integrity and bounded receipt serialization; see
[FULL_ENGINE_REVIEW.md](FULL_ENGINE_REVIEW.md). New focused suite 96/96
under GCC and Clang ASan/UBSan, six compiled mutants detected, two
original digest faults reproduced, actual original PCM16 fixture admission
verified. The portable runner now lists 29 suites. Only the focused suite
was executed against this change; the original host adapter integration
and complete current suite are NOT_RUN, prior full 28/28 is historical.
No changed terminal decision, thresholds, or receipt-field definitions.
Full review remains OPEN; native qualification is independently owned.


## Full engine review — tranche D

See [FULL_ENGINE_REVIEW.md](FULL_ENGINE_REVIEW.md) for the actual capture
integration closure and envelope/warning consolidation. D 120/120 checks
per compiler across three focused suites; twelve complete PCM receipts
byte-identical to prior evidence. Full 30-suite portable gate and native
qualification NOT_RUN. No selector or threshold change.


## Full engine review — tranche E

Canonical global/local candidate admission now checks all original boards before
tracking, window generation and relations, including unselected/empty boards.
See [FULL_ENGINE_REVIEW.md](FULL_ENGINE_REVIEW.md). New 51/51 plus unchanged
134/134 focused tests per compiler, 28 baseline failures corrected, six
compiled mutations detected, 16 valid comparison outputs byte-identical.
Current full 31-suite gate and integrated native receipt NOT_RUN.


## Full engine review — tranche F

Capture-owned immutable evidence, read-only snapshot and pinned receipt
lifetime. See [FULL_ENGINE_REVIEW.md](FULL_ENGINE_REVIEW.md). Seven
integrated portable suites: 281/281 checks per compiler plus nine static
ownership assertions; twelve complete PCM receipts byte-identical to E.
Three original plausible post-capture acoustic edits reproduced.
Current full 32-suite gate and independent native qualification NOT_RUN.
No selector, threshold or JSON schema change.


## Full engine review — tranche G1

Cooperative checkpoints across active periodicity, tracking, fusion and
receipt replay; exact shared-frame counts and reused union buffer in
relations; cancelled public relation calculation leaves caller ledger
unchanged. See [FULL_ENGINE_REVIEW.md](FULL_ENGINE_REVIEW.md).
12 focused suites, 1488/1488 runtime checks per compiler GCC/Clang
ASan/UBSan. Twelve full PCM receipts and three relation views byte-identical
to F. Local relation allocation calls reduced 44–55%, cumulative requested
bytes 41–64%, median wall time increased 2–7%. No speedup/RSS or native
qualification claim. Current 33-suite full gate NOT_RUN. G remains open
for other long stages, replay and total resource cost.


## Full engine review — tranche G2

One background sort per band, reused scratch buffer and shared
quantile interpolation; two borrowed full-spectrum views; additional
cooperative feature/accent/structure checkpoints. See
[FULL_ENGINE_REVIEW.md](FULL_ENGINE_REVIEW.md).
16 focused suites, 2597/2597 checks per compiler GCC/Clang ASan/UBSan;
12 full section PCM receipts and three additional 30/90/180-second
complete captures byte-identical to G1. Local filter allocation
calls 21 to 4, full cumulative requested bytes reduced about 12%;
no general speedup, RSS or native qualification claim.
Full 34-suite gate NOT_RUN. Full review remains OPEN.
