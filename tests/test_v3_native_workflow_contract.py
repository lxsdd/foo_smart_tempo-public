"""Static contract for the exact-branch push v3 native workflow."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github/workflows/smart-tempo-v3-qualification.yml").read_text(encoding="utf-8")
SOURCE_WORKFLOW = (ROOT / ".github/workflows/source.yml").read_text(encoding="utf-8")
PROBE_SOURCE = (ROOT / "tests/v3_qualification/smart_tempo_v3_shadow_probe.cpp").read_text(encoding="utf-8")
PROBE_RUNNER = (ROOT / "tests/run_smart_tempo_v3_native_probe.ps1").read_text(encoding="utf-8")
RHYTHM_TRACKING = (ROOT / "tests/v3_shadow/rhythm_tracking.hpp").read_text(encoding="utf-8")
HOST_CAPTURE = (ROOT / "tests/v3_shadow/foobar_shadow_capture_candidate.hpp").read_text(encoding="utf-8")
LEASED_CAPTURE = (ROOT / "tests/v3_shadow/foobar_leased_shadow_candidate.hpp").read_text(encoding="utf-8")
LEASE_DIAGNOSTICS = (ROOT / "tests/v3_qualification/windows_fixture_lease.hpp").read_text(encoding="utf-8")
HOST_RECEIPT = (ROOT / "tests/v3_shadow/rhythm_host_receipt.hpp").read_text(encoding="utf-8")
RUNNER = (ROOT / "tests/run_smart_tempo_v3_native_probe.ps1").read_text(encoding="utf-8")
SCORECARD = (ROOT / "tools/audit_smart_tempo_v3_scorecard.py").read_text(encoding="utf-8")
RECEIPT_AUDIT = (ROOT / "tools/audit_smart_tempo_v3_probe_receipts.py").read_text(encoding="utf-8")
GUARDED_RECEIPT_DIAGNOSTICS = (ROOT / "tests/v3_qualification/fixture_guarded_capture.hpp").read_text(encoding="utf-8")
LEASED_CANDIDATE_DIAGNOSTICS = (ROOT / "tests/v3_qualification/foobar_leased_shadow_candidate.hpp").read_text(encoding="utf-8")
ADMISSION_DIAGNOSTICS = (ROOT / "tests/v3_qualification/fixture_admission.hpp").read_text(encoding="utf-8")


class V3NativeWorkflowContract(unittest.TestCase):
    def test_exact_branch_push_only_and_registered_job_identity(self):
        self.assertIn(
            "on:\n  push:\n    branches:\n      - work/smart-tempo-v3-qualification\n",
            WORKFLOW,
        )
        self.assertNotIn("\n  pull_request:", WORKFLOW)
        self.assertNotIn("\n  workflow_dispatch:", WORKFLOW)
        self.assertIn("  smart-tempo-v3-qualification:", WORKFLOW)
        self.assertIn("Smart Tempo v3 Win32 x64 native No-Write host evidence", WORKFLOW)
        self.assertIn("ref: ${{ github.sha }}", WORKFLOW)
        self.assertIn("$expected = $env:GITHUB_SHA.ToLowerInvariant()", WORKFLOW)
        self.assertNotIn("expected_sha", WORKFLOW)
        self.assertNotIn("${{ inputs.", WORKFLOW)

    def test_source_workflow_does_not_duplicate_legacy_or_registered_v3_jobs_on_push(self):
        self.assertIn(
            "on:\n  push:\n    branches:\n      - main\n      - 'migration/**'\n"
            "",
            SOURCE_WORKFLOW,
        )
        self.assertIn("  pull_request:\n    branches: [main]", SOURCE_WORKFLOW)
        self.assertIn("  workflow_dispatch:", SOURCE_WORKFLOW)
        # The protected push/pull-request trigger contract is exact. A
        # PR46-only step in the inherited source job is not another push
        # trigger, and must never create a second registered v3 job.
        triggers = SOURCE_WORKFLOW.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
        self.assertEqual(triggers,
            "  push:\n    branches:\n      - main\n      - 'migration/**'\n"
            "  pull_request:\n    branches: [main]\n  workflow_dispatch:\n")
        self.assertNotIn("work/smart-tempo-v3-qualification", triggers)
        discovery = SOURCE_WORKFLOW.split(
            "      - name: Development-only Supplemental reachability observations\n", 1)[1].split(
            "      # Product-specific runtime qualification", 1)[0]
        self.assertIn("if: github.event_name == 'pull_request' && github.event.pull_request.head.ref == 'work/smart-tempo-v3-qualification' && github.event.pull_request.head.repo.full_name == github.repository", discovery)
        self.assertIn("-SupplementalDiscoveryOnly", discovery)
        self.assertNotIn("continue-on-error", discovery)
        for arch in ("Win32", "x64"):
            gate = SOURCE_WORKFLOW.split(
                f"      - name: HARD GATE - {arch} diagnostic menu and media no-write\n", 1)[1].split(
                "\n\n", 1)[0]
            self.assertIn(f"-Architecture {arch} -ComponentDll 'build/ci-probe/{arch}/foo_smart_tempo.dll'", gate)
            self.assertNotIn("-SupplementalDiscoveryOnly", gate)
            self.assertNotIn("continue-on-error", gate)
            self.assertNotIn("if:", gate)
        self.assertNotIn("\n  smart-tempo-v3-qualification:", SOURCE_WORKFLOW)
        self.assertIn("  source:\n", SOURCE_WORKFLOW)
        self.assertNotIn("actions/setup-python@", SOURCE_WORKFLOW)

    def test_two_disjoint_native_batches_keep_existing_job_and_full_audits(self):
        render=WORKFLOW.split("Verify and render first ten balanced public musical native shards",1)[1].split(
            "Checkout pinned public foobar2000 SDK",1)[0]
        self.assertIn("--two-batches",render)
        self.assertIn("test_v3_music_native.py",render)
        self.assertIn("Oracle leaked into combined carrier header",render)
        step=WORKFLOW.split("Run first ten balanced public musical shards through both original engines",1)[1].split(
            "Assert source-only and no uploaded-artifact boundary",1)[0]
        for token in ("foreach ($shard in @(5,0,1,2,3,4,6,7,8,9))","@('Win32','x64')","-Variant legacy","-MusicManifestSha $sha",
                      "score_smart_tempo_v3_music_shard.py score","score_smart_tempo_v3_music_batch.py",
                      "--two-batches","--qualification-sha $env:GITHUB_SHA","if ($LASTEXITCODE -ne 0)"):
            self.assertIn(token,step)
        self.assertNotIn("continue-on-error",step)
        self.assertIn("smart_tempo_v3_music_shard_inputs_v3",RUNNER)

    def test_legacy_parity_diagnostic_continuation_cannot_admit_batch(self):
        step=WORKFLOW.split("Run first ten balanced public musical shards through both original engines",1)[1].split(
            "Assert source-only and no uploaded-artifact boundary",1)[0]
        self.assertIn("$legacyParityRejected = @()",step)
        for token in ("$scoreExit = $LASTEXITCODE","if ($scoreExit -eq 3)",
                      "$legacyParityRejected += $shard","              continue\n",
                      "if ($scoreExit -ne 0) { throw",
                      "Set-Content -LiteralPath (Join-Path $corpus 'score.json')",
                      "if ($legacyParityRejected.Count -gt 0) {",
                      "throw ('Frozen Legacy architecture parity rejected music shards:",
                      "score_smart_tempo_v3_music_batch.py"):
            self.assertIn(token,step)
        ordered=("$scoreExit = $LASTEXITCODE","if ($scoreExit -eq 3)",
                 "$legacyParityRejected += $shard","              continue\n",
                 "if ($scoreExit -ne 0) { throw","Set-Content -LiteralPath",
                 "if ($legacyParityRejected.Count -gt 0) {",
                 "throw ('Frozen Legacy architecture parity rejected music shards:",
                 "score_smart_tempo_v3_music_batch.py")
        # The historical aggregate remains after the original hard failure.
        positions=[step.rindex(token) if token=="score_smart_tempo_v3_music_batch.py" else step.index(token)
                   for token in ordered]
        self.assertEqual(positions,sorted(positions))
        self.assertNotIn("continue-on-error",step)
        self.assertEqual(step.count("$legacyParityRejected = @()"),1)
        self.assertEqual(step.count("score_smart_tempo_v3_music_batch.py"),2)
        branch=step.split("if ($scoreExit -eq 3) {",1)[1].split("              continue\n",1)[0]
        self.assertIn("score_smart_tempo_v3_music_shard.py diagnose-v3",branch)
        self.assertIn("if ($LASTEXITCODE -ne 0) { throw 'Rejected-shard V3-only diagnostic failed' }",branch)
        self.assertNotIn("Set-Content",branch)
        self.assertNotIn("score_smart_tempo_v3_music_batch.py",branch)

    def test_independent_v3_axis_precedes_historical_music_comparison(self):
        step=WORKFLOW.split("Run first ten balanced public musical shards through both original engines",1)[1].split(
            "Assert source-only and no uploaded-artifact boundary",1)[0]
        a=step.index("--v3-only")
        self.assertLess(step.index('build/v3-host/$arch/foo_smart_tempo.dll'),a)
        self.assertLess(a,step.index('build/legacy-comparator/$arch/foo_smart_tempo.dll'))
        self.assertLess(a,step.index("if ($scoreExit -eq 3)"))
        self.assertLess(step.index("throw ('Frozen Legacy architecture parity rejected music shards:"),
                        step.index("--two-batches"))
        self.assertEqual(step.count('build/v3-host/$arch/foo_smart_tempo.dll'),1)
        self.assertEqual(step.count('build/legacy-comparator/$arch/foo_smart_tempo.dll'),1)
        self.assertIn("if ($LASTEXITCODE -ne 0) { throw 'Independent native V3 musical evidence rejected' }",step)
        self.assertNotIn("continue-on-error",step)

    def test_both_real_host_architectures_and_exact_receipt_audits_are_mandatory(self):
        for token in ("Run real Win32 foobar2000 decoder", "Run real x64 foobar2000 decoder",
                      "Audit exact Win32 native receipts", "Audit exact x64 native receipts",
                      "audit_smart_tempo_v3_probe_receipts.py"):
            self.assertIn(token, WORKFLOW)

    def test_joint_architecture_audit_uses_both_current_run_receipts_without_labels(self):
        pos = WORKFLOW.index("Audit paired Win32 x64 terminal source and observed-frame parity")
        self.assertLess(WORKFLOW.index("Audit exact x64 native receipts without reference labels"), pos)
        self.assertLess(pos, WORKFLOW.index("Assert source-only and no uploaded-artifact boundary"))
        step = WORKFLOW[pos:WORKFLOW.index("Build isolated immutable Legacy comparator DLLs")]
        for token in ("--paired-x64", "smart-tempo-v3-Win32.json", "smart-tempo-v3-x64.json",
                      "--ci-run-id $env:GITHUB_RUN_ID", "--ci-run-attempt $env:GITHUB_RUN_ATTEMPT",
                      "--qualification-sha $env:GITHUB_SHA", "--scorecard-projection-output",
                      "SMART_TEMPO_V3_SCORECARD_PROJECTION=V3_PAIR_ONLY",
                      "if ($LASTEXITCODE -ne 0)"):
            self.assertIn(token, step)
        self.assertNotIn("references.json", step)
        self.assertNotIn("continue-on-error", step)
        self.assertIn("SMART_TEMPO_V3_LEGACY_PAIRED_SCORECARD=SYNTHETIC_48_CASES_AUDITED", WORKFLOW)

    def test_complete_native_matrix_scoring_is_after_all_host_audits(self):
        pos = WORKFLOW.index("Score complete current-run native Legacy and v3 matrix after all hosts")
        self.assertLess(WORKFLOW.index("Legacy x64 actual observation audit failed"), pos)
        self.assertLess(pos, WORKFLOW.index("Assert source-only and no uploaded-artifact boundary"))
        step = WORKFLOW[pos:WORKFLOW.index("Assert source-only and no uploaded-artifact boundary")]
        for token in ("--manifest-sha256 $env:V3_MANIFEST_SHA256",
                      "--references-sha256 $env:V3_REFERENCES_SHA256",
                      "--v3-win32", "--v3-x64", "--legacy-win32", "--legacy-x64",
                      "--projection", "--ci-run-id $env:GITHUB_RUN_ID",
                      "--ci-run-attempt $env:GITHUB_RUN_ATTEMPT", "--qualification-sha $env:GITHUB_SHA",
                      "if ($LASTEXITCODE -ne 0)"):
            self.assertIn(token, step)
        assembler = (ROOT / "tools/score_smart_tempo_v3_native_matrix.py").read_text(encoding="utf-8")
        self.assertIn("project_scorecard_pair(manifest, v3_win32, v3_x64", assembler)
        self.assertIn("proof = audit_legacy(manifest, raw, run_id, attempt, arch)", assembler)
        self.assertLess(assembler.index("matrix, ledger, observations = assemble"),
                        assembler.index("refs = checked_json(a.references"))
        self.assertIn("audited_legacy_frames=ledger", assembler)
        self.assertIn("reject_mutations(manifest, *raw, kwargs)", assembler)
        self.assertIn("performance_comparison", assembler)
        self.assertIn("NOT_ATTESTED", assembler)

    def test_native_resource_measurement_is_live_and_development_projection_is_cohort_scoped(self):
        self.assertIn('EntryPoint="K32GetProcessMemoryInfo"', PROBE_RUNNER)
        self.assertIn("peak < current", PROBE_RUNNER)
        self.assertIn("$rss=[V3HostUi]::PeakRss($process.Handle)", PROBE_RUNNER)
        self.assertIn("Cannot measure an exited native host", PROBE_RUNNER)
        self.assertNotIn("$proc.PeakWorkingSet64", PROBE_RUNNER)
        self.assertLess(PROBE_RUNNER.index("$resource=Read-LiveHostResource $proc $timer"),
                        PROBE_RUNNER.index("  } finally {"))
        self.assertIn("runtime=$resource", PROBE_RUNNER)
        self.assertIn("NATIVE_LIVE_RESOURCE_", PROBE_RUNNER)
        assembler = (ROOT / "tools/score_smart_tempo_v3_native_matrix.py").read_text(encoding="utf-8")
        self.assertIn('row["cohort"] == "development"', assembler)
        self.assertIn('case["case_id"] not in ids', assembler)
        self.assertIn('result["decision_evidence"]["views"]', assembler)
        self.assertLess(assembler.index("development = development_diagnostics(manifest, raw[0], raw[1])"),
                        assembler.index("refs = checked_json(a.references"))
        self.assertIn("zero_v3_live_rss", assembler)
        self.assertIn("zero_legacy_live_rss", assembler)
        self.assertIn("SMART_TEMPO_V3_DEVELOPMENT_DIAGNOSTIC=", assembler)

    def test_legacy_comparator_is_separate_reversible_and_never_uses_metadata_hints(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("legacy_prepare", ROOT / "tools/prepare_smart_tempo_v3_legacy_comparator.py")
        prepare = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prepare)
        originals = prepare.read_originals(ROOT)
        staged = prepare.prepare(originals)
        self.assertEqual(len(staged), 3)
        for path in originals:
            self.assertNotEqual(originals[path], staged[path])
            bad = dict(originals)
            bad[path] += b"\n"
            with self.assertRaisesRegex(ValueError, "blob drift"):
                prepare.prepare(bad)
        analyzer = staged["src/foo_smart_tempo/modern_bpm_analyzer.cpp"].decode()
        trace = staged["tests/ci_pipeline_trace.h"].decode()
        adapter = (ROOT / "tests/v3_qualification/legacy_comparator_input.hpp").read_text(encoding="utf-8")
        self.assertIn("input_file.open(p_abort)", analyzer)
        self.assertIn("input_file.finish()", analyzer)
        self.assertNotIn("input_file.open(file_svc, track", analyzer)
        self.assertNotIn("GENERIC_WRITE", trace)
        self.assertNotIn("WriteFile(", trace)
        self.assertIn("store_trace(fixture,std::move(out.lines))", trace)
        self.assertIn("observe_terminal_policy(", trace)
        self.assertIn("actualFullBoardObject ? static_cast<int>(policyPointer.index)", trace)
        self.assertIn("qualification_policy_pointer=result[\"terminal_policy_pointer\"]", (ROOT / "tools/audit_smart_tempo_v3_legacy_probe_receipts.py").read_text(encoding="utf-8"))
        self.assertIn("test_smart_tempo_ci_pipeline_trace.py", WORKFLOW)
        self.assertIn("filesystem::open_mode_read", adapter)
        self.assertIn("input_entry::g_open_for_decoding", adapter)
        self.assertNotIn("metadb_io::", adapter)
        self.assertIn("decoder_->seek(seconds,abort)", adapter)
        self.assertIn("ctx_->decoded+=n", adapter)
        self.assertIn("w.returned_frames+=n;++w.blocks", adapter)
        legacy_audit = (ROOT / "tools/audit_smart_tempo_v3_legacy_probe_receipts.py").read_text(encoding="utf-8")
        self.assertIn("ledger_total != decoded", legacy_audit)
        self.assertIn("returned<original[\"decoded_frames\"]", legacy_audit)
        self.assertIn("reject_actual_mutations(manifest,run,report)", legacy_audit)
        self.assertIn("same_bpm_wrong_terminal_source", legacy_audit)
        self.assertIn("legacy SDK PCM sample/seek mismatch", adapter)
        self.assertIn("git restore --source=HEAD --worktree", WORKFLOW)
        self.assertIn("'/p:SmartTempoV3LegacyComparator=true'", WORKFLOW)
        self.assertIn("-Variant legacy", WORKFLOW)
        self.assertIn("Legacy Win32 actual observation audit failed", WORKFLOW)
        self.assertIn("Legacy x64 actual observation audit failed", WORKFLOW)
        self.assertIn("SMART_TEMPO_V3_LEGACY_PAIRED_SCORECARD=SYNTHETIC_48_CASES_AUDITED", WORKFLOW)
        self.assertLess(WORKFLOW.index("Audit paired Win32 x64 terminal source and observed-frame parity"),
                        WORKFLOW.index("Build isolated immutable Legacy comparator DLLs"))

    def test_legacy_carrier_snapshot_reuses_the_same_admission_pass_on_rewind_only_stream(self):
        adapter = (ROOT / "tests/v3_qualification/legacy_comparator_input.hpp").read_text(encoding="utf-8")
        native = (ROOT / "tests/v3_qualification/test_sdk_leased_path.cpp").read_text(encoding="utf-8")
        self.assertIn("rhythm_r8a::admit_pcm(lease.stream(),fixture.carrier", adapter)
        self.assertNotIn(".seekg(", adapter)
        self.assertIn("if(off!=0||dir!=std::ios::beg||mode!=std::ios::in)", LEASE_DIAGNOSTICS)
        self.assertIn("in.seekg(0,std::ios::beg)", ADMISSION_DIAGNOSTICS)
        self.assertIn("if(observe_pcm)observe_pcm(converted.data(),n*s.channels)", ADMISSION_DIAGNOSTICS)
        self.assertIn("if(fh!=s.wav_sha256||ph!=s.pcm_sha256)", ADMISSION_DIAGNOSTICS)
        self.assertIn("return {std::move(admitted),std::move(samples)}", ADMISSION_DIAGNOSTICS)
        self.assertIn("stream.seekg(44,std::ios::beg)", native)
        self.assertIn("require(stream.fail()", native)
        self.assertIn("admitted.samples==expected", native)
        self.assertIn("wrong PCM hash accepted", native)
        self.assertIn("wrong WAV hash accepted", native)
        self.assertIn("cancelled snapshot accepted", native)
        self.assertIn("truncated physical PCM accepted", native)
        self.assertIn("LEGACY_REWIND_ONLY_PCM_TEST_PASS", native)
        self.assertIn("tests/v3_qualification/test_sdk_leased_path.cpp", WORKFLOW)
        # Finally must verify unchanged media even when the host never
        # publishes a valid receipt; failure must not bypass the stamp.
        finalizer = PROBE_RUNNER[PROBE_RUNNER.index("  } finally {"):]
        finalizer = finalizer[:finalizer.index("\n  }\n")]
        self.assertIn("$after=Stamp $target", finalizer)
        self.assertIn("No-write fixture identity changed", finalizer)
        self.assertIn("NATIVE_FIXTURE_IDENTITY_UNCHANGED_", finalizer)

    def test_pinned_sdk_libraries_are_built_before_the_isolated_probe(self):
        sdk_build = WORKFLOW.index("Build pinned public foobar2000 SDK libraries for Win32 and x64")
        probe_build = WORKFLOW.index("Build isolated v3 probe DLLs for Win32 and x64")
        self.assertLess(sdk_build, probe_build)
        for token in (
            "'/t:pfc:Rebuild;foobar2000_SDK:Rebuild;foobar2000_sdk_helpers:Rebuild;foobar2000_component_client:Rebuild'",
            "'/p:Configuration=Release'",
            "'/p:PlatformToolset=v145'",
            "'Release FB2K/pfc.lib'",
            "'x64/Release FB2K/pfc.lib'",
            "'sdk/foobar2000/shared/shared-Win32.lib'",
            "'sdk/foobar2000/shared/shared-x64.lib'",
            "Pinned public SDK dependency build failed for $arch",
        ):
            self.assertIn(token, WORKFLOW)

    def test_python_313_is_selected_from_the_preinstalled_runner_cache(self):
        for workflow in (WORKFLOW, SOURCE_WORKFLOW):
            self.assertNotIn("actions/setup-python@", workflow)
            uses = [line.strip() for line in workflow.splitlines() if line.strip().startswith("uses:")]
            self.assertTrue(uses)
            allowed = (
                "uses: actions/checkout@",
                "uses: lxsdd/dev-infrastructure-public/.github/actions/foobar-host-smoke@",
            )
            self.assertTrue(all(line.startswith(allowed) for line in uses), uses)
            self.assertNotIn("Get-Command python.exe", workflow)
        for token in (
            "$env:RUNNER_TOOL_CACHE",
            "Join-Path $env:RUNNER_TOOL_CACHE 'Python'",
            "$_.Name -match '^3\\.13\\.\\d+$'",
            "$version -ceq '3.13'",
            "Add-Content -LiteralPath $env:GITHUB_PATH",
            'Add-Content -LiteralPath $env:GITHUB_ENV -Value "V3_PYTHON_EXE=$exe"',
            "refusing downloads or version fallback",
            "SMART_TEMPO_ACTIVE_PYTHON",
        ):
            self.assertIn(token, WORKFLOW)
        self.assertNotIn("actions/setup-python@", SOURCE_WORKFLOW)
        self.assertNotIn("$env:RUNNER_TOOL_CACHE", SOURCE_WORKFLOW)
        for native_workflow in (WORKFLOW,):
            self.assertIn("& $pythonExe -m unittest", native_workflow)
            self.assertNotRegex(native_workflow, r"(?m)^\s+python(?:\s|$)")

    def test_new_role_controls_are_mandatory_without_global_r03_activation(self):
        step=WORKFLOW.split("Compile and run original role and phase-path controls on MSVC Win32 and x64",1)[1].split(
            "Run real Win32 foobar2000 decoder",1)[0]
        for token in ("'test_phase_path','test_shadow'", "@('x86','x64')",
                      "if ($LASTEXITCODE -ne 0)", "$match.Success",
                      "Original control assertion count mismatch",
                      "Role/phase assertion extent differs across architectures",
                      "SCOPE=ISOLATED_CPP_NOT_FOOBAR_R03"):
            self.assertIn(token,step)
        self.assertNotIn("continue-on-error",step)
        build=WORKFLOW.split("Build isolated v3 probe DLLs for Win32 and x64",1)[1].split(
            "Compile and run original P4 research regressions",1)[0]
        self.assertIn("/DST3_TRIAL_PHASE",build)
        self.assertNotIn("/DST3_TRIAL_ROLE_CONTEXT",build)
        self.assertNotIn("/DST3_TRIAL_LATE",build)
        self.assertNotIn("/DST3_TRIAL_ONSETS",build)

    def test_exact_reviewed_engine_commit_and_imported_subtree_are_pinned(self):
        commit = "3bb8cffedd69a62a25977866cdfbb70054224cf2"
        self.assertIn(f"V3_ENGINE_SHA: {commit}", WORKFLOW)
        self.assertIn(f'PINNED_ENGINE_SHA = "{commit}"', SCORECARD)
        self.assertIn(f'PINNED_ENGINE_SHA = "{commit}"', RECEIPT_AUDIT)
        self.assertIn("if ($tree -cne 'de883657ff666e59783ffcdf91ed39b1b9a143c9')", WORKFLOW)

    def test_r01_mode_is_compiled_only_into_native_v3_and_attested_by_host(self):
        step=WORKFLOW.split("Build isolated v3 probe DLLs for Win32 and x64",1)[1].split(
            "Run native Windows fixture-lease adversarial controls",1)[0]
        self.assertIn("/DST3_TRIAL_PHASE",step)
        self.assertNotIn("/DST3_TRIAL_ONSETS",WORKFLOW)
        self.assertEqual(WORKFLOW.count("/DST3_TRIAL_PHASE"),1)
        self.assertIn("SMART_TEMPO_V3_R01_BUILD_ARCH",step)
        self.assertIn("!defined(ST3_TRIAL_PHASE)",PROBE_SOURCE)
        self.assertIn("defined(ST3_TRIAL_ONSETS)",PROBE_SOURCE)
        self.assertIn("R01 native probe requires phase repair only",PROBE_SOURCE)
        self.assertIn("Legacy comparator must not compile research front-end flags",PROBE_SOURCE)
        self.assertIn('frontend_arm\\":\\"R01',PROBE_SOURCE)
        self.assertIn('PINNED_FRONTEND_ARM = "R01"',RECEIPT_AUDIT)
        self.assertIn('result.get("frontend_arm") != PINNED_FRONTEND_ARM',RECEIPT_AUDIT)
        self.assertIn("complete[complete.size()-2]!='}'",PROBE_SOURCE)
        self.assertIn("complete.back()!='\\n'",PROBE_SOURCE)
        self.assertIn("Native v3 front-end arm mismatch",RUNNER)
        self.assertIn("Native probe DLL copy hash mismatch",RUNNER)
        self.assertIn("Compile and run original front-end repair controls on MSVC Win32 and x64",WORKFLOW)
        phase=WORKFLOW.split("Compile and run original front-end repair controls on MSVC Win32 and x64",1)[1].split("Run real Win32 foobar2000 decoder",1)[0]
        for token in ("test_frontend_trial.cpp","@('x86','x64')","& ./frontend.exe",
                      "if ($code -ne 0","SMART_TEMPO_FRONTEND_MSVC_ORIGINAL_"):
            self.assertIn(token,phase)

    def test_original_p4_regressions_run_in_both_msvc_architectures(self):
        step=WORKFLOW.split("Compile and run original P4 research regressions on MSVC Win32 and x64",1)[1].split("Run real Win32 foobar2000 decoder",1)[0]
        for token in ("tests/v3_shadow/test_pulse_research.cpp","@('x86','x64')",
                      "-arch=", "cl /nologo /std:c++17", "& ./p4.exe",
                      "if ($code -ne 0", "SMART_TEMPO_P4_MSVC_ORIGINAL_"):
            self.assertIn(token,step)
        self.assertNotIn("continue-on-error",step)
        self.assertIn("Remove-Item -LiteralPath $work",step)

    def test_pulse_research_is_opt_in_for_music_and_audited_before_labels(self):
        self.assertIn("r.index>=12?smart_tempo::rhythm_r6b::ResearchCapture::enabled",PROBE_SOURCE)
        self.assertIn("capture(pull,contract,checkpoint,360000,research)",(ROOT/"tests/v3_qualification/foobar_shadow_capture_candidate.hpp").read_text(encoding="utf-8"))
        self.assertIn("test_music_pulse_research.py",WORKFLOW)
        scorer=(ROOT/"tools/score_smart_tempo_v3_music_shard.py").read_text(encoding="utf-8")
        self.assertLess(scorer.index("parity,old=admit"),scorer.index("proofs,pulse_deltas=pulse.admit_pair"))
        self.assertLess(scorer.index("proofs,pulse_deltas=pulse.admit_pair"),scorer.index("# Only now use reference labels"))
        self.assertIn("pulse.actual_mutations",scorer)
        self.assertIn("research evidence is not part of the frozen host protocol",RECEIPT_AUDIT)

    def test_host_probe_uses_direct_decoder_and_rejects_metadata_hint_helpers(self):
        self.assertIn("input_entry::g_open_for_decoding", HOST_CAPTURE)
        self.assertIn("admit_decoder_subsong(*decoder.get_ptr())", HOST_CAPTURE)
        self.assertIn('verify_decoder("decoder_subsong_before")', HOST_CAPTURE)
        self.assertIn('verify_decoder("decoder_subsong_after")', HOST_CAPTURE)
        self.assertNotIn("verify_decoder();", HOST_CAPTURE)
        self.assertNotIn("input_helper input", HOST_CAPTURE)
        self.assertNotIn("input.open(", HOST_CAPTURE)
        self.assertNotIn('#include "foobar2000/SDK/playlist_loader.h"', LEASED_CAPTURE)
        self.assertNotIn("playlist_loader::g_path_to_handles_simple", LEASED_CAPTURE)
        self.assertIn("lease.verify_sdk(sdk_path,actual_count,actual_subsong);", LEASED_CAPTURE)
        self.assertIn("o<<std::setprecision(17)", HOST_RECEIPT)
        self.assertNotIn("std::setprecision(12)", HOST_RECEIPT)

    def test_engine_avoids_windows_near_macro_without_clearing_it(self):
        self.assertIn("inline bool tempo_log_near(double a,double b,double tol)", RHYTHM_TRACKING)
        self.assertNotRegex(RHYTHM_TRACKING, r"(?<![A-Za-z0-9_])near\s*\(")
        self.assertIn(
            '#include "../../src/foo_smart_tempo/stdafx.h"\n'
            '// Winsock2 must precede the fixture lease\'s windows.h and all foobar SDK headers.\n'
            '#include <winsock2.h>\n#include "foobar_leased_shadow_candidate.hpp"',
            PROBE_SOURCE,
        )
        self.assertNotIn("#undef near", PROBE_SOURCE)

    def test_probe_is_temp_only_and_does_not_receive_oracle_labels(self):
        for token in ("SMART_TEMPO_V3_PROBE", "SMART_TEMPO_V3_TOKEN", "SMART_TEMPO_V3_INDEX",
                      "SMART_TEMPO_CI_FIXTURE", "Stamp $target", "No-write fixture identity changed",
                      "Unexpected file/metadata/CUE output", "source_path=$name"):
            self.assertIn(token, RUNNER)
        self.assertNotIn("references.json", RUNNER)
        self.assertNotIn("reference_bpm", RUNNER.lower())
        self.assertIn("audit_smart_tempo_v3_probe_receipts.py", WORKFLOW)
        self.assertNotIn("upload-artifact", WORKFLOW.lower())

    def test_qualification_probe_overlay_runs_only_after_exact_engine_pin_check(self):
        pin = WORKFLOW.index("Assert authorized branch, exact source and reviewed v3 subtree")
        overlay = WORKFLOW.index("Apply qualification-only diagnostics after engine-pin assertion")
        tests = WORKFLOW.index("Run frozen qualification and adversarial receipt contracts")
        self.assertLess(pin, overlay)
        self.assertLess(overlay, tests)
        for token in (
            "tests/v3_qualification/smart_tempo_v3_shadow_probe.cpp",
            "tests/v3_shadow/smart_tempo_v3_shadow_probe.cpp",
            "Copy-Item -LiteralPath $source -Destination $target -Force",
            "if ($sourceHash -cne $targetHash)",
        ):
            self.assertIn(token, WORKFLOW)

    def test_diagnostic_overlay_is_hash_checked_after_pin_and_before_execution(self):
        pin = WORKFLOW.index("Assert authorized branch, exact source and reviewed v3 subtree")
        overlay = WORKFLOW.index("Apply qualification-only diagnostics after engine-pin assertion")
        tests = WORKFLOW.index("Run frozen qualification and adversarial receipt contracts")
        self.assertLess(pin, overlay)
        self.assertLess(overlay, tests)
        for token in (
            "tests/v3_qualification/smart_tempo_v3_shadow_probe.cpp",
            "tests/v3_shadow/smart_tempo_v3_shadow_probe.cpp",
            "tests/v3_qualification/foobar_leased_shadow_candidate.hpp",
            "tests/v3_shadow/foobar_leased_shadow_candidate.hpp",
            "tests/v3_qualification/foobar_shadow_capture_candidate.hpp",
            "tests/v3_shadow/foobar_shadow_capture_candidate.hpp",
            "tests/v3_qualification/windows_fixture_lease.hpp",
            "tests/v3_shadow/windows_fixture_lease.hpp",
            "Copy-Item -LiteralPath $source -Destination $target -Force",
            "if ($sourceHash -cne $targetHash)",
        ):
            self.assertIn(token, WORKFLOW)

    def test_guarded_receipt_and_admission_overlays_are_allowlisted_and_hash_checked(self):
        for path in ("tests/v3_qualification/fixture_guarded_capture.hpp", "tests/v3_shadow/fixture_guarded_capture.hpp",
                     "tests/v3_qualification/fixture_admission.hpp", "tests/v3_shadow/fixture_admission.hpp"):
            self.assertIn(path, WORKFLOW)
        for code in ("admission_spec_validation", "admission_initial_checkpoint", "admission_header_read", "admission_header_validation", "admission_payload_read", "admission_trailing_data_check", "admission_digest_check", "receipt_spec_validation", "receipt_initial_checkpoint", "receipt_channel_mask", "receipt_contract_validation", "receipt_rewind_before_admission", "receipt_admission_before", "receipt_admission_before_complete", "receipt_capture_callback", "receipt_capture_completed", "receipt_snapshot", "receipt_rewind_after_capture", "receipt_admission_after", "receipt_admission_after_complete", "receipt_identity_check", "receipt_fixture_stability_check", "receipt_serialize", "receipt_serialize_complete"):
            self.assertIn(code, PROBE_SOURCE + PROBE_RUNNER)
        for code in ("admission_spec_validation", "admission_initial_checkpoint", "admission_header_read", "admission_header_validation", "admission_payload_read", "admission_trailing_data_check", "admission_digest_check", "receipt_spec_validation", "receipt_initial_checkpoint", "receipt_channel_mask", "receipt_contract_validation", "receipt_rewind_before_admission", "receipt_admission_before", "receipt_admission_before_complete", "receipt_capture_callback", "receipt_capture_completed", "receipt_snapshot", "receipt_rewind_after_capture", "receipt_admission_after", "receipt_admission_after_complete", "receipt_identity_check", "receipt_fixture_stability_check", "receipt_serialize", "receipt_serialize_complete"):
            self.assertIn(f'stage("{code}")', GUARDED_RECEIPT_DIAGNOSTICS + ADMISSION_DIAGNOSTICS)
        self.assertIn("Copy-Item -LiteralPath $source -Destination $target -Force", WORKFLOW)
        self.assertIn("if ($sourceHash -cne $targetHash)", WORKFLOW)

    def test_sdk_path_diagnostic_stages_preserve_fail_closed_comparison(self):
        for code in ("sdk_path_parse", "sdk_path_compare", "sdk_path_admission_complete"):
            self.assertIn(code, PROBE_SOURCE + PROBE_RUNNER)
            self.assertIn(f'stage("{code}")', LEASED_CANDIDATE_DIAGNOSTICS)
        self.assertIn(
            'if(!equal_path(lease.path(),sdk_local))throw std::invalid_argument("SDK canonical path mismatch");',
            LEASED_CANDIDATE_DIAGNOSTICS,
        )

    def test_sdk_path_is_constructed_only_from_the_admitted_lease(self):
        path_helper = (ROOT / "tests/v3_qualification/sdk_leased_path.hpp").read_text(encoding="utf-8")
        host_overlay = (ROOT / "tests/v3_qualification/foobar_shadow_capture_candidate.hpp").read_text(encoding="utf-8")
        self.assertIn('canonical=sdk_path_for_lease(lease.path())', LEASED_CANDIDATE_DIAGNOSTICS)
        self.assertNotIn("g_get_canonical_path(", LEASED_CANDIDATE_DIAGNOSTICS)
        self.assertIn("sdk_local_path(sdk)", path_helper)
        self.assertIn("equal_path(local,leased)", path_helper)
        self.assertIn('std::string sdk="file://";', path_helper)
        self.assertIn("local_fs.get_ptr()!=selected_fs.get_ptr()", host_overlay)
        self.assertIn("foobar2000_io::extract_native_path(canonical_path,native)", host_overlay)
        self.assertIn("local_fs->open(file_service,canonical_path,filesystem::open_mode_read,abort)", host_overlay)
        self.assertIn("file_service->get_size(abort)!=expected_carrier_bytes", host_overlay)
        self.assertIn("input_entry::g_open_for_decoding(decoder,file_service,canonical_path,abort,false)", host_overlay)
        self.assertIn("lease.verify_sdk(sdk_path,actual_count,actual_subsong);", LEASED_CANDIDATE_DIAGNOSTICS)
        self.assertIn("lease.verify_sdk(canonical,count,subsong);", LEASED_CANDIDATE_DIAGNOSTICS)
        self.assertIn("tests/v3_qualification/test_sdk_leased_path.cpp", WORKFLOW)
        self.assertIn("Native SDK leased path controls failed", WORKFLOW)
        for code in ("sdk_path_local_construct", "sdk_path_local_provider", "decoder_file_open", "decoder_file_identity"):
            self.assertIn(f'"{code}"', PROBE_SOURCE)
            self.assertIn(f"'{code}'", PROBE_RUNNER)

    def test_every_emitted_stage_is_admitted_by_both_boundaries(self):
        names = ("smart_tempo_v3_shadow_probe.cpp", "foobar_leased_shadow_candidate.hpp",
                 "foobar_shadow_capture_candidate.hpp", "windows_fixture_lease.hpp",
                 "fixture_admission.hpp", "fixture_guarded_capture.hpp",
                 "legacy_comparator_input.hpp", "legacy_comparator_capture.hpp")
        sources = "\n".join((ROOT / "tests/v3_qualification" / name).read_text(encoding="utf-8")
                            for name in names)
        emitted = set(re.findall(r'\b(?:stage|set_stage|diagnostic|verify_decoder)\("([a-z_]+)"\)', sources))
        cpp_block = re.search(r'static constexpr const char\* allowed\[\]=\{(.*?)\};', PROBE_SOURCE, re.S)
        ps_block = re.search(r'\$failureCode -(?:c)?notin @\(([^)]+)\)', PROBE_RUNNER)
        self.assertIsNotNone(cpp_block)
        self.assertIsNotNone(ps_block)
        cpp = re.findall(r'"([a-z_]+)"', cpp_block.group(1))
        ps = re.findall(r"'([a-z_]+)'", ps_block.group(1))
        self.assertTrue(emitted)
        self.assertEqual(len(cpp), len(set(cpp)))
        self.assertEqual(len(ps), len(set(ps)))
        self.assertFalse(emitted - set(cpp), sorted(emitted - set(cpp)))
        self.assertFalse(emitted - set(ps), sorted(emitted - set(ps)))
        self.assertEqual(set(ps) - set(cpp), {"analysis_budget_exhausted", "fixture_capture_failed"})
        self.assertFalse(set(cpp) - set(ps))

    def test_native_probe_failure_receipt_is_sanitized_temp_only_and_fail_closed(self):
        for token in (
            'const auto failed=final+L".failed";',
            'publish_at(failed,code)',
            'lease.verify_current();',
            'path_state(failed+L".partial")!=ProbePath::missing',
            'std::optional<smart_tempo::rhythm_r8b::FixtureLease> lease;',
            '"fixture_capture_failed"',
            '"receipt_publication_failed"',
            '"analysis_budget_exhausted"',
            'std::strcmp(e.what(),"probe deadline")==0',
            'if(failure_request&&lease)publish_failure(*failure_request,*lease,failure_code)',
        ):
            self.assertIn(token, PROBE_SOURCE)
        self.assertIn("$failed=$receipt+'.failed'", PROBE_RUNNER)
        self.assertIn("if (Test-Path -LiteralPath $failed)", PROBE_RUNNER)
        self.assertIn("$failedPartial=$failed+'.partial'", PROBE_RUNNER)
        self.assertIn("$failureFile.Length -gt 64", PROBE_RUNNER)
        self.assertIn("$failureCode -cnotin", PROBE_RUNNER)
        self.assertIn("Get-ChildItem -LiteralPath $fixtureRoot -Force", PROBE_RUNNER)
        self.assertNotIn("Remove-Item -LiteralPath $failed -Force", PROBE_RUNNER)
        self.assertIn("$resource.decode_frames=[long]$result['decoded']", PROBE_RUNNER)
        self.assertIn("Native v3 host probe failed at fixture index $index, sanitized stage: $failureCode", PROBE_RUNNER)
        self.assertIn("'analysis_budget_exhausted','fixture_capture_failed','receipt_publication_failed'", PROBE_RUNNER)
        self.assertNotIn("Get-Content -LiteralPath $failed -Raw | ConvertFrom-Json", PROBE_RUNNER)
        for code in ("fixture_spec","fixture_lease_open","fixture_validate","lease_verify_initial","lease_verify_initial_complete","receipt_guard_before_canonicalize","lease_verify_before_canonicalize_complete","lease_verify_before_decoder_complete","receipt_guard_before_decoder","guarded_receipt_entry","receipt_final_source_verification","receipt_final_source_verified",
                     "lease_directory_identity","lease_directory_final_path","leased_file_identity",
                     "leased_file_final_path","reopen_leased_path","reopened_file_final_path","reopened_file_identity",
                     "reopened_file_identity_read","reopened_volume_compare","reopened_file_index_compare","reopened_file_size_compare","reopened_link_count_compare","reopened_directory_flag_compare","reopened_reparse_flag_compare","reopened_device_flag_compare","reopened_file_type_compare","reopened_device_attribute_compare","reopened_full_identity_guard",
                     "sdk_path_canonicalize","sdk_path_admission","decoder_open","decoder_subsong_before",
                     "decoder_source_identity","decoder_initialize","pcm_capture","decoder_subsong_after",
                     "receipt_source_revalidation"):
            self.assertIn(code, PROBE_SOURCE + PROBE_RUNNER)
        for code in ("lease_directory_identity","lease_directory_final_path","leased_file_identity",
                     "leased_file_final_path","reopen_leased_path","reopened_file_final_path","reopened_file_identity",
                     "reopened_file_identity_read","reopened_volume_compare","reopened_file_index_compare","reopened_file_size_compare","reopened_link_count_compare","reopened_directory_flag_compare","reopened_reparse_flag_compare","reopened_device_flag_compare","reopened_file_type_compare","reopened_device_attribute_compare","reopened_full_identity_guard"):
            self.assertIn(f'diagnostic("{code}")', LEASE_DIAGNOSTICS)
        self.assertIn("void verify_current()const{verify_current([](const char*){});}", LEASE_DIAGNOSTICS)
        self.assertIn("at fixture index $index, sanitized stage: $failureCode", PROBE_RUNNER)
        self.assertNotIn("e.what()", PROBE_SOURCE.replace('std::strcmp(e.what(),"probe deadline")', ""))


if __name__ == "__main__":
    unittest.main()

