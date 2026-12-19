from array import array
import math
import sys


def floor_from_rms(rms, rate, hop):
    """Independent bounded acoustic window replay; no inferred beat/event."""
    from statistics import median
    if not 8000 <= rate <= 192000 or hop != rate // 200:
        raise ValueError("floor geometry")
    if any(not math.isfinite(x) or x < 0 for x in rms):
        raise ValueError("floor RMS")
    width = (2 * rate + hop - 1) // hop
    margin = (3 * rate + hop - 1) // hop
    stride = max(1, rate // (10 * hop))
    separation = (2 * int(.045 * rate)) // hop
    def reference(a, b):
        chosen = []
        peaks = []
        for _ in range(3):
            eligible = (i for i in range(a, b) if rms[i] > 1e-12 and
                        all(abs(i-j) > separation for j in chosen))
            i = max(eligible, key=lambda j: (rms[j], -j), default=None)
            if i is None:
                return 0.
            chosen.append(i)
            peaks.append(rms[i])
        return peaks[1]
    for i in range(margin, len(rms) - margin - width + 1, stride):
        window = rms[i:i+width]
        peak, center = max(window), median(window)
        mad = median(abs(x-center) for x in window)
        if peak > center + 8*mad + 1e-12:
            continue
        end = i+width
        left, right = reference(i-width, i), reference(end, end+width)
        if min(left, right) > 1e-12 and peak <= .1*min(left, right):
            return (i, end, peak, center, mad, left, right)
    return None


def replay_floor(pcm, rate, frames):
    """Use complete original PCM16 windows, exact integer sum of squares."""
    if not 8000 <= rate <= 192000 or len(pcm) != 2*frames:
        raise ValueError("floor PCM extent")
    n = 256
    while n < .025*rate:
        n *= 2
    hop = rate//200
    if frames < n:
        return None
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    total = sum(x*x for x in samples[:n])
    rms = [math.sqrt(total/n)/32768]
    for start in range(hop, frames-n+1, hop):
        total -= sum(x*x for x in samples[start-hop:start])
        total += sum(x*x for x in samples[start+n-hop:start+n])
        rms.append(math.sqrt(total/n)/32768)
    return floor_from_rms(rms, rate, hop)


def admit_floor(line, pcm, events, rate, frames, eligible):
    """Verify optional research evidence independently; never authorize BPM."""
    if not eligible:
        if line != "FLOOR_WITNESS SKIP":
            raise ValueError("ineligible floor receipt")
        return None
    expected = replay_floor(pcm, rate, frames)
    if expected is None:
        if line != "FLOOR_WITNESS NONE":
            raise ValueError("false floor witness")
        return None
    fields = line.split()
    if len(fields) != 10 or fields[:2] != ["FLOOR_WITNESS", "FOUND"]:
        raise ValueError("missing floor witness")
    begin, end = map(int, fields[2:4])
    values = tuple(map(float, fields[4:9]))
    if (begin, end) != expected[:2] or any(not math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-12)
                                         for x,y in zip(values,expected[2:])):
        raise ValueError("floor PCM mismatch")
    n = 256
    while n < .025*rate:
        n *= 2
    lo, hi = n//2 + begin*(rate//200), n//2 + end*(rate//200)
    residual = sum(lo <= t < hi for t in events)
    if int(fields[9]) != residual:
        raise ValueError("floor residual event inventory")
    return dict(begin=lo, end=hi, peak=values[0], median=values[1], mad=values[2],
                left=values[3], right=values[4], residual_events=residual)
