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
