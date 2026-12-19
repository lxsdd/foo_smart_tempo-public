# Smart Tempo 3.0 — full engine review and consolidation

Status: **PORTABLE REVIEW HANDOFF — scoped implementation review A–H complete; C01–C29 dispositioned; exact H source FULL_PORTABLE PASS on GCC and Clang ASan/UBSan. Independent native, comparative and product acceptance remain OPEN.** See the final disposition and handoff below; earlier entries record historical states.
Review baseline: engine commit `6410ebd21ff2aa67043fa00606da058f5afe12d6`, tree
`e70aec077b208aa903447340d38677c735a1ab27` (source development 14).
Only the isolated v3 engine and its portable development tests are in
scope. Legacy stays immutable; native qualification remains independently
owned by PR #46. No new analysis operating points, production writer or
publication authorization.

## Architecture and invariants

- PCM capture: fixed normalized sample format, contiguous complete extent,
  explicit EOF and canonical PCM fingerprint; carrier/path/SDK guards are
  a separate native boundary, not a feature or tempo prior.
- Features: actual sample-relative FFT centers, per-run spectral flux and
  RMS, raw and robust alternatives. Spectral masks are correlated views of
  the same audio, not independent votes.
- Candidate board: original observation/pulse identities, observed event
  matches and local windows. No synthesized tempo or inferred beats in
  the original boards.
- Tracking: local selected source, owned intervals and coherent observed
  segments. Experimental phase-path edge policy and the primary tracker
  are distinct decision policies even when they share an overlap kernel.
- Fusion: exact measured source or explicit Hold; meter, slower grid,
  noninteger and section summaries are descriptive evidence, not overrides.
- Receipt: portable serialization and replay of derived candidate evidence;
  actual native source provenance and no-write execution remain external
  qualification requirements.

Do not rename all historical research namespaces or rewrite proven DSP
solely for cosmetic uniformity. Consolidate only equivalent calculations
and retain a deliberate distinction between exploratory and active
decision policies. No threshold tuning against qualification fixtures.

## Tranche A: consolidated and locally tested

| Finding | Disposition |
| --- | --- |
| C01: Three overlap implementations plus separate frame matcher | One PhaseOverlap kernel and one ordered matcher in rhythm_tracking.hpp; phase-path and hierarchy reuse it. Tracker still requires touching ownership, unlike descriptive overlap. |
| C02: Duplicate local transition penalty | Shared transition_cost; no changed path policy. |
| C03: Candidate match membership repeatedly binary searched | Chronological cursor over already checked event order, preserving exact membership and accumulation order. Reject nonfinite derived period and overflowing event-weight sum/magnitude. |
| C04: DFT paths duplicate normalization/taper and disagree on malformed timestamps | Common validated preparation with owned clock/values. Preserve direct and recurrence arithmetic; irregular clocks use prepared direct path. |
| C05: Quality replays track twice | Retain complete validate_track replay; consume the already validated result, not a second track computation. |
| C06: Original quality test expects silent recovery from forged coverage | Original baseline abort reproduced. Update the assertion to require rejection, preserving the stricter existing provenance rule. |
| C07: No complete portable-suite entry point in engine source | Explicit test manifest and portable runner; missing or unclassified tests fail, compiler warnings fail, partial runs never report full suite. Separate native-only classification. |

Five new negative controls fail against the exact review baseline and pass
after consolidation: invalid phase tempo, finite BPM with nonfinite period,
finite weights with overflowing sum, duplicate direct-DFT clock, and
reversed direct-DFT clock. The previous quality regression also failed on
the baseline at track evidence mismatch; do not weaken that validator.

## Evidence and limits

New test_core_consolidation: 1024/1024 per compiler, including 1000
deterministic generated event-board comparisons against an independent
maximum-cardinality ordered matching dynamic program. Existing portable
regression subset: 16 suites, 557 checks per compiler. Combined:
17/27 portable suites, 1581 checks per compiler, GCC C++17 -O2 and Clang
C++17 -O1 ASan/UBSan, -Wall -Wextra -Wpedantic -Werror.
All executed suites passed, including complete twelve-case section capture,
fusion, chunk identity, and shadow/capture rejection checks. No full-suite
PASS is claimed. The exact locally available baseline headers and
original tests were checked against Git blob IDs. Local direct Git access
was unavailable (DNS); the other source/test bytes were read through the
repository connector but ten remaining portable test sources and their
fixture dependencies were not materialized into this local build. They
are present in the repository manifest and must be run at the next
consolidation gate. The full runner correctly rejected the incomplete
local checkout.

A local original/new GCC comparison, compiled against the exact two
source closures, produced byte-identical output for 2024 valid development
comparisons (1000 phase boards, 1000 candidate measurements, 24
regular/irregular tempogram cases; all 331 bins in both paths). SHA-256:
9507f7fec8d655b5c754add95acdff2aed5f5d53a6d0594be16cb972d9af79c1.
Twelve complete portable PCM receipts, including all preexisting fields,
were also byte-identical:
49e53a3fc7614455c69ed533bb0eeebd4115f9e9b1627c84ee6050bb514882b3.
No new independent music accuracy, resource benchmark, compiled mutation
campaign or native parity result claimed. Parity harnesses and generated
outputs are local evidence, not distributed binaries or private data.

Run from complete source:
```sh
python3 tests/v3_shadow/run_portable_tests.py --cxx g++ --jobs 2
python3 tests/v3_shadow/run_portable_tests.py --cxx clang++ --sanitize --jobs 2
```
Default full manifest has 27 portable suites and one Windows-only test.
The runner does not execute the latter, build the SDK or prove native
no-write. It may be independently incorporated by qualification ownership;
do not change their workflow from this branch.

## Original remaining review register — historical, see final disposition

| Domain / source | Review issue and required evidence |
| --- | --- |
| Feature input and periodicity (rhythm_features, rhythm_periodicity, rhythm_local, rhythm_robust) | Unify validated feature-clock/flux contracts at aggregate consumers; check extreme finite noise-floor arithmetic and malformed/foreign runs. Preserve reference local_pulses vs active tail-anchored tracking_windows distinction until their purposes are explicitly reconciled. Run FFT/feature/contract negative controls and independent DSP checks. |
| Tracking / fusion (rhythm_tracking, rhythm_fusion, rhythm_phase_path, rhythm_multiview) | A single phase kernel is implemented. Global/local board validation, duplicate parent scope, repeated expensive replay across finish/receipt, relation allocation and bounded cancellation still need deeper review. Do not remove independent replay safeguards for speed. Experimental solve is not an active selector. |
| Meter and concurrent rhythms (rhythm_accent, rhythm_hierarchy, rhythm_slower_metric, rhythm_relation_time/receipt) | Review complete vs partial feature context at accent neighborhoods, completeness and exact identity of optional evidence, correlated evidence without double counting. Keep distinct from final tactus decision. Run remaining metric/accent/slow-grid original regressions and mutation controls. |
| Structural evidence (rhythm_structure, rhythm_section_evidence, rhythm_section_context) | Existing gap and observed segment checks are exercised; inspect boundaries, summary completeness, transition brackets and time/space overhead. No assertion of exact musical section classification. |
| Quality and confidence (rhythm_quality, rhythm_contract) | Review scale meaning and calibration separately from numerical correctness; quality remains experimental and no production confidence is calibrated. |
| Session, receipt and resource contract (rhythm_shadow, rhythm_native_capture, rhythm_host_receipt, pcm_digest) | Derived warning ledger is mutable and currently serialized without independent replay; optional metric/slower/section summaries cannot fully authenticate completeness after raw features are discarded. Design a single owned, verified evidence model with explicit completeness and failure states. Check repeated validation/serialization cost, receipt size before allocation and cancellation latency inside lengthy stages. Preserve fail-closed and exact source provenance. |
| Synthetic carrier and native boundary (fixture_admission, fixture_guarded_capture, fixture_path_policy, probe_fixture_contract, shadow_probe_request, windows_fixture_lease, foobar adapters, native probe) | Source-level boundary read performed. Run all missing portable fixture and one-shot tests, actual Windows lease negatives, original-host decode, source binding and native cancellation/no-write. The trusted runner/OS lease contract is not proof of the decoder's actual internal handle, and native probe deadline is checked only at checkpoints. No native build or behavior inferred. |
| Test / release process | Complete 27/27 portable suite on both compilers, static analysis, targeted compiled mutations and adversarial PCM/resource tests; then independent native Win32/x64 qualification and comparative accuracy. Consolidate the architecture and review ledger after evidence. Preserve provenance and remove Legacy-derived linked implementation only during separately qualified product integration. |

Priority next: complete the missing original regression coverage and close
feature/evidence contract gaps before broader feature work. Follow with
bounded replay/resource/cancellation review and architecture consolidation.
The full review closes only when each finding has a recorded disposition,
the complete portable suite is green, and remaining native-only gates
are explicitly separated; no release or superiority inference.


## Tranche B — shared feature contract and complete portable regression gate

Baseline: `c9fce1802669cde215f17025a16bb64a534dc46c`. No new selector, thresholds, or receipt schema.
Shared checks in rhythm_features.hpp now separate the common ordered,
finite, in-extent feature run contract from the aggregate layout and
the stricter contiguous-hop requirement of index-based event detection.
Validate all frames (including short runs and excluded spectral bands)
before use. Validate FFT geometry, supported upper rate, hop and channels;
retain research inputs below the physical PCM minimum for existing
constructed controls. Do not equate feature subsets with full decoded
coverage or require read_frames to represent the original track for a
local slice. Disjoint decoded runs remain distinct observations.
Both local-window policies use the same validated parent count,
analysis identity, nonzero unique serial and span check before binary
searching feature centers. The tail-anchored and reference schedules
remain intentionally distinct.

The robust filter rejects overflow of its finite-derived noise floor.
Masking cannot hide malformed input. Tempogram, accent and section
consumers share ordered finite run validation without requiring
contiguous hops: the timestamp-based DFT still handles irregular clocks,
accent profiles retain their sparse observation semantics and section
contexts exclude missing interior hops. These are validity checks, not
calibration or new musical accuracy claims. Repeated validation scans
may incur overhead; native resource/cancellation and a more efficient
owned immutable evidence model remain open.

New test_feature_contract 36/36 GCC and Clang ASan/UBSan. Exact tranche-A
baseline with the new tests: 10 PASS / 26 FAIL under GCC, demonstrating
the old missing rejections (including a zero-hop negative control;
no original sanitizer success claimed). Six deliberately compiled GCC
mutants (missing hop, RMS, mask admission, noise floor finiteness,
duplicate parent and overlapping run checks) were detected by behavioral
test failures. No full codebase mutation score inferred.

All ten previously missing portable regression sources and their
fixture dependencies were transferred through the repository connector
and independently hash-checked; the native-only test source was also
checked but not executed. Direct local Git access still fails DNS;
raw public file access was unavailable. The 56 original source/test/runner
blob IDs used for the complete portable build were compared against the
exact tranche-A tree. The published 11 changed/new code and runner blobs
match the locally tested bytes. This is no native adapter compilation.

**Complete portable runner**: 28/28 suites, 2036 assertions per compiler,
GCC C++17 -O2 and Clang C++17 -O1 with ASan/UBSan and nonrecovering
sanitizers, strict warnings as errors. Both complete executions exited
zero (FULL_PORTABLE PASS). Includes all previous accent, FFT, contract,
guarded carrier, one-shot, metric, tracker and full capture regressions.
Twelve complete GCC PCM receipts from the same original development
inputs remain byte-identical to the already verified tranche-A output
(SHA-256 49e53a3fc7614455c69ed533bb0eeebd4115f9e9b1627c84ee6050bb514882b3).
These are controlled development inputs, not an independent paired
Legacy comparison. Windows-only lease test remains NOT_RUN. The earlier
17/27 historical result is superseded by this portable gate.

Inherited CI #47592554309 on the tranche-A SHA: ordinary Win32/x64 SDK
builds and host loads PASS, existing frozen Legacy Win32 supplemental
diagnostic FAIL at diagnostic_live_host_smoke.ps1:547, zero artifacts.
Separate native v3 qualification remains NOT_RUN.

Updated remaining review register: aggregate feature admission and shared
parent contract are consolidated; full portable regression coverage now
PASS. Deeper periodicity algorithm limits, canonical candidate/observation
board checks, accent neighborhood coverage and completeness, warning/
diagnostic integrity, common immutable evidence and repeated replay,
bounded cancellation and serialization/resource cost, static analysis and
broader targeted mutations remain open. No functional expansion until
those review findings are resolved or explicitly dispositioned with
evidence. Native-only gates remain independently owned by PR46.


## Tranche C — digest integrity and bounded receipt serialization

Baseline: `448bf813262e9026ac562cd0cd4d9d753f021246`. No changes to candidate construction,
thresholds, decision policy, Hold or previous receipt-field definitions.

