# Smart Tempo 3.0 — evidence-led analysis architecture consolidation

Review baseline d5e3af4171d2a38dd6b9107efe7c5eb2a2b688c7.
Prior full original review FULL_ENGINE_REVIEW.md reused; this is a renewed
analysis-path review of current changed modules and their actual callers,
not a new independent reviewer attestation or whole-product release review.
Native receiver 092e4f8b still qualifying its 200-case batch on 793762a8.
Separate inherited Legacy diagnostic remains red and untouched.

## Actual data and architecture findings

1. Original capture is already one complete normalized PCM stream with fixed
   physical clock and source identity; FFT/RMS and six bands are shared.
   Preserve physical admission, EOF, fingerprints, cancellation and ownership.
   Extractor already has a bounded ring and per-extractor FFT plan.
2. Raw and background-suppressed four-view sets are related transformations
   (rhythm_robust/multiview). Per-window/per-view peak-normalized event strength
   is not absolute acoustic energy or an independent confidence vote.
   Preserve the eight views until ablation proves safe pruning. Normalization
   can amplify relatively weak frequency-region events.
3. Global/local candidate generation uses one event pair lag histogram and
   actual phase anchors (rhythm_periodicity). Local windows re-normalize
   separately: borrowing their features is safe; reusing global onsets in place
   of local onsets would change the analysis. LocalSlice owns original
   observation identities and support. Current code copied the feature range
   for both local_pulses and tracking_windows and copied each event board.
   Consolidate same exact kernel using borrowed chronological feature ranges,
   move event vector to owning result, and sum original event weights once
   lazily per run, same floating point order. No change to source serials,
   peak selection, thresholds or final BPM.
4. Tracker measure() score = sqrt(occupancy * event_fraction) * phase_coherence.
   It rewards many matched events, not musical accent strength. Fourier is
   recorded but not part of score. DP uses .58 admission, tempo continuity cost
   and .08 distinct alternatives before later global/metric evidence. Missing
   phase cells remain unobserved, which is essential. For genuine tempo change,
   distinguish per-region evidence from whole-track scalar inference.
5. Fusion uses selected local paths, >=.58 families, corroboration and early
   conflict/veto. Strong acoustic evidence discovered after this step cannot
   participate symmetrically in the original decision. Repeated view/track
   validation and relation recomputation are plausible CPU costs, not measured
   hotspots yet; preserve complete replay until an immutable per-pass evidence
   cache and exact before/after proof exist.
6. Spectral shape separation is not proof of two independent meters. Existing
   hierarchy/accent, slower-metric, spectral-cover and new RMS/phase research
   partly overlap in intent but have different gates and contracts. Do not
   simply add their scores. Strict pulse research now rejects all 49 unexpected
   pairs while retaining 139/140 originally correct pairs, all 13 extra correct
   scalar recommendations and rejects both aperiodic scalar proposals. 424/800
   correct scalar research recommendations, 20 wrong, 356 held; correct pairs
   separate and not double-counted. Both compilers exact identical 1000 rows,
   CI 48153104489 (48 suites, 9985 assertions each). Native metric-only 40-case
   shard: Legacy 16 correct/16 wrong; v3 recommendation 16 correct/1 wrong/15
   held; all 8 non-scalar held. This is not private real-music evidence.
7. Capture/receipt replay must remain separate from label scoring. Current
   research analyzer re-extracts PCM for energy after ShadowSession finish;
   observe original owned raw run synchronously instead. Never retain borrowed
   references, no extra native output or writer. Error poisons closed session.
   Native capture still calls finish() without an observer.
8. CI redundantly rendered and analyzed identical 1000-case PCM three times
   per compiler. Consolidate using actual original full board plus metric,
   broad pulse and strict pulse projections in one execution. Preserve all
   original full sanitizer suites, ablation/scorer contract tests and report
   schemas. Both qualified prior logs have exact sorted JSON row SHA256
   9ef15e85f1faa6c9f15ebcdb5a1ff715f9192bce7180f75fde29a4f04f225a60
   (joined 1000 lines with LF, no trailing LF). Require this during this
   behavior-preserving refactor. Future intentional accuracy changes version
   the comparison baseline instead of silently adjusting it. PCM manifest
   unchanged. 3000 to 1000 full analysis invocations per compiler, 0 copied
   local feature vectors in the two window builders, no research re-extraction.
   These are source-level operation counts, NOT a measured native speedup.

