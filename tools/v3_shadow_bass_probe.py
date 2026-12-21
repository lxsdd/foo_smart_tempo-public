# Shadow-only excerpt from tests/v3_shadow/music_terminal_composition.py @ 8d15f6e420aeb66d6e654783d486948caf29f0a6
import math
from music_terminal_composition import independent_compound_clock


def contrasting_decay(rows):
    """Require majority joint separation, not a single large transient."""
    for stride in (3, 5):
        for phase in range(stride):
            def separated(late):
                hits = [(s, e) for n,h,s,e in rows if h == late and n%stride == phase]
                rest = [(s, e) for n,h,s,e in rows if h == late and n%stride != phase]
                if len(hits) < 3 or len(rest) < 6:
                    return False
                return 2*sum(all(s > x and e > y for x,y in rest)
                             for s,e in hits) > len(hits)
            if separated(False) and separated(True):
                return True
    return False


def recurring_tonal_tail(samples, rate, beats, period, *, trace=None):
    """Shadow: look past masking attacks for phase-specific pitched decay."""
    from statistics import median
    if not beats:
        return False
    hop = round(.002*rate)
    decay = []
    rows = []
    for a,b in zip(beats, beats[1:]):
        if abs(b-a-period) > .05*period:
            continue
        mid = round((a+b)/2)
        if mid < 11*hop or mid+26*hop >= len(samples):
            continue
        def energy(i):
            return sum((samples[j]-samples[j-1])**2 for j in range(i,i+hop))
        onset = max(range(mid-10*hop, mid+10*hop, hop), key=energy)
        # Pitch should survive the broadband attack, not just dominate
        # a single high-energy onset frame.
        start = onset+6*hop
        tail = [samples[j]-samples[j-1] for j in range(start,start+6*hop)]
        norm = sum(x*x for x in tail)
        lag, score = 0, 0.
        if onset >= 13*hop and norm > 6*energy(onset-12*hop):
            score, lag = max((sum(x*y for x,y in zip(tail,tail[d:]))/norm,d)
                             for d in range(4,hop+1))
        decay.append((round((a-beats[0])/period), mid >= len(samples)//2, score, norm))
        if trace is not None:
            trace.append((round((a-beats[0])/period), int(mid >= len(samples)//2),
                          onset, round(score, 3), lag, round(norm),
                          energy(onset-12*hop) if onset >= 13*hop else None))
        rows.append((round((a-beats[0])/period), mid >= len(samples)//2, score, lag))
    # Masking attenuates absolute correlation and can move the maximizing
    # lag between harmonics. Compare the joint rank of correlation and
    # tail energy to other roles, independently on each side of the break.
    if contrasting_decay(decay):
        return True
    for stride in (3,5):
        for phase in range(stride):
            for pitch in {d for n,h,s,d in rows if n%stride == phase and s > .6}:
                def coherent(late):
                    hit = [s if abs(pitch-d)<=1 else 0 for n,h,s,d in rows
                           if h == late and n%stride == phase]
                    rest = [s for n,h,s,d in rows if h == late and n%stride != phase]
                    return (len(hit)>=2 and len(rest)>=4 and
                            median(hit) > .6 and median(rest) < .4)
                if coherent(False) and coherent(True):
                    return True
    return False


def masked_subdivision_tone(samples, rate, beats, period):
    """Shadow: distinguish recurrent narrow-band overlays from uniform hats."""
    from statistics import median
    if not beats or period <= 0:
        return False
    width = round(.012*rate)
    # A direct short DFT on the attack only. Ignore bass and DC.
    kernels = [tuple(complex(math.cos(math.tau*k*j/width),
                             math.sin(math.tau*k*j/width)) for j in range(width))
               for k in range(math.ceil(500*width/rate), width//2)]
    rows = []
    for a, b in zip(beats, beats[1:]):
        if abs(b-a-period) > .05*period:
            continue
        mid = round((a+b)/2)
        radius = round(.02*rate)
        if mid-radius < 1 or mid+radius+width >= len(samples):
            continue
        # Align to the leading edge, not the predicted sample.
        diff = [samples[j]-samples[j-1] for j in range(mid-radius, mid+radius+width)]
        step = max(1, round(.002*rate))
        pos = max(range(0, 2*radius, step),
                  key=lambda j: sum(v*v for v in diff[j:j+step]))
        block = diff[pos:pos+width]
        norm = sum(v*v for v in block)
        if not norm:
            continue
        powers = [abs(sum(v*w for v,w in zip(block, kernel)))**2
                  for kernel in kernels]
        peak = max(range(len(powers)), key=powers.__getitem__)
        share = 2*sum(powers[max(0,peak-1):peak+2])/(width*norm)
        rows.append((round((a-beats[0])/period), mid >= len(samples)//2, peak, share))
    for stride in (3, 5):
        for phase in range(stride):
            for band in {k for n,_,k,s in rows if n%stride == phase and s >= .2}:
                def repeats(late):
                    hit = [s if abs(k-band) <= 1 else 0 for n,h,k,s in rows
                           if h == late and n%stride == phase]
                    rest = [s if abs(k-band) <= 1 else 0 for n,h,k,s in rows
                            if h == late and n%stride != phase]
                    return (len(hit) >= 2 and len(rest) >= 4 and
                            median(hit) >= max(.2, 2*median(rest)))
                if repeats(False) and repeats(True):
                    return True
    return False


def persistent_high_attacks(pcm, rate, beats, period):
    """Shadow: compare offbeat timbre against its own recurring role, not absolute decay."""
    from array import array
    from statistics import median
    import sys
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    hop = rate // 500
    power = [sum((samples[i]-2*samples[i-1]+samples[i-2])**2
                 for i in range(max(2, start), start+hop))
             for start in range(0, len(samples)-hop+1, hop)]
    floor = median(power)
    peak_power = max(power, default=0)
    # Shadow ablation: a repeated off-grid phase alone can be a regular
    # embellishment. Require an actual fractional-lag pair in each half.
    # First differences retain pitched attacks under broadband noise.
    if beats and period > 0:
        edge = [sum((samples[j]-samples[j-1])**2
                    for j in range(max(1, i*hop), (i+1)*hop))
                for i in range(len(power))]
        half_grid = period / (2*hop)
        origin = beats[0]/hop
        attacks = [[], []]
        for i in range(8, len(edge)-5):
            phase = (i-origin) % half_grid
            if min(phase, half_grid-phase) <= max(10, .12*half_grid):
                continue
            if edge[i] != max(edge[i-5:i+6]):
                continue
            if sum(edge[i:i+4]) <= 4*max(1, sum(edge[i-8:i-4])):
                continue
            attacks[int(2*i >= len(edge))].append(i)
        from bisect import bisect_left
        for stride in (3, 5):
            def paired(rows):
                for i in rows:
                    target = i+stride*half_grid
                    j = bisect_left(rows, target-5)
                    if j < len(rows) and rows[j] <= target+5:
                        return True
                return False
            if all(paired(rows) for rows in attacks):
                return True
    # Search for phase-coherent upper-band waveforms even when the attack
    # falls outside both beat roles. Require repetition at a fractional
    # lag within each half, not just a single coincident transient.
    for factor in (1.5, 2.5):
        lag = round(period*factor)
        width = 8*hop
        votes = [0, 0]
        last = -width
        for i in range(4, len(power)-10):
            start = (i-2)*hop
            end = start+lag+width+hop
            if end >= len(samples) or start-last < period*.4:
                continue
            if power[i] <= max(25*floor, .003*peak_power) or power[i] != max(power[i-3:i+4]):
                continue
            if start < len(samples)//2 <= end:
                continue
            def high(t):
                return [samples[j]-2*samples[j-1]+samples[j-2] for j in range(t,t+width)]
            u = high(start)
            norm = sum(x*x for x in u)
            if not norm:
                continue
            for delta in range(-2,3):
                v = high(start+lag+delta)
                other = sum(x*x for x in v)
                if other and sum(x*y for x,y in zip(u,v)) > .8*math.sqrt(norm*other):
                    votes[int(2*start >= len(samples))] += 1
                    last = start
                    break
            if min(votes) >= 2:
                return True
    tails = []
    for a, b in zip(beats, beats[1:]):
        if abs(b-a-period) > .05*period:
            continue
        mid = round((a+b)/(2*hop))
        if mid < 20 or mid+25 >= len(power):
            continue
        peak = max(range(mid-12,mid+13), key=power.__getitem__)
        if power[peak] <= 16*floor:
            continue
        tails.append((mid, sum(max(0,v-floor) for v in power[peak+4:peak+14])))
    if len(tails) < 8:
        return True
    typical = median(v for _,v in tails)
    threshold = max(4*typical, 20*floor)
    # A recurrent second timbre must persist on both sides of the excerpt.
    if all(any(v > threshold and (2*t >= len(power)) == late for t,v in tails)
               for late in (False, True)):
        return True
    # Compare phase classes within the same metrical role; require repeatable
    # excess at the same phase before and after the interruption.
    for role in (beats, [(a+b)/2 for a,b in zip(beats, beats[1:])
                         if abs(b-a-period) < .05*period]):
        rows = []
        for t in role:
            i = round(t/hop)
            if i < 16 or i+24 >= len(power):
                continue
            index = round((t-role[0])/period)
            rows.append((index, 2*t >= len(samples), sum(power[i-12:i+21])))
        # A tonal overlay can be buried under much louder random attacks.
        # Test short-time periodicity within subdivisions, not total energy.
        if role is not beats:
            tonal = []
            for t in role:
                i = round(t/hop)
                if i < 16 or i+24 >= len(power):
                    continue
                onset = max(range(i-12,i+13), key=power.__getitem__)
                strength = 0.
                for j in range(onset, onset+8, 2):
                    if sum(power[j:j+4]) <= 4*floor*4:
                        continue
                    u = [samples[k]-samples[k-1] for k in range(j*hop,(j+4)*hop)]
                    norm = sum(x*x for x in u)
                    if norm:
                        strength = max(strength, max(
                            sum(x*y for x,y in zip(u,u[d:]))/norm
                            for d in range(4, min(hop, len(u)//4))))
                tonal.append((round((t-role[0])/period), 2*t >= len(samples), strength))
            for stride in (3, 5):
                for phase in range(stride):
                    def tonal_role(late):
                        hits = [v for k,h,v in tonal if h == late and k%stride == phase]
                        rest = [v for k,h,v in tonal if h == late and k%stride != phase]
                        return (len(hits) >= 2 and len(rest) >= 4 and
                                median(hits) > .6 and median(rest) < .4)
                    if tonal_role(False) and tonal_role(True):
                        return True
        # Subdivisions need not inherit alternating kick/snare roles.
        if role is not beats:
            for stride in (3, 5):
                for phase in range(stride):
                    def repeated(late):
                        hits = [v for k,h,v in rows if h == late and k%stride == phase]
                        rest = [v for k,h,v in rows if h == late and k%stride != phase]
                        return (len(hits) >= 2 and len(rest) >= 4 and
                                median(hits) > 2*max(median(rest), 33*floor))
                    if repeated(False) and repeated(True):
                        return True
        # A competing clock must lift the same phase against same-role
        # controls, without contaminating its baseline with that phase.
        for stride in (3, 5):
            for phase in range(stride):
                ratios = [[], []]
                for parity in (0, 1):
                    rest = [v for k,h,v in rows if k%2 == parity and k%stride != phase]
                    if len(rest) < 3:
                        continue
                    baseline = max(1., 33*floor, median(rest))
                    for k,h,v in rows:
                        if k%2 == parity and k%stride == phase:
                            ratios[int(h)].append(v/baseline)
                if all(len(group) >= 2 and median(group) > 2 for group in ratios):
                    return True
    return (masked_subdivision_tone(samples, rate, beats, period) or
            recurring_tonal_tail(samples, rate, beats, period))


def clock_provenance(board, matches, key, rate, extent, *, detailed=False):
    """Describe every veto witness. Never change its vote or select a pulse."""
    from bisect import bisect_left
    beat = matches[key]
    period = rate * 60 / board[key]
    tol = min(.02 * rate, .08 * period)
    mids = sorted((a+b)/2 for a, b in zip(beat, beat[1:])
                  if abs(b-a-period) <= .05*period)
    def near(grid, t):
        i = bisect_left(grid, t-tol)
        return i < len(grid) and grid[i] <= t+tol
    witnesses = []
    for k in sorted(board):
        if k == key or not independent_compound_clock(
                {key: board[key], k: board[k]}, matches, key, rate, extent):
            continue
        halves = [[0]*(5 if detailed else 3) for _ in range(2)]
        for t in matches[k]:
            role = 0 if near(beat, t) else 1 if near(mids, t) else 2
            if detailed and role == 2:
                right = bisect_left(beat, t)
                if right == 0 or right == len(beat):
                    role = 3  # open edge, no bracketing primary events
                elif beat[right]-beat[right-1] >= 2*rate:
                    role = 4  # unobserved grid across a long interruption
            halves[int(t >= extent//2)][role] += 1
        witnesses.append((list(k), round(board[k]/board[key], 5), halves))
    return witnesses


def clock_class(witnesses):
    if any(len(h) == 5 for _, _, halves in witnesses for h in halves):
        if any(h[2] for _, _, halves in witnesses for h in halves):
            return "interior_outside"
        if any(h[4] for _, _, halves in witnesses for h in halves):
            return "gap_outside"
        if any(h[3] for _, _, halves in witnesses for h in halves):
            return "edge_outside"
    if not witnesses:
        return "none"
    if any(all(h[2] >= 2 for h in halves) for _, _, halves in witnesses):
        return "recurring_outside"
    if any(h[2] for _, _, halves in witnesses for h in halves):
        return "partial_outside"
    return "shared_subdivision" if any(h[1] for _, _, halves in witnesses
                                        for h in halves) else "shared_beat"


def bass_guards(bass, receipt, matches, events, rate, extent, pcm):
    """Shadow ablation only. Compare independent clock veto and local subdivisions."""
    from bisect import bisect_left
    board = receipt[0][0][2]
    key = tuple(bass["source"])
    beat = matches[key]
    period = rate * 60 / board[key]
    raw = events[4]
    # Require a measured subdivision between consecutive beats in both halves.
    # Do not impose a pulse count across a silent gap.
    halves = [[0, 0], [0, 0]]
    for a, b in zip(beat, beat[1:]):
        if abs(b-a-period) > .05 * period:
            continue
        mid = (a+b)/2
        half = halves[int(2*mid >= extent)]
        half[0] += 1
        tol = min(.02*rate, .08*period)
        i = bisect_left(raw, mid-tol)
        if i < len(raw) and raw[i] <= mid+tol:
            half[1] += 1
    return (bool(receipt[1][3]),
            independent_compound_clock(board, matches, key, rate, extent),
            all(n >= 4 and hits >= .8*n for n, hits in halves),
            persistent_high_attacks(pcm, rate, beat, period))
