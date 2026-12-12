#!/usr/bin/env python3
"""Bounded development-only native Supplemental branch discovery.

Reuse the unchanged rational-grid waveform generator; do not replace the
failed fixed positive fixture, modify the selector, or supply an oracle.
Construction parameters are not measured BPMs. Run every predeclared case;
no stopping at a favorable result or prospective-cohort feedback.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from generate_synthetic_supplemental_policy_route import CASES, make_case

# Three predeclared high-pulse variants. Relative attack energy is varied
# because the previous grid produced a 119.99 BPM incumbent rather than
# reaching the existing >=168 BPM exact-half guard. Reachability is unknown.
VARIANTS = (
    ("reach_a", 16000, 3, 11000, 3000, .04, 51211),
    ("reach_b", 5000, 1, 9500, 4500, .04, 51212),
    ("reach_c", 32000, 7, 10000, 3500, .08, 51213),
)


def generate(output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("discovery output must be empty")
    rows = []
    for case_id, numerator, denominator, fast, slow, accent, seed in VARIANTS:
        config = dict(CASES[0], id=case_id, duration_seconds=24,
                      fast_period_numerator_samples=numerator,
                      slow_period_numerator_samples=2*numerator,
                      period_denominator=denominator,
                      fast_amplitude=fast, slow_amplitude=slow,
                      flank_accent_delta=accent, seed=seed)
        rows.append(make_case(output, config))
    manifest = {"schema": "supplemental_reachability_development_v1",
                "selection_oracle": None, "accuracy_cohort": False,
                "cases": rows}
    (output / "manifest.json").write_text(json.dumps(manifest, sort_keys=True,
        indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return manifest


# Separate coverage-only experiment: remove simultaneous carriers and
# overlapping accents. Earlier development-only pulse_60 and pulse_120_sparse
# runs actually reached a 180 BPM incumbent, unlike the dual-carrier series.
# These exact grid periods are construction settings, not measured outcomes.
SINGLE_CARRIER_CASES = (
    ("single_a", 64000, 3, 51221),
    ("single_b", 32000, 3, 51222),
    ("single_c", 16000, 3, 51223),
)


def generate_single_carrier(output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("discovery output must be empty")
    rows = []
    for case_id, numerator, denominator, seed in SINGLE_CARRIER_CASES:
        config = dict(CASES[0], id=case_id, duration_seconds=24,
                      fast_period_numerator_samples=numerator,
                      slow_period_numerator_samples=2*numerator,
                      period_denominator=denominator,
                      fast_amplitude=19000, slow_amplitude=0,
                      fast_frequency_hz=910., slow_frequency_hz=910.,
                      flank_accent_delta=0., seed=seed)
        row = make_case(output, config)
        # A zero-amplitude construction lane contributes no measured onset.
        row["slow_family_sample_positions"] = []
        row["style"] = "route_coverage_only_single_carrier"
        rows.append(row)
    manifest = {"schema": "supplemental_reachability_single_carrier_v1",
                "selection_oracle": None, "accuracy_cohort": False,
                "cases": rows}
    (output / "manifest.json").write_text(json.dumps(manifest, sort_keys=True,
        indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--single-carrier", action="store_true")
    args = parser.parse_args()
    (generate_single_carrier if args.single_carrier else generate)(args.output)


if __name__ == "__main__":
    main()