## Consolidated decision architecture, subsequent implementation

- One original observation/identity ledger per view and window; derive an
  immutable evidence record once per exact candidate (coverage, phase,
  temporal continuation, absolute acoustic strength, spectral separation).
  Reuse in relation and ranking paths; explicitly keep correlated views as
  corroboration rather than votes. Scope cache to one admitted board/clock,
  not global mutable state. Validate externally supplied records as before.
- First describe temporal regimes (sustained pulse / variable / localized /
  insufficient); then resolve alternatives within each regime. Track competing
  paths instead of forcing the locally densest grid to become incumbent.
  Keep exact candidate membership and observed phase. No label, genre or
  reference BPM as a feature.
- Unified relation ledger distinguishing nested subdivision, harmonic octave,
  real competing layers, syncopated displaced accents and tempo changes.
  The strict regional result suggests actual exclusive-event phase continuity
  is more discriminating than timbre alone. 61 remaining true polyrhythm
  pairs unresolved; review covered/ambiguous relation multiplicity and regional
  support rather than relax all gates.
- Rank actual candidates on separate acoustic/temporal evidence axes, evaluate
  alternatives at their original IDs. Use repeated phase/energy and regional
  local continuity to resolve nested pulse where justified; retain distinct
  multilayer output and abstain if a scalar is not warranted. Evaluate the 20
  remaining octave errors and syncopated displacement using existing observed
  event boards; investigate whether onsets are weak rather than absent before
  proposing a new measure. Do not conflate accuracy with conditional precision.
- Single final read-only arbitration policy after evidence consolidation.
  Research recommendations remain nonterminal until separately reviewed and
  accepted; never overwrite a measured source using arithmetic BPM scaling.
  No writer activation or Hold bypass. Measure exact source/index, correct
  scalar, wrong, abstention, layer accuracy, tempo regions/beat coverage and
  same-instrumentation CPU/wall/RSS. Validate varied prospective signals and
  private blind musical holdout without tuning to it.
- Profile actual original stages separately (decode, features, global/local
  candidate generation, track/relation, serialization) under comparable
  instrumentation, then optimize dominant loops. Retain all original negative
  receipt tests and exact output parity for performance-only edits.

Scope this block: analysis core and research harness only; native receiver,
UI, SDK/license, immutable Legacy, no-write lease and owner acceptance not
changed. Original source review by implementing context; independent second
review remains OPEN. Both portable CI legs and actual performance measurement
pending. No generalized real-music superiority or release claim.

## P1 — shared original candidate measurements

Exact previous consolidation d8fd8d09 / run 48161191913 both portable
jobs 48/48, 9990 assertions, all 1000 sorted research rows identical to
d5e3af41 (digest above), no artifacts. Previous matrix steps GCC
271+271+283=825 s; consolidated step 197 s. Clang 192+191+199=582 s,
consolidated 175 s. Hosted wall times are observed development-cycle
measurements, not controlled native engine performance. Native
receiver 092e4f8b run 48153734220 all steps PASS, 800 actual musical
observations, 200/200 parity for each engine, 11 mutations per shard,
zero artifacts. Per arch 160 scalar cases Legacy 82 correct/78 wrong,
v3 terminal 24 correct/4 wrong/132 held, nonterminal recommendation
80 correct/4 wrong/76 held; 40 non-scalar v3 held, Legacy 32 accepts.
This pin is still 793762a8, not the later consolidation/strict research.

