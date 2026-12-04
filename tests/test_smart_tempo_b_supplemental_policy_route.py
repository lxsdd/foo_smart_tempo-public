from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "tools" / "generate_synthetic_supplemental_policy_route.py"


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
            "triple_overlay", "pair_long_segmented"])
        self.assertEqual(len({row["seed"] for row in rows}), len(rows))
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
                "supplementalManifest.cases",
                "$case.wav_sha256",
                "-RequireDecodedPolicySourceIdentity",
                "-RequireNoSupplementalPolicyReadmission",
                "--skip-low-continuous-fates",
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


if __name__ == "__main__":
    unittest.main()
