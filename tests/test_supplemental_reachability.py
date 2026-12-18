"""Development stimulus and isolation contract; not native branch evidence."""
from __future__ import annotations
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from generate_supplemental_reachability import generate, VARIANTS
from generate_synthetic_supplemental_policy_route import rational_sample, CASES


class ReachabilityFixtureTests(unittest.TestCase):
    def test_deterministic_separate_oracle_free_cases(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            a, b = root / "a", root / "b"
            m, n = generate(a), generate(b)
            self.assertEqual(m, n)
            self.assertEqual(m["schema"], "supplemental_reachability_development_v1")
            self.assertIsNone(m["selection_oracle"])
            self.assertIs(m["accuracy_cohort"], False)
            self.assertEqual([x["id"] for x in m["cases"]], [x[0] for x in VARIANTS])
            self.assertEqual(CASES[0]["id"], "exact_half_2to1_rational_grid")
            self.assertEqual(CASES[0]["fast_amplitude"], 5200)
            for row, variant in zip(m["cases"], VARIANTS, strict=True):
                cid, num, den, fast, slow, accent, seed = variant
                self.assertIsNone(row["reference_bpm"])
                self.assertGreater(fast, slow)
                self.assertEqual(row["seed"], seed)
                self.assertEqual(row["fast_family_sample_positions"], [
                    4000+rational_sample(i, num, den)
                    for i in range(len(row["fast_family_sample_positions"]))])
                self.assertEqual(row["slow_family_sample_positions"],
                                 row["fast_family_sample_positions"][::2])
                rel = Path(cid) / "synthetic-oracle" / "supplemental_policy_pair.wav"
                self.assertEqual((a/rel).read_bytes(), (b/rel).read_bytes())
                self.assertEqual(hashlib.sha256((a/rel).read_bytes()).hexdigest(),
                                 row["wav_sha256"])
                with wave.open(str(a/rel), "rb") as wav:
                    self.assertEqual((wav.getnchannels(), wav.getsampwidth(),
                                      wav.getframerate(), wav.getnframes()),
                                     (1, 2, 16000, 384000))
            self.assertEqual(len({x["wav_sha256"] for x in m["cases"]}), 3)
            with self.assertRaisesRegex(ValueError, "must be empty"):
                generate(a)

    def test_single_carrier_campaign_is_deterministic_and_has_no_oracle(self):
        from generate_supplemental_reachability import generate_single_carrier, SINGLE_CARRIER_CASES
        import struct
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            a, b = root / "a", root / "b"
            m, n = generate_single_carrier(a), generate_single_carrier(b)
            self.assertEqual(m, n)
            self.assertEqual(m["schema"], "supplemental_reachability_single_carrier_v1")
            self.assertIsNone(m["selection_oracle"])
            self.assertIs(m["accuracy_cohort"], False)
            self.assertEqual([x["id"] for x in m["cases"]], [x[0] for x in SINGLE_CARRIER_CASES])
            for row, (cid, num, den, seed) in zip(m["cases"], SINGLE_CARRIER_CASES, strict=True):
                self.assertIsNone(row["reference_bpm"])
                self.assertEqual(row["slow_amplitude"], 0)
                self.assertEqual(row["slow_family_sample_positions"], [])
                self.assertEqual(row["flank_accent_delta"], 0.)
                self.assertEqual(row["fast_frequency_hz"], 910.)
                self.assertEqual(row["fast_family_sample_positions"], [
                    4000+rational_sample(i, num, den)
                    for i in range(len(row["fast_family_sample_positions"]))])
                rel = Path(cid) / "synthetic-oracle" / "supplemental_policy_pair.wav"
                self.assertEqual((a/rel).read_bytes(), (b/rel).read_bytes())
                self.assertEqual(hashlib.sha256((a/rel).read_bytes()).hexdigest(), row["wav_sha256"])
                with wave.open(str(a/rel), "rb") as wav:
                    self.assertEqual((wav.getnchannels(), wav.getsampwidth(),
                                      wav.getframerate(), wav.getnframes()),
                                     (1, 2, 16000, 384000))
                    pcm = struct.unpack("<384000h", wav.readframes(384000))
                starts = row["fast_family_sample_positions"]
                active = {i for start in starts for i in range(start, start+120)}
                self.assertTrue(all(sample == 0 for i, sample in enumerate(pcm) if i not in active))
                self.assertTrue(all(any(pcm[start:start+120]) for start in starts))
                self.assertEqual(max(abs(sample) for sample in pcm), max(abs(sample) for sample in pcm[starts[0]:starts[0]+120]))
            self.assertEqual(len({x["wav_sha256"] for x in m["cases"]}), 3)
            with self.assertRaisesRegex(ValueError, "must be empty"):
                generate_single_carrier(a)
        host = (ROOT / "tests/diagnostic_live_host_smoke.ps1").read_text()
        workflow = (ROOT / ".github/workflows/source.yml").read_text()
        self.assertIn("$SupplementalSingleCarrier -and -not $SupplementalDiscoveryOnly", host)
        self.assertIn("$expectedCases='single_a,single_b,single_c'", host)
        self.assertIn("if (-not $SupplementalSingleCarrier)", host)
        self.assertIn("if ($observedCount -ne 6)", host)
        self.assertNotIn("-SupplementalDiscoveryOnly -SupplementalSingleCarrier", workflow)
        self.assertIn("Historical supplemental reachability campaign: archived", workflow)

    def test_discovery_does_not_replace_original_hard_gate(self):
        host = (ROOT / "tests/diagnostic_live_host_smoke.ps1").read_text()
        workflow = (ROOT / ".github/workflows/source.yml").read_text()
        self.assertIn("supplementalManifest.cases.Count -ne 1", host)
        self.assertIn("('SYNTHETIC_supplemental_policy_'+$case.id) -RequireSupplementalPolicyReadmission", host)
        self.assertIn("Decoded host did not prove a selected supplemental source through the indexed terminal writer", host)
        self.assertIn("SUPPLEMENTAL_DISCOVERY_OBSERVATIONS_COMPLETE", host)
        self.assertIn("original_hard_gate='UNCHANGED_NOT_RUN_IN_DISCOVERY'", host)
        self.assertIn("work/smart-tempo-v3-qualification", workflow)
        self.assertNotIn("Development-only Supplemental reachability observations", workflow)
        self.assertIn("HARD GATE - Win32 diagnostic menu and media no-write", workflow)
        self.assertIn("V3 host safety cannot use archived discovery modes", host)
        self.assertIn("HARD GATE - x64 diagnostic menu and media no-write", workflow)

    def test_positive_route_is_not_an_accuracy_cohort(self):
        host = (ROOT / "tests/diagnostic_live_host_smoke.ps1").read_text()
        # Even if the fixed positive native gate eventually passes, no
        # reference.json is present and the shadow scorer must not run.
        for anchor, invocation in (("$scoreEvidence=@{}", "$scoreOutput=@("),
                                   ("$recallSeen=@{}", "$recallOutput=@("),
                                   ("$shadowEvidence=@{}", "$shadowOutput=@(")):
            guard = host.split(anchor, 1)[1].split(invocation, 1)[0]
            self.assertIn("if (-not (", guard)
            self.assertIn("$RequireSupplementalPolicyReadmission -or", guard)
        pos = host.index("Decoded supplemental readmission lacks route, measured gain, or same-source terminal identity")
        branch = host.index("} elseif ($RequireSupplementalPolicyReadmission) {", pos)
        cohort = host.index("$script:pilotEvidence.Add(", branch)
        self.assertLess(pos, branch)
        self.assertLess(branch, cohort)
        self.assertIn("SMART_TEMPO_NATIVE_SUPPLEMENTAL_COVERAGE_", host[branch:cohort])
        self.assertNotIn("reference.json", host[branch:host.index("} elseif ($RequireDecodedPolicySourceIdentity)", branch)].replace("no scoring reference", ""))


    def test_high_context_changes_only_existing_route_not_waveform(self):
        host = (ROOT / "tests/diagnostic_live_host_smoke.ps1").read_text()
        block = host.split("  if ($SupplementalDiscoveryOnly) {", 1)[1].split(
            "  $wav=Join-Path $root 'rhythm.wav'", 1)[0]
        self.assertIn("@{Name='unmatched';Genre='Acapella';File='supplemental_policy_unmatched.cue'}", block)
        self.assertIn("@{Name='matched';Genre='Chill';File='supplemental_policy_chill.cue'}", block)
        self.assertIn("@{Name='high';Genre='Hardcore';File='supplemental_policy_high.cue'}", block)
        self.assertEqual(block.count("Run-Case $installer $root $routeCue @($wave,$routeCue)"), 1)
        self.assertEqual(block.count(" -DiscoverSupplemental"), 1)
        self.assertNotIn("-RequireSupplementalPolicyReadmission", block)
        self.assertIn("if ($observedCount -ne 9)", block)
        self.assertIn("=9;PHASE_B=NOT_ATTESTED", block)
        self.assertIn("-cne $case.wav_sha256", block)
        self.assertIn("FILE \"supplemental_policy_pair.wav\" WAVE", block)
        guard = (ROOT / "tests/ci_fixture_allowlist.h").read_text()
        self.assertEqual(guard.count("supplemental_policy_high.cue"), 1)
        self.assertIn("runner_temp", guard)
        config = (ROOT / "src/foo_smart_tempo/preferences.cpp").read_text(encoding="utf-8")
        self.assertIn("Hardcore; Gabber; Mainstream Hardcore = center 180.00, spread 16.00", config)

    def test_positive_terminal_checks_actual_reason_and_action_separately(self):
        host = (ROOT / "tests/diagnostic_live_host_smoke.ps1").read_text()
        pipeline = (ROOT / "src/foo_smart_tempo/mir_candidate_pipeline.cpp").read_text()
        trace = (ROOT / "tests/ci_pipeline_trace.h").read_text()
        block = host.split("$allowedTerminalReasons=@()", 1)[1].split(
            "Decoded supplemental readmission lacks route, measured gain, or same-source terminal identity", 1)[0]
        for reason in ("measured_partial_bar_family_conflict_release",
                       "measured_partial_bar_dominant_octave_release",
                       "measured_partial_bar_exact_half_recovery_gate",
                       "measured_partial_bar_topk_exact_rational_release",
                       "measured_partial_bar_topk_exact_center_release"):
            self.assertIn("'" + reason + "'", block)
            self.assertIn('"' + reason + '"', pipeline)
        self.assertIn("$terminal[0].reason_code -cnotin $allowedTerminalReasons", block)
        self.assertNotIn("$terminal[0].reason_code -cne 'writer_override'", block)
        self.assertIn("$terminal[0].metrics.action_code -ne 3", block)
        self.assertIn("$terminal[0].outcome -cne 'selected'", block)
        self.assertIn("$terminal[0].metrics.score -ne 1", block)
        self.assertIn("$terminal[0].metrics.support -ne 0", block)
        self.assertIn("$diagnostics[0].metrics.comparison_gain -le 0", block)
        self.assertIn("$terminal[0].parent_candidate_ids[0] -cne $sourceId", block)
        self.assertIn("$writer[0].parent_candidate_ids[0] -cne $sourceId", block)
        self.assertIn("$witness[0].parent_candidate_ids -cnotcontains $sourceId", block)
        self.assertIn('policy.reason, "", selected_policy_pointer', trace)
        self.assertIn('"none", "keep_current", "keep_review_hold", "writer_override"', trace)

    def test_fixed_positive_resource_identity_and_canonical_report_order(self):
        from audit_smart_tempo_b_resources import CASES as RESOURCE_CASES, self_test
        import re
        host = (ROOT / "tests/diagnostic_live_host_smoke.ps1").read_text()
        block = host.split("$resourceCase=$null", 1)[1].split("# Mutation battery", 1)[0]
        self.assertIn("if ($RequireSupplementalPolicyReadmission)", block)
        self.assertIn("$label -cne 'SYNTHETIC_supplemental_policy_exact_half_2to1_rational_grid'", block)
        self.assertIn("$resourceCase='exact_half_2to1_rational_grid'", block)
        self.assertIn("--expected-fixture-sha256 $fixtureHash", block)
        pattern = re.search(r"\$label -cmatch '([^']+)'", block).group(1)
        for cid in RESOURCE_CASES[:-1]:
            self.assertEqual(re.fullmatch(pattern, "SYNTHETIC_"+cid).group(1), cid)
        for foreign in ("SYNTHETIC_exact_half_2to1_rational_grid",
                        "SYNTHETIC_supplemental_policy_unmatched",
                        "SYNTHETIC_supplemental_discovery_reach_a_matched"):
            self.assertIsNone(re.fullmatch(pattern, foreign))
        pilot = re.search(r"\$pilotCases=@\(([^)]+)\)", host).group(1)
        prospective = re.search(r"\$script:prospectiveCases=@\(([^)]+)\)", host).group(1)
        expected = tuple(re.findall(r"'([^']+)'", pilot+prospective)) + ("exact_half_2to1_rational_grid",)
        self.assertEqual(expected, RESOURCE_CASES)
        self.assertIn("$resourceOrder=@($pilotCases)+@($script:prospectiveCases)+@('exact_half_2to1_rational_grid')", host)
        self.assertIn("$resourceByCase.ContainsKey($resourceRow.case)", host)
        self.assertIn("$resourceRow.case -cnotin $resourceOrder", host)
        self.assertIn("Missing native resource case:", host)
        self.assertIn("cases=$orderedResourceRows", host)
        self.assertTrue(self_test())


if __name__ == "__main__":
    unittest.main()
