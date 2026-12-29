"""Post-decision shadow audit. A frame identity is (view, sample), not a sound."""
from bisect import bisect_left
from collections import Counter


def ledger_roles(key, bpm, witnesses, matches, events, rate, extent):
    raw = events[key[0]]
    beats = matches[key]
    period = rate * 60 / bpm
    tol = min(.02*rate, .08*period)
    if list(raw) != sorted(set(raw)) or not set(beats).issubset(raw):
        raise ValueError("ambiguous primary ledger")
    anchors = set(beats)
    mids = set()
    ambiguous = set()
    for a, b in zip(beats, beats[1:]):
        if abs(b-a-period) > .05*period:
            continue
        mid = (a+b)/2
        options = [v for v in raw if abs(v-mid) <= tol]
        if len(options) == 1:
            mids.add(options[0])
        else:
            ambiguous.update(options)
    grid = sorted(anchors | mids)
    seen = [set(), set()]
    rows = []
    for source, _, _ in witnesses:
        k = tuple(source)
        frames = matches[k]
        if not set(frames).issubset(events[k[0]]) or len(set(frames)) != len(frames):
            raise ValueError("unbound competing event")
        bins = [Counter(), Counter()]
        for t in frames:
            half = int(2*t >= extent)
            seen[half].add((k[0], t))
            i = bisect_left(grid, t-tol)
            near = i < len(grid) and grid[i] <= t+tol
            if k[0] != key[0]:
                role = "cross_near" if near else "cross_other"
            elif t in anchors:
                role = "same_beat"
            elif t in mids:
                role = "same_mid"
            elif t in ambiguous:
                role = "ambiguous_mid"
            else:
                role = "raw_near" if near else "raw_other"
            bins[half][role] += 1
        rows.append((source, list(map(dict, bins))))
    return dict(rows=rows, unique=list(map(len, seen)), measured_mids=len(mids))


def event_profile(ledger):
    if not ledger:
        return "absent"
    roles = {role for _, halves in ledger["rows"] for half in halves for role in half}
    if not roles:
        return "no_clock"
    return "+".join(sorted(roles))


def verify_pair(line, decision, strict):
    """Exact ordered identities, independently bound to the admitted strict pair."""
    words = line.split() if line else []
    if strict is None:
        if words != ["PREVIEW_PAIR", "NONE"]:
            raise ValueError("unexpected or missing terminal pair receipt")
        return None
    if (len(words) != 7 or words[0] != "PREVIEW_PAIR" or
            decision["source"] is not None or decision["bpm"] is not None or
            decision["route"] != "base"):
        raise ValueError("terminal pair scope")
    pair = tuple(((4, int(words[i]), int(words[i+1])), float(words[i+2])) for i in (1,4))
    if pair != strict or pair[0][0] == pair[1][0]:
        raise ValueError("terminal pair differs from measured witnesses")
    return pair


def transfer_scores(rows, minimum=2):
    """Cross-role replication, not a vote. Index in half beats, not event order.

    At odd strides, a distinct clock alternates beat and offbeat positions.
    Compare its timbre to *other phases of the same role* before comparing
    roles across disjoint halves. Score every rotation including placebos.
    """
    from statistics import median
    import math
    def contrasts(group, stride):
        # A leave-one-phase-out median makes both inactive phases of a
        # three-cycle negative. Multiplying two negatives then rewards
        # their shared absence. Use one robust centre per role and half,
        # weighting each rotation equally even around an interruption.
        bins = [[] for _ in range(stride)]
        for i,v in group:
            bins[i % stride].append(v)
        if min(map(len,bins)) < minimum:
            return None
        prototypes = [tuple(map(median,zip(*bucket))) for bucket in bins]
        center = tuple(map(median,zip(*prototypes)))
        return [tuple(x-y for x,y in zip(v,center)) for v in prototypes]

    groups = [[(i,v) for i,h,v in rows if h == late and i%2 == role]
              for late in (False,True) for role in (0,1)]
    scores = []
    for stride in (3,5):
        rotations = [contrasts(g,stride) for g in groups]
        if any(group is None for group in rotations):
            continue
        for phase,vectors in enumerate(zip(*rotations)):
            def dot(a,b):
                return math.fsum(x*y for x,y in zip(a,b))
            a,b,c,d = vectors
            scores.append((stride, phase, min(dot(a,d),dot(b,c)), min(dot(a,c),dot(b,d))))
    return scores


