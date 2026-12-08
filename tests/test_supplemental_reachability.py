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

    def test_discovery_does_not_replace_original_hard_gate(self):
        host = (ROOT / "tests/diagnostic_live_host_smoke.ps1").read_text()
        workflow = (ROOT / ".github/workflows/source.yml").read_text()
        self.assertIn("supplementalManifest.cases.Count -ne 1", host)
        self.assertIn("('SYNTHETIC_supplemental_policy_'+$case.id) -RequireSupplementalPolicyReadmission", host)
        self.assertIn("Decoded host did not prove a selected supplemental source through the indexed terminal writer", host)
        self.assertIn("SUPPLEMENTAL_DISCOVERY_OBSERVATIONS_COMPLETE", host)
        self.assertIn("original_hard_gate='UNCHANGED_NOT_RUN_IN_DISCOVERY'", host)
        self.assertIn("work/smart-tempo-v3-qualification", workflow)
        self.assertLess(workflow.index("Development-only Supplemental reachability observations"),
                        workflow.index("HARD GATE - Win32 diagnostic menu and media no-write"))
        self.assertIn("HARD GATE - x64 diagnostic menu and media no-write", workflow)


if __name__ == "__main__":
    unittest.main()
