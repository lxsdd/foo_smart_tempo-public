from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import wave

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "tools" / "generate_synthetic_supplemental_policy_route.py"
sys.path.insert(0, str(ROOT / "tools"))
import audit_smart_tempo_native_mutations as native_mutations  # noqa: E402
import audit_smart_tempo_b_candidate_fates as candidate_fates  # noqa: E402


class SupplementalPolicyRouteFixtureTests(unittest.TestCase):
    def generate(self, directory: Path) -> tuple[list[bytes], dict]:
        result = subprocess.run(
            [sys.executable, str(GENERATOR), "--output", str(directory)],
            check=False, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("SUPPLEMENTAL_POLICY_ROUTE_FIXTURE_NO_BPM_ORACLE=PASS",
                      result.stdout)
        manifest = json.loads((directory / "manifest.json").read_text())
        payloads = [
            (directory / row["id"] / "synthetic-oracle" /
             "supplemental_policy_pair.wav").read_bytes()
            for row in manifest["cases"]]
        return payloads, manifest

    def test_single_causal_decoded_route_probe_is_deterministic_and_unlabeled(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            first, manifest1 = self.generate(root / "first")
            second, manifest2 = self.generate(root / "second")
        self.assertEqual(first, second)
        self.assertEqual(manifest1, manifest2)
        self.assertEqual(manifest1["schema"], "supplemental_policy_route_probe_v1")
        self.assertIsNone(manifest1["selection_oracle"])
        self.assertTrue(manifest1["stimulus_parameters_are_not_bpm_observations"])
        rows = manifest1["cases"]
        self.assertEqual([row["id"] for row in rows], [
            "exact_half_2to1_rational_grid"])
        row = rows[0]
        self.assertEqual(row["seed"], 51205)
        self.assertEqual(row["duration_seconds"], 24)
        self.assertEqual(row["fast_period_numerator_samples"], 16000)
        self.assertEqual(row["slow_period_numerator_samples"], 32000)
        self.assertEqual(row["period_denominator"], 3)
        self.assertNotEqual(row["fast_amplitude"], row["slow_amplitude"])
        self.assertNotEqual(row["fast_frequency_hz"], row["slow_frequency_hz"])
        self.assertEqual(row["flank_accent_delta"], 0.1)
        self.assertEqual(row["segments_seconds"], [[0, 24]])
        self.assertGreater(len(row["fast_family_sample_positions"]), 1)
        self.assertGreater(len(row["slow_family_sample_positions"]), 1)
        from generate_synthetic_supplemental_policy_route import rational_sample
        fast = row["fast_family_sample_positions"]
        slow = row["slow_family_sample_positions"]
        self.assertEqual(fast[0], 4000)
        for i, position in enumerate(fast):
            self.assertEqual(position, 4000 + rational_sample(i, 16000, 3))
        for i, position in enumerate(slow):
            self.assertEqual(position, 4000 + rational_sample(i, 32000, 3))
            self.assertEqual(position, fast[2 * i])
        for row, payload in zip(rows, first, strict=True):
            self.assertIsNone(row["reference_bpm"])
            self.assertEqual(row["style"],
                             "route_coverage_only_native_decoded_exact_half_2to1")
            self.assertEqual(row["wav_sha256"], hashlib.sha256(payload).hexdigest())
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "fixture.wav"
                path.write_bytes(payload)
                with wave.open(str(path), "rb") as decoded:
                    self.assertEqual((decoded.getnchannels(), decoded.getsampwidth(),
                                      decoded.getframerate(), decoded.getnframes()),
                                     (1, 2, 16000, 16000 * row["duration_seconds"]))

    def test_existing_output_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "nonempty"
            output.mkdir()
            marker = output / "keep.txt"
            marker.write_text("unchanged")
            result = subprocess.run(
                [sys.executable, str(GENERATOR), "--output", str(output)],
                check=False, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertTrue(marker.exists())
            self.assertEqual(marker.read_text(), "unchanged")

    def test_native_host_positive_and_negative_gates_are_wired(self):
        host = (ROOT / "tests" / "diagnostic_live_host_smoke.ps1").read_text()
        allowlist = (ROOT / "tests" / "ci_fixture_allowlist.h").read_text()
        workflow = (ROOT / ".github" / "workflows" / "source.yml").read_text()
        trace = (ROOT / "tests" / "ci_pipeline_trace.h").read_text()
        for token in (
                "generate_synthetic_supplemental_policy_route.py",
                "SUPPLEMENTAL_POLICY_GENERATOR_SHA256=",
                "SUPPLEMENTAL_POLICY_MANIFEST_SHA256=",
                "supplementalManifest.cases",
                "$case.wav_sha256",
                "-RequireDecodedPolicySourceIdentity",
                "-RequireSupplementalPolicyReadmission",
                "-RequireNoSupplementalPolicyReadmission",
                "INDEXED_SUPPLEMENTAL_FINAL_WITNESS",
                "comparison_gain -le 0",
                "pointer_native_supplemental_consistent",
                "mir_writer_override",
                "Decoded supplemental readmission lacks route, measured gain, or same-source terminal identity",
                "audit_smart_tempo_native_mutations.py @mutationArgs",
                "audit_smart_tempo_b_candidate_fates.py @fateArgs",
                "('SYNTHETIC_supplemental_policy_'+$case.id)",
                "'REM GENRE \"Chill\"'",
                "'REM GENRE \"Acapella\"'",
                "SUPPLEMENTAL_SELECTED_SOURCES",
                "POLICY_SUPPLEMENTAL_POINTER_IDENTITY_COMPLETE",
                "INDEXED_NATIVE_FINAL_WITNESS",
                "'mir_primary'"):
            self.assertIn(token, host)
        self.assertIn("supplementalManifest.cases.Count -ne 1", host)
        self.assertIn("supplemental_policy_unmatched' -RequireDecodedPolicySourceIdentity -RequireNoSupplementalPolicyReadmission", host)
        # The coverage-only route must never reach any reference scorer.
        # Check each actual guard rather than counting a formatting fragment.
        for anchor, invocation in (("$scoreEvidence=@{}", "$scoreOutput=@("),
                                   ("$recallSeen=@{}", "$recallOutput=@("),
                                   ("$shadowEvidence=@{}", "$shadowOutput=@(")):
            guard = host.split(anchor, 1)[1].split(invocation, 1)[0]
            self.assertIn("if (-not (", guard)
            self.assertIn("$RequireSupplementalPolicyReadmission -or", guard)
            self.assertIn("$RequireNoSupplementalPolicyReadmission", guard)
        self.assertLess(host.index("'SYNTHETIC_supplemental_policy_unmatched' -RequireDecodedPolicySourceIdentity"),
                        host.index("-RequireSupplementalPolicyReadmission\n"))
        self.assertIn("supplemental_policy_pair.wav", allowlist)
        self.assertIn("supplemental_policy_chill.cue", allowlist)
        self.assertIn("supplemental_policy_unmatched.cue", allowlist)
        self.assertIn("test_smart_tempo_b_supplemental_policy_route.py", workflow)
        self.assertIn("actualSupplementalObject", trace)
        self.assertIn("applied_writer_source = selected_policy_pointer", trace)
        auditor = (ROOT / "tools" / "audit_smart_tempo_ci_pipeline_trace.py").read_text()
        candidate_auditor = (ROOT / "tools" / "audit_smart_tempo_b_candidate_fates.py").read_text()
        mutation_auditor = (ROOT / "tools" / "audit_smart_tempo_native_mutations.py").read_text()
        for text in (host, auditor, candidate_auditor, mutation_auditor):
            self.assertNotIn("skip-low-continuous-fates", text)
            self.assertNotIn("skip_low_continuous_fates", text)

    def test_mutation_audit_keeps_strict_low_continuous_validation_on_both_passes(self):
        rows = [{"stage": "supplemental_diagnostic", "reason_code": "none"}]
        expected_rejection = native_mutations.TraceError("mutated evidence rejected")
        with (mock.patch.object(native_mutations, "validate",
                                side_effect=[None, expected_rejection]) as validate,
              mock.patch.object(native_mutations, "reconcile"),
              mock.patch.object(native_mutations, "mutations",
                                return_value=[("fixture", rows)])):
            native_mutations.audit(rows, native_comparator=True)
        self.assertEqual(validate.call_count, 2)
        self.assertTrue(all("skip_low_continuous_fates" not in call.kwargs
                            for call in validate.call_args_list))

        with (mock.patch.object(native_mutations, "validate",
                                side_effect=[None, expected_rejection]) as validate,
              mock.patch.object(native_mutations, "reconcile"),
              mock.patch.object(native_mutations, "mutations",
                                return_value=[("fixture", rows)])):
            native_mutations.audit(rows, native_comparator=True)
        self.assertEqual(validate.call_count, 2)
        self.assertTrue(all("skip_low_continuous_fates" not in call.kwargs
                            for call in validate.call_args_list))

    def test_candidate_fate_audit_keeps_strict_low_continuous_validation(self):
        rows = [{"stage": "supplemental_diagnostic"}]
        expected = candidate_fates.TraceError("native validation completed")
        with mock.patch.object(candidate_fates, "validate",
                                side_effect=[None, expected]) as validate, \
             mock.patch.object(candidate_fates, "reconcile", return_value={"ok": 1}):
            self.assertEqual(candidate_fates.audit(rows), {"ok": 1})
        self.assertEqual(validate.call_count, 1)
        self.assertNotIn("skip_low_continuous_fates", validate.call_args.kwargs)

        with mock.patch.object(candidate_fates, "validate") as validate, \
             mock.patch.object(candidate_fates, "reconcile", return_value={"ok": 1}):
            candidate_fates.audit(rows)
        self.assertNotIn("skip_low_continuous_fates", validate.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