C08: PCM digest updates now validate the complete supplied block and
its byte extent before modifying SHA-256 state. The original implementation
could retain a valid prefix of an otherwise rejected PCM block and silently
accept an empty update after finalization. Both failures reproduced with the
exact original digest header and both fixed. The caller must keep PCM memory
immutable throughout the synchronous call. Raw SHA-256 consumes chunks into
its existing 64-byte compression block; canonical IEEE binary32 little-
endian PCM bytes are batched in fixed 4096-byte scratch storage rather than
calling SHA update once for each sample. Signed zero, subnormal handling,
normalized range and input byte ordering remain unchanged. No altered
fingerprint format, waveform processing or decode contract.

C09: Enforce the existing 64 MiB synthetic receipt limit during
serialization rather than only at native publication. ReceiptBuffer owns a
bounded logical byte string, checks the limit before append, checks for
cancellation at each 65536-byte boundary and final delivery, and never
returns a partial result after a failed append or callback. The stream
preserves the prior classic locale and precision formatting. The logical
byte limit is not an RSS ceiling; allocation capacity and analysis state
still require measurement. The host serializer now uses this buffer,
with the existing native guard checkpoint forwarded through serialization
and called between major evidence stages. The native publication cap uses
the same constant and remains a defense in depth. The actual serialization
stage may still contain lengthy uninterrupted computation between checks;
this is not a hard in-process deadline or a proof of native cancellation.

New test_digest_receipt: 96/96 per compiler, GCC C++17 -O2 and Clang
C++17 -O1 ASan/UBSan, nonrecovering sanitizers and strict warnings as errors.
Sixty checks against independently calculated hashlib SHA-256 references
(12 generated sample lengths, five chunkings), signed zero/subnormal and
raw SHA reference vectors, all-or-none invalid PCM block handling, invalid
extent and closed digest controls. Actual stereo PCM16 fixture admission
using the original fixture_admission.hpp across the 4096-frame boundary
(4101 frames, 16 kHz), independently calculated WAV and PCM hashes;
changed final sample, truncation, appended byte and cancellation rejected.
Standard formatted JSON byte parity at exact output limit, negative one-
byte/bulk overruns, callback cancellation, clearing stream after failure,
and double-finalization controls. Six compiled GCC mutants were behaviorally
detected: byte order, partial digest mutation, closed-empty update,
missing receipt limit, missing checkpoint and missing poison on failure.

Local exploratory digest-only benchmark (GCC -O2, 15 seconds stereo
48 kHz equivalent samples hashed eight times, three alternating runs):
original 249.276/245.763/232.399 ms, new 219.224/195.867/241.328 ms.
All six digests identical, aa68062a175754c33e2a097c4eb5af52444d661384396b7c76e5795ef1525f18.
Timing variability precludes an engine/native speedup claim. No whole-
engine resource measurement.

Scope: exact local original pcm_digest.hpp and fixture_admission.hpp
Git blobs verified. New digest, buffer, test and runner blobs independently
match the locally executed bytes. Runner reports PARTIAL_PORTABLE 1/29
PASS for both compilers. The prior 28/28 full-suite result is historical,
not a PASS for this commit. Direct Git connection fails DNS; public raw
access unavailable; remaining original source closure is not materialized
in this session. The source-reviewed host receipt, guarded-capture adapter,
native probe and three additional original test_section_capture assertions
were edited in the exact repository sources but their integrated
translation unit and full 29-suite run are NOT_RUN locally. The runner
correctly rejects the incomplete full checkout. No full receipt byte
parity or native compile/runtime result is inferred from the standalone
formatted-stream test. Complete integrated regression, including original
fixture/section capture and byte-level full receipt comparisons, is
required before accepting this tranche. No new accuracy, native
performance, source identity or no-write qualification inferred.

Inherited CI #47594109142 at the tranche-B SHA: ordinary Win32/x64 SDK
builds and host loads PASS, existing frozen Legacy Win32 supplemental
diagnostic FAIL at diagnostic_live_host_smoke.ps1:547, zero artifacts.
Native v3 qualification remains NOT_RUN, independently owned by PR46.

Next review: restore and execute complete source closure (29/29 portable),
validate the original host receipt adapter, then close warning-ledger
integrity, capture-envelope validation, evidence completeness and
redundant replay/resource checks. Full review remains OPEN. No new
functional expansion, Legacy changes, production writer or release.


## Tranche D — complete capture envelope and derived warnings

Baseline: `6297d5448a014ca9ffdbeff24bcafa11a2324ceb`. No new selector, thresholds, or receipt schema.
C integration closure: the original 49-assertion test_section_capture
completed under GCC and Clang ASan/UBSan, and the original
test_guarded_fixture completed 18/18 under GCC. The twelve complete
PCM receipts (including all previous fields) are byte-identical to the
earlier A/B evidence. This closes the specific C capture integration
gap, not the full portable suite.

C10: Bind the receipt to the physical capture contract, exact decoded
extent, block count and all eight original observation identities.
Require the complete tail-anchored local window plan and its exact
parent/analysis IDs, including windows and views with no candidates.
Check every global and local event for strict timestamp order,
in-support placement and finite nonnegative strength/flux, independent
of whether a pulse references it. Extract the existing FFT geometry,
tracking support plan and section clock/count into shared helpers,
preserving arithmetic and scheduling. A full contiguous capture requires
the complete acoustic window ledger and exact observed feature counts
derived from the physical FFT/hop geometry. This is a structural
consistency check, not an independent replay of discarded raw acoustic
scores or a proof that a consistently fabricated board came from PCM.

C11: Eliminate the separately mutable warning ledger in ShadowResult.
Derive the same warning predicates from the validated original boards
at serialization, retain exact source identities/order and warning
strings using a closed enum, check cancellation during warning loops,
and bound the ratio before integer rounding. Warnings remain diagnostic,
never a vote or selector. Perform envelope validation and fusion replay
before delivering the receipt, then use the validated nested writer
rather than a second validation at that point. The direct receipt
entry point still validates. Other diagnostic replay and resource/
cancellation work remains open; this is not an immutable full evidence
model.

New test_capture_integrity: 53/53 under GCC C++17 -O2 and Clang C++17
-O1 ASan/UBSan with nonrecovering sanitizers and strict warnings.
The baseline-compatible subset (-DBASELINE) on the exact C source
yielded 3 PASS / 19 FAIL: invalid layout/channels, forged extent/block
count, missing acoustic rows, incorrect feature counts, malformed
global/local events on empty candidate boards, foreign local ID,
missing/changed local plan even with replay, and direct receipt
admission. All 19 are rejected in D. Additional controls include
24 actual extractor geometry comparisons across eight sample rates,
tail-anchored/short-run scheduling, exact receipt byte limit, three
warning kinds with constructed event boards, Hold and cancellation.
Nonempty warning controls are deliberately constructed boards, not a
claim of warning detection on real PCM. No new mutation campaign or
independent accuracy result.

D original test_section_capture 49/49 and test_guarded_fixture 18/18
both compilers. Total executed in D: 3 suites, 120 assertions per
compiler. Twelve complete D PCM receipts under both compilers are
byte-identical to C and A/B, SHA-256
49e53a3fc7614455c69ed533bb0eeebd4115f9e9b1627c84ee6050bb514882b3.
Includes actual synthetic PCM, no-write receipt, budget and cancellation
checks. Direct local Git access unavailable; exact source and tests
recovered via connector and matched Git blob IDs. Full runner now
lists 30 portable suites. Full current 30/30 gate NOT_RUN; only the
three focused suites above executed. Native-only tests, broader
mutations, complete warning PCM corpus, board validation outside capture,
optional diagnostic completeness and raw acoustic authentication,
resource/cancellation profiling, and final architecture review remain
open. No native qualification or analytical superiority inferred.

Inherited CI #47690045095 at the C SHA: ordinary Win32/x64 SDK builds
and host loads PASS, existing frozen Legacy Win32 supplemental
diagnostic FAIL at diagnostic_live_host_smoke.ps1:547, zero artifacts.
Independent PR46 has prepared a manual-only native gate at
1603b89d0da2a256f1b81d47c38da63de6fee847:
.github/workflows/smart-tempo-v3-qualification.yml,
job smart-tempo-v3-qualification, pinned engine
6410ebd21ff2aa67043fa00606da058f5afe12d6. Actual controller registration
and execution remain separate Portfolio/AGENT responsibilities.
No changes to their branch, controller, task, Legacy or release.

Next: restore complete portable test manifest and run all 30 suites
on exact D source, then consolidate remaining canonical board checks
and optional acoustic evidence ownership/completeness. Keep functional
expansion paused until review findings are dispositioned.


## Tranche E — canonical candidate board admission

Baseline: `c73643db1c67c542bc5f6191539d4f9ee6069940`. No changes to candidate construction, decision
thresholds, diagnostic schemas or terminal policy.

C12: Introduce one structural ResearchResult admission contract
(rhythm_board.hpp) for all supplied global and local observations, events
and pulses, not just the selected candidates. Validate matching event-board
cardinality, nonzero unique serials within a shared analysis identity,
chronological disjoint observation extents, exact parent IDs, half-open
support, strict event and matched-frame order, finite nonnegative event
strength/flux and finite accumulated weight, positive finite tempo and
derived period, finite unit-range candidate support measures and actual
matched-event membership. Parent lookup is indexed; match membership
uses a chronological cursor. Sparse local subsets retain their original
decoded extent but must have events and matches inside their actual
support. This is structural consistency, not independent authentication
of acoustic values.

Use the same validator in both original window schedules, the public
relation/diagnostic entry points and primary tracking. Validate all local
windows, including those outside the selected observation, before early
Hold/insufficient returns: reject orphan parents, reused local analysis
IDs across observations, mismatched original extents, support outside the
parent, unordered start/midpoint, and more than the existing 4096-window
budget. Do not require the full capture's exact tail-anchored schedule
for this general research API. Preserve the existing scoring and selected
path; the internal relation calculation reuses admission already done
by track. Direct measure retains its own defensive input contract. No
change to native capture envelope or its separate event checks here;
unifying those and measuring additional validation/replay overhead remain
open.

New test_board_integrity: 51/51 under GCC C++17 -O2 and Clang C++17 -O1
ASan/UBSan, nonrecovering sanitizers and strict warnings. Exact baseline
with the same test: 23 PASS / 28 FAIL under GCC, reproducing the missing
rejections. All 28 now pass. Six deliberately compiled GCC mutants were
behaviorally detected: bypass flux validation, match membership, pulse
support ranges, local analysis identity uniqueness, foreign local parent
rejection and both window schedules' board admission.

Unchanged test_tracking 21/21, test_tracking_integrity 42/42 and
test_track_phase_continuity 71/71 on both compilers. Total 185/185 checks
per compiler (4 focused suites). Ten original source/test blob IDs of
the exact D closure were independently checked. Actual PCM controls:
six disjoint-run cases at 8/16 kHz, 90/120/150 BPM, plus two 24-second
180/120 dual-pulse signals at both rates. Fourteen tracking outputs
(two constructed, twelve actual observed-run paths), and two actual
ordered relation ledgers (all fields, time bins and source witnesses)
were byte-identical across baseline GCC, candidate GCC and candidate
Clang ASan/UBSan, SHA-256
873d01a4bc43622cfd9cf9447e9a2f109755337173e1a7ff1040f1d16e37ded0.
This is not full receipt parity, independent music accuracy, or native
qualification.

The current session's local checkout was unavailable; direct Git still
fails DNS. Exact relevant sources restored from connector and verified,
not replaced with mock headers. Runner manifest now lists 31 portable
suites. Current complete 31/31 gate NOT_RUN; only the four focused suites
above were executed. The full host receipt/capture translation unit,
other existing portable suites, native compilation, memory/time overhead
and cancellation inside board scans are NOT_RUN in this tranche.
Do not infer current full-suite PASS from B. Need full integrated
regression before final review acceptance.

Inherited CI #47700011761 on the D SHA: ordinary Win32/x64 SDK builds
and host loads PASS, existing frozen Legacy Win32 supplemental diagnostic
FAIL at diagnostic_live_host_smoke.ps1:547, zero artifacts. PR46 at
1603b89d0da2a256f1b81d47c38da63de6fee847 contains the separate staged
native workflow; actual controller required_jobs still empty, NOT_RUN.
Portfolio registration and AGENT execution remain separate; no writes to
PR46, controller, task or Legacy.

Next: restore full portable closure and execute all 31 suites; close
remaining evidence ownership/completeness (raw acoustic summaries),
repeat/replay and resource/cancellation findings. Functional expansion
remains paused. Full review remains OPEN.


## Tranche F — capture-owned immutable evidence and publication lifetime

Baseline: `510481a9e874aa347222ef2551dee291655dc137`. No changes to candidate construction,
thresholds, diagnostic schema, terminal selection or Hold policy.

C13: Bind the completed Capture to one immutable owned record. The
original public aggregate allowed genuine completed PCM captures to be
modified after raw features were discarded. Actual baseline reproductions
with a 20-second alternating-accent PCM capture (8 kHz) accepted three
separate changes into host_result_json: deleting both slower-metric
witnesses, changing a finite section level ratio, and changing a valid
accent R2 within its accepted range. Structural replay cannot authenticate
these plausible acoustic-score edits without the original raw data.

