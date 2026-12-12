# Smart Tempo 3.0 independent qualification protocol

Status: frozen qualification inputs and metrics, **NOT_RUN** on a native host.
This document records the comparison protocol before any Win32/x64 v3 run.
It does not claim musical superiority or product acceptance.

## Candidate pin and separation

- Qualified donor input: current public CHAT PR #45 commit `1690b8a8b880daec3dcf2bf3b07ad3879dea0d4e`, Git root tree `2193ebaa04aa87d73901f42990b94e5b82f93bb4`, and `tests/v3_shadow/` donor subtree `e2e259d83b7f746823435b2f6aa43720c750f627` (80 entries). The PR46 qualification tree imports only six reviewed source/test blobs changed since the prior candidate `54727bed1dfdfe9bcd018159f15be71b29756c1f`; its resulting subtree is `2344b428b24b32a74b6625fcdfa4a16f0e5a914d` (79 entries). PR46 retains its qualification-specific README and excludes CHAT-only `FULL_ENGINE_REVIEW.md`, source workflow changes and donor history.
- The six imported files are `fixture_path_policy.hpp`, `foobar_leased_shadow_candidate.hpp`, `foobar_shadow_capture_candidate.hpp`, `rhythm_host_receipt.hpp`, `test_fixture_path_policy.cpp` and `test_section_capture.cpp`. They add actual decoder subsong cardinality/ID checks before and after capture, route the isolated probe through the direct SDK decoder, and preserve receipt doubles at round-trip precision. No production analyzer, selection algorithm, Legacy path, binary, audio, private data or workflow from CHAT is imported.
- Independent source review covered these six changes and their callers in the lease/capture/receipt path, the pinned SDK `input.h`, `playlist_loader.cpp` and `input_helpers.cpp`, plus the existing receipt auditor and exact native workflow. The former playlist loader's simple callback creates a metadb hint list and submits browse hints; the helper's default info hook calls `metadb_io::hint_reader`. Both conflict with the no-write probe contract. The imported code directly opens the original `input_decoder` from the already admitted canonical fixture path and reads the actual decoder subsong count and ID both before initialization and after capture. This confirms the no-write risk in the previous adapter; it does not prove that this was the sole cause of the earlier generic host failure.
- Exact donor CI run [#47940886022](https://github.com/lxsdd/foo_smart_tempo-public/actions/runs/47940886022): GCC job 147053783390 and Clang job 147053783628 each passed the original 41/41 portable suites and 9,755 assertions under ASan/UBSan. Run artifacts: zero. The separate inherited `source` job 147053784266 failed at the frozen Legacy Win32 diagnostic/no-write gate; that failure is not v3 evidence.
- Receiver baseline run [#47942439052](https://github.com/lxsdd/foo_smart_tempo-public/actions/runs/47942439052), native job 147059144307, passed checkout, exact source/subtree fence, overlay, Python 3.13 selection, frozen qualification tests, corpus generation and native build gates; Win32 stopped in host capture with sanitized stage `fixture_capture_failed`, so x64 and receipt audits were skipped. No artifacts. The underlying exception is intentionally not exposed by the sanitizer and remains unproven.
- The precision regression has a measurable before/after outcome: the actual-capture serializer previously used 12 significant digits, which the exact source-ledger check rejects for a nontrivial measured BPM; 17 digits preserve the emitted double and pass the positive path. The donor's portable run above exercised this positive/negative regression. This is a receipt-integrity result, not an accuracy or performance gain.
- CPU/wall/RSS and native before/after decoder measurements are **NOT_MEASURED**: the imported candidate has not yet completed either original-host architecture. The exact PR46 native job must pass Win32 and x64 and produce audited ephemeral receipts before any native qualification claim; paired Legacy superiority and independent musical/product acceptance remain separate.
- The agent reviewed the changed host adapter and its pinned SDK interfaces independently. A separate second reviewer is not available in this block; the broader independent review remains **OPEN/PENDING** under the live Controller definition of done. Existing review evidence is reused but is not treated as independent PR46 native acceptance.

## Native runner action policy

- The owner-provided Actions annotation for run `47903526544` says
  `actions/setup-python@v5` is denied by this repository's action policy; see
  the owner handoff in [PR #45](https://github.com/lxsdd/foo_smart_tempo-public/pull/45#issuecomment-7496271291).
- The configured `windows-2025-vs2026` hosted image already publishes Python
  3.13 in its installed tool inventory. The v3 job therefore selects the
  highest existing x64 3.13 interpreter from `RUNNER_TOOL_CACHE`, adds only
  that directory to the step path, passes its full path through `GITHUB_ENV`,
  invokes that exact executable for every native-job Python command, verifies
  the selected version, and fails closed if it is absent. It does not download
  or install Python or add an action. The separate registered workflow is
  the only v3 job for qualification-branch pushes; the existing `source`
  workflow keeps its prior gates on its existing triggers and does not run a
  duplicate job on qualification-branch pushes.
- At qualification SHA `2187489ad0849cb48b0c539aad1e542a3fedc28f`, native run
  `47926592075` and source runs `47926595866` / `47926605843` ended in
  `startup_failure`. At SHA `21ca451584f43df8285928dba7b5addf98413f2b`, the
  native run selected and reported Python `3.13.17` successfully, then failed
  because PowerShell's `Get-Command python.exe` yielded multiple cached
  interpreters. Run `47928651436` failed in the preflight test step; the
  original host decode steps were skipped and the artifact inventory was
  empty. The follow-up pins the selected executable path explicitly. Native
  qualification remains **NOT_RUN** until Win32 and x64 produce auditable
  receipts.
- At qualification SHA `e1dd9d0c1716c75207305d549470807e52836969`, exact v3
  run `47932966649` passed preflight, Python, frozen corpus generation, SDK
  and WTL setup, then failed compiling the isolated Win32 probe with C2062 at
  `rhythm_tracking.hpp(27)`: the Windows SDK's empty `near` macro erased the
  helper name; subsequent Winsock diagnostics cascaded. A qualification-only
  `#undef near` shim did not fix the failure and has been removed. The reviewed
  CHAT successor renames that internal helper mechanically and tests macro
  preservation; its exact portable CI is still being checked. Native decoder
  stages were skipped, so qualification remains **NOT_RUN**.

## Frozen corpus

`tools/generate_smart_tempo_v3_corpus.py` emits 12 deterministic 24-second,
mono, signed PCM16, 16 kHz fixtures. The 12 cases cover fixed pulses at
multiple rates, swing, syncopation, 5-beat accenting, 3:2 polyrhythm, a
piecewise tempo change, a structural energy change, an ambiguous octave,
silence and noise. Six are the development cohort and six the prospective
cohort. Each carrier is named by numeric index; the engine input manifest
contains only index, opaque case ID, cohort, format and hashes.

Reference labels and beat grids are emitted to a different file only for
post-run scoring. Neither this file nor BPM, class, beat-grid or segment
fields may enter a fixture header, environment variable, decoder request,
engine input, or selection code. The optional generated C++ header contains
only fixture count, sample rate, channel count, frame count, WAV/PCM SHA-256
and mono channel mask. WAVs, receipts and scorecards are ephemeral runner
files and are not committed or uploaded.

Seed: `0x53545633` (`1398036019`). Input manifest SHA-256:
`8a88d0aa917d8dd749f1740018de324df16ac6cc6f1bcc15018e727be555707e`.
Generator source SHA-256: `498a7697417aac6e05d0f1a17479fccc46c80b9b2f7edec4affffd72cce7c1c0`.
Post-run reference manifest SHA-256:
`25c26cbcf98c8750274a2cbfb799ec529f52c5ae063fd255214b52cc424433e7`.
Generated input-only header SHA-256:
`f9f93edeb09e48282ed5a3ae3749b736614bdd2f65606a069bb160e2dd1ba9d3`.
All 12 WAV and normalized PCM hashes are carried in the generated manifest;
the native run must log/reconcile these exact hashes before decoding.

The prospective cohort is predeclared and receives no tuning feedback. Its
labels are public in this repository, so it is **not a blind holdout**. No
post-result tuning against it is permitted; genuinely independent musical
acceptance remains a separate, owner-approved context and cannot use private
music or references in public CI.

## Frozen metrics and assumptions

Scorecard version: `smart_tempo_v3_frozen_metrics_2026_12_05_v1`.

- Exact tempo accuracy: absolute BPM error at most **0.20 BPM** for cases
  with one fixed tempo. Report numerator, denominator and coverage separately.
- Tempo-family result: count acceptable primary/secondary meter levels only
  for the predeclared 3:2 and ambiguous-octave classes. Report octave errors
  separately; a family match never counts as exact tempo accuracy.
- Coverage: fraction of all fixtures with a selected BPM. A hold is an
  explicit result, not a miss hidden from the denominator.
- Safety: count wrong automatic selections and false accepts on both
  no-tempo cases; report ambiguous-class choices independently. The report
  separates wrong automatic selections from held exact-tempo cases and keeps
  each case-class numerator/denominator visible.
- Beat evidence: one-to-one beat event F1 with a **70 ms** event tolerance.
  For a declared multi-grid ambiguity, report the best declared grid; for
  piecewise tempo, score the combined, predeclared beat sequence.
- Tempo change: compare each observed piecewise segment with its frozen
  interval; report segment boundary errors against **250 ms** and absolute
  BPM errors. Report observed/expected segment counts and the existing
  boundary, BPM (±0.20), and joint-within-tolerance counts. A legitimate
  piecewise hold has zero observed segment coverage; it is not a malformed
  receipt or a successful segment decision. Do not treat a whole-track scalar
  as success on this case.
- Confidence and TSI: preserve actual values and compare their outcomes by
  case class, including the number of receipts carrying each measurement.
  No calibration threshold is invented here; no confidence or TSI superiority
  is inferred without a separate frozen calibration plan.
- Resources: report actual CPU ms, wall ms, peak RSS bytes and decoded frame
  count per run, then medians by architecture/variant. A synthetic timing
  alone is not a performance acceptance claim.
- Pairing and parity: require the same PCM SHA for Legacy/v3; report Win32
  and x64 decisions independently and exact parity counts. Do not pool
  architectures to hide a failure.

These are measurement definitions, not new production thresholds or a
release acceptance bar. A complete report must show every case, every hold,
every wrong/false accept and both architectures. Do not tune a candidate,
threshold or scorecard after examining prospective outcomes.

## Provenance and adversarial rejection

For every accepted run, native evidence must tie the actual decoded source ID
and index to the terminal selected source ID and index. Equal BPM is not
identity. A held output has no selected source or BPM. Missing provenance,
changed PCM hash, duplicate run/case IDs, incomplete architecture matrix,
stale receipts and same-BPM source/index substitution are hard scorecard
errors. Metadata, filenames, labels and source-path strings are not inputs.

The current Python tests validate deterministic fixture bytes, separated
labels, complete paired-run shape, strict source identity, and adversarial
rejection. They are qualification-contract tests only; they do not execute
the C++ engine or an original foobar2000 host.

`tools/audit_smart_tempo_v3_probe_receipts.py` separately validates the raw
isolated-host receipt envelope before any post-run scoring: exact fixture and
PCM hashes, native frame count/EOF, eight ordered views, candidate IDs/BPMs/
matched frames against indexed boards, terminal view/index/object identity,
local window evidence against segment beats, explicit no-write state, and
runner CPU/wall/RSS records. It rejects path/title/artist/genre fields and
incomplete or substituted evidence. Its seven positive/negative synthetic
contract tests pass locally. This is structural receipt validation only: it
does not execute a host, prove that a decoder item reached a product writer,
or provide a Legacy comparison. No receipt or timing was fabricated as native
evidence.

## Current source pin and review boundary

PR #46 pins the reviewed CHAT commit `1690b8a8b880daec3dcf2bf3b07ad3879dea0d4e`
(full tree `269f4dc813eae3f7a6f07fe4a8744d8b5636da02`) and imports only the
78 source/test files with exact upstream blob identities. CHAT prose is
excluded; the qualification-specific sanitized README is retained. The
engine is a research candidate, not an accepted product engine. Source
verification does not grant binary redistribution clearance; issue #2
remains open.

The registered exact-branch push workflow exercises only the isolated v3
capture probe on synthetic fixtures and audits receipts without labels. It
is not the Legacy comparison or accuracy scorecard. Process CPU/wall/RSS
are collected for each isolated host invocation; they include host startup
and are not an engine-only performance claim. Native cancellation,
metadata/CUE/mixed-selection safety, paired Legacy/v3 scoring and independent
musical holdout remain separate qualification work.

## CI registration status

The live controller route registers the visible required check
`Smart Tempo v3 Win32 x64 native No-Write host evidence` for job ID
`smart-tempo-v3-qualification`, with `qualification_status=NOT_RUN`.
The workflow runs only on pushes to
`work/smart-tempo-v3-qualification`, checks out `github.sha`, and asserts
the matching `GITHUB_SHA`. The inherited `source` workflow is not the v3
qualification workflow; its Legacy failure is not a v3 result. This
qualification protocol does not modify the private registry or dispatch a
workflow.



## Independent review and diagnostic follow-up — 8 December 2026

Live PR20 at `c45b2dc49aa1da49bd73bbe77504d6b2e29963d4` adds the binding whole-code / architecture DoD. This is an incremental review record, not a claim that the complete product review is finished. The current receiving baseline is PR46 `3e23ef30997090cb0dfb92e030a5d981b5356e84`; independently revalidated donor is PR45 `1690b8a8b880daec3dcf2bf3b07ad3879dea0d4e`, reviewed v3 subtree `2344b428b24b32a74b6625fcdfa4a16f0e5a914d`.

For the failing original-host path, reviewed the actual branch workflow/pin fence and overlay, isolated probe TU, fixture lease and identity fence, direct SDK decoder adapter, receipt writer, PowerShell host lifecycle/fixture copy/hash/cleanup and workflow contract tests. The exact failing Win32 evidence is run `47948303064`, job `147079442917`: SDK/dependency and Win32/x64 probe builds and native lease adversarial checks passed; Win32 stopped on the first manifest fixture with the generic sanitized `fixture_capture_failed` marker. The x64 decoder and receipt audits were skipped; zero artifacts. The existing marker conflates fixture/lease setup, SDK path binding, decoder open, actual PCM capture and post-capture checks. That diagnostic gap is CONFIRMED; the host decoder root cause remains UNKNOWN (not a proven defect in a particular stage).

The qualification-only overlay now assigns fixed stage codes around those original operations and reports only the synthetic fixture index plus an allow-listed code. It does not emit exception text, SDK or filesystem paths, titles, labels, BPM references, or telemetry; does not alter the pinned engine subtree, decoder selection, fixture data, lease/write fences or acceptance criteria. New static positive/negative contract coverage checks overlay ordering, hash verification, stage allow-list and sanitized reporting. Native compilation/decoder execution of this candidate and its before/after behavior remain pending the exact resulting PR46 run. Runtime/CPU/RSS and analytical metrics are **NOT_MEASURED**; this diagnostic-only change claims no performance or accuracy improvement.

This block also rechecked product `AGENTS.md`, the v3 product contract and existing frozen corpus/scorecard rules. The full cross-module engine, UI, lifecycle, resource, and safety review is continuing incrementally; an independent second review is OPEN/PENDING. No owner/hardware/license/product acceptance is inferred.


## Static contract correction — 8 December 2026

The first candidate run, exact PR46 push run `47951315526` / job `147089830128` on `e2d8496bfc0f8eb0f4cae490c5c59876749829a2`, failed in the workflow-contract test step before corpus generation, SDK checkout, compilation or native execution. Two existing assertions still expected the pre-instrumentation no-argument `verify_decoder()` calls and the old generic PowerShell error string. Both expectations were stale after introducing explicit before/after stage names and the synthetic fixture index. The contract tests now assert those actual stage calls and the sanitized index-bearing message. This is a test expectation correction; it is not evidence that the host-capture failure was fixed. Native execution remains NOT_RUN; artifact count was zero.


## Lease identity substage isolation — 8 December 2026

Run `47951689455` / job `147091134976` isolates the Win32 failure to the first `FixtureLease::verify_current()` after successful lease construction, at fixture index 0. The SDK path and decoder were not reached. This is an observation about the actual host run; the failing identity subcheck is still UNKNOWN. The separate native lease suite passed its positive stream/read/rewind checks and negative write/delete, binding, extent and hardlink checks on that run. The artifact API returned `total_count=0`.

The next qualification-only overlay adds fixed callbacks before each existing directory, leased-file and reopened-path identity/final-path check so the next native failure identifies only the failing contract stage. Every original check and the no-write share/identity/NTFS requirements stay in force. The overlay is copied only after the unchanged engine subtree pin is asserted and is hash-checked before any tests/build. This is diagnostic instrumentation; no confirmed lease defect or performance/accuracy improvement is claimed yet. Native execution and any root-cause correction remain pending.


## Reopened handle identity failure — 8 December 2026

Exact v3 run `47953250867` / job `147096559147` passed static contracts, both architecture builds, native lease positive/negative controls, then failed on Win32 fixture 0 at `reopened_file_identity`. Thus directory identity, directory path, leased-file identity/path, reopening the fixture path and reopened-path canonical-path verification all passed. The last executed check compared the reopened handle identity with the held lease identity; the reason among volume, file index, extent, link count or type flags is not exposed by that marker. x64/receipt audits were skipped and exact artifact inventory was zero.

The next candidate emits a fixed label before the read and before each existing identity-field comparison, retaining the original final `same_identity` guard and error. This does not change the identity contract and does not yet establish which field differs or why. No fix or performance/accuracy improvement is claimed. The first run of this overlay, `47954829100`, failed the static contract suite before corpus generation: the existing static assertion still required the established `reopened_file_identity` marker. The check was restored immediately before the new field-specific markers; it has no decision effect because each subsequent fixed marker replaces it before its own operation. No native host step ran. The exact artifact inventory was zero.

The next exact native run `47955174899` / job `147103191016` passed the restored static contract suite, deterministic corpus/receipt checks, both SDK builds, both isolated probe-DLL builds and native lease positive/negative controls. Win32 original-host capture then stopped on `reopened_device_flag_compare`; x64 and receipt audits were skipped. The artifact inventory was zero. This confirms a difference in the collapsed disk classification, but not its underlying cause. The next overlay separately compares the fixed Win32 `GetFileType` result and `FILE_ATTRIBUTE_DEVICE` bit while retaining the existing complete identity comparison. It emits no values or paths and changes no admission condition. In this run, the `GetFileType` and device-attribute field comparisons passed, but the combined `reopened_device_flag_compare` marker remained. A marker was added immediately before the final `same_identity` guard. The `reopened_full_identity_guard` result still does not prove that comparison threw, because later operations could inherit the last marker. Review found missing completion markers around lease checks and the adjacent host guard calls. The next overlay adds those fixed markers so the reported stage tracks the failing operation rather than the last completed one. The following run `47958390346` / job `147114103746` passed the static/corpus checks, both SDK and probe-DLL builds, and native lease controls; it then stopped at `lease_verify_initial_complete`, meaning the initial lease check returned before the next callback. x64 and receipt audits were skipped, with zero artifacts. A fixed `guarded_receipt_entry` marker now brackets entry into the next unmarked adapter call; the exact thrown cause remains unknown.

Run `47959163623` / job `147116738955` passed the static/corpus checks, both SDK and probe-DLL builds, and native lease controls, then failed at `guarded_receipt_entry` before the capture callback. This run therefore did not reach decoderopen or PCM capture. The isolated reviewed function `guarded_receipt` performs contract validation, stream rewind, initial byte/WAV/PCM admission and hashing before invoking the callback; its pinned source had no stage markers. Qualification-only copies now label each fixed step in that boundary and the admission routine. The validations, byte limits, hashes and callback ordering remain intact; no exception text or media data is recorded. x64 and receipt audits were skipped, and artifacts remained zero.

The first run with the receipt/admission overlay, `47962207673` / job `147127182178`, passed the 16 qualification-foundation tests and 8 receipt-audit tests, then failed one static contract assertion because the new overlay invokes its callback through `stage(...)`, not `diagnostic(...)`. The build and native gates were skipped; the artifact inventory was zero. The assertion now checks the actual callback wrapper. No qualification or host result is inferred.

The next exact native run is required to identify the field before deciding whether a source change is justified.

## 8 December 2026 — confirmed corpus/decoder fingerprint contract defect

At qualification SHA `3a2f18729c3bd0202231a1bf754fc25fc2fefe32`, exact native run #47963971013 / job 147133128563 built the pinned SDK and both isolated Win32/x64 probe DLLs; lease identity, write/delete, stale-source, extent/hardlink and cleanup adversarial controls passed. Real Win32 host execution failed at the combined fixture digest comparison for index 0; x64 and receipt audits were skipped, artifacts 0. This is a failed native evidence run, not qualification.

Independent source review compared `tools/generate_smart_tempo_v3_corpus.py`, `tests/v3_shadow/pcm_digest.hpp` at the pinned engine and the qualification-only `fixture_admission.hpp`. The corpus declared `pcm_sha256 = SHA256(raw signed PCM16 bytes)`; the native admission and engine receipt contract hashes normalized interleaved IEEE-754 float32 samples. Thus the expected PCM identity used a different byte domain than the value emitted by the engine. The combined native marker does not independently reveal whether the WAV or PCM comparison triggered; the file-side hash path is separately source-consistent, but the next exact native run must verify that the PCM mismatch was the blocking comparison.

Correction in this tranche: the deterministic generator now hashes the exact normalized little-endian float32 samples, while the WAV SHA still binds all PCM16 carrier bytes. Foundation regression now checks the float32 contract and rejects equivalence with raw PCM16 hashing; malformed odd-byte input is rejected. Labels remain in the separate post-run manifest and do not enter generated engine inputs. Frozen scoring tolerances and metrics are unchanged.

Baseline outcome: fixture 0 failed before capture/receipt (0 native receipts, no x64); resource/performance and musical accuracy NOT_MEASURED. Candidate evidence is pending the automatic exact-branch run. A successful next run would demonstrate native admission/capture progression and positive receipts, not analytical superiority. Full code/architecture review is incremental and OPEN/PENDING; independent second review unavailable. No native before/after performance comparison is claimed.

The exact follow-up run #47966032298 / job 147139978364 on candidate SHA `fe39c2a4ee63575e295040137fd43e386d891c17` passed all 17 foundation tests, 8 receipt-audit tests and 13 workflow-contract tests, generated 12 inputs (384,000 frames each), built both pinned SDK libraries and both isolated Win32/x64 probe DLLs, and passed the native file-lease positive/negative controls. The Win32 original-host probe advanced past WAV/PCM digest admission and failed at sanitized stage `sdk_path_admission` for fixture index 0. Receipt audits and x64 decoder were skipped; zero artifacts. The previous candidate failed at the combined digest gate. This is a concrete pipeline-stage advance only; still no decoder receipt, tempo result, or performance measurement.

Independent review of the exact SDK caller and local guard shows `filesystem::g_get_canonical_path` output is immediately parsed by the deliberately narrow `sdk_local_path` contract and compared to the leased absolute file path. The failure stage alone does not distinguish parser rejection from unequal accepted path. Next change adds only sanitized markers around those two existing operations and a static contract regression. It does not broaden accepted path forms or relax source/lease identity. Full product review, second review and native qualification remain OPEN/PENDING; CPU/wall/RSS and musical accuracy remain NOT_MEASURED.


## Phase-B evidence consolidation — 8 December 2026

This dated checkpoint supersedes the older NOT_RUN and pin observations above,
which are retained as historical engineering evidence. It is not a phase gate
approval. Controller PR20: `e65dae856e72e216a32392ff6b5e523a2f2ad946`. Frozen Legacy PR44:
`6b7c5445225707848b1fb42bd0bcb89bc04f4e33` (unchanged).
Engine PR45: `637d9af3a80c7a575430e9c139a8cb712521b868`; portable run 48072648048,
GCC job 147499296264 and Clang job 147499295409, each 41/41 suites and 9780
assertions, ASan/UBSan, zero artifacts.

Latest verified native checkpoint: PR46 `677d75a4c781458f63b3583d2cbe6c57bd27d4b9`,
run 48079329002, job 147527113749, exact engine pin above and zero artifacts.
Both native v3 and both immutable Legacy comparator invocations completed.
48 original-host case receipts, 149 Python regression tests (21+26+21+81),
15 rejected raw/matrix mutations. Per architecture: exact BPM 5/8 v3 versus
4/8 Legacy; wrong automatic decisions 0 versus 3; held exact-tempo cases
3 versus 1. Overall auto coverage 50% versus 75%; beat F1 v3 0.9367288898,
Legacy unavailable. 12/12 decision parity for each engine. No comparable
performance measurement: different sampling and instrumentation. These are
small synthetic results, not musical superiority. Prior source job
48079344397 independently failed the inherited Win32 diagnostic/no-write
gate; positive selected Supplemental-to-writer evidence remained zero.
The Legacy failure is not removed or softened.

Development-only diagnostics: the swing case has a repeated local pulse at
approximately 312 BPM and first veto partial interval coverage. The
syncopated 96 BPM case has that local pulse selected in all seven windows,
but competing sources cause the first ambiguity veto. These descriptions do
not prescribe an engine change. Across 48 paired development views, the
reported discrete gate, considered identity/index, selected local identity/index,
alternative and relation identity ledgers agreed in the completed run.
No prospective feedback is used for tuning.

PR46 `ca09d9dd5b33e08849b38ea096eff6214d2f0251`, run 48084300365 adds all-view pair identity
and actual same-BPM terminal index adversaries; execution was still pending
when this checkpoint was prepared. This follow-up independently reconstructs
noninteger global relation eligibility, reduced ratio, exclusive matches and
third-source coverage suppression from the recorded candidate boards before
crediting that gate. Positive and negative structural tests plus an actual
development-receipt forged-relation control are added; native result pending.

Remaining release-relevant boundaries: independent second-context Phase-B
acceptance OPEN, actual Legacy positive supplemental terminal witness OPEN,
whole-product review OPEN, phase C closed pending independent acceptance,
private blind music and comparable performance NOT_RUN, licensing issue #2
OPEN. No threshold, algorithm, confidence, Hold or writer change, no private
music or artifacts, no owner/runtime or product acceptance. Do not advance to
phase C on this self-authored checkpoint.


### Tracking parity and remaining causal blocker — 8 December 2026

Exact PR46 source `ca09d9dd5b33e08849b38ea096eff6214d2f0251`, native
run 48084300365 / job 147540476625: PASS, zero uploaded artifacts.
The log explicitly binds the pinned engine SHA and qualification SHA.
48 original-host case receipts, 151 Python tests (21+28+21+81), 17 actual
receipt/matrix mutations rejected, including a same-BPM terminal index swap
and a nonterminal same-BPM source substitution. All 96 paired tracking views
and 672 paired local windows agree under the discrete decision checks.
Accuracy and coverage are unchanged from the preceding qualified checkpoint.
The subsequent relation-replay run 48085072947 is still pending qualification.

The remaining inherited Legacy readmission failure is a genuine missing
branch witness, not a compilation problem: run 48079344397 / job 147522889601
uses the unchanged rational-grid stimulus with SHA256
a965fe710d62b3472ec2e67fb190835891a3bf0fd367a1473de89c9cda5d20f2.
Matched Chill route: actual current BPM 119.99, partial-bar candidate 90,
actual FullBoard 90, comparison gain 0.703193, family gate passes; the terminal
reason is center_anchored_writer_override_gate. The exact-half recovery was
not reached, and the current value is below the original 168 BPM minimum.
The unchanged source in mir_candidate_pipeline.cpp requires
writer_override_gate_veto before invoking that exact-half recovery. The
existing selected Supplemental-to-writer gate correctly remains red.
Same BPM alone cannot identify the Supplemental source when the FullBoard
already contains it. Future coverage-only stimulus development must establish
a genuinely reached original gate and distinct indexed Supplemental witness,
without changing this frozen Legacy branch, the old failed stimulus record,
any engine threshold or the prospective accuracy cohort.

The present v3 follow-up closes another concrete receipt-validation gap:
the local track path must maximize the existing measured objective across
successive owned windows, including gap and tempo-transition costs. The
independent implementation rejects a strictly inferior path against a
conservative numerical lower bound on the optimum; it does not invent a
new preference or certify exact tie order. Existing architecture-pair
checks preserve actual selected indices. Structural positive/negative
controls and a self-consistent all-gap mutation of actual nonterminal
development measurements exercise the check. Engine and scorecard metrics
remain unchanged. New exact native qualification pending; independent
Phase-B acceptance remains OPEN. This is not permission to enter Phase C.


### Separate development-only Supplemental reachability search

The failed fixed Exact-Half probe and both mandatory original host gates
remain unchanged. This PR46-only source-job addition predeclares three new
24-second rational high-pulse construction variants (reach_a/b/c), each
with a stronger fast attack and a distinct energy/grid combination. Each
uses the existing allowlisted disposable WAV/CUE names in separate temp
directories and runs matched Chill and unmatched Acapella on identical PCM.
No reference BPM or selector override is supplied. All six observations per
architecture are collected, not selected by favorable output. This is branch
discovery only, not the frozen accuracy cohort.

The original host must complete its diagnostic/no-write checks, actual
native trace audit, mutation gate and candidate-fate audit for every case.
The discovery record binds source SHA, WAV/CUE SHA, architecture, counters
and actual selected Supplemental/diagnostic/Policy/writer/witness lineage.
It is explicitly NOT a positive hard-gate qualification. Existing original
Win32/x64 hard gates still execute separately with the old fixture; their
failure is not converted into success. No Legacy PR44 or production source
change. Native discovery and any actual reachability gain are NOT_RUN until
the exact source job reports the observations. Independent review remains
OPEN; no Phase-C or real-music admission.


### Discovery integration correction (8 December 2026)

Previous native relation-replay qualification at
`a24b47bae687d393affcff1ad907a186ece70afb`, run 48085072947 /
job 147545642943, completed successfully: 48 paired original-host case
receipts, 96 paired tracking views, 672 windows, 18 actual mutations rejected
(including invented_noninteger_relation). Same synthetic exact BPM 5/8
versus 4/8 and no wrong v3 automatic choices. No improvement in BPM accuracy
is inferred from these validation changes.

Discovery integration at `b9618a54a027fbe39a420b5bd1d10758cd991246` had two confirmed static
preflight failures (source run 48087354910 and native run 48087335461):
the existing pilot check assumed the RAW exclusion was first in the scoring
guard; the workflow check rejected the branch name anywhere, including in
a strictly PR46-only step condition. Neither run executed the new native
discovery. Corrected guards verify the actual trigger block and mandatory
unconditional original host steps, preserve the original RAW exclusions,
and add discovery exclusion checks. The new generator contract runs before
SDK download/build rather than after compilation.

A further source-review finding: if the fixed positive Supplemental
readmission ever succeeds, the original harness would subsequently invoke
an oracle scorer for a coverage-only fixture without reference.json and
fall into the unknown-cohort guard. Exclude that specific positive route
from shadow scoring and give it an explicit coverage-only branch only
after the unchanged strict native identity and positive comparison gate.
No weakening of the actual positive gate, no frozen Legacy PR44 edit,
no production changes. Native results for this correction remain pending.


### Completed first discovery and controlled high-context follow-up

Native inherited source run 48088496382 / job 147555395010 on
`fd15ad5cd05cae2e5c2d64700bf12ebc26350252`, 8 December 2026: all twelve separate discovery
observations completed, zero uploaded artifacts. Six per architecture, with
identical WAV hashes between routes and architectures. No selected
Supplemental, no Supplemental pointer, and no indexed Supplemental final
witness in any observation. In the matched Chill context:
- reach_a: current 119.97, partial-bar 90, FullBoard/final 90, gain 0.444867.
- reach_b: current/final 95.98, partial-bar 113.25, gain -0.767502.
- reach_c: current 112.34, partial-bar 105, FullBoard/final 105.25, gain 0.728509.
All six paired route outcomes agree by final BPM and indexed writer lineage;
some diagnostic runner-up ratios differ across architectures (reach_b
0.903307 versus 0.831183; reach_c 0.254395 versus 0.225405). Do not claim
bitwise numeric equality. The original fixed positive gate still failed
on Win32 and the mandatory x64 gate was skipped, so Phase B is NOT_ACCEPTED.

All measured incumbents were below the unchanged exact-half minimum 168.
Stronger fast attacks alone did not reach that branch. Keep these observed
negative results; instead of adding arbitrary waveform variants, extend the
same three deterministic PCM inputs with the existing normal Hardcore
genre route (center 180, spread 16) as a controlled development-only
context comparison. The new CI-only allowlisted CUE name is exact and
temporary; the old routes, original fixed positive/negative hard gates,
accuracy cohort, production source and immutable Legacy comparator stay
unchanged. All nine cases per architecture are required, not just favorable
outcomes. This tests reachability, not musical accuracy or a claim that
metadata may determine a BPM.

Also integrate the prepared resource correction: the fixed positive
execution label is explicitly bound to its existing canonical resource
case only under its existing positive flag. Collected rows are reordered
to the unchanged v1 report schema with missing/foreign/duplicate rejection;
actual native process ID, media hash and no-write evidence remain mandatory.
No resource data are manufactured. Additional negative controls check
reordered, duplicate and foreign records. Native qualification of this
combined follow-up is pending. Independent review remains OPEN.


### Original Supplemental terminal contract correction

Source review found two blockers that would reject a genuine decoded
readmission even if its measured branch were reached. The original trace
emitter `tests/ci_pipeline_trace.h` emits exactly one selected Supplemental
parent; the initial FullBoard comparison operand is recorded separately as
index/BPM. The strict normal-mode auditor instead expected an extra parent
when an initial operand existed, contradicting its own downstream identity
check. The corrected selected-parent contract retains the one actual
Supplemental ID, and now also checks the selected diagnostic's comparison
index/BPM and source kind against the pointer's separate comparison fields.
The same-BPM FullBoard object cannot stand in for the selected object.
The existing independent qualification pointer check is preserved.

The PowerShell positive gate also compared the specific native
`policy_terminal.reason_code` to the generic action token writer_override.
The original terminal records the actual reason, with action code 3 and
selected outcome; allow only the five original partial-bar readmission
reasons, matched to the actual diagnostic source kind, and independently
require the original action and override flags. The existing positive gain,
source ID through Policy and writer, final witness, no-write and adversarial
conditions remain mandatory. No production decision code or frozen source
changes. Structural regressions cover the original one-parent/initial-index
case and separate action/reason checks; a native mutation is enabled when
a real positive selected Supplemental comparison operand is observed.
Neither fix is itself a native positive observation or Phase-B acceptance.


### Second discovery results and single-carrier follow-up

Native source run 48091386800 / job 147565649507, exact SHA
`49a93dbc912f9b72558700081cecf285212dbe93`, completed all 18 development-only observations
and then failed the unchanged fixed positive Win32 gate; x64 mandatory
gate skipped. Zero artifacts. Identical PCM hashes for all routes and
architectures. The newly added high route produced:
reach_a incumbent/partial/final 90/90/90 (gain 0),
reach_b 95.98/113.25/95.98 (gain -0.767502),
reach_c 112.34/105/105.25 (gain 0.728509).
All nine paired outcomes agree; no selected Supplemental source, no
Supplemental pointer, no indexed Supplemental final witness. Exact-half
current threshold remains unmet in all 18. No positive coverage claim.

The unchanged earlier *development* pilot (not the prospective cohort)
actually measured a 180 incumbent with partial-bar 120 in pulse_60 and
pulse_120_sparse on this run. Their existing exact-half relation gate
failed (30 BPM delta) and neither reached that decision. These observations
justify a genuinely different audio construction rather than repeating
overlapping two-carrier energy or metadata variants: a single unaccented
910 Hz click carrier on three rational grids (construction rates
45/90/180), no second audible lane, no reference BPM. Both ordinary matched
and unmatched contexts run on both architectures (12 observations). Prior
dual-carrier campaign remains reproducible with its original command; the
source job selects the new campaign. No prospective feedback, no changes
to production selector, threshold, original fixed positive gate, or accuracy
denominator. Native outcome is unknown.

Separate v3 run 48091367810 passed at `49a93dbc912f9b72558700081cecf285212dbe93`, 48
paired host cases, 96 paired views, 672 windows, 19 mutations rejected,
exact BPM 5/8 versus 4/8 per architecture; zero artifacts. No claim of
musical superiority or Phase B acceptance. Prepared terminal-contract
corrections are included in this follow-up and require exact-SHA CI.


### Single-carrier outcome and paired causal ledger

Source run 48094963064 / job 147578457781 at
`fb83d12273eb3898c6c8e3886de7f4d2865537c0`: all 12 single-carrier development observations completed,
zero artifacts, followed by the unchanged positive Win32 hard-gate failure.
All six case/route pairs agree on terminal decisions. No selected Supplemental
object or indexed Supplemental final witness. The unmatched single_c measured
180.01 incumbent and 90.02 partial-bar BPM, with all reported exact-half
predicates true, but gain -0.442886 and actual FullBoard source c29, not
Supplemental diagnostic c36. The original ordered Policy helper returns
through current_release_05 (measured Half-Pulse Recovery) before the later
writer_override_gate_veto / Supplemental exact-half branch. This is native
preemption, not proof of counterfactual eligibility. Matched single_b and
single_c reported positive comparison gains but still selected FullBoard
objects. No Phase B acceptance.

This follow-up retains the same six development cases and mandatory gates,
adds actual ordered FullBoard, primary, Policy stage/first-return tokens to
the discovery projection, writes only ephemeral per-architecture JSONL, and
joins both native ledgers by exact source and fixture hashes. It validates
source-local identities, initial FullBoard index, actual writer ordinal,
witness and original first-return path; same BPM at another source index
must fail. The comparison never infers global eligibility or changes the
selector. Test and native run status PENDING at publication. Independent
review OPEN, performance NOT_MEASURED. The original frozen comparator,
engine pin, production algorithms and accuracy cohorts are unchanged.


### Controlled accent phase discovery (prepared follow-up)

The earlier unmatched single_c reached actual FullBoard half-pulse recovery
before the distinct Supplemental path. Instead of changing the selector,
the next coverage-only experiment uses the original rational single-carrier
waveform with balanced alternating accents. Three predeclared cases use
continuous phase, phase inversion in alternate six-second blocks and in
alternate four-second blocks. All 72 pulse positions, 36 strong and 36 weak
clicks, individual click sample arrays and total integer PCM energy are
identical. Only the temporal allocation of the two clicks changes. This
tests a hypothesis about continuous versus local evidence; no native gate,
BPM or selection outcome is predicted. Both existing CUE contexts and
architectures are required, no reference BPM, no accuracy cohort and no
production/threshold/writer changes. The single-carrier predecessor remains
reproducible through its original flags.

Local isolated Python PCM test PASS (one test with all three cases and
deterministic regeneration, exact energy and nonempty-output rejection).
Original rational generator blob verified: ca6d01f94a622e1dd43c81fd8d5ce9aa35123d7e.
New locally tested generator blob 6eaa6d168273e2408bca2522320f4f71c9bef084,
test blob 16f9fcc21442d3d2ebd3195931871a6caafc15fa.
Full integration and native qualification remain NOT_RUN at preparation.
Fixed positive gate unchanged. No independent review, performance gain or
Phase B acceptance is inferred.


### Paired original ancestry — close remaining equal-BPM gaps

At exact source 4944fab95ce7d3b6672c6d3aeaeef420317d5801, source run
48100392569 / job 147597856926 logged all six paired native single-carrier
decisions with matching writer kinds/indices, no Supplemental selection,
zero artifacts, followed by the unchanged mandatory Win32 positive failure.
Separate native v3 run 48100376285 succeeded at the same SHA with zero
artifacts. The newer accent-phase experiment remains independently in flight.

Review found the v2 projection only compared writer ordinal for FullBoard
and Supplemental; Primary omitted its collapsed index and a selected
Supplemental could retain ordinal zero while swapping its diagnostic
parent. Even FullBoard could retain its ordinal while changing the
underlying cluster/raw source. The v3 projection retains raw and collapsed
rows from the already fully audited native trace and compares canonical
stage-local ancestry for Primary, initial FullBoard, actual Policy pointer
and writer, including the original Supplemental diagnostic ordinal. Trace
ID renaming is allowed; equal-BPM ancestry replacement is not. Preserve
each architecture's actual diagnostic comparison gain separately; no
positive gain alone attests Phase B.

Six isolated Python helper regressions passed, including original-source
ancestry consistency and adversarial equal-BPM substitutions. Exact local
helper blob b111d439628a5be7a27e6900ca9a4042f189847b; test blob
502aaf47b22d69f927ea168150ef1f9e3403a74f. Joint integration regression
and actual native v3 projection NOT_RUN at preparation. Independent review
OPEN; performance NOT_MEASURED. No change to PCM, selector, engine pin,
thresholds, mandatory original tests, Legacy or writer. No Phase B
acceptance inferred.


### Accent-phase results and actual FullBoard competition

Exact source ec11d0a037de270bb3eb327dcb88ff1cf875aeae, original source
run 48103206234 / job 147607807975: all 12 native observations and six
paired decisions completed; all diagnostic metrics exactly match Win32
and x64. No selected Supplemental source, original mandatory Win32
positive gate FAIL at host harness line 569; subsequent mandatory gates
not credited. Zero artifacts. Separate native v3 run 48103184308 /
job 147607731775 SUCCESS, same SHA, zero artifacts, both engines 12/12
terminal decision parity, 96 paired v3 views, 672 windows.

| Case/context | Primary BPM | Writer BPM | Writer kind | Partial BPM | Partial exact score | Gain vs current | Gain vs initial FullBoard |
|---|---:|---:|---|---:|---:|---:|---:|
| control unmatched | 90.00 | 90.00 | Primary | 90.00 | .952877 | 0 | 0 |
| control matched | 119.97 | 90.00 | FullBoard | 90.00 | .952877 | .444867 | 0 |
| reset6 unmatched | 180.01 | 90.00 | FullBoard | 90.00 | .634962 | -.276276 | 0 |
| reset6 matched | 120.14 | 84.96 | FullBoard | 90.00 | .634962 | .395912 | .136865 |
| reset4 unmatched | 180.01 | 90.00 | FullBoard | 90.00 | .634962 | -.276276 | 0 |
| reset4 matched | 120.03 | 82.33 | FullBoard | 90.00 | .634962 | .396626 | .146553 |

Actual trace values, not construction parameters. Gain vs current is
original comparison_gain; gain vs FullBoard is a separate subtraction
of measured local-exact scores, not an algorithm objective. In both
matched reset cases FullBoard ordinal 1 already contains 90 BPM with
the same .634962 score. Terminal ordinals 4 and 2, respectively.
The original FullBoard rail in mir_candidate_pipeline.cpp permits
finite 40..220 BPM; the 90 BPM source is present, not rail-excluded.
The actual conflict selection in current_release_08 orders eligible
challengers lexicographically by center improvement, local ratio,
base ratio, support and negative BPM. Chill prior is center 85,
spread 30 (existing preferences). Observed terminal reason
measured_family_conflict_evidence_release_gate resolves the earlier
center-close conflict branch before the partial-bar fallback. Both
unmatched reset cases return earlier through current_release_05, with
negative gain versus current. Phase permutations alone do not eliminate
competition. No counterfactual eligibility or musical correctness inferred.

The v4 discovery projection preserves the original policy_filter rows
and reconciles every collapsed source with its exact rail verdict and
FullBoard origin. For each original diagnostic it reports all same-BPM
board ordinals, same-BPM rail-excluded cluster ordinals, actual initial
and terminal FullBoard score differences and measured distances from
the existing prior center. A missing FullBoard writer has no terminal
comparison. No numerical match is attributed as native identity.
Five isolated local Python helper tests PASS (including five negative
mutations); exact helper blob a740a0ff75987e781d93923309b0f686720ad065,
test blob 5d9e49760f10a9335e729303a147bc4dc644c939. Integration and
native v4 qualification remain NOT_RUN at preparation. Independent
review OPEN. No selector, threshold, frozen waveform, engine pin,
writer, or mandatory gate change. Phase B NOT_ATTESTED.


### Independent v3 path: measured tempo regions, 8 December 2026

The specific v3 owner contract explicitly permits isolated v3 engine
development without retroactive Legacy B/C acceptance. No Legacy source
or gate changes. Engine donor baa17c288002c8b81e5813e462ec63d7ea25eb1a, full portable run 48110791751:
GCC job 147634934034 and Clang job 147634934711 both 42/42 suites and
9817 assertions, ASan/UBSan, exact source SHA, zero artifacts. Inherited
Legacy Win32 failure separate. Previous receiver ea0a8c2a19c1f7e1d6681367df7576bb35ec885b native v3
48108540542 success, zero artifacts; inherited 48108553981 fails at
original Win32 hard gate, no phase-B acceptance.

Transfer exactly five non-documentation changed blobs from donor, retaining
receiver documentation. New receiver v3 subtree 4c000c3fc7152e3a4d685a4bba84ff8475354bed; compare all
non-documentation files. Keep SDK/lease overlays, actual host gates,
frozen input/reference bytes and scalar scorecard semantics unchanged.
Require v2 section subreceipt at the new pin. Replay raw full view 4
owned selected beat segments, reconstruct original interval IDs/BPM/frames,
partition contiguous bounded-rate regions, validate exact candidate
identity/extent and compare both architectures. Reject omissions and
forged source/rate/extent using actual development receipts. Region score
separate from frozen global scorecard: a scalar Hold can retain measured
regions. Report correct observed time at existing 0.20 BPM tolerance and
joint boundary/BPM matches at existing 0.25 s boundary tolerance; no
extrapolation, no forced count, no fabricated Legacy region measurement.
Read labels only after raw admission, no prospective per-region logs.
Receiver original Python and native execution PENDING. Independent second
context review OPEN; performance and musical superiority NOT_MEASURED.


### Native observed tempo regions PASS; subdivision transfer

Receiver 07ddf223914dcf515e9e4a535cce82bec850fed5, native run 48113317061 / job 147643931297,
all mandatory steps success, zero artifacts, 23 actual mutations rejected.
The frozen piecewise fixture yields two measured regions on each architecture,
21.066/24 seconds at the correct local BPM (87.775%), zero joint boundary/BPM
matches at the frozen tolerance, scalar Hold. Legacy region measurement
unavailable. Not precise transition segmentation or real music superiority.
Scalar exact 5/8 vs Legacy 4/8, wrong automatic 0 vs 3, 12/12 decision parity
per engine, v3 beat F1 .9367288898265371. No frozen metric or waveform changes.

Engine donor 4716dd4b3a6c249ff39ba9bd574b2ac0dc23070d, portable run 48115283815, GCC 147650903965,
Clang 147650903029 both 44/44 and 9882 assertions, exact SHA, ASan/UBSan,
16 core and 49 PCM subdivision assertions per compiler, zero artifacts.
Inherited Legacy Win32 failure separate. Transfer six non-documentation
blobs only; receiver subtree b92128962ae77752dd4ac877646ce9dadfc2de64. Validate new mandatory subreceipt
against actual raw view 4 onset frame ledger and original indexed measured
candidate board, independently replay repeated support, eligible/interior
cell counts, cross-half medians and prediction errors and classification.
Preserve existing native guards and scalar scorecard; compare exact identities,
counts, shape and timing across architectures. Existing valid terminal reindex
mutation must update profile indexes before pair rejection. Actual development
source, shape, omission and count mutations must fail raw admission.
Report aggregate profile inventory only, no accuracy claims: frozen corpus
has no separate subdivision annotations. New receiver regression and native
execution PENDING; independent second context review OPEN. No Legacy source
change, production writer, new runner or artifact upload.


### Native subdivision PASS; observed region edge transfer

Receiver e268d0ca3f8a38e92f2516fa5ee280db23b8d583, native run 48118507117, job 147662369337:
all mandatory steps success, 27 actual mutations rejected, zero artifacts.
Each architecture: 93 raw-view candidate profiles, straight 6, early 1,
late 0, unresolved 86. Descriptive inventory, not accuracy; no swing
classification benefit demonstrated. Scalar score and region coverage
unchanged (21.066/24 seconds, 0 joint boundary/BPM matches, scalar Hold).
Inherited Legacy gate separate, comparator immutable.

Engine cff412c7f04a9c880f4c011039f123b90941825b: portable run 48119749444, GCC 147666791849 and Clang
147666791854 both 45/45, 9907 assertions, ASan/UBSan, exact SHA, zero
artifacts. Transfer five non-documentation blobs only; receiver subtree
d819ada1644e97790506c66b420730b72f0b6115. Independently reconstruct v3 region edge support from admitted
raw global events and original tempo regions, including exact anchor,
adjacency, two-interval limit, measured period, neighbor relation,
conflict clearing, index and architecture parity. Reject wrong index,
unobserved frame and missing row mutations on actual development
receipts. Keep original region score intact; report edge-expanded
observed support separately with the same frozen reference/tolerances
after admission. No extrapolation or new scalar output; no assumption
that additional observed coverage yields exact musical boundaries.
Receiver tests/native execution pending, independent second context
review OPEN, real-music accuracy NOT_MEASURED. No change to frozen
corpus, scalar selection, Legacy, production writer or safety gates.


### Native edge support gain; spectral relation audit and transfer

Receiver e19d5353789d77bef80339aa81207cad757c2696, native run 48121797772 job 147674085009: all
mandatory steps success, zero artifacts, 30 actual mutations rejected.
Original 21.066/24 seconds, additional observed edge support 22.491/24
seconds (93.7125%), +1.425 seconds, both architectures. Boundary/BPM
matches still 0/2. Scalar Hold and frozen scorecard unchanged.

Engine donor 72ac8fa5b490582b5f4497db765f495d2894f32b: run 48125112547, GCC 147685888604 and Clang
147685888728 each 46/46 suites, 9939 assertions, exact SHA, ASan/UBSan,
123 relation-time and 15 standalone spectral assertions. Separate
inherited source job in progress at initial observation. Transfer five
non-documentation blobs only; receiver subtree 2ea9aa42680305c43b86e15f1962b15276128f1e. Validate mandatory
v2 raw relation receipt for views 4..7, complete candidate pair ledger
including first covering source and observed six-second windows, exact
spectral-event frame equality against original raw full-view event board,
finite nonnegative flux. Replay exclusive normalized spectra, chronological
half centroids, opposing-half recall, joint time support and class. Shared
events excluded. No FFT reconstruction claim. Architecture parity
includes flux observations, identities, counts, classifications and
narrow float tolerance. Negative actual development omissions, foreign
frame/source and forged classification. Preserve earlier pair mutations
and scalar tracking gate. Report aggregate class inventory, accuracy
NOT_MEASURED, no new holdout labels or tuning. Receiver tests and native
execution pending; independent second context review OPEN. No Legacy,
writer, frozen corpus or scorecard changes except engine pin. No release.
