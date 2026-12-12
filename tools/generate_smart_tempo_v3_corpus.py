#!/usr/bin/env python3
"""Deterministic public synthetic PCM corpus; labels are a separate post-run input.

No BPM/reference field is emitted into the native input manifest or WAV name.
Only standard-library code is used so the corpus can be regenerated offline.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import struct
import wave
from pathlib import Path

RATE = 16_000
SECONDS = 24
FRAMES = RATE * SECONDS
SEED = 0x53545633
SCHEMA_INPUT = "smart_tempo_v3_native_inputs_v1"
SCHEMA_REFERENCE = "smart_tempo_v3_post_run_references_v1"

# Recipe identifiers are stable opaque fixture IDs. Reference values live only
# in REFERENCE_CASES, which is serialized to a different file and must never be
# supplied to the engine, native host, fixture header, or CI probe process.
RECIPES = (
    ("v3f_0001", "pulse", 72),
    ("v3f_0002", "pulse", 90),
    ("v3f_0003", "pulse", 128),
    ("v3f_0004", "swing", 104),
    ("v3f_0005", "syncopated", 96),
    ("v3f_0006", "meter5", 100),
    ("v3f_0007", "polyrhythm32", 120),
    ("v3f_0008", "tempo_change", 84),
    ("v3f_0009", "structural_change", 110),
    ("v3f_0010", "ambiguous_octave", 120),
    ("v3f_0011", "silence", 0),
    ("v3f_0012", "noise", 0),
)

REFERENCE_CASES = {
    "v3f_0001": {"class": "fixed", "bpm": 72.0},
    "v3f_0002": {"class": "fixed", "bpm": 90.0},
    "v3f_0003": {"class": "fixed", "bpm": 128.0},
    "v3f_0004": {"class": "fixed", "bpm": 104.0},
    "v3f_0005": {"class": "fixed", "bpm": 96.0},
    "v3f_0006": {"class": "fixed_meter_5", "bpm": 100.0, "beats_per_bar": 5},
    "v3f_0007": {"class": "polyrhythm_3_2", "bpm": 120.0, "secondary_bpm": 80.0},
    "v3f_0008": {"class": "piecewise", "segments": [[0.0, 12.0, 84.0], [12.0, 24.0, 112.0]]},
    "v3f_0009": {"class": "structural", "bpm": 110.0, "change_seconds": 12.0},
    "v3f_0010": {"class": "ambiguous_octave", "acceptable_bpm": [60.0, 120.0]},
    "v3f_0011": {"class": "no_tempo"},
    "v3f_0012": {"class": "no_tempo"},
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalized_float32_pcm_sha256(pcm16le: bytes) -> str:
    """Hash the exact canonical float32 stream produced by the native decoder adapter.

    The WAV carrier is PCM16, while the engine receipt hashes normalized,
    interleaved IEEE-754 binary32 samples. Keeping those byte domains explicit
    prevents comparing a raw carrier digest with a decoded PCM fingerprint.
    """
    if len(pcm16le) % 2:
        raise ValueError("PCM16 byte extent must be sample-aligned")
    digest = hashlib.sha256()
    for (sample,) in struct.iter_unpack("<h", pcm16le):
        digest.update(struct.pack("<f", sample / 32768.0))
    return digest.hexdigest()


def _pulse_train(kind: str, bpm: float, rng: random.Random) -> list[tuple[float, float]]:
    period = 60.0 / bpm
    events: list[tuple[float, float]] = []
    n = 0
    while n * period < SECONDS:
        t = n * period
        amp = 0.62 if n % 4 == 0 else 0.28
        if kind == "meter5":
            amp = 0.66 if n % 5 == 0 else (0.36 if n % 5 == 3 else 0.20)
        elif kind == "swing":
            # Add quieter off-beat taps at a fixed 2:1 subdivision.
            events.append((t + period * 2.0 / 3.0, 0.12))
        elif kind == "syncopated" and n % 4 == 2:
            t += period * 0.25
        elif kind == "ambiguous_octave":
            # Equally strong two-level pulse; intentionally no unique octave.
            amp = 0.42
        events.append((t, amp))
        n += 1
    if kind == "polyrhythm32":
        # 3:2 layer: one secondary accent every three half-beats (80 BPM
        # against a 120 BPM primary), with distinct, lower energy.
        beat = 60.0 / bpm
        for n in range(math.ceil(SECONDS / (beat * 1.5))):
            t = n * beat * 1.5
            if t < SECONDS:
                events.append((t, 0.13 if n % 3 else 0.22))
    if kind == "structural_change":
        events = [(t, a if t < 12.0 else a * (0.45 if t < 18.0 else 1.25)) for t, a in events]
    return events


def reference_for(case_id: str, kind: str, bpm: int) -> dict:
    def grid(period: float, start: float = 0.0, end: float = SECONDS) -> list[float]:
        n = 0
        out = []
        while start + n * period < end:
            out.append(round((start + n * period) * RATE) / RATE)
            n += 1
        return out
    base = REFERENCE_CASES[case_id].copy()
    if kind == "tempo_change":
        base["beat_grids"] = [grid(60.0 / bpm, 0.0, 12.0) + grid(60.0 / 112.0, 12.0, 24.0)]
        base["segments"] = [[0.0, 12.0, float(bpm)], [12.0, 24.0, 112.0]]
    elif kind == "polyrhythm32":
        base["beat_grids"] = [grid(60.0 / bpm), grid(60.0 / base["secondary_bpm"])]
    elif kind == "ambiguous_octave":
        base["beat_grids"] = [grid(60.0 / 60.0), grid(60.0 / 120.0)]
    elif kind not in ("silence", "noise"):
        base["beat_grids"] = [grid(60.0 / bpm)]
    return base


def pcm_for(case_id: str, kind: str, bpm: int) -> bytes:
    rng = random.Random(SEED ^ int(case_id[-4:]))
    samples = [0.0] * FRAMES
    if kind == "noise":
        samples = [rng.uniform(-0.06, 0.06) for _ in range(FRAMES)]
    elif kind not in ("silence",):
        if kind == "tempo_change":
            events = [(t, a) for t, a in _pulse_train("pulse", bpm, rng) if t < 12.0]
            events += [(t + 12.0, a) for t, a in _pulse_train("pulse", 112, rng) if t < 12.0]
        else:
            events = _pulse_train(kind, bpm, rng)
        for t, amp in events:
            center = int(round(t * RATE))
            width = 96 if kind != "swing" else 72
            for j in range(-width, width + 1):
                ix = center + j
                if 0 <= ix < FRAMES:
                    # Deterministic short, decaying, sign-alternating transient.
                    x = abs(j) / width
                    sign = -1.0 if (j & 1) else 1.0
                    samples[ix] += amp * sign * math.exp(-7.0 * x) * math.cos(0.13 * j)
    # Soft limiter, fixed scale, deterministic round-to-nearest conversion.
    out = bytearray(FRAMES * 2)
    for i, value in enumerate(samples):
        v = max(-0.92, min(0.92, value * 0.78))
        q = int(round(v * 32767.0))
        struct.pack_into("<h", out, i * 2, q)
    return bytes(out)


def wav_for(pcm: bytes) -> bytes:
    from io import BytesIO
    sink = BytesIO()
    with wave.open(sink, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return sink.getvalue()


def reference_manifest() -> dict:
    """Build frozen labels in memory; the CLI writes them only post-run."""
    return {"schema": SCHEMA_REFERENCE, "seed": SEED,
            "cases": [{"case_id": case_id, **reference_for(case_id, kind, bpm)}
                      for case_id, kind, bpm in RECIPES]}


def generate(root: Path) -> tuple[dict, dict]:
    wav_dir = root / "inputs"
    wav_dir.mkdir(parents=True, exist_ok=True)
    inputs = {"schema": SCHEMA_INPUT, "seed": SEED, "sample_rate": RATE,
              "channels": 1, "bits_per_sample": 16, "frames": FRAMES,
              "fixture_count": len(RECIPES), "fixtures": []}
    refs = reference_manifest()
    for index, (case_id, kind, bpm) in enumerate(RECIPES):
        pcm = pcm_for(case_id, kind, bpm)
        wav = wav_for(pcm)
        name = f"fixture_{index:03d}.wav"
        (wav_dir / name).write_bytes(wav)
        inputs["fixtures"].append({"index": index, "case_id": case_id,
                                   "cohort": "development" if index < 6 else "prospective",
                                   "file": name, "wav_sha256": sha256(wav),
                                   "pcm_sha256": normalized_float32_pcm_sha256(pcm)})
    return inputs, refs


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def input_header(inputs: dict) -> str:
    """Render only carrier-format/hash facts into the isolated SDK probe header."""
    rows = inputs["fixtures"]
    lines = ["#pragma once", "#include \"probe_fixture_contract.hpp\"",
             "#include <cstddef>", "#include <stdexcept>",
             "namespace smart_tempo::rhythm_v3_qualification {",
             f"inline constexpr std::size_t fixture_count = {len(rows)};",
             "inline rhythm_r8c::ProbeFixture fixture_spec(std::size_t index) {",
             "  static const rhythm_r8c::ProbeFixture fixtures[] = {"]
    for row in rows:
        # SDK channel_config_mono is channel_front_center (1 << 2).
        lines.append("    {{16000, 1, 384000, \"%s\", \"%s\"}, 4ull}," %
                     (row["wav_sha256"], row["pcm_sha256"]))
    lines.extend(["  };", "  if (index >= fixture_count) throw std::out_of_range(\"fixture index\");",
                  "  return fixtures[index];", "}", "}", ""])
    return "\n".join(lines)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path, nargs="?",
                   help="input corpus output directory; omit only for --post-run-references")
    p.add_argument("--header", type=Path,
                   help="optional generated input-only qualification_fixture_specs.hpp")
    p.add_argument("--post-run-references", type=Path,
                   help="write the frozen label manifest only after every native decode has completed")
    a = p.parse_args()
    if a.post_run_references is not None:
        if a.output is not None or a.header is not None:
            p.error("--post-run-references cannot be combined with input generation")
        write_json(a.post_run_references, reference_manifest())
        print(json.dumps({"reference_manifest_sha256": sha256(a.post_run_references.read_bytes()),
                          "label_phase": "post_run"}, sort_keys=True))
        return 0
    if a.output is None:
        p.error("input corpus output directory is required")
    inputs, _ = generate(a.output)
    write_json(a.output / "input_manifest.json", inputs)
    if a.header:
        a.header.parent.mkdir(parents=True, exist_ok=True)
        a.header.write_text(input_header(inputs), encoding="utf-8")
    print(json.dumps({"input_manifest_sha256": sha256((a.output / "input_manifest.json").read_bytes()),
                      "fixture_count": len(RECIPES), "frames_each": FRAMES,
                      "labels": "NOT_EMITTED"}, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

