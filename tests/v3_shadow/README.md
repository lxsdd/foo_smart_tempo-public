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
