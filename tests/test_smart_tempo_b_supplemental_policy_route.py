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

    def test_bounded_decoded_route_batch_is_deterministic_and_unlabeled(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            first, manifest1 = self.generate(root / "first")
            second, manifest2 = self.generate(root / "second")
        self.assertEqual(first, second)
        self.assertEqual(manifest1, manifest2)
        self.assertEqual(manifest1["schema"], "supplemental_policy_route_batch_v1")
        self.assertIsNone(manifest1["selection_oracle"])
        rows = manifest1["cases"]
        self.assertEqual([row["id"] for row in rows], [
            "pair_base", "pair_accented", "pair_segmented",
            "triple_overlay", "pair_long_segmented",
            "pair_segmented_high_accent", "pair_segmented_high_dominant",
            "pair_segmented_shifted_boundary"])
        self.assertEqual(len({row["seed"] for row in rows}), len(rows))
        targeted = rows[-3:]
        self.assertEqual({row["low_period_samples"] for row in targeted}, {11429})
        self.assertEqual({row["high_period_samples"] for row in targeted}, {5714})
        self.assertGreater(len({row["high_accent_scale"] for row in targeted}), 1)
        self.assertGreater(len({tuple(map(tuple, row["segments_seconds"]))
                                for row in targeted}), 1)
        self.assertGreater(len({row["duration_seconds"] for row in rows}), 1)
        self.assertGreater(len({row["low_period_samples"] for row in rows}), 1)
        self.assertTrue(any(row["overlay_sample_positions"] for row in rows))
        self.assertTrue(any(row["low_accent_every"] for row in rows))
        for row, payload in zip(rows, first, strict=True):
            self.assertIsNone(row["reference_bpm"])
            self.assertEqual(row["style"],
                             "route_coverage_only_native_decoded_pulse_overlay")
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
                "-RequireNoSupplementalPolicyReadmission",
                "--skip-low-continuous-fates",
                "$mutationArgs+=('--skip-low-continuous-fates')",
                "audit_smart_tempo_native_mutations.py @mutationArgs",
                "$fateArgs+=('--skip-low-continuous-fates')",
                "audit_smart_tempo_b_candidate_fates.py @fateArgs",
                "SYNTHETIC_supplemental_policy_*",
                "'REM GENRE \"Chill\"'",
                "'REM GENRE \"Acapella\"'",
                "SUPPLEMENTAL_SELECTED_SOURCES",
                "POLICY_SUPPLEMENTAL_POINTER_IDENTITY_COMPLETE",
                "INDEXED_NATIVE_FINAL_WITNESS",
                "'mir_primary'"):
            self.assertIn(token, host)
        self.assertIn("supplemental_policy_pair.wav", allowlist)
        self.assertIn("supplemental_policy_chill.cue", allowlist)
        self.assertIn("supplemental_policy_unmatched.cue", allowlist)
        self.assertIn("test_smart_tempo_b_supplemental_policy_route.py", workflow)
        self.assertIn("actualSupplementalObject", trace)
        self.assertIn("applied_writer_source = selected_policy_pointer", trace)
        auditor = (ROOT / "tools" / "audit_smart_tempo_ci_pipeline_trace.py").read_text()
        self.assertIn("--skip-low-continuous-fates", auditor)

    def test_mutation_audit_skip_is_scoped_and_propagated_to_both_passes(self):
        rows = [{"stage": "supplemental_diagnostic", "reason_code": "none"}]
        expected_rejection = native_mutations.TraceError("mutated evidence rejected")
        with (mock.patch.object(native_mutations, "validate",
                                side_effect=[None, expected_rejection]) as validate,
              mock.patch.object(native_mutations, "reconcile"),
              mock.patch.object(native_mutations, "mutations",
                                return_value=[("fixture", rows)])):
            native_mutations.audit(rows, native_comparator=True,
                                   skip_low_continuous_fates=True)
        self.assertEqual(validate.call_count, 2)
        self.assertTrue(all(call.kwargs["skip_low_continuous_fates"]
                            for call in validate.call_args_list))

        with (mock.patch.object(native_mutations, "validate",
                                side_effect=[None, expected_rejection]) as validate,
              mock.patch.object(native_mutations, "reconcile"),
              mock.patch.object(native_mutations, "mutations",
                                return_value=[("fixture", rows)])):
            native_mutations.audit(rows, native_comparator=True)
        self.assertEqual(validate.call_count, 2)
        self.assertTrue(all(not call.kwargs["skip_low_continuous_fates"]
                            for call in validate.call_args_list))

    def test_mutation_audit_cannot_skip_low_continuous_without_supplemental_route(self):
        with self.assertRaisesRegex(native_mutations.TraceError,
                                    "skip requires supplemental route evidence"):
            native_mutations.audit([{"stage": "primary_rank"}],
                                   native_comparator=True,
                                   skip_low_continuous_fates=True)

    def test_candidate_fate_skip_is_scoped_and_keeps_source_id_reconciliation(self):
        rows = [{"stage": "supplemental_diagnostic"}]
        expected = candidate_fates.TraceError("native validation completed")
        with mock.patch.object(candidate_fates, "validate",
                                side_effect=[None, expected]) as validate, \
             mock.patch.object(candidate_fates, "reconcile", return_value={"ok": 1}):
            self.assertEqual(candidate_fates.audit(
                rows, skip_low_continuous_fates=True), {"ok": 1})
        self.assertEqual(validate.call_count, 1)
        self.assertTrue(validate.call_args.kwargs["skip_low_continuous_fates"])

        with mock.patch.object(candidate_fates, "validate") as validate, \
             mock.patch.object(candidate_fates, "reconcile", return_value={"ok": 1}):
            candidate_fates.audit(rows)
        self.assertFalse(validate.call_args.kwargs["skip_low_continuous_fates"])
        with self.assertRaisesRegex(candidate_fates.TraceError,
                                    "skip requires supplemental route evidence"):
            candidate_fates.audit([{"stage": "primary_rank"}],
                                  skip_low_continuous_fates=True)


if __name__ == "__main__":
    unittest.main()