def fingerprints(pcm, frames, rate, bpm, envelope=None, level=None):
    """Normalized short-lag autocorrelation of the onset derivative, no pitch template."""
    from array import array
    import sys
    samples = array("h", pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    period = 60*rate/bpm
    hop = rate//500
    width = 8*hop
    rows = []
    # Only use individually bracketed intervals. Preserve skipped grid indices.
    for a,b in zip(frames,frames[1:]):
        if abs(b-a-period) > .05*period:
            continue
        n = round((a-frames[0])/period)
        for role,center in enumerate((a,(a+b)//2)):
            lo = center-10*hop
            hi = center+10*hop
            if (lo < 1 or hi+width > len(samples) or
                    lo < len(samples)//2 <= hi+width):
                continue
            delta = [samples[k]-samples[k-1] for k in range(lo,hi+width)]
            start = max(range(0,20*hop,hop),
                        key=lambda i: sum(x*x for x in delta[i:i+hop]))
            block = delta[start:start+width]
            norm = sum(x*x for x in block)
            if level is not None:
                # Preserve relative level across events. Within-role log
                # contrasts cancel common gain, unlike per-event normalization.
                import math
                if norm:
                    level.append((2*n+role,2*center>=len(samples),(math.log(norm),)))
            if envelope is not None:
                # Relative attack/decay, invariant to gain and polarity.
                # Preserve actual event indices even on silent positions.
                powers = [sum(x*x for x in block[i:i+hop])
                          for i in range(0,width,hop)]
                if norm:
                    envelope.append((2*n+role,2*center>=len(samples),
                                     tuple((p/norm)**.5 for p in powers)))
            if norm:
                v = tuple(sum(x*y for x,y in zip(block,block[j:]))/norm
                          for j in range(1,hop+1))
                rows.append((2*n+role, 2*center >= len(samples), v))
    return rows


def audit_roles(pcm, decision, pair, bass, matches, rate, stability=None, decay=None, level=None):
    """Shadow only. Audit scalars on their own grid even without a bass proposal."""
    if pair is not None:
        return ("layers",)
    if decision["source"] is not None:
        primary = decision
        kind = "scalar"
    elif bass and bass["proposed"]:
        primary = bass
        kind = "held"
    else:
        return ("no_grid",)
    key = tuple(primary["source"])
    shape = [] if decay is not None else None
    energy = [] if level is not None else None
    rows = fingerprints(pcm, matches[key], rate, primary["bpm"], shape, energy)
    if energy is not None:
        level.extend(delete_beat_check(energy,transfer_scores(energy)))
    if shape is not None:
        decay.extend(delete_beat_check(shape,transfer_scores(shape)))
    scores = transfer_scores(rows)
    if stability is not None:
        stability.extend(delete_beat_check(rows,scores))
    # Retain the full rotation inventory. No winner, threshold or decision.
    return (kind, key, primary["bpm"],
            [(s,p,round(cross,7),round(same,7)) for s,p,cross,same in scores])


def report_roles(corpus, rows, expected):
    counts = Counter()
    if len(rows) != expected or len({r["case_id"] for r in rows}) != expected:
        raise ValueError("incomplete role audit")
    for row in rows:
        record = row["role_transfer"]
        kind = record[0]
        if kind in ("scalar","held"):
            outcome = (row["verified_preview"]["outcome"] if kind == "scalar"
                       else row["shadow_bass_outcome"])
            if row.get("terminal_pair_reference",row["pair_reference"]):
                outcome = "protected_pair"
            counts[kind,outcome, bool(record[3])] += 1
            print("V3_TRANSFER", corpus, row["case_id"], row["verified_preview"]["route"],
                  outcome, record)
        else:
            counts[kind,"-",False] += 1
    print("V3_TRANSFER_COUNTS", corpus, sorted(counts.items()))

def blind_rotation(record):
    """No stimulus or reference inputs. Compare all observable periods jointly."""
    if record[0] not in ("scalar", "held"):
        return (record[0],)
    scores = record[3]
    periods = tuple(sorted({s for s,_,_,_ in scores}))
    if not periods:
        return ("missing",)
    keys = [(s,p) for s,p,_,_ in scores]
    if sorted(keys) != [(s,p) for s in periods for p in range(s)]:
        raise ValueError("incomplete or duplicate phase inventory")
    # Use both independent comparisons; a tie never breaks by array order.
    ranked = sorted((min(x,y),s,p) for s,p,x,y in scores)
    peak,s,p = ranked[-1]
    rival = ranked[-2][0]
    state = "absent" if peak<=0 else "tie" if peak==rival else "peak"
    return (state,periods,(s,p) if state=="peak" else None,peak,rival)

def delete_beat_check(rows,scores):
    """Stress only: freeze full-data periods; singleton bins never authorize a vote."""
    def peak(values):
        return blind_rotation(("held",(),0,[(s,p,round(x,7),round(y,7)) for s,p,x,y in values]))
    base = peak(scores)
    if base[0] != "peak":
        return (base[0],)
    votes = Counter()
    for beat in sorted({i//2 for i,_,_ in rows}):
        reduced = [r for r in rows if r[0]//2 != beat]
        values = [v for v in transfer_scores(reduced,minimum=1) if v[0] in base[1]]
        test = peak(values)
        if test[0]=="missing" or test[1]!=base[1]:
            votes["missing"] += 1
        elif test[2]==base[2]:
            votes["same"] += 1
        else:
            votes["changed"] += 1
    return ("peak",base[2],votes["same"],votes["changed"],votes["missing"])

def residual_trains(raw, origin, bpm, rate, extent, *, indexed=False):
    """Shadow: recurring raw events outside both half-beat roles.
    Time domain only; never fill missing beats or vote on a BPM.
    """
    if origin is None:
        return None
    period = rate*60/bpm
    tol = min(.020*rate, .08*period)
    outside = [t for t in raw if abs((t-origin+period/4)%(period/2)-period/4)>tol]
    def support(stride):
        lag = stride*period/2
        best = (0,0)
        chain = 0
        # Circular phase shortlist only. The original exact time test below
        # remains authoritative, including at the wrap and tolerance boundary.
        if indexed:
            from bisect import bisect_left, bisect_right
            import math
            pad = 32*math.ulp(float(max(extent,lag)))
            index = sorted((t%lag+offset,t) for t in outside for offset in (-lag,0,lag))
        for anchor in outside:
            # One observed attack per cycle. Count adjacent cycles only;
            # a gap or the midpoint cannot supply a missing interval.
            slots = [set(),set()]
            candidates = outside
            if indexed:
                phase = anchor%lag
                lo = bisect_left(index,(phase-tol-pad,))
                hi = bisect_right(index,(phase+tol+pad,extent))
                candidates = (index[i][1] for i in range(lo,hi))
            for t in candidates:
                k = round((t-anchor)/lag)
                if abs(t-anchor-k*lag)<=tol:
                    slots[int(2*t>=extent)].add(k)
            pairs = [sum(k+1 in half for k in half) for half in slots]
            best = max(best,(min(pairs),sum(pairs)))
            def longest(half):
                return max((length(k,half) for k in half if k-1 not in half),default=0)
            def length(k,half):
                end = k
                while end+1 in half:
                    end += 1
                return end-k
            chain = max(chain,min(map(longest,slots)))
        return (*best,chain)
    return (len(outside),support(3),support(5))

def check_residual_cost(raw, origin, bpm, rate, extent, baseline):
    from time import thread_time_ns
    start = thread_time_ns()
    result = residual_trains(raw,origin,bpm,rate,extent,indexed=True)
    elapsed = thread_time_ns()-start
    if result != baseline:
        raise ValueError("indexed residual evidence mismatch")
    return elapsed

def compound_cycles(raw, origin, bpm, rate, extent, *, bounded=False):
    """Four beats against three: require two off-grid attacks per complete cycle.
    Shared beats can bridge events, never establish a rival by themselves.
    """
    from bisect import bisect_left
    if origin is None:
        return None
    period = rate*60/bpm
    tol = min(.020*rate,.08*period)
    def outside(t):
        return abs((t-origin+period/4)%(period/2)-period/4)>tol
    def support(lag):
        best = (0,0)
        for anchor in raw:
            if not outside(anchor):
                continue
            hits = [0,0]
            for half in (0,1):
                lo = half*(extent//2)
                hi = extent if half else extent//2
                first = math.ceil((lo-anchor)/lag)
                for k in range(first,math.ceil((hi-anchor)/lag)-2,3):
                    triple = []
                    for j in range(3):
                        center = anchor+(k+j)*lag
                        a = bisect_left(raw,max(lo,center-tol))
                        if a==len(raw) or raw[a]>=hi or raw[a]>center+tol:
                            break
                        triple.append(raw[a])
                    if len(triple)==3 and sum(map(outside,triple))>=2:
                        hits[half] += 1
                # The second half cannot improve a strictly smaller minimum.
                if bounded and half == 0 and hits[0] < best[0]:
                    break
            best = max(best,(min(hits),sum(hits)))
        return best
    import math
    return support(period*4/3)