The actual capture factory now moves the complete result into a private
shared_ptr<const CapturedShadowData> after verified PCM digest, explicit
EOF and completed analysis. CapturedShadow is non-default-constructible,
noncopyable and move-only. Its read-only data() accessor borrows the
owned record; temporary borrowing is deleted. snapshot() shares the same
immutable storage. The public direct and complete receipt entry points
accept only CapturedShadow and acquire their own lifetime pin before
calling the original validated serializer, including synchronous
checkpoint callbacks which may release the outer owner. Guarded fixture
receipt retains its own pin and checks actual capture identity. No second
copy of the evidence or retained raw features is introduced by this
ownership mechanism. Moved-from owners cannot start publication.
Research DTOs remain deliberately mutable for structural validator tests,
and the internal detail serializer retains those tests without conferring
capture ownership. This is a typed API integrity boundary, not
cryptographic authentication, hostile in-process memory protection or
concurrent access safety for the same owner handle. Borrowed references
require a living owner or snapshot. The existing independent replay
checks remain. Capture event checks reuse E's canonical board event
validation, without claiming removal of every repeated scan.

Regression: seven integrated portable suites pass under GCC C++17 -O2
and Clang C++17 -O1 ASan/UBSan, nonrecovering sanitizers and strict
warnings. Per compiler: test_capture_ownership 20/20 (plus nine static
assertions), test_capture_integrity 54/54, test_section_capture 49/49,
test_native_capture 28/28, test_guarded_fixture 18/18,
test_metric_observed_flat 44/44, test_slower_metric 68/68.
Total 281/281 runtime checks per compiler. Original structural negative
controls remain exercised with detached research records; guarded
identity substitutions use real alternate captures. An additional EOF
negative control is retained. The final ownership test exercises
synchronous reentrant release during serialization and checks output
identity, separate empty optional evidence vs absent capture, moved-from
rejection, cancellation and move/storage identity. Six compile-negative
API cases also rejected by both compilers during development (default,
raw construction, copy, mutation, raw public serialization and
temporary borrow). No whole-code mutation campaign is claimed.

Twelve complete PCM receipt records from the original E GCC build, final
F GCC and final F Clang ASan/UBSan are byte-identical:
SHA-256 49e53a3fc7614455c69ed533bb0eeebd4115f9e9b1627c84ee6050bb514882b3.
No changed JSON schema. The isolated native adapter returns the owning
capture by value; qualification consumers must migrate direct field
access to data() or snapshot(). Actual Windows v3 build and native
execution remain NOT_RUN.

Exact relevant original capture closure and tests were reconstructed
from the repository connector and checked against 36 original blob IDs.
Direct Git access was unavailable. Current portable runner lists 32
suites, but only the seven above were executed on this exact candidate.
Do not infer current full-suite PASS from historical B or other tranches.
Resource benchmarks, bounded internal cancellation latency, remaining
repeated computation review and complete 32-suite regression remain open.

Inherited CI #47706118015 at E: ordinary Win32/x64 SDK builds and host
loads PASS, frozen Legacy Win32 supplemental diagnostic FAIL at
diagnostic_live_host_smoke.ps1:547, zero artifacts. PR46 remains at
1603b89d0da2a256f1b81d47c38da63de6fee847 with staged independent native
workflow. Controller b41f36f8cab5f8131edc523801c29d65c2933707 now registers
its actual native job; execution remains NOT_RUN. The independent AGENT
is authorized to correct the trigger to its exact branch, since the
manual-only workflow is absent on protected main.
No writes to PR46, controller, task or Legacy. Full review remains OPEN;
functional expansion stays paused. Next: consolidate remaining replay
and resource/cancellation findings, then full integrated regression and
independent native qualification on the actual reviewed source.


## Tranche G1 — cooperative work checkpoints and relation allocations

Baseline: `fef1d26f0e074fdf4b27abd4a3d7f449f7e7dea5`. No changes to candidate construction,
arithmetic order, decision thresholds, source selection, Hold, receipt
schemas or native writer. Preserve all independent replay checks.

C14: Propagate one optional caller-owned synchronous Checkpoint from
ShadowSession through actual periodicity, local window generation,
board validation, pulse measurement, tracking, fusion and its replay,
and from the bounded host receipt through capture envelope checks,
fusion replay, relation diagnostics and section interval replay.
WorkPoll calls at stage boundaries and every 256 explicitly instrumented
work iterations; no global or thread-local cancellation state. The
callback must not mutate supplied research inputs, and exceptions
propagate. A cancelled finish remains closed; a cancelled receipt never
returns a record and leaves the immutable capture usable. This is
cooperative polling, not a time bound: feature/event preprocessing,
robust background sorting, uninstrumented metric/section loops,
some STL operations, allocations, alignment and remaining fusion loops
can still run between checkpoints. Further bounded-latency analysis and
actual native cancellation measurement are required.

C15: Eliminate materialized intersection vectors in the original
relation calculation, using exact ordered shared counts; reuse one
union buffer across pairs. Both merge/count loops poll. Public
analyze_relations stages additional witnesses locally and commits them
only after successful computation, including its final checkpoint;
successful append semantics remain unchanged. Avoid an unnecessary
Member copy while building fusion families. No new evidence, reordering,
threshold changes or deduplication of distinct acoustic sources.

Verified original local closure retained from F: 36 Git blob identities.
New test_work_checkpoint 1022/1022 per compiler (1000 deterministic
generated comparisons with std::set_union and std::set_intersection,
extreme frames, cancellation inside merge/count and actual 90-second
dual-pulse periodicity, event scan, board validation, window generation,
tracking/replay, and actual capture finish/receipt; late relation
cancellation preserves caller ledger; successful polling preserves
source fields, relation and receipt bytes).
Eleven original suites passed unchanged: board_integrity 51,
tracking 21, tracking_integrity 42, track_phase_continuity 71,
capture_integrity 54, capture_ownership 20, guarded_fixture 18,
metric_observed_flat 44, native_capture 28, section_capture 49,
slower_metric 68. Total 1488/1488 per compiler in 12 portable
suites, GCC C++17 -O2 and Clang C++17 -O1 ASan/UBSan, nonrecovering
sanitizers and strict warnings. Twelve full section PCM receipts
from F GCC and G1 GCC/Clang byte-identical:
49e53a3fc7614455c69ed533bb0eeebd4115f9e9b1627c84ee6050bb514882b3.
No new independent music accuracy or complete mutation campaign.

Local allocation measurement: actual 8 kHz dual-pulse PCM, 30/90/180 s,
11 measured pulses and 120/360/720 onsets respectively. Compare
exact F and G1 GCC -O2, relation_evidence only, no callback. Count
scalar operator new calls and cumulative requested bytes during one
call, not peak memory or RSS; median wall-clock per call over nine
batches of 50 calls. Development machine/container only, no native
host inference. Results:

| Seconds | F allocations / bytes | G1 allocations / bytes | F/G1 median microseconds |
| --- | --- | --- | --- |
| 30 | 88 / 11720 | 43 / 5632 | 45.5597 / 46.6618 |
| 90 | 107 / 38600 | 48 / 14080 | 133.699 / 143.186 |
| 180 | 80 / 39760 | 45 / 23408 | 258.238 / 274.078 |

Allocation calls reduced 44–55%; cumulative requested bytes reduced
41–64%; measured median wall time increased about 2–7%. Do not claim
speedup or peak RSS savings. Retain the tradeoff for cooperative
cancellation and reduced allocation churn; reassess whole-engine
resource cost and redundant replay before final acceptance.
Three complete relation view JSON records byte-identical across the two
GCC builds, SHA-256
92cd9035da79d54effa7827584b80f88b95e4ab7ae2195712fdf2665030d325b.
The measurement harness and outputs were local, not distributed
binaries or private data.

Current portable runner lists 33 suites; full 33-suite gate NOT_RUN.
G1 focuses on the actual available integrated closure; the other 21
portable suites must be restored/run, plus independent Windows v3
qualification. Inherited CI #47709541256 on F: Win32/x64 ordinary SDK
builds and real component loads PASS, existing frozen Legacy Win32
supplemental diagnostic FAIL at diagnostic_live_host_smoke.ps1:547,
zero artifacts. Controller current c879c5a1722bf600d6b3d0db4cdae39ae46e871b
retains exclusive CHAT/AGENT split and registered actual v3 job;
PR46 remains 1603b89d0da2a256f1b81d47c38da63de6fee847, separate v3
execution NOT_RUN. AGENT-only exact-branch trigger correction remains
pending. No writes to PR46, controller, task or Legacy.
Full review remains OPEN, G partially consolidated: next close remaining
long-stage cancellation and repeated validated computations, measure
end-to-end resource costs, and complete current integrated regressions.


## Tranche G2 — shared feature work, acoustic cancellation and resource evidence

Baseline: `ad8ff7445b87df3bdfdc8e8c2192889d29b46ab4`. No changes to candidate construction,
thresholds, arithmetic accumulation order, selected source, Hold,
receipt schema or native writer. No independent replay removed.

C16: The robust background filter now sorts one validated sample per
run/band, interpolates the median and 90th percentile using the same
internal sorted-quantile arithmetic as the checked public quantile,
and reuses its scratch vector across bands. Preserve original
max-element peak selection before sorting, including signed zeros.
Reserve the event normalization vector once. Both full-spectrum
views (0 and 4) borrow the immutable input Features during synchronous
analysis rather than copy all feature frames. Masked views still own
their transformed data. Their original validation is retained.

C17: Propagate optional cooperative Checkpoint through original feature
validation, event normalization and peak neighborhoods, spectral
masking, robust filtering (including sort comparisons), acoustic
accent neighborhoods/cross-validation, slower-metric assessment and
section prefix/window calculations. Reuse WorkPoll from G1.
All temporary storage is local; cancellation propagates without
changing the input Features. No hard deadline guarantee: feature
copies, some standard-library operations, allocations, FFT and
remaining matching/metric-replay loops can still run between callbacks.
The same owner handle must not be concurrently mutated; no new
threading or global cancellation state.

Verification: exact G1 dependency/test closure plus three restored
original tests (42 original blob identities verified). New
test_feature_work 1012/1012 per compiler including 1000 deterministic
constructed feature samples with empty runs, duplicate values and
signed zeros, checked against the original two-sort algorithm;
compare every derived feature and noise field bitwise. Real 24-second
8 kHz alternating-accent PCM exercises filter, original source,
event/feature validation, mask, accent and section cancellation and
unchanged inputs. Both original copied full-view paths agree with the
borrowed paths. G1 work-checkpoint regression remains 1022/1022.
Original test_contract 31, test_contract_integrity 30 and
test_feature_contract 36 checks pass unchanged. Other eleven G1
suites pass unchanged. Total 2597/2597 checks per compiler (16
portable suites); GCC C++17 -O2 and Clang C++17 -O1 ASan/UBSan,
nonrecovering sanitizers and strict warnings. No complete mutation
campaign or independent musical accuracy inferred.

All twelve full section-capture PCM records byte-identical across
G1 GCC, G2 GCC and G2 Clang:
49e53a3fc7614455c69ed533bb0eeebd4115f9e9b1627c84ee6050bb514882b3.
Additional three complete 30/90/180-second dual-pulse PCM captures
(8 kHz) including receipts were byte-identical across the two GCC
versions, concatenated SHA-256:
ec71ef53633f9846e6faa6a1c57bfea20e0a5efd0f98281500b6b68eb80ba8a8.

Local resource comparison: same generated 180/120 pulse signal as G1,
both exact source closures, GCC -O2. Filter alone: count scalar
operator new calls and cumulative requested bytes during one call,
no callback; median wall time over seven batches of ten calls.
Complete portable capture and host_result_json: one measured run per
duration per version in separate processes, a no-op checkpoint
enabled, 4096-frame chunks. Includes extraction, all eight views,
replay and full JSON; excludes PCM generation/expected digest setup
and printing the result. CPU via std::clock, wall via steady_clock,
process peak RSS via GNU time (includes harness/PCM). Not native
foobar/SDK or decoder measurement.

| Seconds | G1 filter allocs / bytes | G2 filter allocs / bytes | G1/G2 median us |
| --- | --- | --- | --- |
| 30 | 21 / 1247000 | 4 / 431816 | 596.337 / 599.214 |
| 90 | 21 / 3743000 | 4 / 1295816 | 2411.71 / 2256.95 |
| 180 | 21 / 7487000 | 4 / 2591816 | 5349.47 / 4902.65 |

| Seconds | G1 full allocs / bytes | G2 full allocs / bytes | G1/G2 wall s | G1/G2 CPU s | G1/G2 peak RSS KiB |
| --- | --- | --- | --- | --- | --- |
| 30 | 36665 / 33172071 | 35748 / 29256775 | .0483627 / .0447393 | .048149 / .044738 | 4868 / 4940 |
| 90 | 104286 / 105368000 | 101593 / 92201376 | .139244 / .135282 | .139232 / .135281 | 11384 / 11360 |
| 180 | 205021 / 212343665 | 199680 / 185824337 | .269023 / .267991 | .269011 / .267987 | 20812 / 20836 |

