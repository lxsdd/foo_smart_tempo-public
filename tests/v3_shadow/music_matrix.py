#!/usr/bin/env python3
"""Frozen public synthetic development matrix v1; not native or private music.
The C++ child receives only 24 seconds of mono PCM16LE on stdin.
"""
import argparse
from array import array
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile

RATE = 16000
FRAMES = RATE * 24
SEED = 0x53544D31
TEMPI = (72, 82, 92, 102, 112, 122, 132, 144, 156, 168)
FAMILIES = ("straight", "swing", "syncopation", "meter5", "meter7",
            "breaks", "poly32", "poly43", "tempo_change", "aperiodic")
TOLERANCE = 0.2
ROOT = Path(__file__).resolve().parent

def cases():
    return [(f"m1_{i:04d}", family, bpm, v)
            for i, (family, bpm, v) in enumerate(
                (f, b, v) for f in FAMILIES for b in TEMPI for v in range(10))]

def reference(case):
    _, family, bpm, _ = case
    if family in ("aperiodic", "tempo_change"):
        return ()
    if family == "poly32":
        return (bpm, bpm * 2 / 3)
    if family == "poly43":
        return (bpm, bpm * 3 / 4)
    return (bpm,)

def render(case,*,secondary_offset=None):
    cid, family, bpm, variation = case
    if secondary_offset is not None and (family not in ("poly32","poly43") or not math.isfinite(secondary_offset) or not 0<=secondary_offset<=.14):
        raise ValueError("secondary phase control")
    rng = random.Random(SEED ^ int(cid[3:]))
    buf = [0.] * FRAMES
    phase = 0.12 + variation * 0.013
    noise = (variation % 5) * 0.0015
    def transient(t, amp, hz, width, noisy=False):
        start = round(t * RATE)
        for j in range(width):
            at = start + j
            if 0 <= at < FRAMES:
                envelope = math.exp(-5 * j / width)
                carrier = rng.uniform(-1, 1) if noisy else math.sin(
                    2 * math.pi * hz * j / RATE + 0.35 * math.sin(j / 15))
                buf[at] += amp * envelope * carrier
    def beat(t, n, meter, period):
        if family == "breaks" and 8 <= t < 12:
            return
        gain = (0.65 + 0.05 * variation) * (1 if n % meter == 0 else .60)
        if family == "syncopation" and n % 4 == 2:
            t += period * .25
        transient(t, gain * .65, 72 + 9 * (variation % 3), 1100)
        if n % meter in (1, meter - 1):
            transient(t, gain * .40, 390, 650, True)
        if family not in ("poly32", "poly43"):
            off = period * (2/3 if family == "swing" else .5)
            transient(t + off, .07 + .015 * variation, 2300, 320, True)
        if variation >= 5 and n % 4 == 1:
            transient(t + period * .25, .06, 720, 180)
    if family == "aperiodic":
        t = phase
        while t < 24:
            transient(t, rng.uniform(.04, .5), rng.uniform(80, 2600),
                      rng.randint(200, 1100), bool(rng.randrange(2)))
            t += rng.uniform(.15, 1.7)
    else:
        meter = 5 if family == "meter5" else 7 if family == "meter7" else 4
        segments = [(0., 24., bpm)]
        if family == "tempo_change":
            segments = [(0., 12., bpm), (12., 24., bpm * (1.25 if variation % 2 == 0 else .8))]
        for start, end, rate in segments:
            period = 60 / rate
            n = 0
            while start + phase + n * period < end:
                t = start + phase + n * period
                jitter = rng.uniform(-.002, .002) * (variation % 3)
                beat(t + jitter, n, meter, period)
                n += 1
        if family in ("poly32", "poly43"):
            secondary = reference(case)[1]
            period = 60 / secondary
            n = 0
            origin=phase if secondary_offset is None else phase+secondary_offset
            while origin + n * period < 24:
                transient(origin + n * period, .14 + .035 * variation,
                          820 + 150 * (variation % 3), 750)
                n += 1
    if noise:
        pcm = array("h", (round(max(-.94, min(.94, x + rng.uniform(-noise, noise))) * 32767)
                          for x in buf))
    else:
        pcm = array("h", (round(max(-.94, min(.94, x)) * 32767) for x in buf))
    if pcm.itemsize != 2:
        raise RuntimeError("PCM16 unavailable")
    if sys.byteorder != "little":
        pcm.byteswap()
    return pcm.tobytes()

