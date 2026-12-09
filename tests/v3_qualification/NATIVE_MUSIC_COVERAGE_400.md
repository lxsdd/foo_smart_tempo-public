# Native music coverage extension: first two disjoint balanced batches

Baseline exact PR46 285852f7d0caa022fb52a01bdbfa905ed632fb50, native
run 48297062048 SUCCESS; engine e7b26678fa11af87d9f586851643b7d10cc47382,
200 music cases per architecture, 800 engine/architecture observations,
zero artifacts. Frozen 48-case observation contract remains mandatory.

This additive receiver-only change retains the original five shards,
their v2 schema and compiled slots 12–211, and adds shards 5–9
with distinct global slots 212–411 under v3 manifest schema. Both
batches use the same pinned P7 engine and unchanged immutable Legacy
comparator in the same native workflow run and attempt. One combined
input-only header, both original host architectures, all existing
per-shard audits and mutation controls, then exact cross-batch case,
slot, manifest and all three carrier hash deduplication before aggregate
reporting. Coverage is 400/1000 synthetic music cases per architecture,
1600 observations if all native gates pass; not a full matrix or holdout.
No engine-subtree change, decision change, writer change, new job,
permissions or artifact upload. The 120-minute existing timeout remains;
actual runtime, all new shard witness controls and qualification are
NOT_RUN until the new exact-SHA workflow completes. Local source review
is not an independent second review; performance NOT_MEASURED.


## Observed architecture divergence — 2026-12-09

Exact run 48324273687, job 148374983076, receiver c3ade778: shards
0–4 each emitted admitted paired score receipts; shard 5 completed four
40-case original-host runs, then failed the unchanged Legacy terminal
architecture parity predicate in admit(). V3 architecture audit and
both Legacy receipt audits precede that predicate. The failed run did
not log case-level divergence values. No complete 400-case PASS, no
proof of a V3 divergence, no conclusion about root cause.

Receiver-only correction: identify every divergent admitted synthetic
case, exact carrier hash and compiled index, actual per-architecture
BPM/Hold/source and sampling counters before rejecting the shard. The
existing Legacy parity predicate and all mandatory gates are unchanged.
Run shard 5 first to avoid repeating the previously admitted five
before reproducing this blocker; all ten are still required for any
complete PASS. If the divergence is confirmed, preserve it as a frozen
reference limitation and do not claim a successful 400-case gate or
modify the frozen comparator. No engine-pin or production change.


## Confirmed frozen Legacy divergence and complete diagnostic collection

Exact receiver 38d5254094d033abbdbc01b1edb1abc958191ca9, native run
48335849337 / job 148416561125: the initial frozen 48-observation
comparison and all preceding original-host gates passed. Shard 5 then
completed all four 40-case original-host runs; V3 architecture parity
and both Legacy receipt audits preceded the rejection. One divergent
synthetic case m1_0614, compiled index 238, PCM16 SHA256
544a3599e700b634b5620fcba9e40430d08c7a0c0826dd9563c75544d7896676:
Legacy x86 204.99 BPM, c38/index 0/policy_eligibility; x64 204.75 BPM,
c43/index 17/candidate_transform. Both consumed 16000000 analysis
frames, returned 16012800 SDK frames, 50 seeks and 20 seconds unique
coverage. Difference 0.24 BPM exceeds the unchanged 0.20 predicate.
Zero artifacts. This is a confirmed frozen reference limitation, not
a V3 parity failure or a proven explanation of the Legacy root cause.

The receiver now distinguishes the typed Legacy-only parity exception
from all other failures. Only that exception yields diagnostic exit 3
after original receipt admission; no score receipt or label scoring is
emitted for the rejected shard. The existing job continues collecting
the remaining mandatory shards on the same run and attempt, while
every other scorer error still aborts. Any recorded parity rejection
throws before batch aggregation, so a failed shard can never produce
an admitted 400-case report. No Legacy, engine pin, parity predicate,
threshold, writer, timeout, runner, trigger, permissions or artifact
policy change. The new tests cover typed vs generic failure and the
workflow ordering. Native execution and independent second review of
this change are pending; no product acceptance or performance claim.


## Complete ten-shard execution, frozen reference limitation and V3-only diagnostic

Exact receiver 41e4f0ac0461702d0f4c19de9ab839eefd3daee8, run
48394246072, job 148626150298: all earlier native steps and the
original frozen 48-observation gate passed. All ten musical shards
executed all four hosts (400 synthetic cases per architecture,
1600 engine/architecture observations). Eight emitted the original
admitted shard score; the combined 400 gate FAILS before aggregation.
Zero uploaded artifacts. The V3 original paired audit passed all ten;
P4/P6 research proof admission and label score available for eight
only. No partial score promoted to a complete batch.