Filter allocation calls reduced 81%, cumulative requested bytes about
65%; full cumulative requested bytes reduced about 12%. Process RSS
essentially unchanged in these runs; short single-run wall/CPU
measurements do not establish a general speedup. Filter median
results varied by duration. No native resource or hard latency
acceptance claimed. Benchmark harness and outputs were local.

Current portable runner lists 34 suites; 16/34 executed here, full
34-suite gate NOT_RUN. Direct checkout still unavailable (DNS);
reuse exact local G1 sources and restore targeted originals via
connector, rather than invent or omit the absent tests. Inherited
CI #47710926012 at G1: ordinary Win32/x64 SDK builds and actual host
loads PASS, frozen Legacy Win32 supplemental diagnostic FAIL at
diagnostic_live_host_smoke.ps1:547, zero artifacts. Current controller
cd9005bd9b38d4a42eaa31051ba1f741574c18d5 retains exclusive CHAT/AGENT
split, registered v3 job. PR46 remains
1603b89d0da2a256f1b81d47c38da63de6fee847; actual native v3 job NOT_RUN.
No writes to PR46, controller, task or Legacy.

Review remains OPEN. Next: restore and execute remaining original
portable suites, measure cancellation/resource limits on denser and
higher-rate input, review residual repeated validated calculations
without weakening replay, and close review findings explicitly.
Do not start new features or infer native qualification from this
portable development evidence.


## Tranche G3 — chronological coverage and owned interval statistics

Baseline: `0cdc9f8db2fa8cc5fe594187a29ee5d7f5633698`. No changes to candidate construction,
thresholds, selected source, Hold, receipt schema, native writer or
independent replay. The canonical coverage validator remains mandatory.
The original public covered() and quantile() functions retain their
general input contracts.

C18: In tempo_stats, walk the validated chronological coverage spans
once alongside ordered beat segments rather than restarting a full
span search for every segment. Reject exclusive ends, gaps, reversed
and overlapping segments. The previously checked positive uint64_t
intervals convert to finite positive doubles; their median is positive
and the derived relative deviations are finite. Sort the owned interval
sample in place, compute the median with the existing interpolation,
then reuse the sample for dispersion. The count and duration remain
unchanged. This eliminates the two by-value quantile copies and separate
deviation vector for this call, without weakening malformed external
quantile/coverage checks. No measured native or whole-engine speedup.

Current-turn verification: original header and both original test Git
blobs matched exactly. GCC C++17 -O2 and Clang C++17 -O1 with ASan/UBSan,
nonrecovering sanitizers and strict warnings as errors:
test_tempo_stats_work 1015/1015 per compiler, including 1000 deterministic
constructed comparisons to the original arithmetic, all six fields
bitwise/equality checked, explicit multiple segments in the same span,
exclusive ends, gaps, malformed coverage, chronology and uint64_t extremes.
Original test_contract 31/31 and test_contract_integrity 30/30 on both.
Total 1076 checks per compiler. These are isolated contract tests, not
decoded audio or independent musical accuracy evidence. The new suite
is registered in the portable runner (35 suites); full suite NOT_RUN.
Direct local Git checkout failed DNS; remaining source closure not restored.
The integrated engine regression, resource/cancellation tests, actual
independent native v3 qualification and paired comparison remain open.
No production or Legacy source, controller, AGENT route or workflow change.

At pre-publication check the inherited source workflow #47712117666 on
the G2 baseline was in progress; no terminal result inferred. PR46
remains 1603b89d0da2a256f1b81d47c38da63de6fee847 with registered native
workflow, execution NOT_RUN as last observed. Full architecture review
remains OPEN, no new functional expansion or release acceptance.


## Tranche G4 — fail-closed portable development runner evidence

Baseline: `c615d9851ff38b1b94cb27897855ef1d421b5344`. Development test tooling only; no engine,
Legacy source, workflow or native qualification ownership change.

C19: The original runner treated a zero process exit code as PASS even
without assertion evidence. Actual compiled GCC controls reproduced three
false passes on the exact original runner: empty stdout, zero assertions
and a success-looking summary emitted solely to stderr. All three are
rejected by the candidate runner. Preserve separate stdout and stderr;
require a positive terminal assertion count, reject unequal totals,
reported failures, error lines and nonempty stderr. The six parser
patterns cover the seven terminal summary forms read from the 35 actual
portable original test sources. Aggregate successful assertion counts
separately from suite counts. Any explicit --only selection is labeled
PARTIAL_PORTABLE, even if the selection lists every portable test; only
the default run with the full manifest may report FULL_PORTABLE.
Timeout, compiler error, missing and unclassified source gates remain.
This checks declared test results, not authenticity or completeness of
arbitrary test implementations; positive counts are not independently
replayed or frozen per suite.

New test_portable_runner.py: 5/5 unittest methods PASS with GCC and
5/5 with Clang. Each execution includes seven accepted summary forms,
17 rejected output cases, two simulated process error paths, seven
actual compiled C++ controls (one intentionally invalid source),
and five manifest/scope scenarios. These are runner regressions,
not 35 engine suites, native SDK tests, sanitizer or audio evidence.
The exact original runner blob was verified locally, and source/test
blobs are checked before publication. Reproduce in tests/v3_shadow:
python -m unittest -v test_portable_runner.py
CXX=clang++ python -m unittest -v test_portable_runner.py

Direct checkout again failed DNS (github.com). The full integrated
35-suite regression is NOT_RUN in this turn. No previous full-suite
PASS is promoted to the current source. Inherited source CI
47712794630 on G3: Win32/x64 SDK builds and real ordinary host loads
PASS; frozen Legacy Win32 diagnostic/no-write FAIL, subsequent
diagnostics and joined gates skipped, zero uploaded artifacts.
Controller 06041f8535db5717f093e4cef9e862100b068ccb confirms exclusive
CHAT PR45 and AGENT PR46. The separate v3 native push workflow on
PR46 a894c14eb97917332e3500b42d96912c4cbb28b6 has terminal
startup_failure (47717210430), no native execution or superiority
evidence. The independent AGENT owns the documented recovery.
No Legacy repair/weakening or foreign branch/task/controller change.
Full review OPEN; next complete the actual integrated portable
regression and remaining cancellation/resource review.


## Tranche G5 — bounded synthetic probe admission and one-shot integrity

Baseline: `bb2ff2d23bcb5f015872cfb59bea4a3444d5f3bc`. Isolated v3 synthetic-host helper source,
not production writing, Legacy, workflow or independent qualification.
C20: Use one existing 1..1000 fixture-count contract at both initial
request admission and the lower-level fixture/receipt/ready path
derivation. Previously the latter accepted a forged oversized count
when the index itself was within 0..999. The existing valid filename
format and exact case binding are unchanged. Share the existing
component/directory limits and reject an over-budget SDK path before
allocating/converting the wide representation; retain the lexical
maximum of 349 characters after the optional file:// prefix. This
is a lexical/resource boundary, not a proof of Windows filesystem
identity or long-path support. Existing OS lease checks unchanged.
C21: OneShot is now noncopyable/nonmovable, preventing reset/duplication
of the same admission object's state through value operations. The
existing consumed-before-callback rule still rejects reentrant work
and publication and retry after failure. The probe still uses the
single serialized host callback; no new concurrency/thread-safety
claim or cross-process admission guarantee.

Exact original headers and three original probe test Git blobs were
restored and verified locally, as was the G4 runner. The new original
regression test_probe_admission_integrity failed 14 of 1025 checks
against the exact old headers, and passed all 1025 against the
candidate. Tests cover every valid index 0..999, exact fixture/receipt/
ready name agreement, invalid manifest counts at each boundary,
copy/move traits, reentrancy, valid maximum lexical paths and early
oversize rejection including one-million-character input. Four
separately compiled GCC mutations of the new/retained count, path
budget, ownership and consumption checks were behaviorally detected
(6, 4, 4 and 5 failures respectively). No global mutation score.
Actual hardened portable runner results, both GCC C++17 -O2 and Clang
C++17 -O1 with ASan/UBSan, nonrecovering sanitizers and strict warnings:
test_fixture_path_policy 63/63; test_probe_admission_integrity
1025/1025; test_probe_start 39/39; test_shadow_probe_request 27/27.
PARTIAL_PORTABLE PASS 4/36, 1154 assertions per compiler.
The new source/test/runner blob IDs are verified before publication.

Direct git ls-remote again failed DNS (github.com); the exact public
archive could not be downloaded through the available tools.
Full 36-suite runner correctly refused the incomplete local closure,
so integrated portable qualification is NOT_RUN, not an engine failure.
Native lease/host behavior and actual v3 resource costs remain
independently unqualified. Inherited source CI 47778744523 on the G4
baseline: SDK builds and actual ordinary Win32/x64 loads PASS;
frozen Legacy Win32 diagnostic/no-write FAIL, subsequent diagnostic/
joined steps skipped, zero uploaded artifacts. Controller
06041f8535db5717f093e4cef9e862100b068ccb still separates PR45 and PR46.
PR46 a894c14eb97917332e3500b42d96912c4cbb28b6 still has terminal
startup_failure 47717210430, no actual v3 native jobs. Recovery remains
AGENT-owned. No source/CI/branch/task changes outside this CHAT draft.
Review remains OPEN; complete integrated regression, remaining
cancellation/resource review and independent native/paired comparison.


## Tranche G6 — integrated CI baseline and PCM cancellation boundaries

Exact G5 engine subtree ffcf579d146b03c064d928d0f1fd10338ce55695
qualified on source commit 121869fae5e71cebf02fe30328c9f099e7a93f34,
public CI 47806677451. GCC 13.3.0 job 146586270440 and Clang 18.1.3
job 146586270721 both ran the exact full manifest with ASan/UBSan:
36/36 suites, 6334 assertions and 5/5 runner self-tests each.
Both full receipts, exact checkout SHA, runner/selftest blob IDs and
zero artifacts independently read. Legacy source job remains FAIL at
the unchanged Win32 diagnostic/no-write gate; SDK and ordinary
Win32/x64 loads passed. Separate native v3 is still NOT_RUN.
Portable baseline is no longer dependent on local DNS.

C22: WorkPoll borrows a named callback, not a temporary std::function.
Delete rvalue construction to prevent an immediately dangling reference.
C23: Extractor::push accepts a per-call checkpoint, polls during PCM
validation and frame ingestion and before/after each channel FFT.
ShadowSession forwards its existing callback inside the original
4096-frame chunks. Cancellation poisons both layers; reentrant push
and finish reject while a push is active. No change to FFT arithmetic,
window geometry, feature values, candidate thresholds or decision
ordering is intended. One channel transform is bounded by the existing
8192-point FFT cap; this is cooperative polling, not a hard real-time
latency guarantee. Callback still requires valid immutable inputs and
serialized caller ownership, not a new concurrent/thread-safe API.

New test_pcm_checkpoint covers named/temporary callback admission,
bit-identical feature values across rates/channels/chunks/gaps,
cancellation at six actual validation/ingestion/FFT/return boundaries,
terminal failed extractors/sessions and denied callback reentry.
Registered as the 37th portable suite. All new source/test results
require actual exact-SHA hosted GCC/Clang sanitizer execution;
no local compile or candidate PASS claimed at publication.
Full review, native resource/no-write and paired superiority remain
open. No workflow, Legacy, AGENT, default branch or writer change.


## Tranche G7 — cancel and consolidate tempo statistics and relation scans

G6 qualification: exact source d15e2ef0c23814d1942dd1419ef47d80ec63868c,
subtree 93fc6064ba1661a83da26fda9b6411375836a964, CI 47815938821.
GCC 13.3.0 job 146618003410 and Clang 18.1.3 job 146618002828:
37/37 portable suites, 6363 assertions each, 5/5 runner self-tests,
both ASan/UBSan, exact checkout and full receipts verified, zero
artifacts. Legacy Win32/x64 SDK and ordinary component loads PASS;
inherited Win32 diagnostic/no-write FAIL as frozen; native v3 NOT_RUN.

C24: The original tempo_stats path had no cooperative checkpoints
during coverage validation, beat gathering, median sort, deviation
calculation or p90 sort. Reuse WorkPoll for those loops/comparisons
and final return boundary. Preserve comparator, interval arithmetic
and order of all computations. The track path borrows its already-owned
segments via a shared internal helper, rather than copying all beat
segments into a temporary Hypothesis. Public Hypothesis API delegates
to the same implementation; no decision or thresholds changed.
C25: Replace two unpolled relation-grid validation scans with one
strict chronological and extent scan; poll inside it and before
returning windows. Half-open bins, shared event identities, support
criteria and output ordering remain unchanged.
Extend the original tempo statistics oracle to check both callback
and default paths, including 1000 deterministic fixtures and extreme
frame values. Add long-work cancellation, input preservation and
replay checks; relation tests cover the original PCM cases plus a
4096-event one-sided grid and cancellation during validation and
at return. All changes are pending exact-SHA integrated hosted tests.
No native latency, BPM accuracy improvement or hard real-time
guarantee claimed. No workflow, Legacy, AGENT or production change.


