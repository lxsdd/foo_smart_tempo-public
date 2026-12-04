#!/usr/bin/env python3
"""Generate an oracle-free decoded-audio Policy supplemental route probe.

The two independent click trains are only a route-coverage stimulus. The
fixture carries no reference BPM and is not scored as a tempo-accuracy case.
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


def positions(bpm: float) -> list[int]:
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


def add_clicks(samples: list[int], bpm: float, amplitude: int,
               frequency: float) -> list[int]:
    starts = positions(bpm)
    for start in starts:
        for offset in range(CLICK_SAMPLES):
            envelope = (CLICK_SAMPLES - offset) / CLICK_SAMPLES
            sample = amplitude * envelope * math.sin(
                2.0 * math.pi * frequency * offset / SAMPLE_RATE)
            samples[start + offset] += round(sample)
    return starts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        parser.error("output directory must be empty (fail closed)")

    pcm = [0] * (SAMPLE_RATE * DURATION_SECONDS)
    # Chill's public route center is 85 BPM. The stronger lower family and
    # weaker 3:2-related higher train challenge native Policy conflict and
    # partial-bar TopK release without supplying any oracle to the analyzer.
    lower = add_clicks(pcm, 57.0, 19000, 730.0)
    higher = add_clicks(pcm, 85.5, 2400, 1310.0)
    wav_path = output / "supplemental_policy_pair.wav"
    with wave.open(str(wav_path), "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(SAMPLE_RATE)
        target.writeframes(b"".join(
            struct.pack("<h", max(-32768, min(32767, sample)))
            for sample in pcm))

    case = {
        "id": "supplemental_policy_pair",
        "reference_bpm": None,
        "style": "route_coverage_only_dual_family_click_trains",
        "duration_sec": DURATION_SECONDS,
        "sample_rate": SAMPLE_RATE,
        "lower_family_sample_positions": lower,
        "higher_family_sample_positions": higher,
        "wav_sha256": hashlib.sha256(wav_path.read_bytes()).hexdigest(),
    }
    (output / "reference.json").write_text(json.dumps({
        "schema": "synthetic_bpm_reference_v1", "cases": [case]},
        indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("SUPPLEMENTAL_POLICY_ROUTE_FIXTURE_GENERATED=1")
    print("SUPPLEMENTAL_POLICY_ROUTE_FIXTURE_NO_BPM_ORACLE=PASS")


if __name__ == "__main__":
    main()
