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
