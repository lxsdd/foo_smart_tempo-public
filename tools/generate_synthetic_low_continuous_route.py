#!/usr/bin/env python3
"""Generate an oracle-free composite pulse WAV for native route coverage.

This is a selector-path stimulus, not a BPM accuracy fixture. The low pulse
and higher continuous click trains are generated independently and combined
without metadata or owner audio.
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
DURATION_SECONDS = 20
CLICK_SAMPLES = 120


def beat_positions(bpm: float) -> list[int]:
    period = 60.0 / bpm
    result = []
    beat = 0
    while True:
        at = 0.25 + beat * period
        if at >= DURATION_SECONDS - 0.025:
            break
        result.append(round(at * SAMPLE_RATE))
        beat += 1
    return result


def render_clicks(samples: list[int], bpm: float, amplitude: int,
                  frequency: float) -> list[int]:
    positions = beat_positions(bpm)
    for start in positions:
        for offset in range(CLICK_SAMPLES):
            envelope = (CLICK_SAMPLES - offset) / CLICK_SAMPLES
            sample = amplitude * envelope * math.sin(
                2.0 * math.pi * frequency * offset / SAMPLE_RATE)
            index = start + offset
            samples[index] += round(sample)
    return positions


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--route", choices=("upper_preempts", "rescue"),
                        default="upper_preempts")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        parser.error("output directory must be empty (fail closed)")

    pcm = [0] * (SAMPLE_RATE * DURATION_SECONDS)
    # Keep the low pulse as the strongest audible beat train so the original
    # low-pulse lane remains incumbent while the weaker continuous stream is
    # qualified only by its independently measured audio evidence.
    low_positions = render_clicks(pcm, 60.0, 19000, 730.0)
    route = {
        "upper_preempts": (100.0, "low_continuous_overlay", 600),
        # 96 BPM remains inside the existing continuous-rescue window but
        # outside the independent 98..102 upper-pulse recovery window. Keep
        # its pulse energy low so the existing low-pulse incumbent can reach
        # the unchanged continuous-center comparison.
        "rescue": (96.0, "low_continuous_rescue", 180),
    }
    continuous_bpm, case_id, amplitude = route[args.route]
    continuous_positions = render_clicks(pcm, continuous_bpm, amplitude, 1310.0)
    wav_path = output / (case_id + ".wav")
    with wave.open(str(wav_path), "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(SAMPLE_RATE)
        target.writeframes(b"".join(
            struct.pack("<h", max(-32768, min(32767, sample)))
            for sample in pcm))

    case = {
        "id": case_id,
        "reference_bpm": None,
        "style": "route_coverage_only_two_independent_click_trains",
        "duration_sec": DURATION_SECONDS,
        "sample_rate": SAMPLE_RATE,
        "low_pulse_sample_positions": low_positions,
        "continuous_sample_positions": continuous_positions,
        "wav_sha256": hashlib.sha256(wav_path.read_bytes()).hexdigest(),
    }
    (output / "reference.json").write_text(json.dumps({
        "schema": "synthetic_bpm_reference_v1", "cases": [case]},
        indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("LOW_CONTINUOUS_ROUTE_FIXTURE_GENERATED=1")
    print("LOW_CONTINUOUS_ROUTE_FIXTURE_NO_BPM_ORACLE=PASS")


if __name__ == "__main__":
    main()
