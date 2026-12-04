#!/usr/bin/env python3
"""Deterministic, public PCM for original-host RAW selector coverage.

The fixtures carry no BPM oracle, private audio or network imports.
"""
from __future__ import annotations
import argparse
import math
from pathlib import Path
import struct
import wave

RATE = 16000
SECTION_SECONDS = 45
TEMPOS = (103.0, 127.0, 154.0, 181.0)
NAME = "raw_route_multitempo.wav"

READMISSION_NAME = "raw_route_readmission.wav"
READMISSION_SECONDS = 1700
WINDOW_SECONDS = 20
HOP_FRAMES = 256
# Window 24 of the default 50, spanning 20% through 80% in the host.
READMISSION_START_FRAME = round(READMISSION_SECONDS * RATE * (20 + 60 * 24 / 49) / 100)


def generate_readmission(path: Path) -> None:
    """Make one rhythmic window with a constant energy/derivative envelope.

    The measured MIR meter sees spectral changes. The auxiliary energy
    front end sees equal-energy hops with the same count of equal derivative
    steps. Silent windows elsewhere supply a low-support real decode case.
    Two hops of carrier on each edge keep sample-rounded seeks in the block.
    """
    amplitude = 8192
    carrier = [amplitude] * 8 + [-amplitude] * 8
    accent = ([amplitude] * 4 + [-amplitude] * 4 +
              [amplitude] * 12 + [-amplitude] * 12)
    carrier_hop = struct.pack("<256h", *(carrier * (HOP_FRAMES // len(carrier))))
    accent_hop = struct.pack("<256h", *(accent * (HOP_FRAMES // len(accent))))
    block_hops = WINDOW_SECONDS * RATE // HOP_FRAMES + 2
    accents = set()
    for beat in range(40):
        # Start at 2/5 s, then advance by 15/29 s. Round up to a hop.
        numerator = RATE * (58 + 75 * beat)
        denominator = 145 * HOP_FRAMES
        onset = (numerator + denominator - 1) // denominator
        if onset >= block_hops:
            break
        accents.update(range(onset, onset + 4))
    block = carrier_hop * 2 + b"".join(
        accent_hop if hop in accents else carrier_hop for hop in range(block_hops)
    )
    before = READMISSION_START_FRAME - 2 * HOP_FRAMES
    after = READMISSION_SECONDS * RATE - before - len(block) // 2
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, RATE, READMISSION_SECONDS * RATE, "NONE", "not compressed"))
        wav.writeframesraw(b"\0" * (2 * before))
        wav.writeframesraw(block)
        wav.writeframesraw(b"\0" * (2 * after))


def generate(path: Path) -> tuple[int, tuple[int, ...]]:
    total = RATE * SECTION_SECONDS * len(TEMPOS)
    samples = bytearray(total * 2)
    positions = []
    click_samples = 120
    for section, bpm in enumerate(TEMPOS):
        begin = section * SECTION_SECONDS
        end = begin + SECTION_SECONDS
        t = begin + 0.25
        while t < end - 0.025:
            pos = round(t * RATE)
            positions.append(pos)
            for j in range(min(click_samples, total - pos)):
                envelope = (click_samples - j) / click_samples
                value = int(19000 * envelope *
                            math.sin(2 * math.pi * 910 * j / RATE))
                struct.pack_into("<h", samples, (pos + j) * 2, value)
            t += 60.0 / bpm
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(samples)
    return total, tuple(positions)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--readmission", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        parser.error("output directory must be empty")
    if args.readmission:
        generate_readmission(output / READMISSION_NAME)
        print("SMART_TEMPO_RAW_ROUTE_READMISSION_SYNTHETIC_GENERATED=1")
        return
    total, positions = generate(output / NAME)
    if not positions or total != 2880000:
        parser.error("synthetic pulse generation failed")
    print("SMART_TEMPO_RAW_ROUTE_SYNTHETIC_GENERATED=1")
    print("SMART_TEMPO_RAW_ROUTE_NONSTATIONARY_NO_SINGLE_BPM=PASS")


if __name__ == "__main__":
    main()