Legacy rejected shards 5 and 6. The prior m1_0614 result reproduced
exactly. Additional m1_0725, index 281, carrier PCM16 SHA256
0df017c734f12e4d563084f4bdf2af4afffb5d6889b7b5b81d2de5625ccd957b:
x86 80.58 BPM (c16/index 2/candidate_transform), x64 137.99 BPM
(c39/index 18/candidate_transform). Both consumed 16000000 analysis
frames, returned 16012800 SDK frames, 50 seeks and 20 s unique
coverage. Difference 57.41 BPM; not a rounding-only issue. Root
cause not established. Frozen reference and .20 gate unchanged.

Descriptive reaggregation of the eight admitted same-run shards
0,1,2,3,4,7,8,9 (320 cases per arch); both architectures have identical
outcome counts. No complete batch gate or real music inference:
192 scalar-reference cases, correct/wrong/Hold:
Legacy 104/88/0, V3 terminal 39/6/147, strict research 137/6/49,
P4/P6 141/2/49. P4/P6 vs Legacy correct by family (each 32):
straight 31/18, swing 32/13, meter5 31/19, meter7 29/20,
syncopation 4/16, breaks 14/18. All 192 correct candidates exist.
64 pair-reference cases: strict research 46 correct pairs
(poly32 32/32, poly43 14/32), no scalar release. Legacy scalar
match to either member is not a pair detection. Other 64 non-scalar
cases: V3 64 Holds; Legacy 55 accepts/9 Holds.

Separate receiver-only diagnose-v3 action is permitted only after
the actual typed Legacy rejection has been reproduced via the four
original audits. It additionally runs existing native P4/P6 proof
admission, source/frame parity and mutation controls, then scores
ONLY V3 with scalar, pair-reference and non-scalar denominators.
No Legacy reference score; a distinct diagnostic schema cannot
be consumed by the existing batch aggregate. Any V3-only failure
is a hard error. The original score action still exits 3 with
no labels or score.json for rejected shards; the workflow logs
diagnostic output separately and still fails before aggregation.
No new audio runs inside this action or changed donor/Legacy code.
Do not rerun old P7 solely for these diagnostics; integrate the
prepared receiver change with a reviewed next native donor.
New tests and actual native execution/independent review remain OPEN.


## First native R01 front-end ablation (separate no-write qualification)

Portable donor 6a8415a7fef9ccb25c62c624e06a455d20a5e876, subtree bb4ba123cd1e2a6c632d20c53ba637e55a24537d; actual
PR45 run 48406048509 GCC 148668478419 and Clang 148668478505 complete
PASS (49/49 suites, 11226 assertions each, 1300 paired synthetic
cases in each arm, identical discrete results, zero artifacts).
R01 original pair recognition 199/200 vs A0 139/200, but prospective
dual-layer 0/30 and one new terminal non-scalar acceptance. This is
an experiment, not product activation. R02, B1a and pending B1b are
not enabled or imported as new native selectors. No claim that this
single R01 capture is the two-capture R01_PAIR_ONLY projection.

Transfer the exact reviewed donor subtree, preserving all receiver
diagnostic overlays after the subtree assertion. The existing native
job now builds the isolated V3 probe with ST3_TRIAL_PHASE only, for
both original architectures. Compile-time checks forbid accidental
A0/R02/late or phase repair on the immutable Legacy comparator.
Every actual V3 host receipt carries frontend_arm=R01, checked before
scoring; wrong/missing arm is rejected. The actual probe DLL digest
is recorded and the runner verifies the copy. Original P4 MSVC
regressions retained, plus both MSVC executions of the original
front-end controls (phase and onset control test executable, NOT
onset-normalization activation in the V3 probe). Existing frozen
12-case native comparison, ten original balanced shards, labels
separation, actual leases, no-write, full candidate/frame and
architecture parity, immutable Legacy, no artifacts all remain
mandatory. Both audited original engines still run in the current
attempt. Earlier P7 native evidence is a historical same-PCM
reference, not a simultaneous A0/R01 resource comparison. Report
case-level changes and non-scalar/pair roles separately. The previously
prepared rejected-Legacy diagnostic action scores only fully admitted
V3 receipts, even if frozen Legacy parity prevents paired scoring.
No diagnostic output can satisfy the original batch gate. Actual
MSVC, native R01, timing and independent second review remain open.
