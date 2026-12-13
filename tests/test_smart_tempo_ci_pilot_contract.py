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
        for change in (dict(method="V3 preview | pause_consensus | view 1 | source 8193:3"),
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


if __name__ == "__main__":
    unittest.main()