## Tranche G8 — single-board section context receipts

G7 exact commit 983a6442a579beace85645db68603971f5fe4675,
subtree c2590416f54714077fcd589566bd28bad72cec62, CI 47818608118.
GCC 13.3.0 job 146627034893 and Clang 18.1.3 job 146627034191:
37/37 portable suites, 7384 assertions each, 5/5 runner self-tests,
both ASan/UBSan, exact checkout and full receipts verified, zero
artifacts. Inherited source job FAIL at frozen Win32 diagnostic
no-write. Separate native v3 still NOT_RUN.

C26: Real section context receipt builds one replayed interval board
but formerly copied the interval witnesses again for each overlapping
left/right context and rescanned the copied vectors for consecutivity.
Compute a scalar/index-range summary in one chronological pass and
use that directly in the receipt. Preserve existing owning section_rate
API via a shared summary and explicit copy only for callers requesting
individual witnesses. Retain half-open right endpoint, exact source
identity adjacency, arithmetic order and all existing support/rate
criteria. No changes to JSON schema or intended field values.
Extend cooperative polling to summary scans, interval owner traversal
and interval serialization. The stream helper still writes to its
caller-owned stream; native host receipt transaction remains external.
No concurrent or hard real-time claim.
Original section test extended by an independent old owning oracle,
1000 deterministic chronological interval contexts with gaps and source
changes, rate-classification parity, large cancellation/input integrity
and complete actual PCM receipt callback byte parity. Both compiler
results pending. No measured native memory or latency claim. No Legacy,
workflow, AGENT, default branch or writer changes.


### G8a — repair failed integrated section regression

G8 exact commit 680d4d6f5d1898b2caa6b5419a7a7041441b0d86,
CI 47827139990, GCC job 146656272203 and Clang job 146656272215:
both FULL_PORTABLE FAIL, 36/37 suites, 7296 passing assertions.
test_section_context failed at compile, not at runtime: unqualified
detail:: in the new test is ambiguous through transitive namespace
imports (rhythm_r0, rhythm_r3, rhythm_r5e). All remaining suites passed.
Rename the new internal namespace to section_context_detail and use
fully qualified references in the regression. Verified reversible
textual substitution: no other C++ changes, no removed tests, no
arithmetic/schema/threshold changes. No local full compile claim.
New exact-SHA integrated qualification required; G7 is the last fully
qualified portable source until both legs succeed. No new feature
block while this gate is red. Native AGENT remains independently owned.


## Tranche G9 — decision-path phase matching and fusion replay

G8a exact commit a69b41c3722577f831d8c22c5c12e72a9261eb3c,
subtree 8148ec8d8d8dce7b0f1711618bb90f01da63d59d, CI 47827923003:
GCC 13.3.0 job 146659016747 and Clang 18.1.3 job 146659016723,
37/37 portable suites, 9400 assertions each, 5/5 runner self-tests,
ASan/UBSan, exact checkout and full receipts verified, zero artifacts.
Section context 2104/2104 each. Inherited source job FAIL at frozen
Win32 diagnostic/no-write; separate native v3 NOT_RUN.

C27: Shared one-to-one phase matcher now accepts the existing
cooperative checkpoint. Propagate it through active tracking overlap,
fusion grouping, hierarchy veto, recovery and raw warning matches.
Add polling to fusion ordering, nested family scans, final result
and full replay member comparisons. Borrow already-owned immutable
family members for recovery proposals rather than copying their beat
vectors again; their owners remain alive and unchanged through the
decision. Same ordering, tie-breaks, thresholds, matches and witness
identities; no new candidate or confidence calibration.
Original fusion regression adds a 4096-event exact match, inner/final
cancellation, preserved source arrays, complete fusion replay and
late-cancellation checks on actual generated PCM. Exact-SHA integrated
qualification pending. No native latency or analytical gain inferred.

Closing-review scope: complete the remaining material provenance and
evidence-completeness dispositions, including optional meter/slower
evidence and active versus exploratory decision paths. Separate native
lease, decoder, no-write, resource and independent comparative
acceptance from portable closure. Do not indefinitely extend this
review through cosmetic refactoring; freeze a reviewed source for the
independent qualification lane once material findings are resolved.
Native workflow repair and pin/import remain AGENT-owned.
No workflow, Legacy, other branch, production writer or release change.


## Tranche H — capture admission and metrical witness closure

G9 exact source acd4c4d0b177015a962d0097f65f8a5bb1e71c02,
subtree 66f9a314b33c083e195a2a3920910f84b7a789dc, CI 47830532741:
GCC 13.3.0 job 146667908132 and Clang 18.1.3 job 146667908351
both FULL_PORTABLE PASS, 37/37 suites, 9409 assertions each,
5/5 runner self-tests, ASan/UBSan, exact source and zero artifacts.
Inherited source job still in progress at observation; native v3
NOT_RUN.

C28: Capture previously borrowed a caller-owned CaptureContract
across synchronous checkpoint and decoder callbacks. Validate
then take a const value snapshot before calling either callback.
The admitted format, extent and expected digest cannot be changed
by later edits of the caller's object. The snapshot is a small
contract, not a PCM copy; no concurrent-access claim. Add negative
controls for replacing an intentionally mismatching digest at
entry and during pull, plus successful exact-receipt parity after
mutating the external contract during the capture.

C29: Use one source-bound observed-cycle validator for metric and
slower-metric ledgers; derive source cells in one scan, retain
observed membership, complete listed cycles, flat completeness,
phase and finite-score checks. Reject impossible normalized
contrast above cycle length (floating tolerance 1e-10) and
out-of-generation-order metric profiles. No acoustic calculation,
selection, confidence, JSON schema or intended valid output change.
Add original regression negatives and cancellation controls. Both
validation entry points accept optional cooperative checkpoints;
existing callers remain compatible. These are structural checks,
not replay of discarded raw acoustic scores. Optional evidence
completeness at capture publication relies on the private immutable
capture factory and snapshot established in F, not a detached DTO.
Full exact-SHA integrated qualification of H is pending.

Remaining closure: verify H, then consolidate the disposition register
against the exact tested source and establish a reviewed portable
handoff. Native original decoder/lease, paired comparison, acoustic
accuracy, resource measurement, private blind acceptance and actual
product integration remain separate independent gates. Experimental
metric preference and slower grids remain diagnostic, never terminal
overrides. No Legacy, workflow, AGENT, main, writer or release changes.


## Final portable implementation review disposition — 7 December 2026

**Reviewed engine reference: H, exact source
`82704a934af71a005c0655726c6259caf1e61ada`.**
This is a fixed comparison/qualification input, not a release, tag,
merge, production activation or owner acceptance. It is not replaced
by the subsequent documentation-only handoff commit. Keep this
reference stable until actual qualification evidence identifies a
material defect or an explicitly scoped analytical improvement.

### Exact evidence

- Source root tree: `1fe0ee576f2c91016ecbda2f15ab4ec480c2afe6`;
  v3 subtree: `1e449006b7ee92211e639df043cf382e076ced17` (76 blobs).
- Existing source.yml blob `ae495f7b7179eb77b9a606d603661c5fff7fed68`,
  unchanged since portable gate activation. Runner blob
  `085f865ec56025ce7a5f1be74fe4085bf63c80af`, runner selftest blob
  `1c7b6f25b80b52e404e56f2dfde0644f032f2429`.
