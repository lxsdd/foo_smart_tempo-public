# Public musical development matrix v1

Separate from the immutable 12-case native corpus and historical Legacy Phase C.
1000 deterministic 24-second signals: 10 families × 10 tempo anchors × 10
variations. Six single intended tactus families (600 cases), two dual-pulse
families (200), tempo changes (100), aperiodic controls (100). Tempo anchors in
aperiodic cases vary the seed only; no BPM reference is assigned. These are
designed stimuli, not independent samples of real songs or a blind holdout.

Labels never enter the child process: only 16 kHz PCM16LE is passed over stdin.
The same original ShadowSession, fusion replay and measured-source boards are
used. Score after receipt: exact intended BPM or allowed dual-pulse family
within ±0.2 BPM; Hold with/without measured reference candidate, wrong scalar
with/without candidate, octave errors, non-scalar acceptance separately.
Tempo-change and aperiodic cases are not credited as exact-BPM wins; a Hold
alone does not demonstrate segmentation or absence of rhythm. No tuned accuracy
threshold; report every case including failures. Hash all PCM in stable order.
Frozen design, development-only; changing recipes/metrics requires a new
version and a new baseline. Real-music generalization is not inferred.

Run via existing PR45 portable jobs after the original sanitizer manifest,
with optimized compiler builds for the matrix and no native/Legacy claims.
Same PCM hashes enable a later paired comparison, not a Legacy comparison
already executed. Native integration will need versioned manifest/header,
bounded shards, independent receipt audit and equivalent inputs on PR46.
No media files, labels from owner music, external dependencies or artifacts.
