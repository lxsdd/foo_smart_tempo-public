# Smart Tempo 3.0 native synthetic evidence — run 48825051995

**Result scope:** the registered Win32/x64 native evidence job passed on the exact PR #46 source. This does not qualify the product or establish superiority over Legacy.

## Exact inputs and execution

| Item | Observed value |
| --- | --- |
| Repository / PR / branch | `lxsdd/foo_smart_tempo-public` / #46 OPEN+DRAFT / `work/smart-tempo-v3-qualification` |
| Qualification commit / root tree | `86ce5b8ac49ff61e841193343eb153f86c96e549` / `386e444a323f362ec19bbd3f7365c603fe01c1be` |
| Workflow | `.github/workflows/smart-tempo-v3-qualification.yml`, blob `edd57e20276538812dbe193ab51714bf72f9c3fa` |
| Workflow run / job | [#48825051995](https://github.com/lxsdd/foo_smart_tempo-public/actions/runs/48825051995) / `150123891313` |
| Required job | `smart-tempo-v3-qualification` / “Smart Tempo v3 Win32 x64 native No-Write host evidence” |
| Engine source pin / imported subtree | `28c9561683f74f6dfeae3a687db984c9f919477e` / `b234971ba7a9fd6a8d68902df43ca14c0b0d5109` |
| Runner / artifact result | `windows-2025-vs2026` / zero uploaded artifacts |

All 25 substantive workflow steps succeeded. The job checked the exact branch and commit, asserted the engine subtree pin, ran frozen and adversarial receipt contracts, built the pinned public foobar2000 SDK and isolated probe DLLs for Win32 and x64, passed the original P4/front-end/role/phase-path controls, decoded fixtures in the original host on both architectures, audited receipts and paired source/frame parity, and scored the current synthetic evidence. The native matrix rejected all 33 listed receipt mutations. No real or private media was used.

## Frozen 12-case native scorecard

The same result was observed on x86 and x64:

| Measure | Result per architecture |
| --- | ---: |
| Exact BPM within ±0.20 | 5 / 8 eligible (62.5%) |
| Automatic coverage | 5 / 10 cases (50%) |
| Wrong automatic selections | 0 |
| Tempo-family match | 6 / 9 eligible (66.7%); octave errors 0 |
| Beat F1 | 0.9367288898265371; 10 / 10 eligible grids observed |
| Confidence / TSI | 0 observations |
| Piecewise fixture | held; 0 of 2 expected segments observed |

The existing scorer defines automatic coverage as accepted cases divided by all input cases, while exact accuracy uses correct cases divided by eligible cases. Thus 50% coverage and 5/8 eligible accuracy are different denominators by design; no metric change was indicated.

## First ten balanced musical shards

The run processed shards 0–9 of the frozen 1,000-case corpus: 400 cases per architecture, 800 host observations total, with 400 paired architecture-parity cases. Each architecture contained 240 scalar, 80 pair-reference, and 80 non-scalar cases. The pair-reference and non-scalar groups remained held in all 80 cases each.

The separately scored scalar arms were:

| Arm | Correct | Held | Wrong |
| --- | ---: | ---: | ---: |
| Strict | 164 | 68 | 8 |
| P4/P6 | 170 | 68 | 2 |
| Existing terminal decision | 48 | 184 | 8 |
| Guarded grid research | 189 | 49 | 2 |
| Counterfactual terminal-grid trial | 67 | 165 | 8 |

The guarded grid arm scored 19 more correct and 19 fewer holds than P4/P6, with the same two wrong selections in this synthetic subset. The counterfactual terminal-grid trial promoted 19 additional correct cases and introduced zero additional wrong selections relative to the existing terminal decision. These are frozen synthetic research-arm counts, not a production change or a real-music superiority result; the trial remains explicitly nonterminal. The aggregate marks the full matrix false, historical Legacy comparison NOT_EVALUATED, release comparison NOT_RUN, performance comparison NOT_MEASURED, and product acceptance NOT_ATTESTED.

## Review and remaining work

The pinned source was independently content-checked and the workflow enforced its exact subtree. PR #45 is still CHAT-only; its current head `a6b1adad53d595184bd8d7c1a81c4f57723e2584` is five commits beyond the pinned engine input and contains later source/test changes. Those changes were not imported or written to PR #45. The qualification run therefore applies only to the pinned source above.

The documented portable engine review remains useful prior evidence, but it does not close the independent whole-code architecture/security/concurrency/performance/maintainability review for this receiver. The report found no coverage-denominator defect. Remaining qualification gates are a complete frozen corpus run, paired same-PCM Legacy comparison on the frozen Legacy SHA, independent real-music blind acceptance, measured performance comparison, observed confidence/TSI and piecewise behavior, independent second-context review, and separate owner/runtime acceptance. No Legacy source or CI was changed.

The controller ledger still records `qualification_status=NOT_RUN` and bootstrap workflow/pin metadata (`1603b89…` / `6410ebd…`), although the exact registered job has now succeeded at the source and engine pins above. **Portfolio handoff:** reconcile only the PR #46 source/workflow/engine evidence and status against run #48825051995; retain the frozen Legacy FAIL and all separate acceptance gates. This report does not edit the controller registry or assert overall qualification PASS.
