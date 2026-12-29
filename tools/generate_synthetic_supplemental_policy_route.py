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
import struct
import wave

SAMPLE_RATE = 16000
CLICK_SAMPLES = 120

# One causal Exact-Half probe uses two exact rational periods on a common 2:1
# sample grid. Fractions are construction inputs only; no BPM labels or
# references are supplied to decoding or selection.
CASES = (
    {
        "id": "exact_half_2to1_rational_grid",
        "duration_seconds": 24,
        "fast_period_numerator_samples": 16000,
        "slow_period_numerator_samples": 32000,
        "period_denominator": 3,
        "fast_amplitude": 5200,
        "slow_amplitude": 9000,
        "fast_frequency_hz": 1310.0,
        "slow_frequency_hz": 730.0,
        "segments_seconds": [[0, 24]],
        "flank_accent_delta": 0.1,
        "seed": 51205,
    },
)


def rational_sample(index: int, numerator: int, denominator: int) -> int:
    """Round an exact rational grid position, never accumulate rounded steps."""
    return (2 * index * numerator + denominator) // (2 * denominator)


def add_rational_train(samples: list[int], period_numerator: int,
                       period_denominator: int, amplitude: int,
                       frequency: float, segments: list[list[int]],
                       accent_delta: float) -> list[int]:
    starts: list[int] = []
    for segment_start, segment_end in segments:
        first = round((segment_start + 0.25) * SAMPLE_RATE)
        limit = round(segment_end * SAMPLE_RATE) - CLICK_SAMPLES - 1
        beat = 0
        while True:
            start = first + rational_sample(beat, period_numerator,
                                            period_denominator)
            if start >= limit:
                break
            if start >= round(segment_start * SAMPLE_RATE) and start + CLICK_SAMPLES <= limit:
                starts.append(start)
                # Paired accents are exactly +/- one tenth, on the shared grid.
                scale = 1.0 + accent_delta if beat % 2 == 0 else 1.0 - accent_delta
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
    fast = add_rational_train(
        samples, config["fast_period_numerator_samples"],
        config["period_denominator"], config["fast_amplitude"],
        config["fast_frequency_hz"], segments,
        config["flank_accent_delta"])
    slow = add_rational_train(
        samples, config["slow_period_numerator_samples"],
        config["period_denominator"], config["slow_amplitude"],
        config["slow_frequency_hz"], segments,
        config["flank_accent_delta"])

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
        "style": "route_coverage_only_native_decoded_exact_half_2to1",
        "sample_rate": SAMPLE_RATE,
        "fast_family_sample_positions": fast,
        "slow_family_sample_positions": slow,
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
                "stimulus_parameters_are_not_bpm_observations": True,
                "cases": cases}
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"SUPPLEMENTAL_POLICY_ROUTE_CASE_COUNT={len(cases)}")
    print("SUPPLEMENTAL_POLICY_ROUTE_FIXTURE_NO_BPM_ORACLE=PASS")


if __name__ == "__main__":
    main()