Implement pass-local BoardMeasurements / GlobalMeasurements, exact
original board object, observation, rate and candidate object membership,
lazy five-axis Evidence from the unchanged measure kernel. Reuse across
global tracking relation / final score, fusion family and relation/veto
queries, slower-metric and metric-phase analysis, broad and strict pulse
research. No selection thresholds, source order, or terminal semantics
changed. Fresh measurement context for every fusion replay and each
original independent validation; never accept cached scores supplied by
a receipt. No persistent cross-track cache; immutable source lifetime
is an explicit precondition including checkpoint callbacks. Cancelled
computation does not populate cache; cached access remains cancellable.
Do not globally cache relation rows or local window scores yet; their
scope and cost require separate review. Shared observed RMS peak kernel
uses exact original source clock; missing frame vs measured zero distinct,
retain original radius and threshold policies. No raw feature re-extraction.

Add direct-vs-cached all-field evidence, exact one measurement per
global candidate and cache-hit counts, equal-BPM/ID foreign object
and view/rate/board substitution negatives, cancellation and raw peak
extent/missing/silence controls. Original 1000-row exact digest remains
mandatory and all original sanitizer suites stay. Full portable CI
and native parity/performance of this new P1 change pending. No new
BPM recommendations claimed; next P2 consolidate relation/temporal
evidence and compare a single policy on all original candidates.
Independent second review OPEN; no changes to native receiver pin,
Legacy writer, receipt schema, product thresholds or release.

## P1 repair and P2 — common compact rhythm relation topology

P1 6c4b393 run 48166529901 passed both full original sanitizer suites
(48/48, 10003 assertions GCC; Clang same suite success). The subsequent
retained exact textual spectral-veto ablation contract failed because
both original calls now pass the scoped measurement board; the 1000
row equality step was skipped. Update exactly those two source anchors,
retaining fail-closed missing/duplicate tests and unchanged removal
semantics. No decision or test weakening. P1 end-to-end equivalence
remains pending until full matrix executes.

Compact rational pair topology now shared within each immutable
BoardMeasurements scope, retaining original source pointers, exclusive
fractions and the first exact covering source. Scalar-only queries
retain uncovered relations; diagnostic queries add original time bins
on demand. A scoped board computes complete compact topology once,
not repeated pair searches in scalar conflict, covering veto and pulse
research. Without a scope preserve original cheap covered-pair skip
for scalar-only query. No extra full windows for scalar-only use.
Cancellation commits no incomplete topology. Both original temporal
support consumers now use the same disjoint six-second/short-tail
schedule and exact minimum-count predicate, but their different
exclusivity/coverage policies remain distinct. Research observer now
borrows the same capture measurement context as fusion and metric
research instead of building another one. Public replay still fresh;
no persistent cache, output schema, thresholds or writer changes.
Added direct and scoped relation topology/ledger, original object,
transactional cancellation, common temporal schedule and context tests.

Targeted analysis of the actual previous 1000 strict research rows:
all 20 wrong scalar outcomes are octave errors, with 18 in rhythmic
breaks, one straight and one meter7. All 20 terminal reasons are
base_unchanged (stable incumbent not subject to the existing veto-only
phase recommendation). Breaks retain 38 additional scalar holds;
89 syncopation holds and 200 polyrhythm scalar holds remain. Do not
lower a tempo globally or relax repeated support globally. P3 should
evaluate already measured stable incumbent/subdivision alternatives
against actual active sections, local phase continuation across gaps,
and original accent witnesses; distinguish actual absent rhythm from
a tempo change and independently classify simultaneous layers. A new
selection arm must be compared on unchanged and prospective signals;
do not infer correctness from the synthetic labels in engine code.


## P3 — observed section profile of stable incumbent and alternatives

P2 exact 7538920e / run 48167595018 both required portable jobs SUCCESS,
including original full sanitizer suites, retained ablation and unchanged
1000-row outcome digest. Inherited frozen Legacy job remains red.
New P3 research-only observer uses the existing raw feature run and original
selected-view board. All candidate objects admitted, fixed shared temporal
schedule, observed positive RMS count/total/peak, measured matched frames,
matched RMS and first/last actual matched frame. No invented beat cells,
no label passed to C++, no changed threshold or terminal decision. Distinguish
empty observations, missing RMS and unmatched actual events. Python checks
complete exact board, identity, order, extent, finite energy and conserved
shared observations; logs incumbent and measured octave alternatives only
with separate profile digest. Prior original outcome row digest still
mandatory. Next compare stable correct controls against octave errors and
observed breaks before proposing any selection arm. Native/performance
NOT_MEASURED, independent review OPEN; new portable CI pending.


