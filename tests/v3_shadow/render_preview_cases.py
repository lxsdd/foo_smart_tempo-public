"""Emit anonymous, sealed public PCM fixtures for the real preview menu only."""
import hashlib
import math
from pathlib import Path
import struct
import sys
import wave

import music_matrix as original
import music_prospective_matrix as prospective
from music_pause_conflict import mute
from music_role_controls import ACCENT_CASES, accent_pcm
from music_frontend_trial import displaced_compound_pcm

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from generate_synthetic_bpm_reference import event_times

pins = (
    (original, 0, "41c101743d35b44d337c51c2c20a9979fcee5b269dae293c25946d2422040945"),
    (original, 211, "0a7e98ab9eb025c412168a19e90351f82eedf87dae786b983ecbdfc1609193bf"),
    (original, 218, "4a16066b2121094dec14cce7aad39a66310dcd4e14357f3c1f29a776a94ec470"),
    (original, 507, "96218bc27c58ef6307afc292e89424fb7b5bb660bf898300b04deb6e7438a293"),
    (original, 600, "e80c8a5722404c59833e78b4099398407082383d0542869e3f0a858c7a1d8603"),
    (original, 800, "18820759a4da02925d53abe53830efc092a28e69edb346c068d6766be9c869b2"),
    (prospective, 180, "b0b221d7b7cf57e617b625c82f297c98d0146738b6f61364360662659b67138d"),
    (prospective, 204, "0e4055de442dd92095707dc883115726ad46277ee6e44a3bf835defa57c37061"),
    (original, 500, "57edcf1a9b1e860523a27a8c8b9ed187eb093e8561408d5a557690b056bbd859"),
)

stereo = (
    (44100, 128, "e4c895421059910d1514c16d09bbac30f273010c58feb7dae9e12e8641e2ff9b"),
    (48000, 175, "f8dd15dd500a12afd7fa5e4a9ed5a75c22fb9c9124f566c6112a2720ad926b52"),
)


# Stress controls use the exact pre-existing mute transforms, including a
# regular offbeat control on which the old spectral rule was too broad.
gaps = (
    (original, 502, False, "153f0572e6420b484b4c9e493fa03907f0b0b95aaed02af0d6b9003f5e00b7e0"),
    (original, 631, True, "fae1473bd7156dccb43f2c1ead961dedb47aff1beffdfe8fb50d1854c95eb7f5"),
    (prospective, 250, True, "b94a2b05f27fbb2ae8777f6636ce028643959d98df21a6251083e03749fd33b4"),
    (original, 50, True, "7fc09eca30a63da185e4797f3880daddc00f2537b31878c259cf6b8551ba7078"),
    (original, 611, True, "ae29c44b70675e9777a6a89e8966c95ab952b92e05a81c8168bb0ef8e72ecc21"),
    (original, 731, True, "1910b658c1158bbe5adc8395fc702e15772420ad1824430ec68a4ccda4303824"),
)


# Same anonymous stereo source as above, extended to song length so a
# coarse lag error can accumulate at both input sample rates.
continuous = (
    (44100, 123, "2c0e302cab6bf8116348cbdd59bea6125746447d27c5e66affac9b95044fc2f1"),
    (48000, 136, "cc5da9ff98627d7c4a2f5e2c3764e0ec43501edf5fa37b693433b4d8ae20f621"),
    (44100, 157, "9ca3d7fb4239eae27326d49fd5322e577dd41b0fce8df5503e03f7a960d1cc93"),
)


