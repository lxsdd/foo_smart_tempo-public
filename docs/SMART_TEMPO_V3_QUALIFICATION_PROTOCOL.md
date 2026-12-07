# Smart Tempo 3.0 independent qualification protocol

Status: frozen qualification inputs and metrics, **NOT_RUN** on a native host.
This document records the comparison protocol before any Win32/x64 v3 run.
It does not claim musical superiority or product acceptance.

## Candidate pin and separation

- Qualified candidate input: public CHAT PR #45 commit `54727bed1dfdfe9bcd018159f15be71b29756c1f`, Git root
  tree `269f4dc813eae3f7a6f07fe4a8744d8b5636da02`, donor
  `tests/v3_shadow/` subtree `67f6f6c24439cd6e4ac7933f4247a33085fb9a33`.
  This exact PR #45 HEAD is R2a plus a two-commit review-only successor; its
  source changes are limited to a Windows SDK macro/include-order portability
  fix and the matching synthetic regression.
- Exact public CI run [#47911063824](https://github.com/lxsdd/foo_smart_tempo-public/actions/runs/47911063824)
  checked out R2a. GCC 13.3.0 and Clang 18.1.3 each passed all
  41/41 suites, 9,731 assertions and 7 runner self-tests with ASan/UBSan;
  zero artifacts. The separate inherited `source` job failed at the frozen
  Legacy Win32 diagnostic/no-write gate. These portable results do not prove
  native host execution, paired superiority or product acceptance.
- At exact CHAT candidate SHA `54727bed1dfdfe9bcd018159f15be71b29756c1f`,
  PR run [#47933857428](https://github.com/lxsdd/foo_smart_tempo-public/actions/runs/47933857428)
  produced successful GCC and Clang ASan/UBSan portable jobs: each executed
  41/41 suites and 9,731 assertions, with explicit `native=NOT_RUN` markers.
  The inherited `source` job is separate and does not qualify this candidate's
  native host behavior.
- Independent provenance check compared complete, non-truncated Git trees.
  The new candidate commit changes 11 files inside `tests/v3_shadow/`:
  eight headers rename the internal `near` helper and its callers to
  `tempo_log_near` without changing the arithmetic; the probe orders Winsock2
  before the candidate/lease headers; and the capture test defines an empty
  `near` macro around the complete include closure and asserts the caller
  macro remains defined. No threshold, selection rule, writer, or fixture
  decision changed in this commit. PR #46 preserves its qualification-specific
  `README.md`, excludes CHAT-only `FULL_ENGINE_REVIEW.md`, and imports no
  binaries, media, private data, external code or workflow history. Donor
  subtree: `67f6f6c24439cd6e4ac7933f4247a33085fb9a33`; PR #46's updated import
  subtree: `6649c3f8c3860d8716cb951514e98933fdc7568d`.
- The isolated `tests/v3_shadow/` path is not linked into the ordinary
  component. The host probe remains opt-in and accepts only input-only
  fixtures. Source qualification and independent blob checks are separate
  from binary redistribution; licensing issue #2 remains open.
- Candidate source and Legacy comparator are built and run separately. The
  original host must decode each exact same synthetic PCM file for each
  implementation and architecture. Receipts bind exact source/fixture hashes,
  actual decoded Source-ID/index and terminal selection. No oracle labels,
  private media, production writer, or Legacy Phase-C work is part of this pin.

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

PR #46 pins the reviewed CHAT commit `54727bed1dfdfe9bcd018159f15be71b29756c1f`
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