def parse_receipt(output):
    lines = output.splitlines()
    if len(lines) < 2 or lines[-1] != f"COMPLETE {FRAMES}":
        raise ValueError("missing complete PCM receipt")
    def source(fields):
        view, analysis, serial = map(int, fields[:3])
        bpm = float(fields[3])
        if not (0 <= view < 8 and analysis == 1 + 8192 * view and serial > 0
                and math.isfinite(bpm) and 30 <= bpm <= 360):
            raise ValueError("invalid measured source")
        return (view, analysis, serial), bpm
    head = lines[0].split()
    if len(head) == 6 and head[0] == "SELECT":
        identity, bpm = source(head[1:5])
        reason = head[5]
    elif len(head) == 2 and head[0] == "HOLD":
        identity, bpm, reason = None, None, head[1]
    else:
        raise ValueError("invalid terminal receipt")
    if not re.fullmatch(r"[a-z_]+", reason):
        raise ValueError("invalid reason")
    board = {}
    for line in lines[1:-1]:
        fields = line.split()
        if len(fields) != 5 or fields[0] != "CANDIDATE":
            raise ValueError("invalid candidate row")
        key, value = source(fields[1:])
        if key in board:
            raise ValueError("duplicate candidate identity")
        board[key] = value
    if identity is not None and board.get(identity) != bpm:
        raise ValueError("terminal source not on exact measured board")
    return bpm, reason, board

def outcome(case, receipt):
    bpm, reason, board = receipt
    refs = reference(case)
    match = lambda value: any(abs(value - x) <= TOLERANCE for x in refs)
    has_ref = bool(refs)
    recall = has_ref and any(match(x) for x in board.values())
    if not has_ref:
        result = "non_scalar_hold" if bpm is None else "non_scalar_accept"
    elif bpm is None:
        result = "held_candidate_present" if recall else "held_candidate_missing"
    elif match(bpm):
        result = "correct"
    else:
        result = "wrong_candidate_present" if recall else "wrong_candidate_missing"
    octave = bool(has_ref and bpm is not None and not match(bpm) and any(
        abs(bpm - 2*x) <= TOLERANCE or abs(bpm - x/2) <= TOLERANCE for x in refs))
    return {"case_id": case[0], "family": case[1], "bpm": bpm, "reason": reason,
            "result": result, "octave_error": octave, "candidates": len(board)}

def run_case(binary, case):
    pcm = render(case)
    if len(pcm) != FRAMES * 2:
        raise RuntimeError("render extent")
    child = subprocess.run([str(binary)], input=pcm, capture_output=True, timeout=90)
    if child.returncode or child.stderr:
        raise RuntimeError(f"{case[0]} analyzer failed: {child.returncode}: {child.stderr[-500:]!r}")
    result = outcome(case, parse_receipt(child.stdout.decode("ascii")))
    result["pcm_sha256"] = hashlib.sha256(pcm).hexdigest()
    return result

def summarize(rows, expected):
    if [r["case_id"] for r in rows] != [c[0] for c in expected]:
        raise ValueError("missing, reordered, or duplicate case")
    if len({r["pcm_sha256"] for r in rows}) != len(rows):
        raise ValueError("duplicate PCM")
    counts = defaultdict(Counter)
    for row in rows:
        counts[row["family"]][row["result"]] += 1
        counts[row["family"]]["cases"] += 1
        counts[row["family"]]["octave_errors"] += int(row["octave_error"])
    return {f: dict(v) for f, v in counts.items()}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cxx", default="g++")
    parser.add_argument("--jobs", type=int, choices=(1, 2, 3, 4), default=2)
    parser.add_argument("--smoke", action="store_true", help="one case per family; never full")
    args = parser.parse_args()
    expected = cases()
    if args.smoke:
        expected = [c for c in expected if int(c[0][3:]) % 100 == 0]
    with tempfile.TemporaryDirectory(prefix="st-v3-matrix-") as work:
        binary = Path(work) / "analyzer"
        subprocess.run([args.cxx, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Wpedantic",
                        "-Werror", str(ROOT / "music_matrix_analyzer.cpp"), "-o", str(binary)],
                       check=True, timeout=300)
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            rows = list(pool.map(lambda c: run_case(binary, c), expected))
    report = summarize(rows, expected)
    for row in rows:
        print(json.dumps(row, sort_keys=True, allow_nan=False))
    digest = hashlib.sha256("\n".join(r["pcm_sha256"] for r in rows).encode("ascii")).hexdigest()
    print(json.dumps({"schema": "v3_public_music_matrix_v1",
                      "scope": "SMOKE" if args.smoke else "FULL_PORTABLE_DEVELOPMENT",
                      "cases": len(rows), "pcm_manifest_sha256": digest, "by_family": report,
                      "native": "NOT_RUN", "legacy": "NOT_RUN", "musical_acceptance": "NOT_ATTESTED"},
                     sort_keys=True, allow_nan=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
