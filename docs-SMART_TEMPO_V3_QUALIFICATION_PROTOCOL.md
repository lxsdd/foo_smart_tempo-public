# Smart Tempo 3.0 independent qualification protocol

Status: frozen qualification inputs and metrics, **NOT_RUN** on a native host.
This document records the comparison protocol before any Win32/x64 v3 run.
It does not claim musical superiority or product acceptance.

## Candidate pin and separation

- Engine source: CHAT PR #45, branch `chat/smart-tempo-v3-engine`, verified
  source commit `82704a934af71a005c0655726c6259caf1e61ada`, full Git tree
  `1fe0ee576f2c91016ecbda2f15ab4ec480c2afe6`; upstream
  `tests/v3_shadow/` tree `1e449006b7ee92211e639df043cf382e076ced17`.
- Independent provenance check: this head is seven commits ahead of the prior
  pin `1a38e14e51a6d0e8680de22dd1f24caaa1fd274d`; GitHub reports that pin as
  the merge base. All seven commits list `lxsdd` as author and committer but
  are unsigned (`verified=false`). Each of the 22 changed source/test blobs
  was fetched from this exact commit and matched the recursive Git tree. Only
  these `.hpp`, `.cpp` and portable-runner source/test changes were imported;
  CHAT review prose and its workflow were excluded, and the earlier sanitized
  source README remains. No archive, private media, references or external
  code was imported. The resulting 75-file qualification subtree is
  `aa514ff6820abae4b932bf5729bbe3c84b07e1d7` and is pinned by the workflow.
- PR #45's exact-head portable matrix run `47831732201` passed **37/37** full
  suites and **9,417 assertions** under both GCC and Clang with ASan/UBSan;
  both receipts report `native=NOT_RUN`, and the run uploaded zero artifacts.
  The inherited `source` job in that same workflow failed at the unchanged
  Legacy Win32 diagnostic/no-write gate; x64/joined gates were skipped. This
  portable pass does not establish native host execution, musical
  superiority, or binary redistribution clearance. Issue #2 remains open.
  The imported `tests/v3_shadow/` path is not linked into the ordinary
  component; its host probe remains opt-in and requires an input-only header.
- PR #46 imports only byte-identical, reviewed source/test blobs from this
  exact pin. It does not import private archives, external dependencies,
  audio, reference labels or the frozen Legacy matrix. The license issue
  remains open; source review is not binary redistribution clearance.
- Candidate source and Legacy comparator are built and run separately. The
  original host must decode each exact same synthetic PCM file for each
  implementation/architecture. The receipt is bound to the exact commit,
  fixture PCM hash, actual decoded source ID/index and terminal selection.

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
- Beat evidence: maximum order-preserving one-to-one beat event F1 with a
  **70 ms** event tolerance. Ordered events are paired at most once; a local
  nearest-neighbor tie cannot consume a target needed by a later event.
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
  architectures to hide a failure. The post-run report also lists paired
  exact-tempo and tempo-family outcomes, acceptance/hold outcomes, and
  no-tempo false-accept discordances by predeclared cohort and case class.
- Paired continuous diagnostics: for beat F1, confidence, TSI, CPU, wall time
  and peak RSS, report observed/paired/missing counts, medians and signed
  v3-minus-Legacy deltas by cohort and case class. Only beat F1 and resource
  directions receive descriptive higher/lower counts; confidence and TSI
  remain uninterpreted without a separately frozen calibration plan.
- Paired tempo changes: align each predeclared segment by case and ordinal
  index, report how many boundaries, BPM values and joint segment results are
  within the existing tolerances for each engine and which side alone meets
  each tolerance. Missing held segments remain uncovered, never imputed.

All paired counts and deltas are finite-corpus diagnostics, not confidence
intervals or population-level superiority claims. Resource direction is
descriptive; synthetic timings are not performance acceptance.

These are measurement definitions, not new production thresholds or a
release acceptance bar. A complete report must show every case, every hold,
every wrong/false accept and both architectures. Do not tune a candidate,
threshold or scorecard after examining prospective outcomes.

## Provenance and adversarial rejection

For every accepted run, native evidence must tie the actual decoded source ID
and index to the terminal selected source ID and index. The receipt also
records only the sanitized relative fixture basename after the native SDK path
binding matches the leased file; absolute runner paths are never emitted. Equal
BPM is not identity. A held output has no selected source or BPM. Missing provenance,
changed PCM hash, duplicate run/case IDs, incomplete architecture matrix,
stale receipts and same-BPM source/index substitution are hard scorecard
errors. Metadata, filenames, labels and source-path strings are not inputs.

The current Python tests validate deterministic fixture bytes, separated
labels, complete paired-run shape, strict source identity, and adversarial
rejection. They are qualification-contract tests only; they do not execute
the C++ engine or an original foobar2000 host.

`tools/audit_smart_tempo_v3_probe_receipts.py` separately validates the raw
isolated-host receipt envelope before any post-run scoring: exact fixture and
relative source-path identity, PCM hashes, native frame count/EOF, eight
ordered views, candidate IDs/BPMs/
matched frames against indexed boards, terminal view/index/object identity,
local window evidence against segment beats, explicit no-write state, and
runner CPU/wall/RSS records. It rejects path/title/artist/genre fields and
incomplete or substituted evidence. Its seven positive/negative synthetic
contract tests pass locally. This is structural receipt validation only: it
does not execute a host, prove that a decoder item reached a product writer,
or provide a Legacy comparison. No receipt or timing was fabricated as native
evidence.

## Current source pin and review boundary

PR #46 now pins CHAT commit `82704a934af71a005c0655726c6259caf1e61ada`
(full tree `1fe0ee576f2c91016ecbda2f15ab4ec480c2afe6`) and imports only
byte-verified source/test files. The CHAT prose files and portable workflow
are excluded; the sanitized README is retained. The imported subtree
`aa514ff6820abae4b932bf5729bbe3c84b07e1d7` is separately checked by the
native workflow. This is a research candidate, not an accepted product
engine. Source verification does not grant binary redistribution clearance;
issue #2 remains open.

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


