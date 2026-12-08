#!/usr/bin/env python3
"""Development-only single-carrier accent-phase experiment, no BPM oracle.

Reuse the original rational-grid waveform. Swap strong/weak click blocks in
predeclared even-length ranges, preserving pulse times, click waveforms,
counts and total energy. This is a coverage hypothesis, not a predicted
native decision or an accuracy cohort.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
from pathlib import Path
import wave

from generate_synthetic_supplemental_policy_route import CASES, CLICK_SAMPLES, make_case

PHASE_CASES = (
    ("phase_control", ()),
    ("phase_reset6", ((6, 12), (18, 24))),
    ("phase_reset4", ((4, 8), (12, 16), (20, 24))),
)


def generate(output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("discovery output must be empty")
    rows = []
    for case_id, intervals in PHASE_CASES:
        config = dict(CASES[0], id=case_id, duration_seconds=24,
                      fast_period_numerator_samples=16000,
                      slow_period_numerator_samples=32000,
                      period_denominator=3, fast_amplitude=19000,
                      slow_amplitude=0, fast_frequency_hz=910.,
                      slow_frequency_hz=910., flank_accent_delta=.35,
                      seed=51223)
        # The original generator reports its unmodified PCM hash. Report only
        # the final construction hash here, after the exact click permutation.
        with contextlib.redirect_stdout(io.StringIO()):
            row = make_case(output, config)
        path = output / case_id / "synthetic-oracle" / "supplemental_policy_pair.wav"
        grid = row["fast_family_sample_positions"]
        if len(grid) != 72:
            raise ValueError("unexpected original carrier geometry")
        with wave.open(str(path), "rb") as wav:
            params = wav.getparams()
            pcm = bytearray(wav.readframes(wav.getnframes()))
        for start, end in intervals:
            first, last = start * 3, end * 3
            if not (0 <= first < last <= len(grid) and first % 2 == last % 2 == 0):
                raise ValueError("invalid accent permutation interval")
            for i in range(first, last, 2):
                a, b = grid[i]*2, grid[i+1]*2
                width = CLICK_SAMPLES*2
                pcm[a:a+width], pcm[b:b+width] = pcm[b:b+width], pcm[a:a+width]
        if intervals:
            with wave.open(str(path), "wb") as wav:
                wav.setparams(params)
                wav.writeframes(pcm)
        row.update(slow_family_sample_positions=[],
                   style="route_coverage_only_single_carrier_accent_phase",
                   accent_inverted_intervals_seconds=[list(i) for i in intervals],
                   wav_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        print(f"SUPPLEMENTAL_PHASE_CASE_GENERATED={case_id};wav_sha256={row['wav_sha256']};reference_bpm=null")
        rows.append(row)
    if any(row["fast_family_sample_positions"] != rows[0]["fast_family_sample_positions"]
           for row in rows):
        raise ValueError("accent phase campaign changed pulse times")
    if len({row["wav_sha256"] for row in rows}) != len(PHASE_CASES):
        raise ValueError("accent phase campaign contains duplicate PCM")
    manifest = {"schema": "supplemental_reachability_accent_phase_v1",
                "selection_oracle": None, "accuracy_cohort": False,
                "cases": rows}
    (output / "manifest.json").write_text(json.dumps(manifest, sort_keys=True,
        indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    generate(args.output)


if __name__ == "__main__":
    main()
