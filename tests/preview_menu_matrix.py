"""Public synthetic menu qualification. No original product results or owner data.

The ten balanced manifests are frozen by the public input run 49112375607.
Only anonymous single-track WAVs reach the host. Read decisions only after
the full multi-selection has returned and the write guards have passed.
"""
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import sys
import wave

sys.path.insert(0, str(Path(__file__).resolve().parent / "v3_shadow"))
import music_matrix as matrix

PINS = (
    "d4cdb1b007a1153b15805f1f1e71ae6e2a659808ef62edcd9e42785ee4691dcb",
    "05e9e149c342a351514652c4a6ff418397503f611ae825e5686d6313d9948547",
    "0795b494f36dfd9f718aec65a4dbcc1ac36ed81ddec1db1f3ddcdb41ec6877e9",
    "547377133409758649378c2417dfc270215c4a68472bd2b9eac37c1eb6555535",
    "ba8773ca34a4cfc2f402559b9175beee4b476f6f4f0fbbd641e35cacd656dbc3",
    "2d184be31dc7b6d7259256fa5763aefcb1399260520f5255e57ae146dada988d",
    "fb44a47d94b7f195bc583fae608b6c51f5b9342fd2cef95231e6038fd027ce10",
    "ec10ce6831fc741dbe0bfd306d9fe598482b7e0a98e3bde890247eeedd94a366",
    "c4fc3e2ca1e8c9450da9830358d10df55884ec959b87d59cc26b9dceb5674cf5",
    "ddc89b1ebfd52326435429736d343fdf30ccc21850d896c0c1d823c168cddf33",
)
COUNT = 40
# Actual dual-architecture public synthetic capture, run 50170745569:
# 96a5bf478961c03a550f9e0830cd5bc2755a663bd2ae24b48c87df59b6db4ba6.
# Offline regression oracle only, never an analyzer input. A recovered case
# cannot compensate for losing an already qualified one.
QUALIFIED_HELD_CASES = frozenset((
    "m1_0207", "m1_0225", "m1_0236", "m1_0262",
    "m1_0266", "m1_0269", "m1_0500", "m1_0503",
    "m1_0544", "m1_0548", "m1_0555", "m1_0558",
    "m1_0570", "m1_0573", "m1_0577", "m1_0584",
    "m1_0585", "m1_0588", "m1_0592", "m1_0595",
    "m1_0596", "m1_0599",
))


def plan(shard):
    if type(shard) is not int or not 0 <= shard < 10:
        raise ValueError("matrix shard")
    cases = matrix.cases()
    return [cases[100*f + ((4*shard + j)*37) % 100] for f in range(10) for j in range(4)]


def path(root, shard, slot):
    return root / f"balanced-{shard}" / f"slot-{slot:02d}" / "synthetic-oracle" / "preview-input.wav"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest_pin(shard, rows):
    version = 2 if shard < 5 else 3
    manifest = dict(schema=f"smart_tempo_v3_music_shard_inputs_v{version}",
                    shard=shard, sample_rate=16000, channels=1, bits_per_sample=16,
                    frames=384000, fixture_count=COUNT, fixtures=rows)
    # Reproduce the pinned Windows manifest serialization in memory.
    data = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").replace("\n", "\r\n")
    if len(rows) != COUNT or digest(data.encode("ascii")) != PINS[shard]:
        raise ValueError(f"public input identity mismatch in shard {shard}")


def inputs(root, shard, create):
    rows = []
    for slot, case in enumerate(plan(shard)):
        wav = path(root, shard, slot)
        if create:
            wav.parent.mkdir(parents=True, exist_ok=False)
            with wave.open(str(wav), "wb") as w:
                w.setparams((1, 2, 16000, 384000, "NONE", "not compressed"))
                w.writeframes(matrix.render(case))
        data = wav.read_bytes()
        with wave.open(io.BytesIO(data), "rb") as w:
            if w.getparams()[:4] != (1, 2, 16000, 384000):
                raise ValueError("public WAV geometry")
            pcm = w.readframes(384000)
        # Bind the actual file bytes, PCM16 and normalized float input separately.
        samples = memoryview(pcm).cast("h")
        if sys.byteorder != "little" or len(samples) != 384000:
            raise ValueError("public PCM extent or byte order")
        normalized = struct.pack("<384000f", *(s / 32768. for s in samples))
        index = 12 + COUNT * shard + slot
        rows.append(dict(index=index, case_id=case[0], file=f"fixture_{index:03d}.wav",
                         wav_sha256=digest(data), pcm_sha256=digest(normalized),
                         pcm16_sha256=digest(pcm)))
    manifest_pin(shard, rows)
    return rows


SCALAR = re.compile(r"V3 (?:baseline preview|preview \| (?:metric_phase|section|strict_pulse|grid_promote|pause_consensus|syncopated_clock))"
                    r" \| view ([0-7]) \| source ([1-9][0-9]*):([1-9][0-9]*)")
HOLD = re.compile(r"V3 (?:baseline preview \| hold (?:ambiguous|partial|insufficient|variable)"
                  r" \| reason (?:base_unchanged|recovery_conflict|spectral_cover_grid_conflict|"
                  r"coexisting_noninteger_pulses|unresolved_metric_hierarchy)|preview \| hold "
                  r"(?:cross_band_layers|alternating_bands|restart_tempo_change|transition_veto|"
                  r"grid_veto|sparse_octave_conflict|simultaneous_roles|pause_octave_conflict|"
                  r"density_transition_veto))")
