"""Verify actual PCM controls; native reachability is separately measured."""
from __future__ import annotations

from collections import Counter
import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from generate_supplemental_phase_reset import generate, PHASE_CASES
from generate_synthetic_supplemental_policy_route import CLICK_SAMPLES, rational_sample


class PhaseResetTests(unittest.TestCase):
    def test_exact_grid_and_energy_preserving_accent_assignment(self):
        with tempfile.TemporaryDirectory() as temp:
            a, b = Path(temp) / "a", Path(temp) / "b"
            manifest = generate(a)
            self.assertEqual(manifest, generate(b))
            self.assertIsNone(manifest["selection_oracle"])
            self.assertIs(manifest["accuracy_cohort"], False)
            self.assertEqual(manifest["schema"], "supplemental_reachability_accent_phase_v1")
            grid = [4000 + rational_sample(i, 16000, 3) for i in range(72)]
            actual_assignments, energies = [], []
            waveform_by_strength = {}
            for row, (case_id, intervals) in zip(manifest["cases"], PHASE_CASES, strict=True):
                self.assertEqual(row["id"], case_id)
                self.assertIsNone(row["reference_bpm"])
                self.assertEqual(row["slow_amplitude"], 0)
                self.assertEqual(row["slow_family_sample_positions"], [])
                self.assertEqual(row["fast_family_sample_positions"], grid)
                self.assertEqual(row["accent_inverted_intervals_seconds"], [list(i) for i in intervals])
                rel = Path(case_id) / "synthetic-oracle" / "supplemental_policy_pair.wav"
                data = (a / rel).read_bytes()
                self.assertEqual(data, (b / rel).read_bytes())
                self.assertEqual(hashlib.sha256(data).hexdigest(), row["wav_sha256"])
                with wave.open(str(a / rel), "rb") as wav:
                    self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getnframes()),
                                     (1, 2, 16000, 384000))
                    pcm = struct.unpack("<384000h", wav.readframes(384000))
                active = {i for start in grid for i in range(start, start + CLICK_SAMPLES)}
                self.assertTrue(all(v == 0 for i, v in enumerate(pcm) if i not in active))
                self.assertLess(max(map(abs, pcm)), 32767)
                energies.append(sum(v*v for v in pcm))
                assignments = []
                for i, start in enumerate(grid):
                    inverted = any(a_*3 <= i < b_*3 for a_, b_ in intervals)
                    strength = (i % 2) ^ inverted
                    click = pcm[start:start + CLICK_SAMPLES]
                    self.assertTrue(any(click))
                    self.assertEqual(click, waveform_by_strength.setdefault(strength, click))
                    assignments.append(strength)
                self.assertEqual(Counter(assignments), {0: 36, 1: 36})
                actual_assignments.append(tuple(assignments))
            self.assertEqual(len(set(actual_assignments)), 3)
            self.assertEqual(len(set(energies)), 1)
            self.assertGreater(max(map(abs, waveform_by_strength[0])), max(map(abs, waveform_by_strength[1])))
            self.assertEqual(len({r["wav_sha256"] for r in manifest["cases"]}), 3)
            with self.assertRaisesRegex(ValueError, "must be empty"):
                generate(a)


if __name__ == "__main__":
    unittest.main()