## P4 — symmetric nonterminal section-energy arbitration

P3 exact 7025c893 / run 48176289584: GCC and Clang 48/48 original
sanitized suites and 10019 assertions each, all original outcome rows and
148 selected profiles identical across compilers, profile digest
d1cc2e5ab09620a488c01a8ac5589ed8b622256a1374d58297395ced73d22f89,
zero artifacts. Frozen Legacy diagnostic remains separate FAIL. Every
selected profile has a measured octave alternative. Actual development
profile replay: 20/20 wrong octaves favor the slower measured candidate
in all four energy scores, no correct incumbent exhibits this pattern.
Conservative complete-board symmetric .92 margin with >=3 observed and
weighted matched events per section, reused original energy/expected-cell
kernel, predicts 15 corrected original decisions, 0 lost correct, 0 new
wrong; 5 errors unresolved. These are exploratory retrospective results
from actual P3 synthetic observations, not prospective or native evidence.

P4 implements this same research-only comparison in C++ over the complete
admitted selected-view original board, with exact source-bound preference,
no arithmetic BPM synthesis, no preference if any octave rival lacks
section evidence, no preference for held input. Both directions allowed.
Original common score kernel shared with existing support; independent
Python arithmetic replay before labels, immutable P3 profile and prior
outcome digests, complete separate 1000-case paired report including losses
and new wrong. Positive slower/faster cases, sparse/foreign/tied/cancelled
negatives and forged receipt source/BPM/sparse/hold regression. No terminal
change, no native writer or Hold bypass, no tuning of frozen labels or
thresholds. New exact CI pending. Next independent prospective and native
qualification before any production arbitration; performance NOT_MEASURED,
second independent context OPEN.


## P5 — frozen prospective public stress corpus

P4 exact 846194cb / run 48178584862: GCC and Clang 48/48 full original
ASan/UBSan suites, 10026 assertions each, complete 1000-case paired report
identical digest 516a00a6131c44ace7988ad5757642c6a61e80397ac8719cb48a1606ed2883c0.
15 wrong octaves corrected (13 breaks, 1 straight, 1 meter7), zero new wrong
or lost correct, 5 wrong remain. No hold bypass. No artifacts. Existing
frozen Legacy native diagnostic still fails separately.

New P5 separate deterministic 300-case public stress corpus: six previously
unused tempi, five variations, ten families (accent variation, stronger
subdivision, alternating backbeat, two off-grid gaps, syncopation, section
gain change, octave tempo switch, tempo ramp, simultaneous 3:2, irregular).
Different transient envelopes, timbres, phase, noise, and seed. Same original
compiled C++ analyzer reused; only PCM reaches it. Fixed declared generator
reference policy: scalar for first six families, non-scalar for last four,
separate dual-layer pair measurement. Exact 300-case inventory, unique PCM,
no overlap with original 1000, full baseline/P3/P4 paired per-case results
and adverse changes logged without imposing an accuracy PASS. Keep original
1000 row, section profile and qualified P4 paired digests mandatory. No
algorithm, threshold, hold, writer or native code changes. This is a new
public development corpus frozen before its first measurement, not an
independent reviewer or private blind acceptance. P5 actual results pending;
performance NOT_MEASURED, independent second review OPEN.


## P6 — chronological octave conflict research

