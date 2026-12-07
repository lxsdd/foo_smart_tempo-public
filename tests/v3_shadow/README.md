# Smart Tempo 3.0 isolated research source

This directory contains first-party source and regression tests for the
isolated, read-only Smart Tempo 3.0 research path. It is not linked into the
ordinary component and cannot write media metadata.

The imported implementation and test files come from the public PR #45 source
commit recorded in `docs/SMART_TEMPO_V3_QUALIFICATION_PROTOCOL.md`. Their
contents were fetched at that exact commit and checked against the Git tree
blob identities before import. This branch carries code/tests only from that
source subtree; the CHAT review prose is not imported.

No audio fixtures, BPM references, private data, archive, generated binary, or
external code dependency is stored here. Host fixtures are generated
ephemerally from the separate oracle-free manifest. Portable development tests
do not establish native foobar2000 qualification, musical superiority, binary
redistribution clearance, or product acceptance.
