"""Source-only safeguards for the nonstationary original-host RAW fixture."""
from __future__ import annotations
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
import wave
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from generate_synthetic_raw_route import (
    HOP_FRAMES, NAME, RATE, READMISSION_NAME, READMISSION_SECONDS,
    READMISSION_START_FRAME, SECTION_SECONDS, TEMPOS, WINDOW_SECONDS,
    generate, generate_readmission,
)


class RawRouteGeneratorTests(unittest.TestCase):
    def test_four_distinct_fixed_regions_and_pcm_contract(self):
        self.assertEqual(TEMPOS, (103.0, 127.0, 154.0, 181.0))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / NAME
            total, positions = generate(path)
            with wave.open(str(path), "rb") as wav:
                self.assertEqual(wav.getnchannels(), 1)
                self.assertEqual(wav.getsampwidth(), 2)
                self.assertEqual(wav.getframerate(), RATE)
                self.assertEqual(wav.getnframes(), total)
            self.assertEqual(total, RATE * SECTION_SECONDS * len(TEMPOS))
            self.assertTrue(positions)
            self.assertEqual(len(positions), len(set(positions)))
            for section in range(len(TEMPOS)):
                self.assertTrue(any(section * SECTION_SECONDS * RATE <= p <
                                    (section + 1) * SECTION_SECONDS * RATE
                                    for p in positions))
            first = path.read_bytes()
            generate(path)
            self.assertEqual(path.read_bytes(), first)

    def test_readmission_pcm_has_fixed_hash_and_equal_energy_spectral_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / READMISSION_NAME
            generate_readmission(path)
            with path.open("rb") as source:
                self.assertEqual(hashlib.file_digest(source, "sha256").hexdigest(),
                                 "7e0f4281bf9c0f49dcd2566c7b9dda7641daafa03dc5b9e60e30b206aa343a1e")
            with wave.open(str(path), "rb") as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()),
                                 (1, 2, RATE))
                self.assertEqual(wav.getnframes(), READMISSION_SECONDS * RATE)
                self.assertEqual(wav.readframes(HOP_FRAMES), bytes(2 * HOP_FRAMES))
                wav.setpos(READMISSION_START_FRAME)
                length = WINDOW_SECONDS * RATE
                data = wav.readframes(length)
            hop_bytes = 2 * HOP_FRAMES
            hops = {data[i:i + hop_bytes] for i in range(0, len(data), hop_bytes)}
            self.assertEqual(len(hops), 2)
            moments = set()
            for hop in hops:
                samples = struct.unpack(f"<{HOP_FRAMES}h", hop)
                moments.add((sum(x * x for x in samples),
                             sum((b - a) ** 2 for a, b in zip(samples, samples[1:]))))
            self.assertEqual(len(moments), 1)

    def test_no_oracle_in_source_or_public_audio(self):
        source = (Path(__file__).resolve().parents[1] / "tools" /
                  "generate_synthetic_raw_route.py").read_text(encoding="utf-8")
        for forbidden in ("reference_bpm", "owner_path", "artist", "track_title",
                          "user_audio", "requests.get", "http://"):
            self.assertNotIn(forbidden, source)
        self.assertIn("output directory must be empty", source)
        self.assertIn("RAW selector coverage", source)


if __name__ == "__main__":
    unittest.main()