def stereo_pcm(rate, tempo, seconds=37):
    data = bytearray(rate * seconds * 4)
    width = round(.0075 * rate)
    for t in event_times(tempo, "regular", seconds):
        start = round(t * rate)
        for i in range(width):
            value = int(19000 * (1 - i / width) * math.sin(2 * math.pi * 910 * i / rate))
            struct.pack_into("<hh", data, (start + i) * 4, value, value // 2)
    return data


# Restart the attacks at a fresh phase after the interruption. The lead
# section can be shorter than the final one and have its own rate.
def restart_pcm(first, second, seconds, gap, pos):
    rate = 16000
    data = bytearray(round(seconds * rate) * 2)
    width = round(.048 * rate)
    for begin, end, tempo in ((0, seconds * pos - gap / 2, first), (seconds * pos + gap / 2, seconds, second)):
        n = 0
        while begin + .242 + n * 60 / tempo < end:
            start = round(rate * (begin + .242 + n * 60 / tempo))
            gain = .42 if n % 4 == 0 else .30
            for i in range(min(width, round(rate * end) - start)):
                value = round(32767 * gain * math.exp(-5 * i / width) * math.sin(2 * math.pi * 91 * i / rate))
                struct.pack_into("<h", data, 2 * (start + i), value)
            n += 1
    return data


def interrupted_pcm(tempo, seconds, mode):
    """Short isolated development controls with two phrases and offbeats."""
    from array import array
    from random import Random
    if mode not in ("change", "overlap", "noise") or sys.byteorder != "little":
        raise ValueError("unexpected phrase control")
    rate = 16000
    rng = Random(54013)
    mix = array("d", [0.]) * (rate * seconds)
    def attack(onset, gain, frequency, duration):
        start = round(rate * onset)
        for i in range(min(round(rate * duration), len(mix) - start)):
            mix[start+i] += gain * math.exp(-6 * i / (rate * duration)) * math.sin(2 * math.pi * frequency * i / rate)
    t = .205
    period = 60. / tempo
    cut = seconds * .45
    n = 0
    while t < seconds:
        at = t + rng.uniform(-.002, .002)
        attack(at, .61 if n % 4 == 0 else .34, 83, .054)
        attack(at + period * .5, .11, 1900, .021)
        t += period
        n += 1
        if mode == "change" and t > cut:
            period = 60. / (tempo + 1.)
    if mode == "overlap":
        onset = .265
        while onset < seconds:
            attack(onset, .25, 870, .045)
            onset += period * 4 / 3
    for i in range(round((cut - 1.6) * rate), round((cut + 1.6) * rate)):
        mix[i] = 0
    if mode == "noise":
        for i in range(len(mix)):
            mix[i] += rng.uniform(-.003, .003)
    return array("h", (round(32767 * v) for v in mix)).tobytes()


def write_case(folder, pcm, digest, channels, rate, frames):
    if len(pcm) != frames * channels * 2 or hashlib.sha256(pcm).hexdigest() != digest:
        raise ValueError("preview PCM identity")
    path = folder / "synthetic-oracle" / "preview-input.wav"
    path.parent.mkdir(parents=True, exist_ok=False)
    fmt = (channels, 2, rate, frames)
    with wave.open(str(path), "wb") as w:
        w.setparams((*fmt, "NONE", "not compressed"))
        w.writeframes(pcm)
    with wave.open(str(path), "rb") as w:
        if w.getparams()[:4] != fmt or w.readframes(frames) != pcm:
            raise ValueError("preview WAV readback")


def main(root):
    for i, (matrix, number, digest) in enumerate(pins):
        pcm = matrix.render(matrix.cases()[number])
        write_case(root / f"audio-{i}", pcm, digest, 1, 16000, 384000)
    for i, (rate, tempo, digest) in enumerate(stereo, len(pins)):
        folder = root / f"audio-{i}" / "Stück 1"
        write_case(folder, stereo_pcm(rate, tempo), digest, 2, rate, 37 * rate)
    for i, (matrix, number, muted, digest) in enumerate(gaps, len(pins) + len(stereo)):
        case = matrix.cases()[number]
        pcm = matrix.render(case)
        if muted:
            pcm = mute(pcm, case[3])
        write_case(root / f"audio-{i}", pcm, digest, 1, 16000, 384000)

    # Existing role controls. Preserve the true fast pulse alongside
    # the alternating weak subdivision and phase-shifted layer.
    roles = (
        (original.render(original.cases()[600], secondary_offset=.035),
         "fc827e36251ed87065b265c5c3f0657034b9e48f8114ebf9a203e775104e0d86"),
        (accent_pcm(*ACCENT_CASES[4][1:]),
         "70423460d0dfee1e4172c18d3399acc4e9c704624ea96ae41976094f6ba5698d"),
        (accent_pcm(*ACCENT_CASES[7][1:]),
         "25108e05971e239c4de9f86a8fb6e609ac76775d7170e6bff610344a34149601"),
    )
    for i, (pcm, digest) in enumerate(roles, len(pins) + len(stereo) + len(gaps)):
        write_case(root / f"audio-{i}", pcm, digest, 1, 16000, 384000)

    start = len(pins) + len(stereo) + len(gaps) + len(roles)
    for i, (rate, tempo, digest) in enumerate(continuous, start):
        write_case(root / f"audio-{i}", stereo_pcm(rate, tempo, 181), digest, 2, rate, 181 * rate)

    # The denser candidate alone doubles the section control. Exercise
    # final musical selection and exact source IDs at the real menu.
    metrical = (
        (77, "bc48435b04c70148290e398891f9927e76c10051c7fe7483eff4ff1884d14f4d"),
        (372, "7e1b8bcfbf8f741185650df87e250a88307d068f9e0ddff0824612072d750575"),
        (498, "3b794e52ced5e4e67b3bbf83eeb6847065a54f6d72b2a990b604e4e78b6b5d2d"),
    )
    for i, (number, digest) in enumerate(metrical, start + len(continuous)):
        pcm = original.render(original.cases()[number])
        write_case(root / f"audio-{i}", pcm, digest, 1, 16000, 384000)

    restarts = (
        ((102, 102, 39, 3.5, 0.5), "970b51572c11284582d2f3cfeec92260742c6f861354515f3a27049358969257"),
        ((83, 86.0, 32, 2.4, 0.33), "69d7a4fc6a12cef1b265378bde9151272d7dc3be2bb2e5268b24d4f5ed51b34a"),
        ((97, 100.0, 32, 2.4, 0.33), "de8837e7d2aa6637cfa2395d8b8733b7d84eb16e24d2b2d06788a75368e5fe1a"),
        ((97, 97, 38, 3.8, 0.57), "a7fbfdc77c2f1763e4253bb19357fd04d97a7ddf81ecc821d6789bfea130a01c"),
        ((103, 106.0, 32, 2.4, 0.33), "12f890d880d70835bb166af09916d90c32793003d58af5fc0dbda672abca0422"),
        ((179, 179, 32, 2.4, 0.33), "e6dd5b95c21b7962245a27423f7f06ad0ef7b666a7dba2888cdd38fd74b8e030"),
    )
    for i, (args, digest) in enumerate(restarts, start + len(continuous) + len(metrical)):
        write_case(root / f"audio-{i}", restart_pcm(*args), digest, 1, 16000, args[2] * 16000)

    # Real menu regressions for a competing rhythm with offbeats, two
    # small tempo changes, and noisy alternating vs stable pulse controls.
    phrases = (
        ((89, 43, "overlap"), "f64cafe095f8fc61aedb77c0ee27dbf437dccea3cdd5c4098a584af40e253aca"),
        ((116, 43, "change"), "29f7e1f24899f7887f5adb34ccdf6ac05ea3b595bee754dbc10e364df7a2c658"),
        ((162, 30, "change"), "5e2bb9d8aa64a9dc1a853fa825301299a299ffc22e0d228e36ee6768a25bc347"),
        ((108, 30, "noise"), "b910f2fe48cf5d81196d2344006e4757242c7711d77f96063b65b698b8f52ac1"),
        ((76, 30, "noise"), "5f05e84d685384ca4cea73ab8c34ef775591b49b9c1b4fb4ac0fa4957754b82b"),
    )
    first = start + len(continuous) + len(metrical) + len(restarts)
    for i, (args, digest) in enumerate(phrases, first):
        write_case(root / f"audio-{i}", interrupted_pcm(*args), digest, 1, 16000, args[1] * 16000)

    single, mixed = displaced_compound_pcm()
    write_case(root / "audio-37", mixed, "b6a02a5f31f2e75a50bf5d6bd80dce41af67595a0910560345899a8ce50b6450", 1, 16000, 384000)
    write_case(root / "audio-38", single, "0f14467feab7d76bd11e9cae4e5a4efeabf8e6f7e546e4fb97694e68c0bd5485", 1, 16000, 384000)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
