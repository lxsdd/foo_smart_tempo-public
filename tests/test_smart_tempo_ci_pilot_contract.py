"""Source-only guard for the fixed four-case, dual-architecture B pilot."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
CASES = ("pulse_60", "pulse_128", "pulse_120_sparse", "silence")
PROSPECTIVE = ("probe_72_regular", "probe_104_offbeat", "probe_132_swing", "probe_156_half_pulse", "probe_90_polyrhythm", "probe_150_sparse")


class PilotContract(unittest.TestCase):
    def test_balanced_menu_selection_is_complete_and_disjoint(self):
        import preview_menu_matrix as menu
        import collections
        ids = set()
        self.assertEqual(len(set(menu.PINS)), 10)
        for shard in range(10):
            batch = menu.plan(shard)
            self.assertEqual(len(batch), 40)
            self.assertEqual(set(collections.Counter(c[1] for c in batch).values()), {4})
            ids.update(c[0] for c in batch)
            with self.assertRaises(ValueError):
                menu.manifest_pin(shard, [{"index": 12}] * 40)
        self.assertEqual(len(ids), 400)
        for i in (-1, 10, True):
            with self.assertRaises(ValueError):
                menu.plan(i)

    def test_balanced_menu_rejects_reordered_or_unmeasured_results(self):
        import preview_menu_matrix as menu
        row = dict(index="17", bpm="122.000000", write_suppressed="1",
                   method="V3 preview | metric_phase | view 4 | source 32769:3")
        self.assertEqual(menu.decision(row, 17), 122.)
        self.assertEqual(menu.decision(dict(row,
            method="V3 preview | pause_consensus | view 4 | source 32769:3"), 17), 122.)
        self.assertEqual(menu.decision(dict(row,
            method="V3 preview | syncopated_clock | view 4 | source 32769:3"), 17), 122.)
        for change in (dict(method="V3 preview | syncopated_clock | view 1 | source 8193:3"),
                       dict(method="V3 preview | pause_consensus | view 1 | source 8193:3"),
                       dict(index="16"), dict(write_suppressed="0"), dict(bpm="nan"),
                       dict(method="V3 baseline preview | view 1 | source 1:3"),
                       dict(bpm="0.000000"), dict(method="V3 preview | hold alternating_bands"),
                       dict(bpm="0.000000", method="V3 input | invalid_track"),
                       dict(bpm="0.000000", method="V3 preview | hold invalid_track"),
                       dict(bpm="0.000000", method="V3 baseline preview | hold partial | reason unknown"),
                       dict(bpm="0.000000", method="V3 preview | layers 32769:2 32769:2 | bpm 120.00 80.00"),
                       dict(bpm="0.000000", method="V3 preview | layers 32769:2 32769:3 | bpm 120.00 120.00"),
                       dict(bpm="0.000000", method="V3 preview | layers 32769:2 32769:3 | bpm 120.00 800.00"),
                       dict(bpm="0.000000", method="V3 preview | layers 32769:2 32769:3")):
            with self.assertRaises(ValueError):
                menu.decision({**row, **change}, 17)
        self.assertIsNone(menu.decision(dict(row, bpm="0.000000",
            method="V3 preview | layers 32769:2 32769:3 | bpm 120.00 80.00"), 17))
        self.assertIsNone(menu.decision(dict(row, bpm="0.000000",
            method="V3 baseline preview | hold ambiguous | reason recovery_conflict"), 17))

    def test_public_scoring_requires_correct_role_and_both_tempi(self):
        # Unit-test records only. No engine execution or host evidence.
        import preview_menu_matrix as menu
        rows = []
        for shard in range(10):
            for slot, case in enumerate(menu.plan(shard)):
                refs = menu.matrix.reference(case)
                bpm = refs[0] if len(refs) == 1 else None
                method = ("V3 preview | layers 32769:2 32769:3 | bpm "
                          f"{refs[1]:.2f} {refs[0]:.2f}" if len(refs) == 2 else
                          "V3 baseline preview | view 0 | source 1:2" if bpm else
                          "V3 baseline preview | hold variable | reason base_unchanged")
                rows.append([shard, slot, case[0], None, bpm, method])
        self.assertEqual(menu.score_public(rows),
                         dict(correct=240, held=0, both_layers=80, no_tempo=80))
        # Exact prior native holds remain permitted; equal-total case swapping
        # must fail the current gate but stay readable by the historical scorer.
        baseline = [row.copy() for row in rows]
        for row in baseline:
            if row[2] in menu.QUALIFIED_HELD_CASES:
                row[4:] = [None, "V3 baseline preview | hold ambiguous | reason base_unchanged"]
        self.assertEqual(menu.score_public(baseline, preserve_qualified=True),
                         dict(correct=218, held=22, both_layers=80, no_tempo=80))
        lost = next(i for i, row in enumerate(baseline) if row[4] is not None)
        recovered = next(i for i, row in enumerate(baseline)
                         if row[2] in menu.QUALIFIED_HELD_CASES)
        baseline[lost][4:] = [None, "V3 baseline preview | hold ambiguous | reason base_unchanged"]
        baseline[recovered] = rows[recovered].copy()
        self.assertEqual(menu.score_public(baseline)["correct"], 218)
        with self.assertRaisesRegex(ValueError, "previously qualified case lost"):
            menu.score_public(baseline, preserve_qualified=True)
        baseline[lost] = rows[lost].copy()
        self.assertEqual(menu.score_public(baseline, preserve_qualified=True)["correct"], 219)
        for index, field, value in ((0, 4, rows[0][4] + .21), (0, 1, 1),
                                    (24, 5, "V3 preview | layers 32769:2 32769:3 | bpm 61.00 72.00"),
                                    (24, 5, rows[32][5]), (24, 4, 72.), (32, 4, 120.)):
            bad = [row.copy() for row in rows]
            bad[index][field] = value
            with self.assertRaises(ValueError):
                menu.score_public(bad)
        for row in rows:
            if row[4] is not None:
                row[4:] = [None, rows[32][5]]
        with self.assertRaises(ValueError):
            menu.score_public(rows)

    def read(self, path):
        return (ROOT / path).read_text(encoding="utf-8")

    def test_v3_review_ui_is_separate_from_previous_writer_and_options(self):
        menu = self.read("src/foo_smart_tempo/bpm_contextmenu_item.cpp")
        indices = self.read("src/foo_smart_tempo/bpm_contextmenu_item.h")
        factory = self.read("src/foo_smart_tempo/bpm_analyzer_factory.cpp")
        prefs = self.read("src/foo_smart_tempo/bpm_preferences_page.cpp")
        resources = self.read("src/foo_smart_tempo/foo_smart_tempo.rc")
        result = self.read("src/foo_smart_tempo/bpm_result_dialog.cpp")
        smoke = self.read("tests/diagnostic_live_host_smoke.ps1")
        self.assertLess(indices.index("mnuV3Preview,"), indices.index("mnuAutoAnalysis,"))
        self.assertIn("return guid_v3_preview_bpm;", menu)
        self.assertIn("return guid_auto_bpm;", menu)
        self.assertIn("p_data, false, true, true", menu)
        self.assertIn("std::make_unique<ModernBpmAnalyzer>", factory)
        self.assertIn('L"Details..."', result)
        self.assertIn("IDD_BPM_PREF_V3 DIALOGEX", resources)
        self.assertIn("Legacy Genre Rules", prefs)
        self.assertIn("m_pageV3->ShowWindow(index == 0 ? SW_SHOW : SW_HIDE)", prefs)
        self.assertIn("m_tabs.SetCurSel(3);", prefs)
        dbl = result.split("LRESULT bpm_result_dialog::OnResultDoubleClick(",1)[1]
        self.assertLess(dbl.index("ShowV3Details(modelIndex);"), dbl.index("static_api_ptr_t<playlist_manager>"))
        self.assertIn("ShowV3Details(modelIndex);\n        return 0;", dbl)
        details = result.split("void bpm_result_dialog::ShowV3Details(",1)[1].split("LRESULT bpm_result_dialog::OnItemChanged",1)[0]
        self.assertIn("m_method_results[index].get_ptr()", details)
        self.assertNotIn("create_v3_preview", details)
        self.assertNotIn("safe_update_info_async", details)
        self.assertIn("if (m_batchDryRunMode) return 0; // Secondary hard guard", result)
        self.assertIn("V3ReviewControls($dialog)", smoke)
        self.assertIn("ProbeBlockedV3Commands($dialog)", smoke)
        self.assertIn("V3 visible result counts disagree", smoke)

    def test_v3_review_uses_original_measured_board_not_legacy_candidate_editor(self):
        factory = self.read("src/foo_smart_tempo/bpm_analyzer_factory.cpp")
        worker = self.read("src/foo_smart_tempo/bpm_auto_analysis_thread.cpp")
        result = self.read("src/foo_smart_tempo/bpm_result_dialog.cpp")
        resources = self.read("src/foo_smart_tempo/foo_smart_tempo.rc")
        self.assertIn("preview::measured_source(result, view.index, p.id)", factory)
        self.assertIn("selectedCount != (d.source ? 1u : 0u)", factory)
        self.assertIn("aCount != (d.layers ? 1u : 0u)", factory)
        self.assertIn("bCount != (d.layers ? 1u : 0u)", factory)
        self.assertIn("diag_.v3_review_candidates = std::move(review)", factory)
        self.assertIn("m_v3_review_candidates[index]=diag.v3_review_candidates", worker)
        self.assertIn("m_v3PreviewMode, std::move(m_v3_review_candidates)", worker)
        self.assertIn("dialog.DoModal(m_hWnd);", result)
        smoke = self.read("tests/diagnostic_live_host_smoke.ps1")
        self.assertIn("SelectFirstV3Result($dialog,$hostProcess.Id)", smoke)
        self.assertIn("V3_CANDIDATE_UI_", smoke)
        self.assertIn("Visible selected candidate disagrees with native source", smoke)
        self.assertIn("Visible layer source mismatch", smoke)
        self.assertIn("Held input has a selected candidate", smoke)
        self.assertIn("Audition started without user action", smoke)
        self.assertIn("V3 details changed media", smoke)
        self.assertIn("GetWindowThreadProcessId(list,out pid)", smoke)
        self.assertIn("VirtualFreeEx(p,addr,UIntPtr.Zero,0x8000)", smoke)
        self.assertIn("IDD_BPM_V3_DECISION_DIALOG DIALOGEX", resources)
        review = result.split("class v3_decision_dialog :",1)[1].split("std::vector<int> parseCSVInts",1)[0]
        self.assertIn("c.bpm, 0, 6", review)
        self.assertIn("smart_tempo::ui::scale_for_window_dpi(m_hWnd, widths[i])", review)
        self.assertIn("c.matched", review)
        self.assertIn("c.observed", review)
        self.assertIn("metronome.enable(m_hWnd, c->bpm, 1, 60)", review)
        self.assertIn("void OnDestroy() { stop(); }", review)
        self.assertIn("controller::instance().release(m_hWnd)", review)
        for forbidden in ("safe_update_info_async", "ModernBpmAnalyzer", "playlist_manager", "set_playback", "cfg_"):
            self.assertNotIn(forbidden, review)

    def test_package_binds_native_engine_sources_and_host_tested_dlls(self):
        pack = self.read("pack_component.bat")
        factory = self.read("src/foo_smart_tempo/bpm_analyzer_factory.cpp")
        workflow = self.read(".github/workflows/source.yml")
        verify = self.read("tools/verify-smart-tempo-package-identity.ps1")
        self.assertIn("verify-fb2k-component.ps1", verify)
        self.assertIn("verify-private-data-package-boundary.ps1", verify)
        self.assertIn('../../tests/v3_shadow/rhythm_preview.hpp', factory)
        self.assertIn(r'tests\\v3_shadow', pack)
        self.assertIn(r'src\\kiss_fft', pack)
        self.assertLess(workflow.index('ST_PACKAGE_SOURCE=$buildSource'),
                        workflow.index('HARD GATE - real foobar2000 Win32 component load'))
        self.assertLess(workflow.index('HARD GATE - real foobar2000 x64 component load'),
                        workflow.index('-ExpectedWin32Sha256 $env:ST_PACKAGE_WIN32_SHA256'))
        self.assertIn('$source -cne $env:ST_PACKAGE_SOURCE', workflow)
        self.assertIn('$rootHash -cne $ExpectedWin32Sha256', verify)
        self.assertIn('$x64Hash -cne $ExpectedX64Sha256', verify)
        self.assertIn('ST_PACKAGE_PROVENANCE_NEGATIVE=3/3 PASS', workflow)
        self.assertIn('No upload-artifact here', workflow)

    def test_shared_compiled_fixture_whitelist(self):
        header = self.read("tests/ci_fixture_allowlist.h")
        for case in CASES + PROSPECTIVE:
            self.assertEqual(header.count(case + ".wav"), 1)
        self.assertEqual(header.count("preview-input.wav"), 1)
        self.assertEqual(header.count(".wav"), len(CASES) + len(PROSPECTIVE) + 6)
        self.assertEqual(header.count("raw_route_multitempo.wav"), 1)
        self.assertEqual(header.count("pulse_60_chill.cue"), 1)
        self.assertEqual(header.count(".cue"), 10)
        self.assertEqual(header.count("raw_route_multitempo_chill_acapella.cue"), 1)

        self.assertIn("runner_temp", header)
        self.assertIn("_wcsnicmp", header)
        for path in ("tests/ci_bpm_oracle_sink.h", "tests/ci_pipeline_trace.h"):
            source = self.read(path)
            self.assertIn('#include "ci_fixture_allowlist.h"', source)
            self.assertIn("ci_fixture::permitted(fixture, root)", source)
            self.assertIn("GITHUB_ACTIONS", source)

    def test_same_four_cases_in_both_original_host_architectures(self):
        script = self.read("tests/diagnostic_live_host_smoke.ps1")
        self.assertIn("$pilotCases=@('pulse_60','pulse_128','pulse_120_sparse','silence')", script)
        self.assertIn("foreach ($caseId in $pilotCases)", script)
        self.assertNotIn("if ($Architecture -eq 'x64')", script)
        self.assertIn("Run-Case $installer $root $wavFile", script)
        self.assertIn("SYNTHETIC_BPM_NEGATIVE_FALSEACCEPTS=0", script)
        self.assertIn("Missing native B-pilot lineage", script)
        auditor = self.read("tools/audit_smart_tempo_ci_pipeline_trace.py")
        self.assertIn("INCOMPLETE_EMPTY_BOARD_CAUSAL", auditor)

    def test_independent_external_cue_low_pulse_host_coverage(self):
        script = self.read("tests/diagnostic_live_host_smoke.ps1")
        config = self.read("src/foo_smart_tempo/preferences.cpp")
        cohort = self.read("tools/audit_smart_tempo_b_pilot_cohort.py")
        self.assertIn("Chill; Chillout; Easy Listening", config)
        self.assertIn("'REM GENRE \"Chill\"'", script)
        self.assertIn("'FILE \"pulse_60.wav\" WAVE'", script)
        self.assertIn("Run-Case $installer $root $lowCue", script)
        self.assertIn("'SYNTHETIC_pulse_60_chill' -RequireLowPulseCoverage", script)
        self.assertIn("@($wavFile,$lowCue,$reference)", script)
        self.assertIn("if ($episodes -lt 1 -or $wins -lt 1", script)
        self.assertIn("SMART_TEMPO_NATIVE_LOW_PULSE_", script)
        self.assertIn("if ($RequireLowPulseCoverage)", script)
        self.assertIn("} elseif ($RequireRawSelectorCoverage) {", script)
        self.assertIn("} else {\n        $caseId=$label.Substring(10)", script)
        self.assertIn("The original four-case Phase-B pilot is never enlarged", script)
        self.assertIn("elseif ($caseId -cin $script:prospectiveCases)", script)
        self.assertIn("SELECTOR_LOW_BESTBY_EPISODES", cohort)
        self.assertLess(script.index("Run-Case $installer $root $lowCue"),
                        script.index("$pilotReport=Join-Path"))

    def test_low_pulse_fixture_cannot_expand_production_paths(self):
        guard = self.read("tests/ci_fixture_allowlist.h")
        script = self.read("tests/diagnostic_live_host_smoke.ps1")
        self.assertIn("synthetic-oracle\\\\pulse_60_chill.cue", guard)
        self.assertIn("runner_temp", guard)
        self.assertNotIn("SMART_TEMPO_CI_ROUTE_OVERRIDE", script)
        self.assertEqual(script.count("-RequireLowPulseCoverage"), 1)
        self.assertIn("if ($caseId -ceq 'pulse_60')", script)

    def test_real_wav_matched_acapella_route_reaches_raw_pointer_bridge(self):
        script = self.read("tests/diagnostic_live_host_smoke.ps1")
        guard = self.read("tests/ci_fixture_allowlist.h")
        config = self.read("src/foo_smart_tempo/preferences.cpp")
        raw = self.read("tools/audit_smart_tempo_b_raw_fates.py")
        pipeline = self.read("src/foo_smart_tempo/mir_candidate_pipeline.cpp")
        analyzer = self.read("src/foo_smart_tempo/modern_bpm_analyzer.cpp")
        self.assertIn("Chill; Chillout; Easy Listening", config)
        self.assertIn('REM GENRE "Chill; Acapella"', script)
        # The original analyzer deliberately passes the 40..220 production
        # rail, regardless of a genre's soft BPM prior. RAW is reached via
        # a real matched non-generic Acapella lane, not a CI route override.
        self.assertIn("kMirProductionMinBpm, kMirProductionMaxBpm", analyzer)
        self.assertIn('contains_ascii_case_insensitive(routingContext->source_genres,', pipeline)
        self.assertIn('"acapella"', pipeline)
        self.assertIn('return "sparse_or_acapella"', pipeline)
        self.assertIn("select_mir_raw_conservative(", pipeline)
        self.assertIn('FILE "raw_route_multitempo.wav" WAVE', script)
        self.assertIn("raw_route_multitempo_chill_acapella.cue", guard)
        self.assertIn("raw_route_multitempo.wav", guard)
        self.assertIn("generate_synthetic_raw_route.py --output $rawRoot", script)
        self.assertIn("'SYNTHETIC_raw_route_multitempo_chill_acapella' -RequireRawSelectorCoverage", script)
        self.assertIn("SMART_TEMPO_NATIVE_RAW_WAV_HOST_{0}=PASS", script)
        self.assertIn("NATIVE_RAW_OBJECT_BRIDGE_VERIFIED", script)
        self.assertIn("NATIVE_RAW_COMPLETE_INVOCATIONS", script)
        self.assertIn("NATIVE_RAW_COMPARED_SOURCES", script)
        self.assertIn("native_raw_object_bridge_verified", raw)
        self.assertIn("native_raw_complete_invocations", raw)
        self.assertIn("@($rawWav,$rawCue)", script)
        self.assertIn("[STUI]::ButtonDisabled($dialog)", script)
        self.assertIn("MEDIA_WRITE_SAFETY_{0}_{1}=PASS", script)
        self.assertIn("if (-not ($RequireRawSelectorCoverage -or $RequireNoRawSelectorCoverage -or", script)
        self.assertNotIn("SMART_TEMPO_CI_ROUTE_OVERRIDE", script)
        self.assertLess(script.index("Run-Case $installer $root $rawCue"),
                        script.index("$pilotReport=Join-Path"))

    def test_decoded_wav_raw_route_positive_and_two_negative_controls(self):
        script = self.read("tests/diagnostic_live_host_smoke.ps1")
        guard = self.read("tests/ci_fixture_allowlist.h")
        raw = self.read("tools/audit_smart_tempo_b_raw_fates.py")
        for suffix in ("raw_route_multitempo_hardcore.cue",
                       "raw_route_multitempo_acapella_unmatched.cue"):
            self.assertEqual(guard.count(suffix), 1)
            self.assertEqual(script.count(suffix), 1)
        self.assertIn("Genre='Hardcore'", script)
        self.assertIn("Genre='Acapella'", script)
        self.assertIn("-RequireNoRawSelectorCoverage", script)
        self.assertIn("SMART_TEMPO_NATIVE_RAW_NEGATIVE_", script)
        self.assertIn("$rawTraceEvidence[$key] -ne 0", script)
        self.assertIn("orphan raw terminal without selector chronology", raw)
        self.assertIn("Run-Case $installer $root $negativeCue", script)
        self.assertLess(script.index("Run-Case $installer $root $rawCue"),
                        script.index("Run-Case $installer $root $negativeCue"))
        self.assertEqual(guard.count(".cue"), 10)
        self.assertEqual(guard.count("raw_route_readmission_chill_acapella.cue"), 1)
        self.assertIn("'SYNTHETIC_raw_route_readmission' -RequireRawSelectorCoverage -RequireRawReadmission", script)

    def test_native_raw_counts_are_disjoint_from_frozen_pilot_schema(self):
        script = self.read("tests/diagnostic_live_host_smoke.ps1")
        auditor = self.read("tools/audit_smart_tempo_b_pilot_cohort.py")
        pilot = script.split("$script:pilotTraceKeys=@(", 1)[1].split(")\n", 1)[0]
        raw = script.split("$script:rawTraceKeys=@(", 1)[1].split(")\n", 1)[0]
        for key in ("NATIVE_RAW_COMPLETE_INVOCATIONS",
                    "NATIVE_RAW_OBJECT_BRIDGE_VERIFIED",
                    "NATIVE_RAW_COMPARED_SOURCES",
                    "SELECTOR_COMPARE_RAW_WINS",
                    "SELECTOR_COMPARE_RAW_LOSSES"):
            self.assertNotIn("'" + key + "'", pilot)
            self.assertIn("'" + key + "'", raw)
        self.assertIn("$rawTraceEvidence=@{}", script)
        self.assertIn("$bucket=$rawTraceEvidence", script)
        self.assertIn("$bucket=$traceEvidence", script)
        self.assertIn("if (-not $rawTraceEvidence.ContainsKey($key))", script)
        self.assertIn("trace=$traceEvidence;", script)
        self.assertIn("native trace incomplete/privacy field", auditor)

    def test_native_two_center_direct_selector_proof_is_ci_only_and_real_host(self):
        source = self.read("tests/smart_tempo_ci_probe.cpp")
        script = self.read("tests/diagnostic_live_host_smoke.ps1")
        project = self.read("src/foo_smart_tempo/foo_smart_tempo.vcxproj")
        self.assertIn("SMART_TEMPO_CI_ORACLE_PROBE", source)
        self.assertIn("native_continuous_selector_contract(99., 99., 2, 0)", source)
        self.assertIn("native_continuous_selector_contract(96., 96., 1, 1)", source)
        self.assertIn("compute_mir_primary_selection(", source)
        self.assertIn("mir_ci_primary_selector_events()", source)
        self.assertIn('row.tie_metric_4 != -std::abs(row.bpm - center)', source)
        self.assertIn('CREATE_NEW', source)
        self.assertIn('SMART_TEMPO_CI_NATIVE_CONTINUOUS=PASS', source)
        self.assertIn("SMART_TEMPO_CI_NATIVE_CONTINUOUS=PASS", script)
        self.assertIn("Get-Content -LiteralPath $nativeProof -Raw", script)
        self.assertIn("throw 'Original host did not prove native", script)
        self.assertIn("SmartTempoCIRuntimeProbe", project)
        self.assertNotIn("std::getenv(\"USERPROFILE\")", source)
        # Neither generic release component nor owners' music files can run
        # or observe this branch fixture outside ephemeral Actions runner.
        self.assertIn("githubActions != L\"true\"", source)
        self.assertIn("RUNNER_TEMP", source)
        self.assertEqual(script.count('SMART_TEMPO_NATIVE_CONTINUOUS_{0}_{1}=PASS'), 1)

    def test_fail_closed_native_trace_rejection_is_numeric_ci_only(self):
        header = self.read("tests/ci_pipeline_trace.h")
        engine = self.read("src/foo_smart_tempo/modern_bpm_analyzer.cpp")
        script = self.read("tests/diagnostic_live_host_smoke.ps1")
        self.assertIn('SMART_TEMPO_CI_TRACE_REJECT_LINE=', header)
        self.assertIn('fixture + L".pipeline.reject"', header)
        self.assertIn('CREATE_NEW, FILE_ATTRIBUTE_NORMAL', header)
        self.assertIn('return reject(__LINE__);', header)
        self.assertIn('if (!traced && !ciWindowsOk)', engine)
        self.assertIn('if (!traced && ciWindowsOk && !ciSelectorOk)', engine)
        self.assertIn("$reject=$inputFile+'.pipeline.reject'", script)
        self.assertIn("Malformed native trace rejection witness", script)
        self.assertIn("Native CI-only trace rejected:", script)
        self.assertNotIn("Get-Content -LiteralPath $reject", script)

    def test_original_host_script_not_truncated_or_repeated(self):
        script = self.read("tests/diagnostic_live_host_smoke.ps1")
        self.assertEqual(script.count("function Run-Case("), 1)
        self.assertEqual(script.count("$root=Join-Path $env:RUNNER_TEMP ('smart-tempo-'"), 1)
        self.assertEqual(script.count("$trace=$inputFile+'.pipeline.jsonl'"), 1)
        self.assertEqual(script.count("SYNTHETIC_BPM_([A-Z0-9_]+)=([0-9]+)$"), 1)
        self.assertEqual(script.count("SMART_TEMPO_TRACE_([A-Z0-9_]+)=([A-Za-z0-9_.]+)$"), 1)
        self.assertIn("Incomplete native pilot scorer evidence", script)
        self.assertIn("Incomplete native pilot trace evidence", script)
        self.assertIn("$script:pilotEvidence.Add(", script)
        self.assertTrue(script.rstrip().endswith("Remove-Item $root -Recurse -Force -ErrorAction SilentlyContinue } }"))
        workflow = self.read(".github/workflows/source.yml")
        self.assertIn("PowerShell host harness AST parser", workflow)
        self.assertIn("Parser]::ParseFile", workflow)

    def test_current_v3_scope_retains_original_menu_and_media_guards(self):
        workflow=self.read(".github/workflows/source.yml")
        script=self.read("tests/diagnostic_live_host_smoke.ps1")
        route="github.event_name == 'pull_request' && github.event.pull_request.number == 45 && github.event.pull_request.head.repo.full_name == github.repository && github.head_ref == 'chat/smart-tempo-v3-engine'"
        for arch in ("Win32","x64"):
            gate=workflow.split("HARD GATE - "+arch+" diagnostic menu and media no-write",1)[1].split("\n\n",1)[0]
            self.assertIn("ST_V3_HOST_SAFETY: ${{ "+route+" }}",gate)
            self.assertIn("-V3HostSafety:($env:ST_V3_HOST_SAFETY -ceq 'true')",gate)
            self.assertNotIn("continue-on-error",gate)
            self.assertNotIn("if:",gate)
        for label in ("joined Win32/x64 native B-pilot cohort evidence",
                      "joined Win32/x64 prospective synthetic selector ablations"):
            gate=workflow.split(label,1)[1].split("\n\n",1)[0]
            self.assertIn("if: ${{ !("+route+") }}",gate)
        guard=script.split("if ($V3HostSafety) {",1)[1].split("if (Get-Process foobar2000",1)[0]
        for token in ("$event.number -ne 45","$event.pull_request.head.ref -cne 'chat/smart-tempo-v3-engine'",
                      "$event.pull_request.head.repo.full_name -cne $env:GITHUB_REPOSITORY",
                      "$actual -cne $event.pull_request.head.sha","throw 'V3 host safety scope route/source mismatch'"):
            self.assertIn(token,guard)
        body=script.split("function Run-Case(",1)[1].split("$root=Join-Path $env:RUNNER_TEMP",1)[0]
        for token in ("[STUI]::Rows($dialog)","[STUI]::ButtonDisabled($dialog)",
                      "File changed during analysis","[STUI]::ProbeBlockedUpdate($dialog)",
                      "File changed after blocked Update handler","Fixture changed after exit"):
            self.assertIn(token,body)
        self.assertNotIn("if ($V3HostSafety)",body)
        scope=script.index("SMART_TEMPO_SHARED_COMPONENT_UI_NO_WRITE_")
        for token in ("Run-Case $installer $root $wav @($wav) 1 'WAV'",
                      "Run-Case $installer $root $cue @($wav,$cue) 2 'CUE'",
                      "$pilotCases=@('pulse_60','pulse_128','pulse_120_sparse','silence')",
                      "Run-Case $installer $root $wavFile @($wavFile,$reference) 1 ('SAFETY_'+$caseId)",
                      "Run-Case $installer $root $lowCue @($wavFile,$lowCue,$reference) 1 'SAFETY_pulse_60_chill'"):
            self.assertLess(script.index(token),scope)
        self.assertLess(scope,script.index("  # Route-only composite stimulus"))
        self.assertIn("SCOPE=PR45",script)
        self.assertIn("SMART_TEMPO_ORIGINAL_RELEASE_COMPARISON=NOT_RUN",script)

    def test_no_false_causal_or_release_pass(self):
        workflow = self.read(".github/workflows/source.yml")
        self.assertNotIn("upload-artifact@", workflow)
        for arch in ("Win32", "x64"):
            self.assertIn("HARD GATE - " + arch + " diagnostic menu and media no-write", workflow)
        script = self.read("tests/diagnostic_live_host_smoke.ps1")
        self.assertNotIn("PHASE_B_CAUSAL_COMPLETENESS=PASS", script)
        self.assertIn("audit_smart_tempo_b_pilot_cohort.py", script)
        self.assertIn("smart-tempo-b-pilot-", script)
        self.assertIn("media_no_write=$true", script)
        self.assertIn("[Text.UTF8Encoding]::new($false)", script)
        self.assertIn("--expected-source-sha $sourceSha", script)
        self.assertIn("--expected-source-sha $sourceSha", workflow)
        self.assertIn("object_pairs_hook=unique_json_object", self.read("tools/audit_smart_tempo_b_pilot_cohort.py"))
        workflow = self.read(".github/workflows/source.yml")
        self.assertIn("joined Win32/x64 native B-pilot cohort evidence", workflow)
        self.assertIn("test_smart_tempo_b_pilot_cohort.py", workflow)
        self.assertNotIn("MUSICAL_BPM_QUALITY=PASS", script)


class OriginalPreviewCompareContract(unittest.TestCase):
    """Synthetic parser and join controls only; no original/native measurements."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("original_preview_compare",
            ROOT / "tools" / "compare_smart_tempo_original_preview.py")
        cls.compare = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.compare)

    def inputs(self):
        import json
        c = self.compare
        records, manifests = [], []
        for shard in range(10):
            fixtures = []
            for slot, case in enumerate(c.menu.plan(shard)):
                index = 12 + shard*40 + slot
                pcm = c.digest(("pcm"+case[0]).encode())
                fixtures.append(dict(index=index, case_id=case[0],
                    file=f"fixture_{index:03d}.wav",
                    wav_sha256=c.digest(("wav"+case[0]).encode()), pcm16_sha256=pcm))
                refs = c.menu.matrix.reference(case)
                bpm = refs[0] if len(refs)==1 else None
                if bpm is not None:
                    method = "V3 preview | metric_phase | view 4 | source 32769:3"
                elif refs:
                    method = f"V3 preview | layers 32769:2 32769:3 | bpm {refs[0]:.2f} {refs[1]:.2f}"
                else:
                    method = "V3 baseline preview | hold variable | reason base_unchanged"
                records.append([shard,slot,case[0],pcm,bpm,method])
            manifests.append(json.dumps(dict(fixtures=fixtures)).encode())
        data = [json.dumps(row,separators=(",",":")) for row in records]
        pin = c.digest(("["+",".join(data)+"]").encode())
        lines = ["SMART_TEMPO_EXACT_CHECKOUT_SHA="+"a"*40]
        for arch in ("Win32","x64"):
            lines.extend("V3_MENU_CAPTURE_"+arch+"="+line for line in data)
            lines.append("V3_MENU_COMPLETE_"+arch+"=400;SHA256="+pin)
        return ("\n".join(lines)+"\n").encode(), pin, records, manifests

    def archive(self, manifests, *, mutation=None):
        import io
        import json
        import zipfile
        c = self.compare
        report = b'{"fixture_only":true}'
        report_sha = c.digest(report)
        pilot = dict(label_style="filename", host_version="2.26.1.0",
                     positive="PASS", negative="PASS", no_write="PASS")
        state = dict(status="COMPLETE", verified_original_observations=800,
                     sealed=dict(x86=400,x64=400), run_id="123",
                     source_commit="b"*40, report_sha256=report_sha,
                     hold_compatibility=dict(status="PASS"),
                     pilot=dict(x86=pilot,x64=pilot))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            def write(name,obj):
                z.writestr(name,json.dumps(obj))
            if mutation == "incomplete":
                state["verified_original_observations"] = 799
            write("state.json",state)
            z.writestr("report-400.json",report)
            for shard, manifest in enumerate(manifests):
                prefix = f"shard-{shard:02d}/"
                z.writestr(prefix+"input_manifest.json",manifest)
                rows = json.loads(manifest)["fixtures"]
                for arch in ("x86","x64"):
                    root = prefix+arch+"/"
                    write(root+"host.json",dict(host_version="2.26.1.0",no_auto_write=True))
                    write(root+"host-result.json",dict(native_result=True,no_write=True,
                                                      negative=False,terminal_count=40))
                    files = [dict(file="C:\\synthetic\\"+f["file"],hash=f["wav_sha256"]) for f in rows]
                    after = files
                    if mutation=="no_write" and shard==0 and arch=="x86":
                        after = files[:-1]
                    write(root+"no-write.json",dict(files_before=files,files_after=after,
                         metadata_db_before={"db":"same"},metadata_db_after={"db":"same"}))
                    lines = []
                    for fixture, case in zip(rows,c.menu.plan(shard)):
                        refs = c.menu.matrix.reference(case)
                        result = f"{2*refs[0]:.3f} BPM, confidence=98.0, uncertain=0" if len(refs)==1 else "no writable BPM"
                        lines.append(f'foo_smart_tempo: [{fixture["file"]}] Final Output: '+result)
                    if mutation=="duplicate" and shard==0 and arch=="x86":
                        lines[-1] = lines[0]
                    raw = ("\r\n".join(lines)+"\r\n").encode()
                    z.writestr(root+"console.log",raw)
                    z.writestr(root+"sealed/bulk-console.log",raw)
                    z.writestr(root+"sealed/bulk-final.json",b"{}")
        return buf.getvalue(), report_sha

    def test_exact_native_menu_and_pair_join(self):
        from unittest.mock import patch
        c = self.compare
        log,pin,records,manifests = self.inputs()
        native = c.native_menu(log,"a"*40,pin)
        self.assertEqual(native,dict(x86=records,x64=records))
        with patch.object(c.menu,"PINS",tuple(c.digest(m) for m in manifests)):
            data,report_sha = self.archive(manifests)
            original = c.original_archive(data,c.digest(data),report_sha,"123","b"*40,native)
        report = c.paired(original["x86"],native["x86"])
        self.assertEqual(report["cases"],400)
        self.assertEqual(report["totals"]["original"],dict(double=240,held_layers=80,non_scalar_hold=80))
        self.assertEqual(report["totals"]["v3"],dict(correct=240,correct_layers=80,non_scalar_hold=80))
        self.assertEqual(report["totals"]["transitions"]["double->correct"],240)

    def test_native_menu_rejects_source_missing_and_changed_capture(self):
        c = self.compare
        log,pin,_,_ = self.inputs()
        for bad in (log.replace(b"a"*40,b"b"*40,1),
                    log.replace(b"V3_MENU_COMPLETE_x64=",b"OTHER=",1),
                    log.replace(b"V3_MENU_CAPTURE_Win32=",b"OTHER=",1),
                    log.replace(b"metric_phase",b"strict_pulse",1)):
            with self.assertRaises(ValueError):
                c.native_menu(bad,"a"*40,pin)

    def test_original_rejects_incomplete_no_write_duplicate_and_wrong_audio(self):
        from unittest.mock import patch
        c = self.compare
        log,pin,records,manifests = self.inputs()
        native = c.native_menu(log,"a"*40,pin)
        with patch.object(c.menu,"PINS",tuple(c.digest(m) for m in manifests)):
            for change in ("incomplete","no_write","duplicate"):
                data,report_sha = self.archive(manifests,mutation=change)
                with self.assertRaises(ValueError):
                    c.original_archive(data,c.digest(data),report_sha,"123","b"*40,native)
            data,report_sha = self.archive(manifests)
            with self.assertRaises(ValueError):
                c.original_archive(data,"0"*64,report_sha,"123","b"*40,native)
            with self.assertRaises(ValueError):
                c.original_archive(data,c.digest(data),"0"*64,"123","b"*40,native)
            native["x86"][0][3] = "0"*64
            with self.assertRaises(ValueError):
                c.original_archive(data,c.digest(data),report_sha,"123","b"*40,native)

    def test_original_numeric_and_exact_extended_hold_grammar(self):
        c = self.compare
        head = b"foo_smart_tempo: [synthetic.wav] Final Output: "
        files = {"synthetic.wav": "unused"}
        self.assertEqual(c.original_terminal(head+b"120,5 BPM, confidence=98.0, uncertain=0",files),
                         {"synthetic.wav":120.5})
        hold = b'no writable BPM (existing BPM tag left unchanged), confidence=0.0, uncertain=1, policy_reason=mir_review_hold, decision_class=mir-review-hold, decision_note="Hodgkinson/MIR review hold: synthetic_reason"'
        self.assertEqual(c.original_terminal(head+hold,files),{"synthetic.wav":None})
        for bad in (b"0 BPM",b"NaN BPM",b"unrecognized",hold.replace(b"uncertain=1",b"uncertain=0")):
            with self.assertRaises(ValueError):
                c.original_terminal(head+bad,files)

    def test_outcome_categories_are_not_conflated(self):
        c = self.compare
        cases = [(120,(),(120,),"correct"),(60,(),(120,),"half"),
                 (240,(),(120,),"double"),(90,(),(120,),"wrong"),
                 (None,(),(120,),"held"),(120,(),(120,80),"unsafe_scalar"),
                 (None,(),(120,80),"held_layers"),
                 (None,(120,80),(120,80),"correct_layers"),
                 (None,(120,90),(120,80),"wrong_layers"),
                 (None,(),(),"non_scalar_hold")]
        for bpm,layers,refs,expected in cases:
            self.assertEqual(c.classify(bpm,layers,refs),expected)



if __name__ == "__main__":
    unittest.main()
