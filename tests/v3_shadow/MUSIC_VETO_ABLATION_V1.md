# Paired spectral-cover-veto ablation — development only

Baseline a254f2e54c44cf7fb3f217acab5463e136031ab1 run 48133081723:
both GCC/Clang complete 1000, exact row equality, PCM manifest
60fc2d332e8ddacb33e30ffed89cccbe62fd3ba67b52376250587510e750463c.
Of 800 scalar/allowed-family cases 128 correct, 652 held, 20 wrong,
all had a correct candidate on an original measured global board.
Of the 652 holds, 283 spectral cover veto, 230 base unchanged,
138 recovery conflict and 1 coexisting noninteger pulses.
Do not infer musical superiority from synthetic reference matches.

Isolate causal contribution of the spectral cover gate before changing
selection. Keep exact original engine and compile a temporary second copy
with only the two exact gate invocations removed. Same PCM bytes to both,
identical measured candidate boards required. Unrelated decisions must be
identical. Full 1000 cases, report new correct AND new wrong, all classes.
This is not a permanent hold bypass or a suggested product threshold.
Future correction must distinguish legitimate musical subdivisions from
independent competing pulse layers and preserve no-tempo/variable safeguards.
Independent review, native qualification and real music remain separate.
