"""Oracle-free fixture and original-host gates for Low-Continuous coverage."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "tools" / "generate_synthetic_low_continuous_route.py"


class LowContinuousOriginalRouteTests(unittest.TestCase):
    def test_fixture_is_deterministic_composite_and_has_no_bpm_oracle(self):
        with tempfile.TemporaryDirectory() as temp:
            first = Path(temp) / "first"
            second = Path(temp) / "second"
            for output in (first, second):
                result = subprocess.run(
                    [sys.executable, str(GENERATOR), "--output", str(output)],
                    check=True, capture_output=True, text=True)
                self.assertIn("LOW_CONTINUOUS_ROUTE_FIXTURE_NO_BPM_ORACLE=PASS",
                              result.stdout)
            first_wav = first / "low_continuous_overlay.wav"
            second_wav = second / "low_continuous_overlay.wav"
            self.assertEqual(first_wav.read_bytes(), second_wav.read_bytes())
            manifest = json.loads((first / "reference.json").read_text())
            case, = manifest["cases"]
            self.assertIsNone(case["reference_bpm"])
            self.assertEqual(case["low_pulse_sample_positions"],
                             list(range(4000, 320000, 16000)))
            self.assertEqual(case["continuous_sample_positions"],
                             list(range(4000, 316000, 9600)))
            with wave.open(str(first_wav), "rb") as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth(),
                                  wav.getframerate(), wav.getnframes()),
                                 (1, 2, 16000, 320000))

    def test_unreached_fixture_is_oracle_free_and_outside_upper_recovery(self):
        with tempfile.TemporaryDirectory() as temp:
            outputs = [Path(temp) / name for name in ("first", "second")]
            for output in outputs:
                subprocess.run(
                    [sys.executable, str(GENERATOR), "--output", str(output),
                     "--route", "unreached"], check=True, capture_output=True,
                    text=True)
            wav_paths = [output / "low_continuous_unreached.wav"
                         for output in outputs]
            self.assertEqual(wav_paths[0].read_bytes(), wav_paths[1].read_bytes())
            manifest = json.loads((outputs[0] / "reference.json").read_text())
            case, = manifest["cases"]
            self.assertEqual(case["id"], "low_continuous_unreached")
            self.assertIsNone(case["reference_bpm"])
            self.assertEqual(case["low_pulse_sample_positions"],
                             list(range(4000, 320000, 16000)))
            self.assertEqual(case["continuous_sample_positions"],
                             list(range(4000, 320000, 10000)))
            with wave.open(str(wav_paths[0]), "rb") as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth(),
                                  wav.getframerate(), wav.getnframes()),
                                 (1, 2, 16000, 320000))

    def test_jittered_unreached_fixture_is_deterministic_and_oracle_free(self):
        with tempfile.TemporaryDirectory() as temp:
            outputs = [Path(temp) / name for name in ("first", "second")]
            for output in outputs:
                result = subprocess.run(
                    [sys.executable, str(GENERATOR), "--output", str(output),
                     "--route", "jittered_unreached"], check=True,
                    capture_output=True, text=True)
                self.assertIn("LOW_CONTINUOUS_ROUTE_FIXTURE_NO_BPM_ORACLE=PASS",
                              result.stdout)
            wav_paths = [output / "low_continuous_jittered_unreached.wav"
                         for output in outputs]
            self.assertEqual(wav_paths[0].read_bytes(), wav_paths[1].read_bytes())
            manifest = json.loads((outputs[0] / "reference.json").read_text())
            case, = manifest["cases"]
            self.assertEqual(case["id"], "low_continuous_jittered_unreached")
            self.assertIsNone(case["reference_bpm"])
            nominal = list(range(4000, 316000, 10000))
            self.assertEqual(len(case["continuous_sample_positions"]), len(nominal))
            self.assertNotEqual(case["continuous_sample_positions"], nominal)
            self.assertTrue(all(abs(actual - expected) <= 560
                                for actual, expected in zip(
                                    case["continuous_sample_positions"], nominal)))
            with wave.open(str(wav_paths[0]), "rb") as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth(),
                                  wav.getframerate(), wav.getnframes()),
                                 (1, 2, 16000, 320000))

    def test_generator_refuses_to_overwrite_and_host_has_paired_gates(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "existing"
            output.mkdir()
            sentinel = output / "sentinel"
            sentinel.write_text("keep")
            result = subprocess.run(
                [sys.executable, str(GENERATOR), "--output", str(output)],
                capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(sentinel.read_text(), "keep")

        allowlist = (ROOT / "tests" / "ci_fixture_allowlist.h").read_text()
        host = (ROOT / "tests" / "diagnostic_live_host_smoke.ps1").read_text()
        workflow = (ROOT / ".github" / "workflows" / "source.yml").read_text()
        self.assertIn('L"\\\\synthetic-oracle\\\\low_continuous_overlay.wav"', allowlist)
        self.assertIn('L"\\\\synthetic-oracle\\\\low_continuous_overlay_chill.cue"', allowlist)
        self.assertIn('L"\\\\synthetic-oracle\\\\low_continuous_unreached.wav"', allowlist)
        self.assertIn('L"\\\\synthetic-oracle\\\\low_continuous_jittered_unreached.wav"', allowlist)
        self.assertIn('L"\\\\synthetic-oracle\\\\low_continuous_unreached_chill.cue"', allowlist)
        self.assertIn('L"\\\\synthetic-oracle\\\\low_continuous_jittered_unreached_chill.cue"', allowlist)
        self.assertIn("-RequireNoLowContinuousCoverage", host)
        self.assertIn("-RequireLowUpperPreemptsContinuousCoverage", host)
        self.assertIn("NATIVE_LOW_UPPER_PREEMPTS_CONTINUOUS", host)
        pilot_keys = host.split("$script:pilotTraceKeys=@(", 1)[1].split(")\n", 1)[0]
        self.assertNotIn("NATIVE_LOW_CONTINUOUS_COMPLETE_INVOCATIONS", pilot_keys)
        self.assertIn("$script:lowRouteTraceKeys=@(", host)
        self.assertIn("$RequireLowUpperPreemptsContinuousCoverage -or\n                     $RequireLowContinuousUnreachedCoverage -or\n                     $RequireLowContinuousJitteredUnreachedCoverage) -and\n                    $key -cin $script:lowRouteTraceKeys", host)
        self.assertIn("generate_synthetic_low_continuous_route.py", host)
        self.assertIn("-RequireLowContinuousUnreachedCoverage", host)
        self.assertIn("-RequireLowContinuousJitteredUnreachedCoverage", host)
        self.assertIn("low_continuous_unreached", host)
        self.assertIn("test_smart_tempo_b_low_continuous_route.py", workflow)


if __name__ == "__main__":
    unittest.main()
