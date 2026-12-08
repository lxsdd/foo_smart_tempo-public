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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    generate(args.output)


if __name__ == "__main__":
    main()