P5 exact 07f0ecad / run 48182743584: both compiler jobs fully PASS,
48/48 sanitized suites, 10026 assertions each, 300 prospective rows exact
digest 1e72682383d10803e0eb6fa26020d4897c200f502584a49d304897d30accf6a7,
PCM manifest 357d2b8d1336c7537340b43519f3f83ccb4cef3629eb7c190f7a0cb28bcce494,
no original overlap, zero artifacts. All 24 additional scalar octave errors
corrected by P4; 109/180 -> 133/180 correct, 47 held unchanged, zero wrong
and zero lost correct. Six of 30 true octave-switch cases still receive
scalar recommendations: three original terminal and three strict pulse
research (not new P4 errors). The other 90 non-scalar controls held.
Syncope recovery remains low (2/30). Frozen Legacy diagnostic remains FAIL.

P6 reuses the same scoped original section capture for terminal and actual
nonterminal scalar sources (strict pulse or metric). No label or extra PCM
analysis, no source synthesized. Preserve terminal SECTION rows and original
P3/P4/P5 outcome/profile/PCM digests, separately admit complete original
research-source boards; no profiles for unconditionally held inputs. Shared
energy score and competition margin with P4; require one unique winner per
section, exactly one chronological switch between actual octave candidates,
at least two contiguous sections on both sides, active source one of the
winners. Sparse, ambiguous, stable, isolated and unrelated alternatives
cannot assert a conflict. Only the original-anchor octave competitor set is
considered, even if P4 selected an alternative. This is a conservative
exploratory veto, not proof of musical tempo change or a production Hold.
Independent arithmetic/identity replay before reference evaluation; paired
veto-only outcomes on both 1000 and 300 corpora, all losses and remaining
wrong/non-scalar accepts visible. Regression controls for both directions,
stationarity, missing observations, ties, source/chronology substitutions,
no scalar profile, cancellation. Native host scoring not changed; existing
receiver run 48183742928 remains undisturbed. Actual P6 results pending;
independent review OPEN, performance NOT_MEASURED.


## P7a — single capture-owned pulse research contract (prepared)

P6 source 8ab807a2, CI 48185122453 still running at preparation. Native
P4 receiver 9e136157, CI 48183742928 still running; its original MSVC
research regression and frozen host gates already completed successfully.
Do not interrupt either run. P7a shares the exact portable P6 research
collector with an explicit opt-in immutable decoder capture. The original
normal capture remains default-off; no new native host activation or
algorithm/terminal/write changes. The canonical ASCII rows are emitted by
one bounded streaming serializer as either portable lines or JSON strings;
no second analysis, duplicated selection policy or raw feature lifetime
extension. The native JSON adds only an optional separately versioned field.
Validate original source order, BPM, section geometry and matched frames,
strict projection and section/transition replay before publication. Raw RMS
energy remains capture-owned descriptive evidence, not independently
re-extracted. Tests use actual PCM, different decoder chunking, unchanged
original receipt bytes, sealed ownership, invalid identity and matched count,
and explicit held/silence evidence. Existing P3/P4/P5 digests remain hard
gates. Next: receiver-side independent Python receipt admission, native
SDK opt-in only on reviewed exact donor, architecture paired replay and
separate comparative scorecard. No native P4/P6 research result claimed;
independent review OPEN, performance NOT_MEASURED.

Receiver adapter for the fixed 24-second mono 16-kHz public musical cohort:
reconstruct portable rows exclusively from already admitted native board and
exact source/index objects. Verify full original matched-frame counts and
endpoints, onset membership and observed count bounds for every section
row, even rivals outside the projected octave set. Then reuse independent
P4/P6 arithmetic/chronology replay. Contract regressions include missing
research field, stale index, foreign source, changed matched/observed
frames, forged counts, omitted candidate rows, wrong transition and
wrong extent. This is not a substitute for the full receiver host audit
or independent acoustic RMS extraction. Native SDK opt-in and actual
paired native comparison still pending.

P6 actual exact 8ab807a2 portable CI 48185122453: both GCC and Clang
48/48, 10035 assertions each. Original 1000 transition digest
930382dacacffd6629b5637d1929ede4ae6ce2cca7109a0d4c189b70531f4e2e
(no conflicts, no changed outcomes); prospective 300 digest
865938bebe38c173921fce278e740f094de970323518ee24508bf4cb6a25f513
(two of six octave-switch accepts removed, zero lost correct, four remain).
Both complete evidence digests now hard gates for the P7 behavior-preserving
consolidation. No analytical superiority, native P6 or real music claim.


