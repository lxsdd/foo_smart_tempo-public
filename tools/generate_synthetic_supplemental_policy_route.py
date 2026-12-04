#!/usr/bin/env python3
"""Generate one oracle-free decoded-audio Policy route stimulus.

Each WAV is a real synthetic PCM stimulus for the original host path.  The
manifest records generator inputs and hashes, but no reference BPM.  It is
never passed to the selector or to the host process.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import struct
import wave

SAMPLE_RATE = 16000
CLICK_SAMPLES = 120

# One causal probe starts from the previously observed pair_base behavior:
# two independent trains, now at signal periods near the calibrated route
# center and the competing FullBoard pulse. Accents and amplitudes differ so
# the trains remain distinguishable in the actual decoder. Periods are only
# synthetic waveform construction inputs; no BPM labels or references exist.
CASES = (
    {
        "id": "pair_85_route_vs_fullboard",
        "duration_seconds": 20,
        "low_period_samples": 11294,
        "high_period_samples": 8421,
        "low_amplitude": 7200,
        "high_amplitude": 8200,
        "segments_seconds": [[0, 20]],
        "low_accent_every": 4,
        "low_accent_scale": 1.7,
        "high_accent_every": 2,
        "high_accent_scale": 1.2,
        "low_jitter_samples": 0,
        "high_jitter_samples": 40,
        "seed": 4110,
        "overlay_period_samples": 0,
        "overlay_amplitude": 0,
    },
)


def add_train(samples: list[int], period_samples: int, amplitude: int,
              frequency: float, segments: list[list[int]], seed: int,
              jitter_samples: int, accent_every: int,
              accent_scale: float) -> list[int]:
    rng = random.Random(seed)
    starts: list[int] = []
    for segment_index, (segment_start, segment_end) in enumerate(segments):
        first = round((segment_start + 0.25) * SAMPLE_RATE)
        limit = round(segment_end * SAMPLE_RATE) - CLICK_SAMPLES - 1
        beat = 0
        while first + beat * period_samples < limit:
            jitter = rng.randint(-jitter_samples, jitter_samples)
            start = first + beat * period_samples + jitter
            if start >= round(segment_start * SAMPLE_RATE) and start + CLICK_SAMPLES <= limit:
                starts.append(start)
                scale = (accent_scale if accent_every and beat % accent_every == 0
                         else 1.0)
                for offset in range(CLICK_SAMPLES):
                    envelope = (CLICK_SAMPLES - offset) / CLICK_SAMPLES
                    value = amplitude * scale * envelope * math.sin(
                        2.0 * math.pi * frequency * offset / SAMPLE_RATE)
                    samples[start + offset] += round(value)
            beat += 1
    return starts


def make_case(output: Path, config: dict) -> dict:
    duration = config["duration_seconds"]
    samples = [0] * (SAMPLE_RATE * duration)
    segments = config["segments_seconds"]
    low = add_train(samples, config["low_period_samples"],
                    config["low_amplitude"], 730.0, segments,
                    config["seed"] + 1, config["low_jitter_samples"],
                    config["low_accent_every"], config["low_accent_scale"])
    high = add_train(samples, config["high_period_samples"],
                     config["high_amplitude"], 1310.0, segments,
                     config["seed"] + 2, config["high_jitter_samples"],
                     config["high_accent_every"], config["high_accent_scale"])
    overlay: list[int] = []
    if config["overlay_period_samples"]:
        overlay = add_train(samples, config["overlay_period_samples"],
                            config["overlay_amplitude"], 970.0, segments,
                            config["seed"] + 3, 0, 0, 1.0)

    case_dir = output / config["id"] / "synthetic-oracle"
    case_dir.mkdir(parents=True, exist_ok=True)
    wav_path = case_dir / "supplemental_policy_pair.wav"
    with wave.open(str(wav_path), "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(SAMPLE_RATE)
        target.writeframes(b"".join(
            struct.pack("<h", max(-32768, min(32767, sample)))
            for sample in samples))

    row = {key: value for key, value in config.items()}
    row.update({
        "reference_bpm": None,
        "style": "route_coverage_only_native_decoded_pulse_overlay",
        "sample_rate": SAMPLE_RATE,
        "low_family_sample_positions": low,
        "high_family_sample_positions": high,
        "overlay_sample_positions": overlay,
        "wav_sha256": hashlib.sha256(wav_path.read_bytes()).hexdigest(),
    })
    print(f"SUPPLEMENTAL_POLICY_CASE_GENERATED={config['id']};"
          f"wav_sha256={row['wav_sha256']};seed={config['seed']};"
          f"reference_bpm=null")
    return row


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        parser.error("output directory must be empty (fail closed)")
    cases = [make_case(output, config) for config in CASES]
    manifest = {"schema": "supplemental_policy_route_probe_v1",
                "selection_oracle": None,
                "cases": cases}
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"SUPPLEMENTAL_POLICY_ROUTE_CASE_COUNT={len(cases)}")
    print("SUPPLEMENTAL_POLICY_ROUTE_FIXTURE_NO_BPM_ORACLE=PASS")


if __name__ == "__main__":
    main()