LAYERS = re.compile(r"V3 preview \| layers 32769:([1-9][0-9]*) 32769:([1-9][0-9]*)"
                    r" \| bpm ([1-9][0-9]{1,2}\.[0-9]{2}) ([1-9][0-9]{1,2}\.[0-9]{2})")


def decision(row, slot):
    if (set(row) != {"index", "bpm", "write_suppressed", "method"} or
            row["index"] != str(slot) or row["write_suppressed"] != "1" or
            not re.fullmatch(r"[0-9]+\.[0-9]{6}", row["bpm"])):
        raise ValueError("result index, number or suppression")
    bpm, method = float(row["bpm"]), row["method"]
    if bpm == 0:
        layers = LAYERS.fullmatch(method)
        if not (HOLD.fullmatch(method) or
                (layers and layers[1] != layers[2] and layers[3] != layers[4] and
                 all(30 <= float(layers[i]) <= 360 for i in (3, 4)))):
            raise ValueError("input refusal, failed analysis or invalid layers")
        return None
    source = SCALAR.fullmatch(method)
    if not source or not 30 <= bpm <= 360 or int(source[2]) != 1 + 8192*int(source[1]):
        raise ValueError("missing or unrelated measured source")
    if method.startswith(("V3 preview | pause_consensus |", "V3 preview | syncopated_clock |")) and source[1] != "4":
        raise ValueError("clock consensus must retain its raw source")
    return bpm


def score_public(receipts, *, preserve_qualified=False):
    """Score only after host exit. Never give either tempo to the component."""
    plan_rows = [case for shard in range(10) for case in plan(shard)]
    if len(receipts) != len(plan_rows):
        raise ValueError("incomplete public comparison")
    correct = held = paired = no_tempo = 0
    held_cases = set()
    for i, (record, case) in enumerate(zip(receipts, plan_rows)):
        shard, slot, cid, _, bpm, method = record
        if (shard, slot) != divmod(i, COUNT) or cid != case[0]:
            raise ValueError("public comparison order")
        refs = sorted(matrix.reference(case))
        pair = LAYERS.fullmatch(method)
        if pair:
            values = sorted(float(pair[j]) for j in (3, 4))
            if (bpm is not None or len(refs) != 2 or
                    any(abs(x - y) > matrix.TOLERANCE for x, y in zip(values, refs))):
                raise ValueError("incorrect simultaneous pulse decision")
            paired += 1
        elif bpm is not None:
            if len(refs) != 1 or abs(bpm - refs[0]) > matrix.TOLERANCE:
                raise ValueError("wrong or unsafe single tempo")
            correct += 1
        elif len(refs) == 1:
            held += 1
            held_cases.add(cid)
        elif not refs:
            no_tempo += 1
        else:
            raise ValueError("lost simultaneous pulses")
    # Preserve the independently qualified 215/240 native coverage (run 50127769564).
    # An all-Hold implementation must not pass a no-wrong-tempo check.
    if correct + held != 240 or correct < 215 or paired != 80 or no_tempo != 80:
        raise ValueError(f"public preview coverage regression: correct={correct}, held={held}, "
                         f"paired={paired}, no_tempo={no_tempo}")
    if preserve_qualified and (held_cases - QUALIFIED_HELD_CASES or correct < 218):
        raise ValueError("native previously qualified case lost: " +
                         ", ".join(sorted(held_cases - QUALIFIED_HELD_CASES)))
    return dict(correct=correct, held=held, both_layers=paired, no_tempo=no_tempo)


def audit(root, arch):
    if arch not in ("Win32", "x64"):
        raise ValueError("native architecture")
    receipts = []
    for shard in range(10):
        fixtures = inputs(root, shard, False)
        with open(str(path(root, shard, 0)) + ".v3-preview.csv", newline="", encoding="ascii") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != ["index", "bpm", "write_suppressed", "method"]:
                raise ValueError("unexpected native result schema")
            rows = list(reader)
        if len(rows) != COUNT:
            raise ValueError("incomplete menu group")
        for slot, (row, fixture) in enumerate(zip(rows, fixtures)):
            bpm = decision(row, slot)
            receipts.append([shard, slot, fixture["case_id"], fixture["pcm16_sha256"], bpm, row["method"]])
    if len(receipts) != 400 or any(len({r[i] for r in receipts}) != 400 for i in (2, 3)):
        raise ValueError("duplicate or missing case or audio")
    # Retain all measured outputs for diagnosis even if scoring fails.
    for item in receipts:
        print("V3_MENU_CAPTURE_" + arch + "=" + json.dumps(item, separators=(",", ":")))
    fingerprint = digest(json.dumps(receipts, separators=(",", ":")).encode("ascii"))
    print(f"V3_MENU_COMPLETE_{arch}=400;SHA256={fingerprint}")
    print("V3_MENU_PUBLIC_" + arch + "=" + json.dumps(score_public(receipts, preserve_qualified=True), sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "prepare":
        for i in range(10):
            inputs(Path(sys.argv[2]), i, True)
    elif len(sys.argv) == 4 and sys.argv[1] == "audit":
        audit(Path(sys.argv[2]), sys.argv[3])
    else:
        raise SystemExit("expected prepare ROOT or audit ROOT ARCH")