## P7 build correction and native P4 closure

P7 11f6fc23, run 48186838994: both compiler jobs failed compiling
 test_capture_ownership.cpp:46,48 (ambiguous detail namespace). Qualify
 the two calls with smart_tempo::rhythm_r6c::detail. All assertions and
 previously frozen evidence gates remain intact; no acoustic/policy edit.
 No completed P7 corpus or runtime evidence yet. Frozen Legacy diagnostic
 remains separately red. Zero artifacts.

Native P4 receiver 9e136157, push run 48183742928, job 147893214164:
 all 29 steps PASS, zero artifacts, original P4 MSVC Win32/x64 PASS;
 engine 846194cba946f392c59643758240672cac561e7a, 200 paired music cases
 and 800 host observations, exact per-case architecture parity, 11 rejected
 actual mutations per shard. Legacy 82/160 correct, 78 wrong; v3 terminal
 24 correct, 4 wrong, 132 held; metric recommendation 80 correct, 4 wrong,
 76 held, all 40 nonscalar held (Legacy 32 accepts). This is P4 source
 qualification, not native P4 pulse or P6 recommendation evidence. P7
 receiver integration remains pending. Independent review OPEN.


## P8a — candidate fate instrumentation before syncopation changes

P7 portable e7b26678 / 48295291018: both full GCC/Clang sanitizer
jobs 48/48, 10045 assertions each, all original and prospective digests
unchanged, zero artifacts. In the 130 syncopation/syncopated signals,
13 correct research recommendations and 117 holds with correct candidate
present on some original view. Every one of those 117 holds has terminal
reason base_unchanged; no evidence yet identifies the dominant pulse gate.
The candidate generator is not the first investigation target. Native P7
receiver 285852f7 published on its separate route; do not interrupt it.

P8 records the actual early branch, first raw-view candidate exclusion,
measured occupancy/coherence/event fraction, sustained bin vs half energy
admission, actual half competition outcome, region corroboration outcome,
and strict local/region or layer result. No threshold, ranking, candidate,
terminal or writer change; optional trace only in portable analyzer. No
new extraction, no additional PCM run. Exact raw board order/identity,
finite measurements, first decisive evidence, competition and strict
projection checked in Python BEFORE evaluating reference membership.
Separate per-family gate inventory, held raw reference coverage and
syncopation case details; multiple matching candidates may contribute
multiple gate classes (not exclusive case counts). Energy and bin failure
are descriptive original branches, not independently re-extracted RMS.
All existing P3-P6 evidence digests retained. Additional positive/negative
original test cases for actual competition, missing bins/energy, forged
fates and missing/duplicate rows. Native opt-in unchanged; P8 actual
qualification pending, independent review OPEN, performance NOT_MEASURED.


## P9 — separate layer-conflict counterfactual, no decision change

P8 d246a42e / run 48297959653: both portable jobs 48/48, 10051
assertions, identical discrete fate digests now frozen. All 117 remaining
syncopation holds (89 original, 28 prospective) have correct raw candidate
and actual sustained layer_conflict before energy scoring. Original
syncopation 40 strict layer rejects, 49 no original pair; prospective
2 strict layer rejects, 26 no pair. This is a gate diagnosis, not proof
that all competing pulses are spurious. Native P7 remains separate.

