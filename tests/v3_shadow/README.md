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