- Actual PR45 run [47831732201](https://github.com/lxsdd/foo_smart_tempo-public/actions/runs/47831732201):
  GCC 13.3.0 job 146672190810 and Clang 18.1.3 job 146672190454.
  Both all steps success; 37/37 suites, 9417 assertions and 5/5
  runner self-tests each, both ASan and UBSan, exact SHA before and
  after, exact subtree and runner blobs, complete non-skipped
  receipts verified from job logs. Zero artifacts. New H suites:
  capture ownership 23, metric observed flat 48, slower metric 69
  assertions each compiler. Total 18834 runtime assertions across
  both compiler runs, not 18834 independent audio recordings.
- Original source job 146672191222 terminal FAIL at frozen
  Win32 diagnostic/no-write. Whole workflow FAIL; portable legs
  independently PASS. No retroactive Legacy acceptance.

### Disposition of original review register

| Domain | Implemented and exercised | Residual limitation / next evidence |
| --- | --- | --- |
| Feature input and periodicity | A/B, C03–C04, C16–C17, C22–C23: shared validated feature/clock/parent contracts; finite noise floor, exact FFT and chronological candidate processing, cancellation. Full portable suite includes original FFT, feature and periodicity controls. | Reference local_pulses and active tracking_windows are deliberately different schedules, not interchangeable. No independent musical accuracy or native DSP performance inferred. |
| Tracking / fusion | C01–C03, C12, C14–C15, C18, C24–C25, C27: canonical board/identity admission, phase kernel, exact matcher, tracking and fusion replay; redundant copies reduced and checkpoints extended. | Independent replay is retained even where it costs CPU. Experimental phase_path/solve is not called by ShadowSession's terminal selection. Do not remove replay or switch algorithms for performance without evidence. |
| Meter / concurrent rhythms | B, C12, C15, C25, C27, C29: observed-vs-missing contexts, exact source phase, shared-cycle structural validation, flat completeness, correlated/noninteger relation evidence. All original accent/metric/slower tests execute. | A listed cycle can be structurally validated, but its raw spectral score cannot be rederived from a detached record; F's immutable capture is the publication boundary. Metrum preferences and slower grids are diagnostic, not terminal overrides. Actual musical validity remains to compare. |
| Structural evidence | C10, C13, C26: exact section/window counts, observed intervals, source-bound scalar summaries, retained witness ranges and byte-parity tests. | Descriptive acoustic changes are not proven musical sections. The section-context endpoint convention is preserved; no new segmentation threshold. |
| Quality and confidence | C05–C06, C18, C24: validated statistics and unchanged experimental stability arithmetic. | No production confidence calibration. Quality/TSI remains research-only; actual host_result_json writes confidence:null. The isolated candidate must not present diagnostic scores as a probability or substitute for hold. |
| Session / receipt / resources | C08–C11, C13–C14, C16–C17, C20–C23, C28: verified PCM digest and fixed admission, explicit EOF, immutable owned evidence, derived warnings, bounded serialized bytes, callback lifetime and cancellation. | Structural replay is not re-decoding or hostile-memory authentication. Caller input ownership and serialized use remain required. Cooperative checkpoints are not a hard latency bound; some validation, copies, STL work and allocation remain uninterruptible. Measure actual end-to-end CPU/wall/RSS, high-rate/dense inputs and cancellation latency before tuning. |
| Synthetic carrier / native | C20–C21 plus original portable fixture/guard/one-shot regressions; source boundary inspection. | Windows-only fixture lease test, actual SDK decoder ownership, native no-write/cancellation and architecture parity remain NOT_RUN for v3. OS lease evidence cannot alone identify an internal decoder handle. |
| Test / release process | C07, C19: complete classified manifest, strict warnings, fail-closed runner and dual sanitizer CI. Prior tranches record targeted compiled mutations, independent mathematical oracles and controlled PCM parity. | No comprehensive static analyzer or whole-code mutation campaign on H; not a claim of exhaustive defect absence. Any independently found material issue reopens the relevant finding. Separate license issue #2, native comparison, private holdout and product/runtime acceptance remain mandatory. |

C01–C29 have recorded implementations and evidence in the historical
tranches. The scoped implementation review is closed for handoff
purposes, not an independent safety certification. Further general
micro-optimization is deferred in favor of actual comparative evidence.
No new numerical selector, confidence/hold policy, schema, writer or
production behavior is authorized by this disposition. Prior local
allocation measurements are limited to the recorded harnesses; no
general speedup/RSS reduction inferred. A full static-analysis campaign
and broader adversarial resource qualification are explicit residual
verification work, not silently counted as PASS.

### Independent qualification handoff

At the observed PR46 HEAD `00b22ef13bc8890d54f232939b215829e7e3de4d`,
the native workflow blob `8e01a755619fc82cde8b9d2450b2037160d60f95`
pins the exact H engine commit above and imported v3 subtree
`aa514ff6820abae4b932bf5729bbe3c84b07e1d7` (75 blobs).
Both complete Git trees were inspected, with no truncation. All 74
non-documentation files in tests/v3_shadow have identical paths, Git
blob IDs and modes. The only differences are FULL_ENGINE_REVIEW.md
(omitted in AGENT) and README.md (qualification-specific). Thus
implementation/test equality is verified, not identical whole trees.
No re-import of H merely for this review prose is required. Native
workflow, wrappers, comparator and test tooling remain independently
owned and must be qualified on their exact AGENT source.

Exact native run 47881327017 is startup_failure, zero jobs/artifacts.
Controller PR20 at the current authorized rule permits the independent
AGENT to add the unchanged complete native job to its functioning
source.yml, retaining all original gates and the existing separate
workflow pending actual equivalent execution. Portfolio prepared and
statically reviewed that alternative. It has not yet been published
or executed on PR46 at this observation. CHAT has no authority to
publish the alternative or alter the task/registry. Native v3
qualification remains NOT_RUN.

Order of remaining evidence:
1. AGENT executes real Win32/x64 isolated native decode, original
   Windows fixture leases, complete receipts and exact pinned source;
   verify actual steps rather than relying on workflow registration.
2. Run predeclared paired Legacy/H comparison on identical synthetic
   inputs. Report holds, wrong selections, octave/family accuracy,
   beat/segment/structure evidence, paired discordance and resources.
   The 12 public development/prospective cases are not a blind holdout.
   Preserve frozen Legacy, no synthetic injection or oracle leakage.
3. Reopen specific implementation findings or analytical operating
   points only from reproducible development evidence. No tuning
   against prospective/independent blind results.
4. Qualify native physical/virtual/embedded CUE, mixed selections,
   stale source, cancellation and byte/metadata no-write; independent
   private blind comparison with preregistered margins and acceptable
   resources. No real media/private references in public CI.
5. Separately obtain product integration, license and owner acceptance
   before any production writer switch, installation, merge, tag,
   binary distribution or release.

Historical R6c/R8e import evidence is preserved in README; the archive
bytes were not independently reopened in this closure. Source identity
and license clearance are distinct. No new archive, private material,
artifact upload or cost introduced. All work remains on CHAT PR45.


## H1 — bounded reopening of carrier admission provenance (C30)

H remains the immutable independently imported reference. The scoped
review is reopened only for a newly reproduced defect, not general
micro-optimization or a change to musical selection.

The H fixture_admission API validated a caller-owned FixtureSpec but
borrowed it through callbacks and stream reads. A callback could replace
either expected digest after admission, or modify the returned extent
at the final callback. Guarded receipt also called the checkpoint before
validating/pinning the carrier spec. The synthetic SDK wrappers borrowed
their input contracts through callbacks preceding guarded admission or
decoder open. The actual generated native fixture is normally const;
this is a synchronous API provenance defect, not an observed native
exploit or proof of a lease failure.

Reconstructed exact H fixture_admission.hpp blob
7501b4d28e61f8cbe7cf1f575800a7177bf46807 and pcm_digest.hpp blob
2a16507dbc5925053986edbc4c4395d97a4432f8 locally and verified both
Git blob IDs. New test_fixture_admission_snapshot.cpp
cb31a693971cbfe70c0ae2638bab56dd2040da9d uses the already independently
hashed 4101-frame stereo fixture, both digest substitutions at each
of five pre-verification callbacks, extent/identity edits at all six
callbacks, malformed geometry and cancellation. Exact H original
GCC and Clang ASan/UBSan each 8 PASS / 16 FAIL (exit 1).
Candidate fixture_admission.hpp d4e7cfb17c19eb59ecfbf76cf65edce802c37ec0
each 24/24 PASS (exit 0), C++17 -O1 -g, strict warnings as errors,
nonrecovering ASan/UBSan. Local scope is only that original-source
closure, not the complete runner, guard integration or Windows SDK.

Validate and snapshot each bounded input before invoking external
callback/stream/SDK code, including guarded_receipt and both synthetic
SDK adapters. Preserve original hash computations, before/after carrier
verification, exact PCM identity and output format. No PCM copy, new
algorithm, threshold, writer, or claim of thread safety. Existing caller
stream/lease ownership requirements remain. Guarded fixture tests
add wrong-digest substitution at entry, malformed geometry, no
decoder admission on failed identity, successful byte parity after
entry/late contract edits. Register the locally verified new suite
as the 38th portable suite. All integrated tests and native-only SDK
changes still require actual exact-source CI; no native PASS inferred.

The previously reviewed H commit stays fixed for the already pinned
independent qualification. Do not interrupt the authorized native
workflow recovery merely to repin this pending fix. Once H1 passes
both full development jobs, independently review/import the bounded
delta for final qualification before accepting a new reference.
No work in AGENT, main, Legacy, controller, task or workflow.


## H1 exact qualification and H2 bounded receipt reentry correction (C31)

H1 source `cac9702fd9493a43aaeed57d376cfdc4b110a24f`, tree
`bbb553970f10a63447f1cb1040da4c97367f4906`, v3 subtree
`540d3447f5db68660586b121d31fd4b91ca49198` is FULL_PORTABLE PASS.
Actual run [47887856965](https://github.com/lxsdd/foo_smart_tempo-public/actions/runs/47887856965),
GCC 13.3.0 job 146869943311 and Clang 18.1.3 job 146869943471:
38/38 suites, 9448 assertions and 5 runner self-tests each, both
ASan/UBSan, exact checkout SHA before and after, runner blob
2a96b724bc36db094b3fcbf2dcaea1de2ad8e3c9, selftest blob
1c7b6f25b80b52e404e56f2dfde0644f032f2429, zero artifacts.
Fixture admission snapshot 24/24 and guarded fixture 25/25 each.
Whole workflow FAIL at unchanged Legacy Win32 diagnostic/no-write.
H1 is the corrected reviewed portable input, not a native PASS.

C31: The original bounded ReceiptBuffer checked remaining size
before invoking a checkpoint and did not exclude synchronous
reentrant writes or finish. A nested write could consume the
remaining budget before the outer append, and nested finish could
deliver partial bytes. Reproduced on the actual original header,
not an observed native host exploit. The host serializer normally
keeps the buffer local; the defect is in its reusable output
transaction API, not the musical selection path.

Take an explicit busy-state guard during append and seal. Reentrant
mutation or finish poisons the transaction even when the callback
catches the exception; check the failed/stream state after callback
return. Do not retry or publish partial bytes. Preserve the existing
byte budget, checkpoint cadence, serialization arithmetic and
ordinary exact bytes. Still a synchronous caller-owned API, not
general concurrent safety or protection against arbitrary stream
buffer replacement or object destruction by the caller.

Exact original header 9f913fd1610f7e906c95690c197eddf3095c8d9c
reconstructed and Git hash checked locally. New
test_receipt_reentry.cpp ef763bf395fd15536580acb16ec2b06bd9ac6cba
covers nested bulk/character/direct streambuf writes and finish at
the first and second chunk, caught and propagated errors, final
seal reentry, cleared stream, exact successful multi-chunk output
and original limit/cancellation. Both GCC and Clang ASan/UBSan:
original 19 PASS / 28 FAIL (exit 1), candidate 47/47 PASS (exit 0).
Local candidate header 4fcbcdafce5c29b6457af5cc2f04d6c4b39a5738.
C++17 -O1 -g, strict warnings as errors, nonrecovering ASan/UBSan,
non-PIE sanitizer executables. Scoped Clang --analyze of the same
header/test translation unit exited zero without emitted diagnostics;
not a full static-analysis campaign. Add suite 39 to original
manifest. Integrated H2 results pending actual exact-source CI.

Independent PR46 at observed 00b22ef13bc8890d54f232939b215829e7e3de4d
still pins H; native startup_failure run 47881327017. The authorized
alternative native job is not yet published there. Do not delay
that recovery with speculative source churn. H and H1 identities
are immutable; after actual H2 gate, review the complete bounded
H-to-H2 delta as a single input for eventual qualification rather
than importing every intermediate commit. No AGENT write, CI change,
new threshold, Legacy change, production activation or release.


## H2 exact full qualification and resource development block R1

H2 exact source ebfdeb4a9a76c983c22bcf1ba5d5ce4db88ac90a, root
c1cb6d78862162c07c6cf9d30f1b84870f43d987, subtree
a6e9c9986e4849bfff60cc10728b9b346920eed2, runner
570ba4928f616065de7efedca6a7b48b602c2134.
Actual run [47891936786](https://github.com/lxsdd/foo_smart_tempo-public/actions/runs/47891936786):
GCC 13.3.0 job 146884225665 and Clang 18.1.3 job 146884226199
all steps SUCCESS, full 39/39 each, 9495 assertions each,
5/5 original runner selftests each, both sanitizers, exact checkout
and final receipts verified, zero artifacts. Receipt reentry 47/47
each. Inherited source job 146884226039 FAIL at frozen Legacy
Win32 diagnostic/no-write. H2 is the corrected reviewed portable
reference; native v3 NOT_RUN.

R1 addresses the explicitly deferred high-rate/dense PCM and resource
envelope verification, not general selector tuning. Source review
shows that a known complete contiguous extent with insufficient
feature_budget is currently rejected only as extraction exhausts it.
Derive the exact FFT window count from existing geometry using
integer arithmetic, and reject impossible complete captures before
pull/checkpoint or extractor allocation. Keep the existing extractor
runtime budget for arbitrary/gapped streams; do not extend any limit.
Reuse count in capture envelope arithmetic and preserve existing
feature geometry, thresholds, valid results, and output format.
Original test_shadow now expects the same fail-closed rejection
at construction rather than push.

Add test_resource_envelope, the 40th development suite:
eight supported sample rates and exact FFT boundaries, maximum
Frame arithmetic, zero caller work on a known impossible extent;
three actual synthetic PCM development workloads (90 s dense 16 kHz
mono, 24 s 48 kHz stereo, 2 s 192 kHz eight-channel). Exact feature
budget, two different decoder partitions, complete capture/receipt
validation and byte parity except the two legitimate data_blocks
counters, exact byte cap/one-byte deficit and late cancellation.
Measure actual process wall-clock capture/serialization observations,
observed checkpoint gaps including endpoints, counts and receipt
bytes. No timing threshold or CPU/RSS/native/Legacy inference.
The runner exposes only the fixed suite's bounded structured
diagnostics and still requires its original positive terminal
assertion count; malformed/missing observation rows fail closed.
Add runner parser regression; retain all previous runner checks.
No source.yml change, no uploads, no private or prospective
holdout data. No local or native execution claim for R1; actual
integrated CI is required. H2 remains the pinned corrected engine
input until this development delta is verified. H remains the
currently imported AGENT reference; do not interfere with the
authorized native alternative on its branch. All acceptance,
licensing and independent comparison requirements remain open.


## R1 exact full qualification and R2 measured-hot-path candidate

R1 source 7f2c0ef49f4ed78576a9ce4d65d647a34a21fb43, root
5cc823eefa0a6c37cc9b0376c708526253e29569, v3 subtree
4d2de7b242dc1df2d3d37df4fe4d269eec95e884. Actual CI
[47894403929](https://github.com/lxsdd/foo_smart_tempo-public/actions/runs/47894403929):
GCC 13.3.0 job 146892942545 and Clang 18.1.3 job 146892943158
all steps SUCCESS. 40/40 suites, 9585 assertions each, 6 runner
selftests each, ASan/UBSan, exact checkout/final SHA, zero artifacts.
Runner c4eb5c84e52e13ac8da36837c7023f66fcfde0e8, selftest
bf08f5d8e78f4ee7d53343119ba230112981869b. Resource envelope 90/90
each. Inherited source job 146892943304 FAIL at frozen Legacy
Win32 diagnostic/no-write. Native v3 NOT_RUN.

Observed portable synthetic diagnostics (microseconds, GCC/Clang):
case | capture | serialization | largest capture/receipt checkpoint gaps | bytes
--- | --- | --- | --- | ---
dense_90s | 1210869/1296673 | 70878/73622 | 872/1612 and 809/1970 | 1703556
stereo_24s | 1790509/2009008 | 17825/17787 | 4790/1124 and 6939/1387 | 303616
hires_2s | 2398744/2709360 | 656/594 | 2311/101 and 2072/106 | 16494

Identical feature counts 17994/4792/392; capture checkpoints
184627/59925/20893 and receipt checkpoints 15531/4407/223 across
both compilers. 2-second eight-channel 192 kHz workload exceeds
real-time under the observed sanitizer conditions. This is measured
portable workload evidence, not proof of a native bottleneck,
a profile of FFT versus other CPU costs, or a Legacy speed comparison.

R2 candidate: reduce per-window PCM access overhead in that path.
Replace the dynamically segmented frame deque with one bounded
channel-major circular storage allocation (fft_size*channels floats).
Write only real input channels; read two chronological contiguous
spans in original channel/sample order. Advance by exact hop; gaps
reset head/used and spectral history. The power-of-two FFT size
justifies the index mask, with hop below FFT size. Preserve
arithmetic order, original FftPlan, FFT coefficients, input checks,
feature budget, checkpoint cadence, extents and all selection rules.
No new audio transformation, resampling, mixed-channel FFT, threshold,
confidence or schema. No increase to maximum PCM geometry.

Original test_fft_plan's independent direct FFT oracle is unchanged.
Add test_pcm_ring, suite 41, with test-only exact R1 Extractor body
(only class/constructor renamed, shared FFT plan unchanged), extracted
from pinned blob baed0d6f0da2b695bd8885c3f9c232dff849fc58. Verify
every feature bit and checkpoint count at all eight rates and all
eight channel counts, wraps, gaps and short runs. Use R1's actual
synthetic workload generator for three paired feature-only timings per
case, same process/flags/PCM/chunk size, alternating order, compare
complete feature values and counts in every pair. Expose bounded
structured observations; parser negatives added, all old checks
retained. Timing is diagnostic, not a PASS speed threshold or native
CPU/RSS estimate. Compare paired runs rather than infer a speedup
from different CI hosts. R1 remains the corrected qualified reference
pending R2 full gate and measured benefit; if no meaningful benefit
or parity fails, do not advance the optimization for qualification.
No local compilation or native execution claimed for R2. No workflow,
Legacy, AGENT, main, task, writer or release changes. Independent
native alternative still unpublished at PR46 00b22ef13bc8890d54f232939b215829e7e3de4d;
do not delay its recovery with a new pin.


## R2a — restore paired performance regression

R2 exact commit beed672b3f7540005f38ff8763639cc714a2addf,
subtree 55f10db0149e3f3440df50056341c51e5d820df5,
CI [47896865503](https://github.com/lxsdd/foo_smart_tempo-public/actions/runs/47896865503):
GCC job 146901697592 and Clang job 146901697153 both terminal
FULL_PORTABLE FAIL, 40/41 suites, 9585 passing assertions each,
7 runner selftests each; zero artifacts. Only test_pcm_ring failed
to compile: the new test-local Observation type conflicts with
rhythm_r0::Observation imported by the namespace using-directive.
All 40 existing suites, including the independent FFT oracle and
R1 resource envelope (90/90), passed on both compilers.
Source job 146901696691 inherited Legacy diagnostic/no-write FAIL.
Paired timings and full R1/R2 feature parity NOT_RUN; single-run
R1/R2 resource observations from different hosts do not establish
a speedup.

Rename only the three test-local Observation type references to
PcmRingTimingObservation. Exact inverse substitution reconstructs
the original test bytes. No change to ring implementation,
reference implementation, timing or tests. Full gate required on
new exact source before deciding to retain the optimization.
No local compilation claim. R1 remains the accepted portable
comparison input until that decision.

Independent qualification progress: PR46 exact
2e99ac0b5b57de63ff3a69e33c2c1df5775fd8e6 publishes the authorized
alternative native job in source.yml (blob
8ad8f80db2e118b935d657be1d459cb0784ea0b3) and matching workflow
contract test. Actual push run 47903526544, separate native push
run 47903524219 and pull_request run 47903493678 all terminal
startup_failure, zero jobs and zero artifacts. No native step
executed. Earlier source job did start before this change.
This distinguishes a new workflow-start failure from an in-job
SDK, decoder or audio failure; underlying cause remains unknown.
The alternative is implemented but not an executable equivalent
gate yet. No further blind retry or retirement of the original
gate recommended. Independent AGENT/Portfolio must diagnose the
actual workflow validation/annotation or reconcile permitted
alternative. CHAT does not change its branch, workflow, task,
controller, or the frozen Legacy. Native comparison NOT_RUN.


## Qualified R2a — consolidated source handoff, no additional tuning

**Current reviewed portable input: `13b40d3dfbb207131033a07cff11c97f66c2431c`.**
Keep that exact commit as the input to independent qualification,
rather than the subsequent documentation-only handoff. This supersedes
H/H1/H2/R1 as the recommended engine input for eventual native
qualification, not the existing independently pinned H until the
AGENT actually imports and verifies the consolidated delta. It is
not owner acceptance, a release or a native PASS.

Root tree d9c12719abeec30310250b613b917449db707861, v3 subtree
92f2b28d1b450c4f00a61b3b587fb225e6d7e8be. Actual run
[47911063824](https://github.com/lxsdd/foo_smart_tempo-public/actions/runs/47911063824)
GCC 13.3.0 job 146948334207 and Clang 18.1.3 job 146948334451
all steps SUCCESS. Both 41/41 suites, 9731 assertions each,
7 runner selftests each, ASan/UBSan, exact SHA, full receipts,
zero artifacts. Ring regression 146/146 and resource 90/90 each.
Runner 4e61c21790487c37c3c68bda0501adf0c24e806b, selftest
a00ff69bd3aaad09862f1c606e8f334210224c4d.
Inherited source job 146948333751 FAIL at frozen Legacy Win32
diagnostic/no-write. Whole workflow FAIL; portable legs PASS.
19462 runtime assertions are not independent recordings.

### Paired PCM extraction observations

Actual logged observations in microseconds. Same-process original
R1 reference vs R2a, three pairs per workload/compiler, alternating
order. All feature bits, extents and checkpoint counts are equal.
All 18 observed pairs are faster; median of per-pair relative time
reductions: GCC 12.26%, 7.37%, 4.14%; Clang 11.49%, 7.99%, 8.22%
for dense mono, stereo and high-rate eight-channel respectively.
Retain the ring change for its consistent scoped measured benefit.
No significance claim from three pairs, no production or native
speedup inference.

| Compiler | case | round | features | checkpoints | R1 us | R2a us |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| g++ | dense_90s | 0 | 17994 | 47942 | 532891 | 458269 |
| g++ | dense_90s | 1 | 17994 | 47942 | 534667 | 469126 |
| g++ | dense_90s | 2 | 17994 | 47942 | 532481 | 471189 |
| g++ | stereo_24s | 0 | 4792 | 33232 | 1198312 | 1094478 |
| g++ | stereo_24s | 1 | 4792 | 33232 | 1166861 | 1083393 |
| g++ | stereo_24s | 2 | 4792 | 33232 | 1190803 | 1103098 |
| g++ | hires_2s | 0 | 392 | 19960 | 1661162 | 1602707 |
| g++ | hires_2s | 1 | 392 | 19960 | 1670530 | 1601361 |
| g++ | hires_2s | 2 | 392 | 19960 | 1665592 | 1590338 |
| clang++ | dense_90s | 0 | 17994 | 47942 | 650822 | 573514 |
| clang++ | dense_90s | 1 | 17994 | 47942 | 648544 | 574054 |
| clang++ | dense_90s | 2 | 17994 | 47942 | 644726 | 570984 |
| clang++ | stereo_24s | 0 | 4792 | 33232 | 1437487 | 1281308 |
| clang++ | stereo_24s | 1 | 4792 | 33232 | 1384213 | 1273656 |
| clang++ | stereo_24s | 2 | 4792 | 33232 | 1382999 | 1278095 |
| clang++ | hires_2s | 0 | 392 | 19960 | 1936799 | 1767415 |
| clang++ | hires_2s | 1 | 392 | 19960 | 1925399 | 1767214 |
| clang++ | hires_2s | 2 | 392 | 19960 | 1919652 | 1764364 |

Actual complete portable capture and serialization observations:

| Compiler | case | capture us | receipt us | max capture gap us | max receipt gap us | bytes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| g++ | dense_90s | 786095 | 55878 | 649 | 1249 | 1703556 |
| g++ | stereo_24s | 1224874 | 15338 | 357 | 928 | 303616 |
| g++ | hires_2s | 1726813 | 562 | 2235 | 105 | 16494 |
| clang++ | dense_90s | 905449 | 52509 | 583 | 1404 | 1703556 |
| clang++ | stereo_24s | 1396295 | 13214 | 259 | 965 | 303616 |
| clang++ | hires_2s | 1927309 | 474 | 1462 | 99 | 16494 |

All three cases retain R1 feature/receipt sizes and checkpoint
counts. Full capture of the two-second high-rate case was below
two seconds on these runners, not a hard real-time guarantee or
a paired end-to-end speedup. Native CPU, wall, RSS and decode
resources remain unmeasured.

### Exact consolidated engine import manifest (H -> R2a)

Input base H `82704a934af71a005c0655726c6259caf1e61ada`, subtree
1e449006b7ee92211e639df043cf382e076ced17. At observed PR46 HEAD
`2e99ac0b5b57de63ff3a69e33c2c1df5775fd8e6`, AGENT subtree
aa514ff6820abae4b932bf5729bbe3c84b07e1d7, all 74 H
non-documentation files match exactly by path, blob and mode.
R2a has 78 non-documentation files: 62 unchanged, 12 modified,
4 added, no removal. Complete non-truncated Git-tree comparison,
no changed files outside tests/v3_shadow in H-to-R2a. Preserve
qualification-specific README and its independent workflow,
corpus, references and scorecard. FULL_ENGINE_REVIEW.md is CHAT
documentation, not an engine import requirement. Independently
check current AGENT base again before import, reconcile drift
rather than blindly overwrite, and verify all 78 non-documentation
files against the exact R2a input afterward. Do not copy CHAT
source.yml, its CI jobs or its branch history into AGENT.

All paths below are relative to tests/v3_shadow/:

| File | H blob | R2a blob | mode |
| --- | --- | --- | --- |
| `fixture_admission.hpp` | `7501b4d28e61f8cbe7cf1f575800a7177bf46807` | `d4e7cfb17c19eb59ecfbf76cf65edce802c37ec0` | `100644` |
| `fixture_guarded_capture.hpp` | `d35d5e1b20e8cd216320165da49d3167dd7a7a17` | `300235484ba3972e755ff13a057f7b2c097ff73b` | `100644` |
| `foobar_leased_shadow_candidate.hpp` | `fc64ae15070318b14a09d732363e0a3afa625741` | `8f4eea94d8efd5f9be2710218530c875e6bc96a4` | `100644` |
| `foobar_shadow_capture_candidate.hpp` | `a1bd7c052a2c38a5d203f82eb7c58ee8b49cc3b2` | `8efb23c31b88d33bc5b2e7cae6f7025b149648a8` | `100644` |
| `rhythm_features.hpp` | `e1574855b593fc06187ceac72860eda5a65f4db7` | `99e154d7d6f341a2faf18eb6b1fa544e069f1288` | `100644` |
| `rhythm_native_capture.hpp` | `581bd65ee305cc52c4744a9c25e886049903793b` | `ff06a7bb898f647482c1776942f1c4fb071825b0` | `100644` |
| `rhythm_receipt_buffer.hpp` | `9f913fd1610f7e906c95690c197eddf3095c8d9c` | `4fcbcdafce5c29b6457af5cc2f04d6c4b39a5738` | `100644` |
| `rhythm_shadow.hpp` | `45a9c34d7159fd6b4fc4fbba8b745458c9d21f24` | `07a5e94989c2d9c5d29c738b6ec640e0ef5328d9` | `100644` |
| `run_portable_tests.py` | `085f865ec56025ce7a5f1be74fe4085bf63c80af` | `4e61c21790487c37c3c68bda0501adf0c24e806b` | `100644` |
| `test_fixture_admission_snapshot.cpp` | new | `cb31a693971cbfe70c0ae2638bab56dd2040da9d` | `100644` |
| `test_guarded_fixture.cpp` | `33c99d9b9410a7d763c9da2185f14c44db4b389f` | `28a095e11e6896805cc4c5b6243fe52b72a1ad8b` | `100644` |
| `test_pcm_ring.cpp` | new | `ff7030dfd8882e2aaf1c797f9a9f408b821d2841` | `100644` |
| `test_portable_runner.py` | `1c7b6f25b80b52e404e56f2dfde0644f032f2429` | `a00ff69bd3aaad09862f1c606e8f334210224c4d` | `100644` |
| `test_receipt_reentry.cpp` | new | `ef763bf395fd15536580acb16ec2b06bd9ac6cba` | `100644` |
| `test_resource_envelope.cpp` | new | `b55ae6e95f0727043ef03c3b8732d87a8378ce28` | `100644` |
| `test_shadow.cpp` | `6860c6c67b7322a544bd28cf290db3d260a1ca92` | `25e7278b17d2f3cdb1dbad8761b3d9afce714b7c` | `100644` |

H1 and H2 fix reproduced callback provenance and output transaction
defects. R1 moves known impossible feature budgets to pre-admission.
R2a changes PCM buffer layout and validates exact feature equality.
The periodicity, board, tracking, fusion, multiview, accent,
hierarchy, slower metric, section evidence/context, relation-time
and host receipt headers are byte-identical to H. ShadowSession
finish and derived warnings are also exactly unchanged. No altered
candidate-selection arithmetic, confidence threshold, hold rule
or receipt schema intended. This is not exhaustive proof of
identical outcomes for all PCM or independent native compiler
parity; those remain qualification obligations.

### Stop source churn at this handoff

The known native blocker is still the actual independent PR46
startup failure, not a pending CHAT algorithm correction. At
observed PR46 `2e99ac0b5b57de63ff3a69e33c2c1df5775fd8e6`, run 47903526544 (source.yml push,
check suite 129512561891), 47903524219 (separate native push,
check suite 129512555585), and 47903493678 (source.yml PR,
check suite 129512484077) all completed immediately at creation,
zero jobs/artifacts. Combined commit status empty, check-runs
count zero. Direct check-suite endpoints not permitted by the
available connector; no underlying validation annotation obtained.
Do not claim a runner outage, billing issue, YAML error, SDK
failure or decoder defect without actual evidence. Native
qualification NOT_RUN and paired Legacy comparison NOT_RUN.

Further speculative CHAT performance/architecture changes are
deferred. Next substantial engine changes must be driven by
reproducible development findings or actual native/paired
comparison evidence; independent evaluation remains AGENT-owned.
The immediate critical path is targeted startup diagnosis and
an actual native job, then verified consolidated import and
original-host comparison. No unapproved alternate workflow,
protected dispatch, task/registry edit, claim takeover, Legacy
repair, main write, production writer, binary artifact or release.
Historical R6c archive bytes and licensing issue #2 remain open;
private blind musical acceptance and native no-write/resource
qualification remain separate mandatory gates.


## v3 tempo-region extraction from actual measured intervals — 8 December 2026

The specific owner-authorized v3 contract (PORTFOLIO/PRODUCTS/smart-tempo-v3.md)
permits isolated new engine algorithms and explicitly does not require
retroactive Legacy Phase B/C acceptance. Keep Legacy frozen, its inherited
failure separate, and the previous native pin intact. The newest independently
observed native v3 synthetic comparison on engine 637d9af3a80c7a575430e9c139a8cb712521b868
(PR46 f4cbfcefe8853bb2730b773da17e6ebfa146d943 / run 48105993903) has 12/12
architecture decision parity, exact 5/8 vs Legacy 4/8, zero vs three wrong
automatic selections, but no measured piecewise segments (0/2). This is
synthetic evidence only, not musical superiority. Existing section contexts
already prove actual 120-to-180 and 120-to-60 local measured rates on separate
development PCM. They do not form explicit measured tempo regions.

New isolated v3 algorithm: partition the existing observed, source-owned
SectionInterval board by chronological continuity and bounded whole-region
log tempo range (.04, existing section criterion). Never bridge a missing
interval or phase gap. Two consecutive intervals minimum; isolated intervals
remain uncovered. Choose the exact existing endpoint candidate nearest the
observed aggregate interval rate, first encounter on ties. The latter rate
is descriptive, never the output candidate. Preserve exact source identity,
interval range, endpoint selector, observed extent and candidate range.
No extrapolated boundaries, integer-related change interpretation, metadata,
global BPM change, Hold override, calibrated confidence or writer. Linear
scan plus linear representative search, cooperative cancellation.

The original section serializer already consumes the validated immutable
raw full-view track (view 4); reuse its interval board, no additional decode,
new spectral extraction or copied beat ledger. Version only that subreceipt
to rhythm-section-context-v2 with explicit tempo_regions. Current v1 native
auditor must remain pinned to the prior engine until receiver changes and
independent replay of the new subreceipt are ready; do not silently accept
an extra field or change frozen score tolerances. The new region spans are
observed support, not inferred song sections or precise transition boundaries.
Integer-related regions are measured pulse rates, not a resolved tactus change.
Complete coverage, precision/recall and piecewise musical validity NOT_MEASURED.

Local standalone original new C++ core regression executed with GCC and
Clang, both ASan/UBSan, -Wall -Wextra -Werror -pedantic, 17/17 each. Exact
tested header aa384685f5059904407996712c06ec7fefb8b338 and test
95d9d27e13b6c83308d28b3de0994f62837bbe9c. Added original PCM tests for
stationary/acoustic/intensity changes and changing pulse rates at 8/16 kHz,
source/endpoints and silence receipt. Full 42-suite portable gate,
integration and native receiver qualification PENDING; no claimed native
region improvement. Independent review OPEN. No Legacy, source.yml,
qualification branch, frozen corpus, production writer or release change.


## v3 measured binary subdivision timing — 8 December 2026

Donor base baa17c288002c8b81e5813e462ec63d7ea25eb1a portable CI 48110791751: GCC/Clang each
42/42, 9817 assertions, both sanitizers, zero artifacts. Native recipient
07ddf223914dcf515e9e4a535cce82bec850fed5 run 48113317061 pending at
preparation; no new native result inferred. Keep its exact pin until
this separate engine block is portable-qualified and receiver audited.

New audio-only analysis for actual raw full-view candidate grids. On
consecutive observed matched endpoints within the existing 10% period
support rule, count precisely one interior onset, measure its fraction
of the observed interval, and reject near-edge or multi-onset cells as
binary evidence. Never bridge missing beats. Train median timing in
each chronological half and predict the other; minimum four observed
cells and 60% eligible-cell support in each half, median agreement
.04, mean absolute prediction error .035. Classify straight (.46..54),
late (.56..78), early (.22..44) or unresolved. These are exploratory
development operating points, not calibrated musical truth. This is
not proof of swing meter, tactus, or a polyrhythm decision. Require
original repeated-pulse support and eligible intervals across at least
60% of the decoded extent for sustained classification; report actual
observed counts, missing data as null, exact source index and measured
BPM. Separate profile output, no global selection/hold/writer changes,
no genre, no oracle and no new decoder pass. Raw onsets and candidate
boards already present in the receipt permit separate post-host replay.

Original standalone core/test verified locally under GCC and Clang
with ASan/UBSan, -Wall -Wextra -Werror -pedantic: 16/16 each. Tested
blobs ea10ecf5ff7a4e0656add0a2fd969edf3f788251 and
ba5d2631583d2173eb41ada5aad07063c010a017. New actual PCM capture
regression covers straight/late/early, absent offbeat, multiple and
changing timing on 8/16 kHz, receipt identity and chunk partition.
Full 44-suite portable execution, PCM integration, overhead, independent
review and native recipient qualification PENDING. No accuracy or
superiority inferred. No Legacy, workflow, frozen corpus, tag writer,
qualification branch or release changes.


## v3 additional observed tempo-region edge support — 8 December 2026

Native previous engine baa17c288002c8b81e5813e462ec63d7ea25eb1a,
receiver 07ddf223914dcf515e9e4a535cce82bec850fed5, run 48113317061
success both architectures: two observed regions on the frozen piecewise
fixture, 21.066/24 seconds at correct local BPM (87.775%), zero joint
boundary/tempo matches. Scalar Hold remains. These aggregate results
motivate improved boundary support, not tuning against prospective
labels or precise per-fixture errors. No extrapolation to the annotated
song edges. Current subdivision engine 4716dd4b3a6c249ff39ba9bd574b2ac0dc23070d portable
48115283815, 44/44 and 9882 assertions per compiler with ASan/UBSan.
Native receiver e268d0ca3f8a38e92f2516fa5ee280db23b8d583 / 48118507117
still running at preparation. Do not interrupt or transfer unqualified code.

Preserve original selected-path region spans and source identity. Additional
raw full-view onset support: exact existing region endpoint must be present
in the original raw global event ledger; walk at most two immediately
adjacent observed intervals per edge, using original measured candidate
period and existing 10% interval support. No skipped event, no inferred
beat, no extension across another original region. Same-rate and integer-
related internal gaps remain unresolved; the distinct-rate criterion
uses existing .15 log distance and integer ratio .015 rules. Reject
both extensions if they claim overlapping positive-duration support,
allow an actually observed shared endpoint. Separate left/right observed
frame lists indexed to the original region. No change to the original
candidate, scalar selection, Hold, confidence, writer or region spans.
Local raw and global event clocks may not agree at an anchor; then no
extension. Experimental bound of two intervals is a conservative
development choice, not calibrated transition segmentation. No claim
of recovered coverage until native score measured.

Section context subreceipt v3 adds region_edge_support; raw full-view
events and original region witnesses permit independent reconstruction.
Receiver must preserve old score and report additional observed support
separately. Full PCM integration includes original changing-rate,
stationary, intensity and instrument-change signals and silence, checks
raw exact endpoints and nonoverlap. Standalone original core and regression
executed locally under GCC/Clang, ASan/UBSan, -Wall -Wextra -Werror -pedantic:
15/15 each. Exact blobs 951b220d9154e6b555fbf58f974b90217ae6c716 and
2f2d1e3a7050703ca91360efc628501e06dce824; original dependency blob
aa384685f5059904407996712c06ec7fefb8b338 verified. Full 45-suite
portable gate, native qualification, measured gain and independent
review PENDING. No Legacy, frozen corpus, production writer or release
change.


## v3 spectral differentiation of concurrent measured pulse candidates — 8 December 2026

Previous exact native receiver e19d5353789d77bef80339aa81207cad757c2696,
run 48121797772 / job 147674085009: all steps success, zero artifacts,
30 actual negative mutations. Original region coverage 21.066/24 s,
additional observed edge support 22.491/24 s (93.7125%), +1.425 s,
same on both architectures. Boundary/BPM matches still 0/2, scalar Hold.
Existing subdivision profiles unchanged. No real-music inference.

New relation-level analytical classification: compare exclusive observed
onsets of two actual rational-related measured pulse candidates, ignoring
shared onsets and normalizing each six-band flux spectrum by its total
(relative to its finite maximum). This deliberately removes amplitude as
a class feature. Split by the original observation midpoint; require at
least four nonzero exclusive observations per pulse per half. Fit each
half's two class centroids independently, use half-L1 distance, and predict
each class in the opposite half. No ties count as correct. Experimental
operating point: both centroid distances >= .20 and every held-out
class recall >= .80. A sustained classification additionally requires
co-supported time >= .65 of original observation, using existing exact
relation-window witnesses. Retain the original covering-grid identity.
Distinguish sustained distinct spectra, covered grid with distinct spectra,
covered grid, joint pulses unresolved spectrum, and localized/unresolved.
Acoustic separation does not prove separate instruments or perceptual meter,
and absence is not evidence that two rhythmic layers do not exist. No scalar
BPM selection, Hold, confidence, writer, or Legacy change. This new
relation-level feature is a prerequisite for reviewed selection refinement,
not yet a change to terminal selection.

Reuse the original raw full-view relation ledger, original candidate IDs
and matched frames, no new decoder or feature pass, two streaming scans per
pair without duplicate spectral board. Only view 4 provides the full six-band
spectra. Version relation receipt v2; serialize one original spectral event
board for independent replay of the classifier, not per-pair copies; other
raw band views preserve original relation evidence. The receiver must audit
this new subreceipt and account for its resource overhead; source spectra
are measurements, not independently reconstructed FFTs. Local core regression
actual GCC and Clang ASan/UBSan, -Wall -Wextra -Werror -pedantic, 15/15 each,
exact blobs 47a0b11bb73e15c0f4584e2685b68358be9b0da3 and
e8797030f7468d5a1bdda0009b7a57d73879b2af. Existing real PCM relation
fixtures extended to test sustained and localized dual-pulse support,
positive cross-half timbral separation and covering-grid preservation.
Full 46-suite portable CI and actual PCM assertions PENDING. Independent
review, native relation audit, comparative musical accuracy and performance
NOT_MEASURED. No frozen corpus, Legacy, workflow, qualification branch,
production writer or release changes.


## v3 actual scalar arbitration: spectral common-grid veto

Portable parent 72ac8fa5b490582b5f4497db765f495d2894f32b, run 48125112547: both GCC and Clang
46/46, 9939 assertions, 123 relation assertions, exact SHA ASan/UBSan.
Native receiver d4e5148ff24122b393e117c2092e4d08ecbec4cc run 48126601833
in progress at preparation; keep its pin and do not interrupt it.

First scoped terminal v3 decision change using the new layer model:
retain the original noninteger relation and hierarchy/recovery gates.
After the original relation conflict gate, a proposed measured common
grid may now be held when raw view 4 contains an original rational
pair with the first observed covering source, its rate is consistent
with the measured common integer subdivision of both pulses, the
proposed grid aligns in BPM and phase to that exact covering source
(including >=85% matching against the larger event count), all three
raw pulses span both chronological halves, and the original sustained
joint support and cross-half spectral separation pass. Same path for
base and otherwise admissible recovery; no overriding earlier relation
conflicts. Preserve constituent candidates; do not mechanically choose
one of two layers, and do not treat lack of separation as proof of
single rhythm. This is a conservative accuracy/abstention experiment,
not an objective tactus claim. No source or BPM is manufactured.
Move the existing spectral relation helper into shared source header,
reuse the same classifier in the decision and original serializer,
no duplicated algorithm. New terminal reason spectral_cover_grid_conflict,
exact proposed view/ID, raw pair IDs and covering ID witness or null.
Original complete fusion validation replays the new witness.
Structural regression uses exact original candidate and spectral boards
through actual relation and arbitration functions; positive common-grid
Hold, recovery Hold, uniform spectrum, alternating timbre, different
phase, nearby wrong tempo, constituent source, missing cover and
precedence. Actual PCM un-covered and single-pulse controls retain
original decision path; original positive dual-timbre PCM evidence
retained. Structural injected grids are not native BPM accuracy evidence.
Full portable execution and actual PCM controls PENDING; subsequent
receiver must audit the new decision reason and witness from original
raw relation ledger, preserve paired frozen scoring and measure both
recall and new Hold regressions. Independent second review OPEN,
accuracy/performance NOT_MEASURED. No Legacy, writer, frozen inputs
or release changes.
