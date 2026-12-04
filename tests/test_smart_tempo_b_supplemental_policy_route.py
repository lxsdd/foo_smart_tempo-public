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
    def generate(self, directory: Path) -> tuple[bytes, dict]:
        result = subprocess.run(
            [sys.executable, str(GENERATOR), "--output", str(directory)],
            check=False, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("SUPPLEMENTAL_POLICY_ROUTE_FIXTURE_NO_BPM_ORACLE=PASS",
                      result.stdout)
        wav_path = directory / "supplemental_policy_pair.wav"
        payload = wav_path.read_bytes()
        manifest = json.loads((directory / "reference.json").read_text())
        return payload, manifest

    def test_decoded_route_fixture_is_deterministic_and_unlabeled(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            first, manifest1 = self.generate(root / "first")
            second, manifest2 = self.generate(root / "second")
        self.assertEqual(first, second)
        self.assertEqual(manifest1, manifest2)
        row, = manifest1["cases"]
        self.assertIsNone(row["reference_bpm"])
        self.assertEqual(row["style"],
                         "route_coverage_only_dual_family_click_trains")
        self.assertEqual(row["wav_sha256"], hashlib.sha256(first).hexdigest())
        self.assertEqual(len(row["lower_family_sample_positions"]), 19)
        self.assertEqual(len(row["higher_family_sample_positions"]), 38)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.wav"
            path.write_bytes(first)
            with wave.open(str(path), "rb") as decoded:
                self.assertEqual((decoded.getnchannels(), decoded.getsampwidth(),
                                  decoded.getframerate(), decoded.getnframes()),
                                 (1, 2, 16000, 320000))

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
                "-RequireDecodedPolicySourceIdentity",
                "-RequireNoSupplementalPolicyReadmission",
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


if __name__ == "__main__":
    unittest.main()