P9 factors the unchanged original post-conflict energy branch once.
Only for actual original unresolved-layer observations, an optional
portable experiment evaluates the same energy branch and same strict
local/regional filter. The third, guarded arm retains every existing
strict pair and requires the proposed original source in EVERY sustained
uncovered relation edge, positive exclusive local/regional witness for
that source, no such witness for the rival, and strict energy dominance
in every disjoint original section (.92 original competition margin,
shared energy and observed counts). No fabricated candidate or BPM, no
production Hold change, no new FFT or PCM decode. All other cases unchanged.
Lack of rival witness is not proof of absence; genuine coexisting controls
are evaluated separately, including any scalar release in the two-reference
families (even if scalar matches one reference). Report all 1300 paired
outcomes for each arm; reject a missing original pair, foreign IDs, invalid
rational relation, fabricated competition, invalid region/score, and
inconsistent guard outcome. The diagnostic edge ledger is emitted from the
actual original loop; acoustic region and RMS measures remain descriptive
not independently re-extracted. Do not select any arm for production based
on this experiment. Native, performance, independent review OPEN.


## P10 — conflict graph topology and direct witness accounting

P9 exact e4058090 / run 48302799613: both complete portable jobs PASS,
48/48 suites, 10059 assertions each, matching two corpus outcome digests,
zero artifacts. For original/prospective syncopation, 89/20 correctly
qualified scalar proposals all have at least one nonincident edge; 34/16
have no incident edge at all. The four prospective wrong scalar proposals
also have nonincident edges. The P9 guard rejects all releases, and neither
unrestricted energy nor strict-local qualification is safe: the latter
adds 137 correct non-pair scalars, 34 wrong releases and 200 scalar releases
on two-reference cases across both cohorts. Do not equate any arm with a
production decision. Current P7 native PR46 285852f7 / run 48297062048
remains a separate positive 200-case-per-architecture qualification; not P9/P10.

P10 adds source-ID graph connectivity and incident-only witness accounting
on the complete already-admitted 1300-case evaluation. Distinguish an
absent source, an indirect relation in a connected graph, a separate
component and an all-incident graph; count all vertices/edges/components
and preserve pairs. Reuse the original guard on incident edges solely as
a diagnostic, never a new release arm. Connectivity does not imply acoustic
equivalence, and a disconnected relation is not proof of irrelevance.
Reference labels enter only the report after original admission. No new PCM
pass, no threshold, engine, native protocol or decision change; existing
P9 discrete outcome digests untouched. Positive and negative graph tests
added to the existing portable CI contract. New full CI and independent
review pending; performance NOT_MEASURED.


## P11 — direct observed-event relation to every conflict rival

P10 adds descriptive graph topology, but a graph edge is not proof of
acoustic equivalence. P11 collects the actual raw-board matched-frame sets
for the qualified proposal and every distinct original conflict endpoint.
On incident edges reuse the already captured regional witness; for all
other endpoints evaluate the same existing exclusive-frame regional
witness against the proposal directly. No new FFT/decoder pass or threshold.
The new portable-only receipt includes the observed raw onset frames,
ordered source identities, exact matched frames, and regional masks.
Independent Python admission verifies source set/order, observed membership,
unique sorted frame extent, incident-mask equality and minimum exclusive
support. Four disjoint observed-time sections partition shared, proposal-only,
rival-only and neither frames; report exact subsets, duplicates, separately
witnessed rivals and case-level outcomes after reference scoring. These
are descriptive counts, not equivalence, causality or a release arm.
Raw onset/match and spectral masks come from original capture; this is not
independent re-extraction of the audio or native host evidence. Existing P9
full outcome digests now explicitly pinned for both cohorts. P10 and P11
do not modify terminal decisions or frozen Legacy source. Performance
NOT_MEASURED; original-host P11 and independent review OPEN.


### P11 integration correction

Exact P11 4b8396b5 / run 48322734412: both portable full C++ manifest
and 18 Python component contracts PASS; both complete matrix steps FAIL
with transition scalar profile coverage. Source-confirmed integration
regression: the newly admitted conflict frame witness overwrote the
existing section transition witness in analyze_pcm. Separate these two
values by name and add full analyzer-output-to-evaluation regression
fixtures for terminal scalar/no conflict witness and held conflict/no
transition witness, with negative missing profile and forged region cases.
The regression uses simulated process output; actual PCM parity still
requires the complete real matrix on both compilers. No gate weakened,
no DSP or decision change. New exact CI pending.
