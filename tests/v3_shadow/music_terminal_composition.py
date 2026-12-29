"""Label-free composition of already-admitted same-capture research decisions.

Research only. Does not replace original receipt auditors, select a production
BPM, regenerate features, or release a Hold on the authority of pause evidence.
The original P4/P6, guarded grid and B1b receipts remain independently scored.
"""
import math


def _source(board, value):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError("composition source shape")
    key = tuple(value)
    if (any(type(x) is not int for x in key) or not 0 <= key[0] < 8 or
            key[1] != 1 + 8192 * key[0] or key[2] <= 0 or key not in board):
        raise ValueError("composition source not on original board")
    bpm = board[key]
    if type(bpm) not in (int, float) or not math.isfinite(bpm) or not 30 <= bpm <= 360:
        raise ValueError("composition original candidate rate")
    return key


def _preference(board, value):
    if value is None:
        return None
    if not isinstance(value, (tuple, list)) or len(value) != 2:
        raise ValueError("composition preference shape")
    key = _source(board, value[0])
    if type(value[1]) not in (int, float) or value[1] != board[key]:
        raise ValueError("composition preference BPM differs from measured source")
    return key


def _profile(board, profile, anchor, selected):
    if profile is None or _source(board, profile["incumbent"]) != anchor:
        raise ValueError("composition original section anchor")
    keys = set()
    for row in profile["candidates"]:
        k = _source(board, row["source"])
        if k in keys or k[0] != anchor[0] or row["bpm"] != board[k]:
            raise ValueError("composition section source/measurement mismatch")
        keys.add(k)
    if anchor not in keys or selected not in keys:
        raise ValueError("composition selected source missing from section witness")
    return keys


def _decision(board, key, route):
    return {"source": None if key is None else list(key),
            "bpm": None if key is None else board[key], "route": route}


def compose(receipt, profile, actual, transition_witness, observed, grid,
            *, pause=None, active=None):
    """Consume only output of the original label-free admission functions.

    receipt/profile/actual/transition_witness/observed come from
    admit_grid_research; grid comes from admit_terminal_grid; pause/active
    from the existing PCM-bound B1b auditors. No family, labels or score enter.
    The third arm permits a pause correction only on an incumbent P4/P6
    scalar. Explicit holds, transition vetoes and separate grid decisions
    cannot be promoted or overridden by pause evidence.
    """
    original, strict = receipt
    if len(original) != 5 or len(strict) != 5 or original[:2] != strict[:2]:
        raise ValueError("composition original/strict receipt mismatch")
    base, metric_raw, pulse_raw, layers, unresolved = strict
    base_bpm, reason, board = base
    metric = _preference(board, metric_raw)
    pulse = _preference(board, pulse_raw)
    section = _preference(board, actual)
    if pulse is not None and pulse[0] != 4 or metric is not None and metric[0] != 4:
        raise ValueError("composition non-raw research source")
    if metric is not None and pulse is not None:
        raise ValueError("composition multiple prior scalar proposals")
    if layers is not None:
        if len(layers) != 2 or not unresolved:
            raise ValueError("composition pair witness shape")
        a, b = (_preference(board, row) for row in layers)
        if a is None or b is None or a == b or a[0] != 4 or b[0] != 4:
            raise ValueError("composition pair witness source")
    if (layers is not None or unresolved) and (metric is not None or pulse is not None or base_bpm is not None):
        raise ValueError("composition simultaneous layer and scalar evidence")
    if base_bpm is not None:
        if profile is None or metric is not None or pulse is not None:
            raise ValueError("composition incumbent profile missing or unrelated preference")
        base_source = _source(board, profile["incumbent"])
        if board[base_source] != base_bpm:
            raise ValueError("composition exact original terminal source")
        key = section if section is not None else base_source
        _profile(board, profile, base_source, key)
        if transition_witness != profile:
            raise ValueError("composition original transition profile mismatch")
        route = "section" if section is not None else "base"
    else:
        if profile is not None or section is not None:
            raise ValueError("composition section replacement of held terminal")
        base_source = None
        key = pulse if pulse is not None else metric
        route = "strict_pulse" if pulse is not None else "metric_phase" if metric is not None else "base"
    baseline = _decision(board, base_source, "base")
    if key is None:
        if transition_witness is not None or observed is not None:
            raise ValueError("composition transition without incumbent")
    else:
        anchor = base_source if base_source is not None else key
        members = _profile(board, transition_witness, anchor, key)
        if observed is not None:
            if not isinstance(observed, (tuple, list)) or len(observed) != 3:
                raise ValueError("composition transition witness shape")
            a, b = (_source(board, observed[i]) for i in (0, 1))
            if a == b or a not in members or b not in members or key not in (a, b):
                raise ValueError("composition transition witness source")
            if type(observed[2]) is not int or observed[2] <= 0:
                raise ValueError("composition transition boundary")
            key, route = None, "transition_veto"
    p4p6 = _decision(board, key, route)
    if set(grid) != {"source", "bpm", "route"}:
        raise ValueError("composition terminal grid shape")
    groute = grid["route"]
    if groute == "base":
        if grid["source"] is not None or grid["bpm"] != base_bpm:
            raise ValueError("composition terminal grid altered original baseline")
        with_grid = dict(p4p6)
    elif groute in ("promote", "veto"):
        gkey = _source(board, grid["source"])
        if (gkey[0] != 4 or base_bpm is not None or key is not None or
                route != "base" or layers is not None or reason not in ("base_unchanged", "recovery_conflict") or
                grid["bpm"] != (board[gkey] if groute == "promote" else None)):
            raise ValueError("composition unrelated or conflicting grid proposal")
        with_grid = _decision(board, gkey if groute == "promote" else None,
                              "grid_promote" if groute == "promote" else "grid_veto")
    else:
        raise ValueError("composition terminal grid route")
    result = {"baseline": baseline, "p4p6": p4p6, "p4p6_grid": with_grid,
              "pause_correction": None, "pause_gate": "not_captured"}
    if (pause is None) != (active is None):
        raise ValueError("composition incomplete pause evidence")
    if pause is None:
        return result
    result["pause_correction"] = dict(with_grid)
    if pause["source"] is None:
        if pause["reason"] == "unique_role":
            raise ValueError("composition pause missing selected source")
        result["pause_gate"] = "no_selected_pause_role"
        return result
    q = _source(board, pause["source"])
    if (q[0] != 4 or pause["reason"] != "unique_role" or
            _source(board, pause["proposed"]) != q or not pause["gaps"]):
        raise ValueError("composition pause original proposal/selection")
    roles = [r for r in pause["roles"] if tuple(r["source"]) == q]
    if len(roles) != 1 or roles[0]["bpm"] != board[q] or roles[0]["gate"] != "eligible" or roles[0]["local"] is not True:
        raise ValueError("composition pause missing original local role")
    if (type(active["active_regions"]) is not int or active["active_regions"] < 2 or
            active["pcm_flux_replay"] != "PASS_RELATIVE_TO_EMITTED_RAW_EVENTS" or
            type(active["pcm_flux_events"]) is not int or active["pcm_flux_events"] <= 0 or
            any(active[f] for f in ("strict", "pulse", "fusion", "uncovered"))):
        raise ValueError("composition pause PCM or structural conflict")
    # No release from Hold: the unrestricted B1b arm has seven newly unsafe
    # scalar outcomes in existing compound controls. Retain the old arm and
    # its actual receipts; this arm only corrects an existing admitted scalar.
    if p4p6["source"] is None:
        result["pause_gate"] = "hold_preserved"
        return result
    if with_grid != p4p6:
        raise ValueError("composition pause cannot override a grid decision")
    if list(q) == p4p6["source"]:
        result["pause_gate"] = "same_source"
        return result
    result["pause_correction"] = _decision(board, q, "pause_correction")
    result["pause_gate"] = "correct_existing_scalar"
    return result


def pause_octave_guard(decision, composed):
    """Use only the source already admitted by the original gap and local-role checks."""
    if decision["source"] is not None and composed["pause_gate"] == "correct_existing_scalar":
        ratio = composed["pause_correction"]["bpm"] / decision["bpm"]
        if min(abs(math.log(ratio / 2)), abs(math.log(ratio * 2))) <= .008:
            return {"source": None, "bpm": None, "route": "pause_octave_conflict"}
    return decision


def interrupted_grid(profile, rate):
    """Use only the admitted incumbent and its octave competitors."""
    chosen = next(c for c in profile["candidates"] if c["source"] == profile["incumbent"])
    def score(c, b):
        expected = (b[1] - b[0]) * c["bpm"] / (60. * rate)
        return b[6] / b[5] * min(1., b[6] / (expected * b[7]))
    base = chosen["bins"]
    if len(base) < 3 or not all(a[4] == a[2] and a[2] >= 3 for a in base):
        return False
    for other in profile["candidates"]:
        if other is chosen:
            continue
        rival = other["bins"]
        if len(rival) != len(base):
            raise ValueError("inconsistent preview bin inventory")
        if min(rival[0][4], rival[-1][4]) < 3:
            continue
        if not all(b[4] and score(chosen, a) < .92 * score(other, b)
                   for a, b in zip(base, rival)):
            continue
        if any(base[i][8] - base[i-1][9] >= 2 * rate and min(rival[i][4], rival[i-1][4]) < 3
               for i in range(1, len(base))):
            return True
    return False


def preview_conflicts(decision, profile, pause, active, board, matches, active_rows, rate, extent):
    """Reconstruct hold-only decisions before any matrix labels are available."""
    from music_pause_conflict import spectral_replay
    if decision["source"] is None:
        return decision
    key = _source(board, decision["source"])
    if decision["route"] == "base" and interrupted_grid(profile, rate):
        return _decision(board, None, "sparse_octave_conflict")
    if not active["active_regions"]:
        return decision
    spectra = {int(f[1]): list(map(float, f[2:])) for line in active_rows
               if (f := line.split())[0] == "ACTIVE_EVENT"}
    if (active["pcm_flux_replay"] != "PASS_RELATIVE_TO_EMITTED_RAW_EVENTS" or
            len(spectra) != active["pcm_flux_events"] or not pause["gaps"]):
        raise ValueError("missing measured preview spectrum")
    local = [_source(board, r["source"]) for r in pause["roles"] if r["gate"] == "eligible" and r["local"]]
    ratios = [n / d for n in range(3, 6) for d in range(2, n) if math.gcd(n, d) == 1]
    for a in local:
        if _spectral_alignment(board, matches, key, a, rate) is None:
            continue
        for b in local:
            ratio = max(board[a], board[b]) / min(board[a], board[b])
            if not any(abs(math.log(ratio / r)) < .015 for r in ratios):
                continue
            x, y = set(matches[a]), set(matches[b])
            if ((x | y) != spectra.keys() or len(x - y) < .35 * len(x) or
                    len(y - x) < .35 * len(y)):
                continue
            if spectral_replay({"frames": x}, {"frames": y}, (0, extent), spectra) == (True, True):
                return _decision(board, None, "simultaneous_roles")
    return decision


def pause_consensus(decision, receipt, pause, composed, partial, matches, events, rate, extent):
    """Independently replay the three-clock check on the captured frames."""
    from bisect import bisect_left, bisect_right
    base, _, _, layers, unresolved = receipt[1]
    bpm, reason, board = base
    held = (partial and bpm is None and decision["route"] == "base" and
            composed["pause_gate"] == "hold_preserved")
    octave = (bpm is not None and decision["route"] == "pause_octave_conflict" and
              composed["pause_gate"] == "correct_existing_scalar" and
              composed["p4p6"]["route"] == "base")
    if (not (held or octave) or reason != "base_unchanged" or layers or unresolved or
            decision["source"] is not None or decision["bpm"] is not None):
        return decision
    key = _source(board, pause["source"])
    if octave:
        old = _source(board, composed["p4p6"]["source"])
        replacement = composed["pause_correction"]
        ratio = board[key] / board[old]
        if (board[old] != bpm or composed["p4p6"]["bpm"] != bpm or
                replacement["source"] != list(key) or replacement["bpm"] != board[key] or
                min(abs(math.log(ratio / 2)), abs(math.log(ratio * 2))) > .008):
            raise ValueError("pause octave source binding")
    if (key[0] != 4 or pause["source"] != pause["proposed"] or not pause["gaps"] or
            pause["reason"] != "unique_role"):
        raise ValueError("partial pause source")
    beat = matches[key]
    bass = events[1]
    raw = events[4]
    period = 60. * rate / board[key]
    tol = 2 * max(1, rate // 200)
    anchors = [k for k in board if k[0] == 1 and matches[k] == bass and
               abs(math.log(board[k] / board[key])) <= .008]
    faster = [k for k in board if k[0] == 4 and abs(math.log(board[k] / (2 * board[key]))) <= .008]
    if not beat or len(beat) != len(bass) or len(anchors) != 1 or len(faster) != 1:
        return decision
    if any(raw[bisect_left(raw, t - tol):bisect_right(raw, t + tol)] != [u]
           for t, u in zip(bass, beat)):
        return decision
    fast = matches[faster[0]]
    starts = [0] + [g["end"] for g in pause["gaps"]]
    ends = [g["begin"] for g in pause["gaps"]] + [extent]
    count = beat_count = sub_count = 0
    continuous_phase = local_phase = True
    for start, end in zip(starts, ends):
        def region(times):
            return times[bisect_left(times, start):bisect_left(times, end)]
        train, sub, hits = map(region, (beat, fast, raw))
        if (len(train) < 8 or not sub or not hits or sub[0] != hits[0] or sub[-1] != hits[-1] or
                sub[0] - start > period or end - sub[-1] > period or
                train not in (sub[::2], sub[1::2])):
            return decision
        # The candidate rate must fit each complete observed phrase;
        # its phase may restart only at an already verified silence.
        def near_phase(times, step, origin):
            return all(abs(math.remainder(t - origin, step)) <= tol for t in times)
        continuous = all(near_phase(ts, step, beat[0]) for ts, step in
                         ((train, period), (sub, period / 2), (hits, period / 4)))
        continuous_phase &= continuous
        local_phase &= all(near_phase(ts, step, train[0]) for ts, step in
                           ((train, period), (sub, period / 2), (hits, period / 4)))
        count += len(hits)
        beat_count += len(train)
        sub_count += len(sub)
        for left, right in zip(sub, sub[1:]):
            middle = hits[bisect_right(hits, left):bisect_left(hits, right)]
            if (abs(right - left - period / 2) > tol or len(middle) > 1 or
                    middle and abs(middle[0] - (left + right) / 2) > tol):
                return decision
    if (count != len(raw) or beat_count != len(beat) or sub_count != len(fast)):
        return decision
    if octave or not continuous_phase or any(g.get("contextual",False) for g in pause["gaps"]):
        if not local_phase or independent_compound_clock(
                board, matches, key, rate, extent, allow_phase_reset=True):
            return decision
    return _decision(board, key, "pause_consensus")


def observed_subdivided_halfgrid(raw, beat, fast, spans, period, tol):
    """Independent observed-slot replay; never fabricate the complete half-grid."""
    from bisect import bisect_left
    step = period / 4
    if len(spans) < 2 or not beat or not math.isfinite(step) or step <= 2 * tol:
        return None
    core, extras, jitter = [], 0, 0
    counts = [0, 0, 0]
    for start, end in spans:
        def clip(ts):
            return ts[bisect_left(ts, start):bisect_left(ts, end)]
        hits, train, sub = map(clip, (raw, beat, fast))
        if len(train) < 8 or not hits or hits[0] - start > period:
            return None
        slots = [round((t-train[0])/step) for t in hits]
        if any(abs(t-train[0]-slot*step)>tol for t,slot in zip(hits,slots)):
            return None
        bases = [(slot,t) for slot,t in zip(slots,hits) if slot % 2 == 0]
        if not bases or bases[0][1] != hits[0] or bases[-1][1] != hits[-1]:
            return None
        if any(b-a != 2 for (a,_),(b,_) in zip(bases,bases[1:])):
            return None
        if any(b<=a for a,b in zip(slots,slots[1:])) or any(
                i==0 or i==len(slots)-1 or slots[i-1]!=slot-1 or slots[i+1]!=slot+1
                for i,slot in enumerate(slots) if slot%2):
            return None
        base_frames = [t for _,t in bases]
        if train != [t for slot,t in bases if slot%4==0] or not set(sub)<=set(base_frames):
            return None
        if len(sub) < .8*len(bases) or end-base_frames[-1]>period:
            return None
        error = [abs(b-a-2*step) for a,b in zip(base_frames,base_frames[1:])]
        if any(e>1.5*tol for e in error) or sum(e>tol for e in error)>1:
            return None
        jitter += sum(e>tol for e in error)
        extras += len(hits)-len(bases)
        core.extend(base_frames)
        for k,seq in enumerate((hits,train,sub)):
            counts[k] += len(seq)
    if counts != list(map(len,(raw,beat,fast))) or not (extras or jitter):
        return None
    return core


def uniform_subdivision_energy(pcm, core, beat, spans, rate, extent):
    """Independent physical RMS replay for each actually observed offbeat."""
    from array import array
    from bisect import bisect_left,bisect_right
    from statistics import median
    import sys
    if not 8000<=rate<=192000 or not pcm or len(pcm)!=2*extent or not core:
        return False
    n=256
    while n<.025*rate:
        n*=2
    hop=rate//200
    if extent<n:
        return False
    samples=array("h");samples.frombytes(pcm)
    if sys.byteorder!="little":samples.byteswap()
    total=sum(x*x for x in samples[:n]);rms=[math.sqrt(total/n)/32768]
    for start in range(hop,extent-n+1,hop):
        total-=sum(x*x for x in samples[start-hop:start]);total+=sum(x*x for x in samples[start+n-hop:start+n]);rms.append(math.sqrt(total/n)/32768)
    centers=range(n//2,n//2+hop*len(rms),hop)
    before=rate//50;after=7*rate//100;used=0;beat_set=set(beat)
    for start,end in spans:
        hits=core[bisect_left(core,start):bisect_left(core,end)];used+=len(hits);peaks=[]
        for t in hits:
            if t<before or t+after>=extent:return False
            if t in beat_set:continue
            lo=bisect_left(centers,t-before);hi=bisect_right(centers,t+after)
            if lo>=hi or centers[lo]>t-before+hop or centers[hi-1]+hop<=t+after:return False
            peaks.append(max(rms[lo:hi]))
        if len(peaks)<6:return False
        mid=median(peaks)
        if mid<=1e-12 or min(peaks)<.75*mid or max(peaks)>1.25*mid:return False
    return used==len(core)


def contextual_grid_recovery(decision, receipt, pause, composed, partial, matches, events,
                             rate, extent, active_rows, pcm=None):
    """Replay the complete actual half-grid and distinguish spectral aliases."""
    from bisect import bisect_left, bisect_right
    base, metric, preference, layers, unresolved = receipt[1]
    bpm, reason, board = base
    if (not partial or bpm is not None or reason != "base_unchanged" or
            metric or preference or layers or unresolved or receipt[0][4] or
            decision["route"] != "base" or decision["source"] is not None or
            composed["pause_gate"] != "hold_preserved" or not pause["gaps"]):
        return decision
    contextual=all(g.get("contextual",False) for g in pause["gaps"])
    strict=not any(g.get("contextual",False) for g in pause["gaps"])
    if not contextual and not strict:
        return decision
    key = _source(board,pause["source"])
    if key[0]!=4 or pause["source"]!=pause["proposed"] or pause["reason"]!="unique_role":
        raise ValueError("contextual grid source")
    beat, raw = matches[key], events[4]
    period=60.*rate/board[key]
    tol=2*max(1,rate//200)
    def project(times):
        out=[]
        for t in times:
            group=raw[bisect_left(raw,t-tol):bisect_right(raw,t+tol)]
            if len(group)!=1 or (out and out[-1]>=group[0]):
                return []
            out.append(group[0])
        return out
    anchors=[k for k in board if k[0]==1 and abs(math.log(board[k]/board[key]))<=.008
             and len(matches[k])==len(beat) and project(matches[k])==beat]
    faster=[k for k in board if k[0]==4 and abs(math.log(board[k]/(2*board[key])))<=.008]
    low=project(events[1])
    if not beat or len(anchors)!=1 or len(faster)!=1 or len(low)!=len(events[1]) or not set(beat)<=set(low):
        return decision
    fast=matches[faster[0]]
    starts=[0]+[g["end"] for g in pause["gaps"]]
    ends=[g["begin"] for g in pause["gaps"]]+[extent]
    if strict:
        grid_events=observed_subdivided_halfgrid(raw,beat,fast,list(zip(starts,ends)),period,tol)
        if (grid_events is None or pcm is None or not pair_residual_quiet(pcm,events[1],raw,rate,extent) or
                not uniform_subdivision_energy(pcm,grid_events,beat,list(zip(starts,ends)),rate,extent)):
            return decision
    else:
        grid_events=raw
        count=beat_count=fast_count=0
        for start,end in zip(starts,ends):
            def clip(ts):return ts[bisect_left(ts,start):bisect_left(ts,end)]
            hits,train,sub=map(clip,(raw,beat,fast))
            if (len(train)<8 or not hits or hits[0]-start>period or end-hits[-1]>period or
                    train not in (hits[::2],hits[1::2]) or not set(sub)<=set(hits) or len(sub)<.8*len(hits)):
                return decision
            if (any(abs(math.remainder(t-train[0],period/2))>tol for t in hits) or
                    any(abs(math.remainder(t-train[0],period))>tol for t in train) or
                    any(abs(b-a-period/2)>tol for a,b in zip(hits,hits[1:]))):
                return decision
            count+=len(hits);beat_count+=len(train);fast_count+=len(sub)
        if (count,beat_count,fast_count)!=(len(raw),len(beat),len(fast)):
            return decision
    spectra={int(f[1]):list(map(float,f[2:])) for line in active_rows
             if (f:=line.split())[0]=="ACTIVE_EVENT"}
    if set(spectra)!=set(raw):
        return decision
    normalized={}
    for t,x in spectra.items():
        total=sum(x)
        if len(x)!=6 or not math.isfinite(total) or total<=1e-12 or any(not math.isfinite(z) or z<0 for z in x):
            return decision
        normalized[t]=[z/total for z in x]
    beat_set=set(beat)
    ratios=[n/d for n in range(3,6) for d in range(2,n) if math.gcd(n,d)==1]
    for k,value in board.items():
        if k[0] not in (2,3,4) or not math.isfinite(value) or not 30<=value<=360:
            continue
        ratio=max(value,board[key])/min(value,board[key])
        if not any(abs(math.log(ratio/r))<=.015 for r in ratios) or not regular_intervals(
                matches[k],value,rate,extent,allow_phase_reset=True):
            continue
        if k[0]!=4 and len(matches[k])==len(events[k[0]]):
            return decision
        projected=project(matches[k])
        if len(projected)!=len(matches[k]):
            return decision
        step=2*board[key]/value
        if not 2.5<=step<=12 or abs(math.log(step/round(step)))>.008:
            return decision
        stride=round(step);rival=set(projected)
        if not rival<=set(grid_events):
            return decision
        for start,end in zip(starts,ends):
            observed=grid_events[bisect_left(grid_events,start):bisect_left(grid_events,end)]
            if len({i%stride for i,t in enumerate(observed) if t in rival})!=1:
                return decision
        for half in (False,True):
            for phase in (False,True):
                groups=[[normalized[t] for t in grid_events if (t>=extent//2)==half and
                         (t in beat_set)==phase and (t in rival)==lane] for lane in (False,True)]
                if min(map(len,groups))<2:
                    return decision
                means=[[sum(z[j] for z in group)/len(group) for j in range(6)] for group in groups]
                if .5*sum(abs(a-b) for a,b in zip(*means))>.15:
                    return decision
    return _decision(board,key,"pause_consensus")


def displaced_beat_motif(bass, raw, matched, bpm, rate, extent):
    """Positive timing witness from the actual two observed onset clocks."""
    from bisect import bisect_left, bisect_right
    if (not rate or len(bass) < 24 or len(raw) < len(bass) or
            len(matched) < 12 or not math.isfinite(bpm) or not 30 <= bpm <= 360
            or bass[-1] >= extent):
        return False
    period = 60. * rate / bpm
    tol = 2 * max(1, rate // 200)
    origin = bass[0]
    if tol >= period / 8 or origin > period or extent - bass[-1] > 1.5 * period:
        return False
    phases, direction = [], 0
    counts = [[0, 0], [0, 0]]
    own = set(matched)
    for i, t in enumerate(bass):
        if t >= extent or i and t <= bass[i-1]:
            return False
        delta = t - origin - i * period
        phase = 0
        if abs(delta) > tol:
            if abs(abs(delta) - period / 4) > tol:
                return False
            phase = 1 if delta > 0 else -1
            if direction and direction != phase:
                return False
            direction = phase
        phases.append(phase)
        counts[int(t >= extent // 2)][int(bool(phase))] += 1
        hits = raw[bisect_left(raw, max(0,t-tol)):bisect_right(raw,t+tol)]
        if len(hits) != 1 or not phase and hits[0] not in own:
            return False
    if any(normal < 6 or shift < 2 or normal <= shift for normal,shift in counts):
        return False
    if not any(phases[n:] == phases[:-n] for n in range(2,9) if 3*n <= len(phases)):
        return False
    if (any(t >= extent or abs(math.remainder(t-origin,period/4)) > tol for t in raw)
            or any(a >= b for a,b in zip(raw,raw[1:]))
            or any(abs(math.remainder(t-origin,period)) > tol for t in matched)):
        return False
    return True


def quarter_grid_alias(raw, rival, spectra, origin, bpm, other, rate, extent):
    """Independent phase-conditioned spectral and integer slot proof."""
    if not raw or not rival or set(spectra)!=set(raw) or not 30<=bpm<=360 or not 30<=other<=360:
        return False
    ratio=4*bpm/other
    if not 2.5<=ratio<=16 or abs(math.log(ratio/round(ratio)))>.008:
        return False
    stride=round(ratio);step=15*rate/bpm;tol=2*max(1,rate//200)
    if tol>=step/2 or any(a>=b for a,b in zip(rival,rival[1:])):
        return False
    slots=[round((t-origin)/step) for t in raw]
    if (any(t>=extent or abs(t-origin-i*step)>tol for t,i in zip(raw,slots))
            or any(a>=b for a,b in zip(slots,slots[1:])) or not set(rival)<=set(raw)):
        return False
    selected=set(rival)
    if len({i%stride for t,i in zip(raw,slots) if t in selected})!=1:
        return False
    groups={}
    for t,i in zip(raw,slots):
        x=spectra[t];total=sum(x)
        if len(x)!=6 or not math.isfinite(total) or total<=1e-12 or any(not math.isfinite(z) or z<0 for z in x):
            return False
        groups.setdefault((t>=extent//2,i%4,t in selected),[]).append([z/total for z in x])
    phases=0
    for phase in range(4):
        if not any(groups.get((half,phase,True)) for half in (False,True)):
            continue
        phases+=1
        for half in (False,True):
            pair=[groups.get((half,phase,lane),[]) for lane in (False,True)]
            if min(map(len,pair))<2:
                return False
            means=[[sum(z[j] for z in group)/len(group) for j in range(6)] for group in pair]
            if .5*sum(abs(a-b) for a,b in zip(*means))>.15:
                return False
    return phases>=2


def displaced_pair_alias(bass,raw,rival,spectra,bpm,other,rate,extent):
    """Explain a rival through observed paired roles, not retimed events."""
    if not bass or not raw or not rival or set(spectra)!=set(raw) or not rate or not 30<=bpm<=360 or not 30<=other<=360:
        return False
    ratio=4*bpm/other;step=15*rate/bpm;tol=2*max(1,rate//200)
    if not 2.5<=ratio<=16 or abs(math.log(ratio/round(ratio)))>.008 or tol>=step/2:
        return False
    origin=bass[0];stride=round(ratio)
    def slots(times):
        ss=[round((t-origin)/step) for t in times]
        if any(t>=extent or i<0 or abs(t-origin-i*step)>tol for t,i in zip(times,ss)) or any(a>=b for a,b in zip(ss,ss[1:])):
            return None
        return ss
    bs,rs=slots(bass),slots(raw)
    if bs is None or rs is None or any(k//4!=i or k%4>1 for i,k in enumerate(bs)) or not set(rival)<=set(raw) or any(a>=b for a,b in zip(rival,rival[1:])):
        return False
    shifts=[k%4 for k in bs];cells=[set() for _ in bs]
    groups={};moved={False:[],True:[]};residues=set();moved_rival=set()
    selected=set(rival)
    for t,k in zip(raw,rs):
        i,p=divmod(k,4)
        if i>=len(cells):
            return False
        shift=shifts[i];cells[i].add(p)
        lane=t in selected
        if p not in (shift,shift+2):
            if lane or shift or p!=1:
                return False
            continue
        half=t>=extent//2;role=(p-shift)//2
        if lane:
            residues.add((k-shift)%stride)
            if shift:
                moved_rival.add(half)
        x=spectra[t];total=sum(x)
        if len(x)!=6 or not math.isfinite(total) or total<=1e-12 or any(not math.isfinite(z) or z<0 for z in x):
            return False
        normalized=[z/total for z in x]
        groups.setdefault((half,role,lane),[]).append(normalized)
        if shift and role==1:
            moved[lane].append(normalized)
    if len(residues)!=1 or len(moved_rival)!=2:
        return False
    for i,(shift,cell) in enumerate(zip(shifts,cells)):
        if not {shift,shift+2}<=cell and (i+1!=len(cells) or cell!={shift} or origin+(4*i+shift+2)*step<extent-tol):
            return False
    def similar(a,b):
        if min(len(a),len(b))<2:
            return False
        return .5*sum(abs(sum(x[j] for x in a)/len(a)-sum(x[j] for x in b)/len(b)) for j in range(6))<=.15
    return (all(similar(groups.get((h,p,False),[]),groups.get((h,p,True),[])) for h in (False,True) for p in (0,1))
            and similar(moved[False],moved[True]))


def pair_residual_quiet(pcm,bass,raw,rate,extent):
    """Audit the complete physical RMS inventory outside captured attacks."""
    from array import array
    from bisect import bisect_left,bisect_right
    from statistics import median
    import sys
    if not 8000<=rate<=192000 or len(pcm)!=2*extent or not bass or not raw:
        return False
    n=256
    while n<.025*rate:
        n*=2
    hop=rate//200
    if extent<n:
        return False
    samples=array("h");samples.frombytes(pcm)
    if sys.byteorder!="little":
        samples.byteswap()
    total=sum(x*x for x in samples[:n])
    rms=[math.sqrt(total/n)/32768]
    for start in range(hop,extent-n+1,hop):
        total-=sum(x*x for x in samples[start-hop:start])
        total+=sum(x*x for x in samples[start+n-hop:start+n])
        rms.append(math.sqrt(total/n)/32768)
    centers=range(n//2,n//2+hop*len(rms),hop)
    before=rate//40;after=7*rate//100
    peaks=[[],[]]
    for t in bass:
        if not 0<=t<extent:
            return False
        lo=bisect_left(centers,t-before);hi=bisect_right(centers,t+after)
        peaks[int(t>=extent//2)].append(max(rms[lo:hi],default=0.))
    if min(map(len,peaks))<6:
        return False
    thresholds=[.1*median(p) for p in peaks]
    if min(thresholds)<=1e-12:
        return False
    quiet=[0,0]
    for t,v in zip(centers,rms):
        k=bisect_left(raw,t)
        if (k and t-raw[k-1]<=after) or (k<len(raw) and raw[k]-t<=before):
            continue
        half=int(t>=extent//2)
        if v>thresholds[half]:
            return False
        quiet[half]+=1
    return min(quiet)>=2*rate//hop


def syncopated_aliases(board,matches,key,events,rate,extent,pcm):
    from bisect import bisect_left,bisect_right
    import music_pcm_flux_replay as flux
    raw=events[4];origin=events[1][0];tol=2*max(1,rate//200)
    ratios=[n/d for n in range(3,6) for d in range(2,n) if math.gcd(n,d)==1]
    spectra=None;quiet=None
    for k,value in board.items():
        if k[0] not in (2,3,4) or not math.isfinite(value) or not 30<=value<=360:
            continue
        ratio=max(value,board[key])/min(value,board[key])
        if not any(abs(math.log(ratio/r))<=.015 for r in ratios) or not regular_intervals(matches[k],value,rate,extent):
            continue
        if k[0]!=4 and (k[0] not in events or len(matches[k])==len(events[k[0]])):
            return False
        projected=[]
        for t in matches[k]:
            group=raw[bisect_left(raw,t-tol):bisect_right(raw,t+tol)]
            if len(group)!=1 or projected and group[0]<=projected[-1]:
                return False
            projected.append(group[0])
        if spectra is None:
            spectra=flux.replay(pcm,raw,rate,extent)
        if quarter_grid_alias(raw,projected,spectra,origin,board[key],value,rate,extent):
            continue
        if not displaced_pair_alias(events[1],raw,projected,spectra,board[key],value,rate,extent):
            return False
        if quiet is None:
            quiet=pair_residual_quiet(pcm,events[1],raw,rate,extent)
        if not quiet:
            return False
    return spectra is not None


def recovered_displaced_motif(bass,raw,matched,bpm,rate,extent):
    """Independent measured phase and observed halfbeat corroboration."""
    from bisect import bisect_left,bisect_right
    from statistics import median
    if not rate or len(bass)<24 or len(raw)<len(bass) or len(matched)<12 or not math.isfinite(bpm) or not 30<=bpm<=360:
        return False
    period=60.*rate/bpm;step=period/4;tol=2*max(1,rate//200);hop=tol/2
    if tol>=step/2 or bass[0]>period or bass[-1]>=extent or extent-bass[-1]>1.5*period:
        return False
    if any(t<0 or t>=extent for seq in (bass,raw,matched) for t in seq) or any(a>=b for seq in (bass,raw,matched) for a,b in zip(seq,seq[1:])) or not set(matched)<=set(raw):
        return False
    residuals=[[math.remainder(t-bass[0],period) for t in matched if (t>=extent//2)==half] for half in (False,True)]
    if min(map(len,residuals))<6 or any(abs(v)>tol for g in residuals for v in g):
        return False
    left,right=map(median,residuals)
    if abs(left-right)>hop or max(abs(left),abs(right))>hop:
        return False
    origin=bass[0]+(left+right)/2
    def slots(times):
        result=[round((t-origin)/step) for t in times]
        if any(abs(t-origin-i*step)>tol for t,i in zip(times,result)) or any(a>=b for a,b in zip(result,result[1:])):
            return None
        return result
    rs=slots(raw);bs=slots(bass);ms=slots(matched)
    if rs is None or bs is None or ms is None or any(i%4 for i in ms):
        return False
    if bs[0]!=0 or rs[0]<0:
        return False
    own=set(matched);observed=set();groups={}
    for t,i in zip(bass,bs):
        hits=raw[bisect_left(raw,t-tol):bisect_right(raw,t+tol)]
        if len(hits)!=1 or hits[0] in observed or rs[bisect_left(raw,hits[0])]!=i:
            return False
        observed.add(hits[0]);groups.setdefault(i//4,[]).append((i%4,hits[0]))
    phases=[];counts=[[0,0,0],[0,0,0]];primary_matched=set()
    for index in range(bs[-1]//4+1):
        group=groups.get(index,[])
        if not group or len(group)>2:
            return False
        phase,frame=group[0]
        if phase not in (0,1) or (phase==0)!=(frame in own):
            return False
        half=int(frame>=extent//2);counts[half][phase]+=1;phases.append(phase)
        if phase==0:
            primary_matched.add(frame)
        if len(group)==2:
            extra,t=group[1]
            if extra!=phase+2 or t in own:
                return False
            counts[half][2]+=1
    if primary_matched!=own or len(phases)<24 or any(a<6 or b<2 or a<=b or c>=b for a,b,c in counts):
        return False
    return any(phases[k:]==phases[:-k] for k in range(2,9) if 3*k<=len(phases))


def syncopated_clock(decision, receipt, trial, pause, partial, matches, events, rate, extent, pcm=None):
    """Replay the new preview choice without reference labels."""
    base, _, _, layers, unresolved = receipt[1]
    bpm, reason, board = base
    if (partial or bpm is not None or reason != "base_unchanged" or layers or not unresolved
            or decision["source"] is not None or decision["route"] != "base"
            or pause["gaps"] or trial is None or trial["strict"] is None or not trial["edges"]):
        return decision
    roles = trial.get("grid_roles")
    if not roles or roles["source"] != trial["strict"] or not roles["profiles"] or roles["switches"]:
        return decision
    key = _source(board,trial["strict"])
    if key[0] != 4 or set(matches) != set(board):
        raise ValueError("displaced clock source or frame inventory")
    if not displaced_beat_motif(events[1],events[4],matches[key],board[key],rate,extent):
        if (recovered_displaced_motif(events[1],events[4],matches[key],board[key],rate,extent)
                and not independent_compound_clock(board,matches,key,rate,extent)):
            return _decision(board,key,"syncopated_clock")
        return decision
    if independent_compound_clock(board, matches, key, rate, extent):
        if pcm is None or not syncopated_aliases(board,matches,key,events,rate,extent,pcm):
            return decision
    return _decision(board,key,"syncopated_clock")


def independent_compound_clock(board, matches, key, rate, extent, *, allow_phase_reset=False):
    """Reject a distinct measured noninteger clock before any promotion."""
    ratios = [n/d for n in range(3,6) for d in range(2,n) if math.gcd(n,d)==1]
    for k, value in board.items():
        if k[0] not in (2,3,4) or not math.isfinite(value) or not 30 <= value <= 360:
            continue
        ratio = max(value,board[key])/min(value,board[key])
        if (any(abs(math.log(ratio/r)) <= .015 for r in ratios)
                and regular_intervals(matches[k],value,rate,extent,allow_phase_reset=allow_phase_reset)):
            return True
    return False


def opposing_drift(times, period, rate):
    """A phase reset is harmless. Opposite sustained rate errors are not."""
    ends = [i for i in range(1, len(times)) if times[i] - times[i-1] >= max(2 * rate, 2 * period)]
    if not ends:
        return False
    errors = []
    tol = 2 * max(1, rate // 200)
    for left, right in zip([0] + ends, ends + [len(times)]):
        n = right - left - 1
        if n < 7:
            return False
        length = times[right-1] - times[left]
        if (abs(length / n / period - 1) > .10 or
                any(abs(t - times[left] - i * (length / n)) > tol
                    for i, t in enumerate(times[left:right]))):
            return False
        errors.append(length - n * period)
    return min(errors) < -2 * tol and max(errors) > 2 * tol


def regular_intervals(times, bpm, rate, extent, *, allow_phase_reset=False):
    if len(times) < 8:
        return False
    period = rate * 60. / bpm
    direct = [0, 0]
    for x, y in zip(times, times[1:]):
        n = (y - x) / period
        if abs(n - 1.) <= .10:
            if (x < extent // 2) == (y < extent // 2):
                direct[int(y >= extent // 2)] += 1
        elif y - x < 2 * rate or (not allow_phase_reset and abs(n - round(n)) > .10):
            return False
    return min(direct) >= 3

def guard_phrases(decision, board, matches, events, rate, extent):
    """Cross-check a baseline pulse against the complete band clocks."""
    from bisect import bisect_left, bisect_right
    if decision["source"] is None or decision["route"] not in ("base", "section"):
        return decision
    key = _source(board, decision["source"])
    selected = matches[key]
    period = 60. * rate / board[key]
    if opposing_drift(selected, period, rate) or opposing_drift(events[0], period, rate):
        return _decision(board, None, "restart_tempo_change")
    if decision["route"] != "base":
        return decision
    if (key[0] not in (0, 1) or selected != events[key[0]] or
            not regular_intervals(selected, board[key], rate, extent)):
        return decision
    tol = int(min(.025 * rate, .10 * period))
    if key[0] == 0:
        if all(b - a < 2 * rate for a, b in zip(selected, selected[1:])):
            return decision
        def phase(view):
            for k, bpm in board.items():
                if (k[0] != view or abs(math.log(2 * bpm / board[key])) > .008 or
                        matches[k] != events[view] or not regular_intervals(matches[k], bpm, rate, extent)):
                    continue
                groups = [selected[bisect_left(selected, t - tol):bisect_right(selected, t + tol)]
                          for t in matches[k]]
                if all(len(g) == 1 for g in groups):
                    return {g[0] for g in groups}
                break
            return set()
        low, high = phase(1), phase(3)
        if (low and high and low.isdisjoint(high) and low | high == set(selected) and
                all((a in low) != (b in low) for a, b in zip(selected, selected[1:]) if b - a < 2 * rate)):
            return _decision(board, None, "alternating_bands")
        return decision

    # A swung offbeat is not an independent pulse. Every direct bass
    # interval needs a measured subdivision at its midpoint.
    for a, b in zip(selected, selected[1:]):
        if b - a >= 2 * rate:
            continue
        mid = (a + b) / 2
        radius = min(.045 * rate, .10 * period)
        if bisect_left(events[4], mid - radius) == bisect_right(events[4], mid + radius):
            return decision
    ratios = [n / d for n in range(3, 6) for d in range(2, n) if math.gcd(n, d) == 1]
    for k, bpm in board.items():
        if (k[0] != 4 or not any(abs(math.log(board[key] / bpm / r)) <= .015 for r in ratios)
                or not regular_intervals(matches[k], bpm, rate, extent)):
            continue
        outside = [t for t in matches[k] if abs(math.remainder(t - selected[0], period / 2)) > tol]
        count = sum(t < extent // 2 for t in outside)
        if min(count, len(outside) - count) < 3:
            continue
        for other, value in board.items():
            if (other[0] == 2 and abs(math.log(bpm / value)) <= .008 and
                    len(matches[k]) == len(matches[other]) and
                    all(abs(x-y) <= tol for x, y in zip(matches[k], matches[other]))):
                return _decision(board, None, "cross_band_layers")
    return decision


def band_conflict(decision, board, matches, events, rate, extent, active_rows):
    """Replay the two disjoint-band checks from the complete measured frame ledger."""
    from music_pause_conflict import spectral_replay
    if decision["source"] is None or decision["route"] not in ("base", "pause_consensus"):
        return decision
    key = _source(board, decision["source"])
    if decision["bpm"] != board[key] or set(matches) != set(board):
        raise ValueError("preview source or band inventory")
    clock = events[4]
    def regular(k):
        return regular_intervals(matches[k], board[k], rate, extent)

    def project(k, tolerance):
        # Reject absent or ambiguous matches and any reused raw onset.
        from bisect import bisect_left, bisect_right
        projected = set()
        for t in matches[k]:
            i = bisect_left(clock, t - tolerance)
            if bisect_right(clock, t + tolerance) != i + 1 or clock[i] in projected:
                return set()
            projected.add(clock[i])
        return projected

    def sustained(exclusive):
        n = sum(t < extent // 2 for t in exclusive)
        return min(n, len(exclusive) - n) >= 3

    ratios = [n / d for n in range(3, 6) for d in range(2, n) if math.gcd(n, d) == 1]
    tol = int(min(.025 * rate, .10 * rate * 60. / board[key]))
    selected = project(key, tol)
    if not selected:
        return decision
    for low in (k for k in board if k[0] == 1 and matches[k] == events[1]):
        if not regular(low):
            continue
        x = project(low, tol)
        if not x:
            continue
        if selected == x and _spectral_alignment(board, matches, key, low, rate) is not None:
            for other in (k for k in board if k[0] in (2, 3)):
                if not any(abs(math.log(board[low] / board[other] / r)) <= .015 for r in ratios):
                    continue
                y = project(other, int(min(.045 * rate, .10 * rate * 60. / board[low])))
                if (len(x | y) == len(clock) and len(x - y) >= .35 * len(x) and len(y - x) >= .35 * len(y)
                        and sustained(x - y) and sustained(y - x) and sustained(x & y) and regular(other)):
                    return _decision(board, None, "cross_band_layers")
        if (len(selected) != len(clock) or abs(math.log(board[key] / (2 * board[low]))) > .008
                or not regular(key) or not active_rows):
            continue
        for other in (k for k in board if k[0] == 4 and abs(math.log(board[k] / board[low])) <= .008):
            y = set(matches[other])
            if x & y or len(x | y) != len(clock) or not regular(other):
                continue
            spectra = {int(f[1]):list(map(float, f[2:])) for line in active_rows
                       if (f := line.split())[0] == "ACTIVE_EVENT"}
            if spectra and spectral_replay({"frames": x}, {"frames": y}, (0, extent), spectra) == (True, True):
                return _decision(board, None, "alternating_bands")
    return decision


def promoted_layer_conflict(decision, board, matches, events, rate, extent, pcm):
    """Independent label-free replay of the hold-only promoted raw conflict."""
    from bisect import bisect_left, bisect_right
    from music_pause_conflict import spectral_replay
    from music_pcm_flux_replay import replay
    if decision["source"] is None or decision["route"] != "metric_phase":
        return decision
    key = _source(board, decision["source"])
    if key[0] != 4:
        return decision
    if decision["bpm"] != board[key] or set(matches) != set(board):
        raise ValueError("promoted conflict source inventory")
    clock = events[4]
    x = set(matches[key])
    tolerance = int(min(.020 * rate, .10 * 60. * rate / board[key]))
    bass = events[1]
    step = 15. * rate / board[key]
    phase_tol = 2 * (rate // 200)
    if (len(bass) < 12 or phase_tol >= step / 2 or
            any(abs(math.remainder(t-bass[0],step)) > phase_tol for t in bass)):
        return decision
    spectra = None
    for other, bpm in board.items():
        if (other[0] not in (2, 3) or abs(math.log(board[key] / bpm / 2.5)) > .015
                or not regular_intervals(matches[other], bpm, rate, extent)):
            continue
        outside = [[0,0],[0,0]]
        for t in matches[other]:
            offset = math.remainder(t-bass[0], step)
            if abs(offset) > phase_tol:
                outside[int(t >= extent // 2)][int(offset > 0)] += 1
        if all(min(outside[0][j],outside[1][j]) < 3 for j in (0,1)):
            continue
        groups = [clock[bisect_left(clock, t-tolerance):bisect_right(clock, t+tolerance)]
                  for t in matches[other]]
        if any(len(g) != 1 for g in groups):
            continue
        y = {g[0] for g in groups}
        if len(y) != len(matches[other]):
            continue
        if spectra is None:
            spectra = replay(pcm, clock, rate, extent)
        if spectral_replay({"frames": x}, {"frames": y}, (0, extent), spectra) == (True, True):
            return _decision(board, None, "cross_band_layers")
    return decision


def restart_guard(decision, board, events, rate):
    """Check all full-band attacks against separate least-squares clocks."""
    if decision["source"] is None or decision["route"] != "base":
        return decision
    key = _source(board, decision["source"])
    if key[0] != 0:
        return decision
    if key not in board or board[key] != decision["bpm"] or 0 not in events:
        raise ValueError("restart clock provenance")
    clock = events[0]
    fitted = 60. * rate / board[key]
    cuts = [i for i in range(1, len(clock))
            if clock[i] - clock[i-1] >= max(2 * rate, 2 * fitted)]
    if not cuts:
        return decision
    slopes = []
    for lo, hi in zip([0] + cuts, cuts + [len(clock)]):
        if hi - lo < 8:
            return decision
        times = clock[lo:hi]
        n = len(times)
        # Exact integer moments, independent of the C++ centered sums.
        s = n * (n - 1) // 2
        xx = n * (n - 1) * (2 * n - 1) // 6
        xy = sum(i * t for i, t in enumerate(times))
        period = (n * xy - s * sum(times)) / (n * xx - s * s)
        if abs(period / fitted - 1) > .10 or any(
                abs(t - times[0] - i * period) > min(2 * (rate // 200), .12 * period)
                for i, t in enumerate(times)):
            return decision
        slopes.append(period)
    if math.log(max(slopes) / min(slopes)) > .008:
        return _decision(board, None, "restart_tempo_change")
    return decision


def verify_preview(line, decision):
    """Require the C++ preview to match the independent replay before scoring."""
    fields = line.split() if line else []
    if fields[:2] != ["PREVIEW", decision["route"]]:
        raise ValueError("preview route mismatch")
    if decision["source"] is None:
        if decision["bpm"] is not None or fields[2:] != ["HOLD"]:
            raise ValueError("preview hold mismatch")
    elif (len(fields) != 6 or fields[2:5] != list(map(str, decision["source"])) or
          float(fields[5]) != decision["bpm"]):
        raise ValueError("preview measured candidate mismatch")


def bass_trial(board, matches, bass, rate, extent, *, alternatives=None):
    """Shadow only: compare observed bass attacks and matched raw beats in both halves."""
    tol = max(1, rate // 50)
    def score(a, b):
        i = j = hits = 0
        while i < len(a) and j < len(b):
            if abs(a[i] - b[j]) <= tol:
                hits += 1
                i += 1
                j += 1
            elif a[i] < b[j]:
                i += 1
            else:
                j += 1
        return 2 * hits / (len(a) + len(b)) if hits >= 4 else 0.
    def halves(times):
        return ([t for t in times if 2*t < extent], [t for t in times if 2*t >= extent])
    anchors = halves(bass)
    ranked = []
    for key in sorted(board):
        if key[0] != 4:
            continue
        support = min(score(a, b) for a, b in zip(anchors, halves(matches[key])))
        ranked.append((support, board[key], key))
    ranked.sort(key=lambda item: -item[0])
    if not ranked:
        return None
    best, bpm, key = ranked[0]
    if alternatives is not None:
        for support, value, other in ranked:
            if abs(value-bpm) > .001 and support > 0 and best-support < .1:
                alternatives.append((support, value, other))
                break
    rival = max((s for s, value, _ in ranked if abs(value-bpm) > .001), default=0.)
    return dict(source=list(key), bpm=bpm, support=best, rival=rival,
                proposed=best >= .8 and best-rival >= .1)


def score_preview(row):
    """Gate one already verified R01 result against its own fusion decision."""
    pair = row.get("terminal_pair_reference", row["pair_reference"])
    def classify(d):
        if pair:
            if d["bpm"] is not None:
                raise ValueError("preview released simultaneous layers")
            return "pair_hold"
        result = d["outcome"]
        if result == "non_scalar_accept":
            return "non_scalar_accept"
        if result in ("non_scalar_hold", "correct"):
            return result
        if result.startswith(("held_", "wrong_")):
            return result.split("_")[0]
        raise ValueError("unknown preview outcome")
    baseline = row["terminal_composition"]["baseline"]
    preview = row["verified_preview"]
    before, after = classify(baseline), classify(preview)
    if after == "non_scalar_accept" or (before == "correct" and after != "correct"):
        raise ValueError("preview unsafe scalar or lost correct decision")
    if after == "wrong" and (before != "wrong" or baseline["source"] != preview["source"]):
        raise ValueError("new wrong preview candidate")
    return before, after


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


def role_agreement(rows):
    """Shadow only: compare relative band shapes across disjoint halves."""
    from statistics import median
    records = []
    for stride in (3, 5):
        for phase in range(stride):
            differences = []
            for late in (False, True):
                hit, rest = [], []
                for n, h, levels in rows:
                    if h != late or not sum(levels):
                        continue
                    total = sum(levels)
                    shape = [math.sqrt(v/total) for v in levels]
                    (hit if n%stride == phase else rest).append(shape)
                if len(hit) < 3 or len(rest) < 3:
                    break
                differences.append([median(x)-median(y)
                                    for x,y in zip(zip(*hit),zip(*rest))])
            if len(differences) != 2:
                continue
            a,b = differences
            product = sum(x*y for x,y in zip(a,b))
            denom = math.sqrt(sum(x*x for x in a)*sum(y*y for y in b))
            # Each half selects a band; only the OTHER half scores it.
            def cross(train, test):
                return test[max(range(len(train)), key=train.__getitem__)]
            records.append((round(product,6), round(product/denom,6) if denom else 0.,
                            round(min(cross(a,b),cross(b,a)),6), stride, phase))
    return records


def witness_phase_audit(beats, period, extent, rate, witnesses, matches, bass, scores):
    """Bind cross-half comparisons to measured rival events, never to labels."""
    from bisect import bisect_left
    tol = min(.02*rate, .08*period)
    def near(grid, t):
        i = bisect_left(grid, t-tol)
        return i < len(grid) and grid[i] <= t+tol
    mids = [((a+b)/2, round((a-beats[0])/period))
            for a,b in zip(beats,beats[1:]) if abs(b-a-period) <= .05*period]
    mid_times = [m for m,_ in mids]
    records = []
    for source, ratio, _ in witnesses:
        grid = matches[tuple(source)]
        # For a p:q frequency ratio, q beats span a complete phase cycle.
        choices = [(abs(ratio-p/q),q) for q in (3,5) for p in range(1,6)
                   if math.gcd(p,q) == 1]
        error, stride = min(choices)
        align = []
        if error <= .015*ratio:
            for late in (False, True):
                indices = [n%stride for t,n in mids if (t >= extent//2)==late and near(grid,t)]
                align.append(indices[0] if len(indices)>=2 and len(set(indices))==1 else None)
        phase = align[0] if align and align[0]==align[1] else None
        values = {k:v for d,k,_,v in scores if d==stride and v is not None}
        observed = values.get(phase)
        alternate = max((v for k,v in values.items() if k != phase), default=None)
        # Separate bass-supported displacements from attacks near silence.
        displacements = [[0,0,0],[0,0,0]]
        for t in grid:
            j = bisect_left(beats,t)
            if (not j or j==len(beats) or beats[j]-beats[j-1]>=2*rate
                    or near(beats,t) or near(mid_times,t)):
                continue
            half = displacements[int(t>=extent//2)]
            half[0] += 1
            if near(bass,t):
                half[1] += 1
                half[2] += int(abs(abs((t-beats[0])/period-round((t-beats[0])/period))-.25)*period <= tol)
        records.append((source, ratio, phase, observed, alternate, displacements))
    return records


def short_role_audit(rows):
    """Report support and cross-half rank separately, never authorize a decision."""
    out = []
    for stride in (3,5):
        for phase in range(stride):
            groups = [[v for n,h,v in rows if h == late and (n%stride == phase) == hit
                       and sum(v)>0] for late in (False,True) for hit in (True,False)]
            counts = tuple(map(len,groups))
            if min(counts) < 2:
                out.append((stride, phase, counts, None))
                continue
            # A band wins only to the extent that individual events outrank
            # the background. No pooling of events across the interruption.
            scores = []
            for hits,rest in (groups[:2],groups[2:]):
                def normalized(group):
                    return list(zip(*[[x/sum(v) for x in v] for v in group]))
                scores.append([sum((x>y)-(x<y) for x in a for y in b)/(len(a)*len(b))
                               for a,b in zip(normalized(hits),normalized(rest))])
            def held_out(train, test):
                best = max(train)
                return min(y for x,y in zip(train,test) if x == best)
            a,b = scores
            out.append((stride, phase, counts, round(min(held_out(a,b),held_out(b,a)),5)))
    return out


def role_spectrum(pcm, beats, rate, bpm, *, agreement=None, short=None):
    """Descriptive only: rank narrow-band recurrence on measured subdivisions."""
    from array import array
    from statistics import median
    import sys
    samples = array("h", pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    period = rate*60/bpm
    width = round(.024*rate)
    hop = round(.002*rate)
    rows = []
    for a,b in zip(beats, beats[1:]):
        if abs(b-a-period) > .05*period:
            continue
        mid = round((a+b)/2)
        if mid < 11*hop or mid+10*hop+width >= len(samples):
            continue
        def energy(i):
            return sum((samples[j]-samples[j-1])**2 for j in range(i,i+hop))
        start = max(range(mid-10*hop, mid+10*hop, hop), key=energy)
        block = samples[start:start+width]
        # Fixed frequency bank, evaluated once per measured interval.
        levels = []
        for freq in range(400, 4001, 100):
            coef = 2*math.cos(math.tau*freq/rate)
            prev = last = 0.
            for x in block:
                prev, last = last, x+coef*last-prev
            levels.append(max(0., prev*prev+last*last-coef*prev*last))
        rows.append((round((a-beats[0])/period), mid >= len(samples)//2, levels))
    if agreement is not None:
        agreement.extend(role_agreement(rows))
    if short is not None:
        short.extend(short_role_audit(rows))
    best = (0.,0.,0,0)
    for stride in (3,5):
        for phase in range(stride):
            groups = [[v for n,h,v in rows if h == late and (n%stride == phase) == hit]
                      for late in (False,True) for hit in (True,False)]
            if min(map(len,groups)) < 3:
                continue
            ratios = []
            for band in range(37):
                x,y,u,v = [median(row[band] for row in g) for g in groups]
                ratios.append(min(x/max(1.,y), u/max(1.,v)))
            peak = max(range(len(ratios)), key=ratios.__getitem__)
            second = max(v for i,v in enumerate(ratios) if abs(i-peak)>1)
            best = max(best, (round(second,3), round(ratios[peak],3), stride, phase))
    return best


def summarize_bass(corpus, rows):
    from collections import Counter
    import json
    # Separate protected layers, scalar errors and abstentions by existing route.
    shadow_counts = Counter()
    provenance = Counter()
    profiles = Counter()
    for row in rows:
        decision = row["verified_preview"]
        if decision["bpm"] is not None or decision.get("layers"):
            continue
        outcome = row.get("shadow_bass_outcome", "abstain")
        if outcome != "abstain" and row.get("terminal_pair_reference", row["pair_reference"]):
            outcome = "unsafe_pair"
        guards = row.get("shadow_bass_guards")
        if outcome != "abstain" and guards is None:
            raise ValueError("missing bass trial guards")
        signature = "".join(str(int(v)) for v in guards) if guards else "-"
        if guards:
            witnesses = row['shadow_clock']
            print('V3_BOUND_ROLE', corpus, row['case_id'], signature, outcome, row.get('shadow_bound'))
            print('V3_SHORT_ROLE', corpus, row['case_id'], signature, outcome, row.get('shadow_short'))
            print("V3_ROLE_DELTA", corpus, row["case_id"], decision["route"], outcome,
                  signature, clock_class(witnesses), row.get("shadow_agreement"))
            if signature == "0110":
                print("V3_ROLE_BANK", corpus, decision["route"], outcome,
                      clock_class(witnesses), row["shadow_profile"], row["shadow_contrast"])
            if bool(witnesses) != guards[1]:
                raise ValueError('clock provenance mismatch')
            provenance[signature, outcome, clock_class(witnesses)] += 1
            if signature == "0110":
                profiles[decision["route"], outcome, clock_class(witnesses), row["shadow_profile"]] += 1
        shadow_counts[(decision["route"] + ":" + signature, outcome)] += 1
    print('V3_EVENT_PROFILES', corpus, sorted(profiles.items()))
    print('V3_CLOCK_CLASSES', corpus, sorted(provenance.items()))
    for (route, outcome), count in sorted(shadow_counts.items()):
        print(json.dumps(dict(schema="v3_bass_counterfactual_v1", corpus=corpus, route=route, outcome=outcome, count=count), sort_keys=True))


def summarize_preview(corpus, rows):
    """Follow the complete composition admission, preserving its separate report."""
    from collections import Counter
    import hashlib
    import json
    if len(rows) != {"original": 1000, "prospective": 300}[corpus]:
        raise ValueError("incomplete preview cohort")
    before, after, routes = Counter(), Counter(), Counter()
    ledger, ids, pcms = [], set(), set()
    transitions, families = Counter(), {}
    floor_stats, floor_ledger = Counter(), []
    for row in rows:
        a, b = score_preview(row)
        cid, pcm = row["case_id"], row["pcm_sha256"]
        if (not isinstance(cid, str) or not cid or cid in ids or
                not isinstance(pcm, str) or len(pcm) != 64 or
                any(c not in "0123456789abcdef" for c in pcm) or pcm in pcms):
            raise ValueError("preview duplicate case/PCM or invalid identity")
        ids.add(cid); pcms.add(pcm)
        transition = a + "->" + b
        transitions[transition] += 1
        families.setdefault(row["family"], Counter())[transition] += 1
        before[a] += 1
        after[b] += 1
        decision = row["verified_preview"]
        routes[decision["route"]] += 1
        ledger.append([cid, pcm, decision])
        floor = row.get("stationary_floor")
        if floor is not None:
            floor_stats["captures"] += 1
            floor_stats["eligible"] += int(floor["eligible"])
            if floor["witness"] is not None:
                if not floor["eligible"]:
                    raise ValueError("ineligible stationary floor")
                floor_stats["observed"] += 1
                floor_ledger.append({"case_id":cid,"pcm_sha256":pcm,
                                     "family":row["family"],"witness":floor["witness"]})
    # A denser fitted grid can make intermediate fusion more octave-prone.
    # Require the final read-only decision to preserve the qualified coverage
    # floor of f2b8728 (run 50170745569) on each fixed corpus; no wrong scalar.
    if after["wrong"] or after["correct"] < {"original": 557, "prospective": 147}[corpus]:
        raise ValueError(f"preview wrong scalar or reduced qualified coverage: {corpus}, "
                         f"counts={dict(after)}, routes={dict(routes)}")
    if after["correct"] <= before["correct"] or after["wrong"] >= before["wrong"]:
        raise ValueError("no demonstrated paired preview improvement")
    digest = hashlib.sha256(json.dumps(ledger, sort_keys=True, allow_nan=False).encode("ascii"))
    # Diagnostic-only acoustic witnesses; no selection or original gap changed.
    if floor_stats:
        if floor_stats["captures"] != len(rows):
            raise ValueError("incomplete stationary floor inventory")
        for record in floor_ledger:
            print(json.dumps({"schema":"v3_stationary_floor_row_v1","corpus":corpus,
                              **record},sort_keys=True,allow_nan=False),flush=True)
        print(json.dumps({"schema":"v3_stationary_floor_v1","corpus":corpus,
                          "counts":floor_stats,"scope":"ACOUSTIC_EVIDENCE_ONLY",
                          "bpm_policy_change":"NONE"},sort_keys=True,allow_nan=False),flush=True)
    # Already verified public synthetic decisions only. The existing digest
    # still binds the exact ordered entries; no audio or new scoring input.
    for offset in range(0, len(ledger), 20):
        print(json.dumps({"schema": "v3_preview_ledger_v1", "corpus": corpus,
                          "offset": offset, "entries": ledger[offset:offset+20]},
                         sort_keys=True, allow_nan=False), flush=True)
    print(json.dumps({"schema": "v3_preview_paired_v1", "arm": "R01", "corpus": corpus,
                      "support": "confirmed_refined_clock",
                      "fusion": before, "preview": after, "routes": routes,
                      "transitions": transitions, "by_family_transitions": families,
                      "cases": len(rows), "decision_sha256": digest.hexdigest(),
                      "scope": "PORTABLE_SYNTHETIC", "original_release_comparison": "NOT_RUN"},
                     sort_keys=True), flush=True)


def summarize(arm, corpus, rows):
    """Score only after independent admission; never use labels in compose()."""
    from collections import Counter, defaultdict
    import hashlib
    import json
    expected = {"original": 1000, "prospective": 300}
    if corpus not in expected or len(rows) != expected[corpus] or arm not in ("A0", "R01"):
        raise ValueError("composition exact cohort scope")
    ids, pcms, decisions = set(), set(), []
    counts = defaultdict(Counter)
    for row in rows:
        cid, pcm = row["case_id"], row["pcm_sha256"]
        if cid in ids or pcm in pcms or len(pcm) != 64:
            raise ValueError("composition duplicate case or PCM")
        ids.add(cid); pcms.add(pcm)
        d = row["terminal_composition"]
        pair = row.get("terminal_pair_reference", row["pair_reference"])
        names = ("baseline", "p4p6", "p4p6_grid", "pause_correction")
        if (d["pause_correction"] is None) != (arm == "A0"):
            raise ValueError("composition pause arm coverage")
        if d["baseline"]["outcome"] != row["terminal_grid"]["before"] or d["p4p6"]["outcome"] != row["before"]:
            raise ValueError("composition original outcome ledger disagreement")
        def category(x):
            if pair:
                return "pair_hold" if x["bpm"] is None else "pair_scalar_release"
            outcome = x["outcome"]
            return "held" if outcome.startswith("held_") else "wrong" if outcome.startswith("wrong_") else outcome
        for k in ("all", row["family"]):
            c = counts[k]; c["cases"] += 1
            for name in names:
                x = d[name]
                if x is not None:
                    c[name + "_" + category(x)] += 1
                    c[name + "_route_" + x["route"]] += 1
            c["pause_gate_" + d["pause_gate"]] += 1
            if d["pause_correction"] is not None:
                a,b=d["p4p6_grid"],d["pause_correction"]
                if a["bpm"] is None and b["bpm"] is not None:
                    raise ValueError("composition forbidden pause scalar release")
                c["pause_wrong_to_correct"] += int(category(a)=="wrong" and category(b)=="correct")
                c["pause_correct_to_wrong"] += int(category(a)=="correct" and category(b)=="wrong")
        decisions.append({"case_id":cid,"pcm_sha256":pcm,**d})
    report={"schema":"v3_terminal_composition_v1","arm":arm,"corpus":corpus,
            "cases":len(rows),"by_family":{k:dict(v) for k,v in counts.items()},
            "decision_sha256":hashlib.sha256(json.dumps(decisions,sort_keys=True,allow_nan=False).encode("ascii")).hexdigest(),
            "scope":"PORTABLE_COUNTERFACTUAL_TERMINAL","product_change":"NONE","native":"NOT_RUN"}
    print(json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    return report


def density_transition(board, profile, decision, *, rate, frames):
    """Additive hold-only trial using already-admitted selected-view bins.

    A sustained pulse count may remain constant while the number of observed
    events doubles or halves. This is ambiguous (including subdivision changes),
    not evidence of a new BPM. No labels, case identity or scores enter here.
    Four equal bins; two consecutive bins per regime. Bounds are a separate
    development hypothesis, not a production threshold or acceptance rule.
    """
    if type(rate) is not int or type(frames) is not int or rate <= 0 or frames != 24 * rate:
        raise ValueError("density capture scope")
    if set(decision) != {"source", "bpm", "route"}:
        raise ValueError("density decision shape")
    result = {"decision": dict(decision), "reason": "already_held", "witness": None}
    if decision["source"] is None:
        if decision["bpm"] is not None:
            raise ValueError("density held source binding")
        return result
    key = _source(board, decision["source"])
    if decision["bpm"] != board[key]:
        raise ValueError("density measured source binding")
    result["reason"] = "no_selected_profile"
    if profile is None:
        return result
    anchor = _source(board, profile["incumbent"])
    candidates = {}
    for c in profile["candidates"]:
        k = _source(board, c["source"])
        if k in candidates or k[0] != anchor[0] or c["bpm"] != board[k]:
            raise ValueError("density original profile identity")
        candidates[k] = c
    if anchor not in candidates:
        raise ValueError("density original profile anchor")
    if key not in candidates:
        result["reason"] = "selected_source_uncovered"
        return result
    rivals = [list(k) for k in candidates if k != key and
              min(abs(math.log(board[k] / board[key] / 2)),
                  abs(math.log(board[k] / board[key] * 2))) <= .008]
    if not rivals:
        result["reason"] = "no_octave_rival"
        return result
    bins = candidates[key]["bins"]
    width = frames // 4
    if len(bins) != 4:
        raise ValueError("density section extent")
    counts = []
    for i, b in enumerate(bins):
        if (len(b) != 10 or tuple(b[:2]) != (i * width, (i + 1) * width) or
                any(type(n) is not int for n in b[:5]) or
                not 0 <= b[4] <= min(b[2], b[3]) or
                not 0 <= b[2] <= width or not 0 <= b[3] <= width):
            raise ValueError("density original section geometry")
        counts.append([b[2], b[4]])
    expected = width * board[key] / (60. * rate)
    def low(n):
        return .8 * expected <= n <= 1.2 * expected
    def high(n):
        return 1.8 * expected <= n <= 2.2 * expected
    result["reason"] = "no_sustained_density_switch"
    result["witness"] = {"source": list(key), "octave_rivals": rivals,
                         "observed_weighted_counts": counts}
    if not all(weighted >= 3 and low(weighted) for _, weighted in counts):
        return result
    obs = [observed for observed, _ in counts]
    rising = all(map(low, obs[:2])) and all(map(high, obs[2:]))
    falling = all(map(high, obs[:2])) and all(map(low, obs[2:]))
    if rising or falling:
        result["reason"] = "density_switch_up" if rising else "density_switch_down"
        result["decision"] = _decision(board, None, "density_transition_veto")
    return result


def summarize_density(arm, corpus, rows):
    """Score only the additive veto; retain the frozen composition ledger."""
    from collections import Counter, defaultdict
    import hashlib
    import json
    if arm not in ("A0", "R01") or len(rows) != {"original": 1000, "prospective": 300}.get(corpus):
        raise ValueError("density cohort scope")
    counts = defaultdict(Counter)
    ids, pcms, discrete = set(), set(), []
    for row in rows:
        cid, pcm = row["case_id"], row["pcm_sha256"]
        if cid in ids or pcm in pcms or len(pcm) != 64:
            raise ValueError("density duplicate case or PCM")
        ids.add(cid); pcms.add(pcm)
        composed = row["terminal_composition"]
        before = composed["p4p6_grid"] if arm == "A0" else composed["pause_correction"]
        trial = row["density_transition_trial"]
        after, reason = trial["decision"], trial["reason"]
        veto = reason in ("density_switch_up", "density_switch_down")
        if veto:
            if (before["source"] is None or before["bpm"] is None or
                    after["source"] is not None or after["bpm"] is not None or
                    after["route"] != "density_transition_veto" or
                    trial["witness"]["source"] != before["source"]):
                raise ValueError("density veto source/hold mismatch")
        elif before != after:
            raise ValueError("density unrelated change")
        pair = row.get("terminal_pair_reference", row["pair_reference"])
        def category(d):
            if pair:
                return "pair_hold" if d["bpm"] is None else "pair_scalar_release"
            outcome = d["outcome"]
            return "held" if outcome.startswith("held_") else "wrong" if outcome.startswith("wrong_") else outcome
        old, new = category(before), category(after)
        if veto and new not in ("held", "non_scalar_hold", "pair_hold"):
            raise ValueError("density veto outcome is not a hold")
        for group in ("all", row["family"]):
            c = counts[group]
            c["cases"] += 1
            c["before_" + old] += 1
            c["after_" + new] += 1
            c["reason_" + reason] += 1
            c["vetoes"] += int(veto)
            c["lost_correct"] += int(old == "correct" and new != "correct")
            c["removed_wrong"] += int(old == "wrong" and new != "wrong")
            c["removed_non_scalar_accept"] += int(old == "non_scalar_accept" and new != "non_scalar_accept")
        witness = {"case_id": cid, "pcm_sha256": pcm, "reason": reason,
                   "before_source": before["source"], "after_source": after["source"],
                   "before": old, "after": new, "witness": trial["witness"]}
        discrete.append(witness)
        if veto:
            print(json.dumps({"schema": "v3_density_transition_row_v1", "arm": arm, "corpus": corpus,
                              "family": row["family"], **witness}, sort_keys=True, allow_nan=False))
    report = {"schema": "v3_density_transition_v1", "arm": arm, "corpus": corpus,
              "cases": len(rows), "by_family": {k: dict(v) for k, v in counts.items()},
              "decision_sha256": hashlib.sha256(json.dumps(discrete, sort_keys=True,
                                                           allow_nan=False).encode("ascii")).hexdigest(),
              "scope": "PORTABLE_COUNTERFACTUAL_HOLD_ONLY", "native": "NOT_RUN",
              "product_change": "NONE", "blind_holdout": "NO"}
    print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
    if arm == "R01":
        summarize_spectral(rows, corpus)
    return report


def split_spectral_frames(text):
    """Remove only the contiguous, explicitly placed optional capture ledger."""
    lines = text.splitlines()
    indices = [i for i, line in enumerate(lines) if line.startswith("SPECTRAL_")]
    if not indices:
        return text, []
    first, end = indices[0], indices[-1] + 1
    if (indices != list(range(first, end)) or not first or end >= len(lines) or
            not lines[first - 1].startswith("CANDIDATE ") or
            not lines[end].startswith("PREFERENCE ")):
        raise ValueError("spectral frame chronology")
    return "\n".join(lines[:first] + lines[end:]), lines[first:end]


def admit_spectral_frames(rows, board, active, active_rows, *, frames, preview_clock=None, views=None):
    """Admit all emitted event/match inventories and independently cross-bind
    the raw view to the already replayed active-region source ledger.
    This checks emitted geometry; it does not re-extract the other seven views.
    """
    if type(frames) is not int or frames <= 0:
        raise ValueError("spectral capture extent")
    if active is None or (not active["active_regions"] and preview_clock is None):
        if rows:
            raise ValueError("spectral frames without active capture")
        return {}
    if not rows or not active_rows:
        raise ValueError("spectral complete frame ledger missing")

    def sequence(fields, count):
        values = list(map(int, fields))
        if (count != len(values) or any(not 0 <= t < frames for t in values) or
                any(a >= b for a, b in zip(values, values[1:]))):
            raise ValueError("spectral frame inventory")
        return values

    pos = 0
    events, matches = {}, {}
    for view in range(8):
        if pos >= len(rows):
            raise ValueError("spectral missing view")
        f = rows[pos].split()
        pos += 1
        if len(f) < 3 or f[:2] != ["SPECTRAL_VIEW", str(view)]:
            raise ValueError("spectral view order")
        events[view] = sequence(f[3:], int(f[2]))
        event_set = set(events[view])
        for key in (k for k in board if k[0] == view):
            if pos >= len(rows):
                raise ValueError("spectral missing source")
            f = rows[pos].split()
            pos += 1
            if len(f) < 5 or f[0] != "SPECTRAL_MATCH" or tuple(map(int, f[1:4])) != key:
                raise ValueError("spectral source order")
            match = sequence(f[5:], int(f[4]))
            if not set(match) <= event_set:
                raise ValueError("spectral foreign matched frame")
            matches[key] = match
    if pos != len(rows) or set(matches) != set(board):
        raise ValueError("spectral extra frame rows")
    if preview_clock is not None and events[4] != preview_clock:
        raise ValueError("preview raw event clock mismatch")
    if not active["active_regions"]:
        if views is not None:
            views.update(events)
        return matches
    raw_events = [int(f.split()[1]) for f in active_rows if f.startswith("ACTIVE_EVENT ")]
    raw_matches = {}
    for line in active_rows:
        if line.startswith("ACTIVE_SOURCE "):
            f = line.split()
            k = (4, int(f[1]), int(f[2]))
            if k in raw_matches:
                raise ValueError("spectral duplicate raw source")
            raw_matches[k] = sequence(f[8:], int(f[7]))
    if (raw_events != events[4] or
            raw_matches != {k: v for k, v in matches.items() if k[0] == 4}):
        raise ValueError("spectral raw frame binding")
    if views is not None:
        views.update(events)
    return matches


def _spectral_alignment(board, matches, key, endpoint, rate):
    """Use existing fusion tempo tolerance and symmetric covering alignment.
    Within the same view an equal BPM is never a substitute for source ID.
    Across views require actual one-to-one observed-frame corroboration.
    """
    if key[0] == endpoint[0] and key != endpoint:
        return None
    if abs(math.log(board[key] / board[endpoint])) > .008:
        return None
    a, b = matches[key], matches[endpoint]
    if not a or not b:
        return None
    tol = int(min(.025 * rate, .10 * 60. * rate / max(board[key], board[endpoint])))
    i = j = n = 0
    while i < len(a) and j < len(b):
        if a[i] < b[j] - tol:
            i += 1
        elif b[j] < a[i] - tol:
            j += 1
        else:
            i += 1
            j += 1
            n += 1
    if 100 * n < 85 * max(len(a), len(b)):
        return None
    return {"endpoint": list(endpoint), "selected_count": len(a),
            "endpoint_count": len(b), "matched": n, "tolerance_frames": tol}


def spectral_layer_veto(board, active, decision, *, frames, rate):
    """Separate hold-only trial: independent sustained spectral layers.

    Consume the existing PCM-bound B1c receipt, never family/score labels.
    Covered edges and unmeasured spectral separation are not sufficient.
    A raw-board layer witness may veto an incumbent from another view only
    with actual source-linked phase corroboration. Never substitute a
    source or manufacture a tempo.
    """
    if set(decision) != {"source", "bpm", "route"}:
        raise ValueError("spectral decision shape")
    result = {"decision": dict(decision), "reason": "already_held", "witness": None}
    if decision["source"] is None:
        if decision["bpm"] is not None:
            raise ValueError("spectral held source binding")
        return result
    key = _source(board, decision["source"])
    if decision["bpm"] != board[key]:
        raise ValueError("spectral measured source binding")
    result["reason"] = "no_active_region_evidence"
    if active is None:
        return result
    count = active["active_regions"]
    if type(count) is not int or count < 0:
        raise ValueError("spectral active region inventory")
    if count < 2:
        return result
    if (active["pcm_flux_replay"] != "PASS_RELATIVE_TO_EMITTED_RAW_EVENTS" or
            type(active["pcm_flux_events"]) is not int or active["pcm_flux_events"] <= 0):
        raise ValueError("spectral PCM binding")
    if type(rate) is not int or rate <= 0 or set(frames) != set(board):
        raise ValueError("spectral complete selected frame binding")
    edges = active["edges"]
    if active["uncovered"] != sum(e["cover"] is None for e in edges):
        raise ValueError("spectral uncovered inventory")
    selected = []
    sustained = False
    for edge in edges:
        a, b = (_source(board, edge[k]) for k in ("a", "b"))
        if a == b or a[0] != 4 or b[0] != 4 or board[a] <= board[b]:
            raise ValueError("spectral original layer sources")
        if edge["cover"] is not None:
            cover = _source(board, edge["cover"])
            if cover in (a, b) or cover[0] != 4:
                raise ValueError("spectral original cover source")
        regions = edge["regions"]
        if len(regions) != count:
            raise ValueError("spectral region extent")
        for region in regions:
            if (any(type(region[k]) is not bool for k in ("sustained", "measured", "distinct")) or
                    (region["distinct"] and not region["measured"]) or
                    type(region["joint_frames"]) is not int or region["joint_frames"] < 0 or
                    (region["sustained"] and not region["joint_frames"])):
                raise ValueError("spectral region witness")
        if edge["cover"] is None and all(r["sustained"] and r["measured"] and r["distinct"] for r in regions):
            sustained = True
            links = [link for endpoint in (a, b)
                     if (link := _spectral_alignment(board, frames, key, endpoint, rate)) is not None]
            if links:
                selected.append({"a": list(a), "b": list(b), "regions": [dict(r) for r in regions],
                                 "source_links": links})
    result["reason"] = "unlinked_sustained_layers" if sustained else "no_independent_sustained_layers"
    if selected:
        result["reason"] = "independent_sustained_layers"
        result["witness"] = {"source": list(key), "edges": selected}
        result["decision"] = _decision(board, None, "spectral_layer_veto")
    return result


def summarize_spectral(rows, corpus):
    """Independent downstream scoring, including retained unsafe outcomes."""
    from collections import Counter, defaultdict
    import hashlib
    import json
    if len(rows) != {"original": 1000, "prospective": 300, "compound": 116}.get(corpus):
        raise ValueError("spectral cohort scope")
    ids, pcms, evidence = set(), set(), []
    counts = defaultdict(Counter)
    for row in rows:
        cid, pcm = row["case_id"], row["pcm_sha256"]
        if cid in ids or pcm in pcms or len(pcm) != 64:
            raise ValueError("spectral duplicate case or PCM")
        ids.add(cid)
        pcms.add(pcm)
        before = row["density_transition_trial"]["decision"]
        trial = row["spectral_layer_trial"]
        after = trial["decision"]
        veto = trial["reason"] == "independent_sustained_layers"
        if veto:
            if (before["source"] is None or before["bpm"] is None or after["source"] is not None or
                    after["bpm"] is not None or after["route"] != "spectral_layer_veto" or
                    trial["witness"]["source"] != before["source"] or not trial["witness"]["edges"] or
                    any(not e["source_links"] for e in trial["witness"]["edges"])):

                raise ValueError("spectral veto binding")
        elif before != after:
            raise ValueError("spectral unrelated decision change")
        pair = row.get("terminal_pair_reference", row["pair_reference"])
        def category(d):
            if pair:
                return "pair_hold" if d["bpm"] is None else "pair_scalar_release"
            outcome = d["outcome"]
            return "held" if outcome.startswith("held_") else "wrong" if outcome.startswith("wrong_") else outcome
        old, new = category(before), category(after)
        for group in ("all", row["family"]):
            c = counts[group]
            c["cases"] += 1
            c["before_" + old] += 1
            c["after_" + new] += 1
            c["vetoes"] += int(veto)
            c["lost_correct"] += int(old == "correct" and new != "correct")
            c["removed_unsafe"] += int(old in ("non_scalar_accept", "pair_scalar_release") and new in ("non_scalar_hold", "pair_hold"))
            c["removed_wrong"] += int(old == "wrong" and new == "held")
        evidence.append({"case_id": cid, "pcm_sha256": pcm, "family": row["family"], "before": before,
                         "trial": trial})
        if veto:
            print(json.dumps({"schema": "v3_spectral_layer_row_v2", "corpus": corpus, **evidence[-1]},
                             sort_keys=True, allow_nan=False))
    report = {"schema": "v3_spectral_layer_v2", "corpus": corpus, "cases": len(rows),
              "development_verdict": ("REJECT_LOST_CORRECT" if counts["all"]["lost_correct"] else
                                      "NO_CORRECTION" if not (counts["all"]["removed_unsafe"] or counts["all"]["removed_wrong"]) else
                                      "REVIEW_REQUIRED"),
              "by_family": {k: dict(v) for k, v in counts.items()},
              "decision_sha256": hashlib.sha256(json.dumps(evidence, sort_keys=True, allow_nan=False).encode("ascii")).hexdigest(),
              "scope": "PORTABLE_COUNTERFACTUAL_HOLD_ONLY", "native": "NOT_RUN",
              "product_change": "NONE", "blind_holdout": "NO"}
    print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
    return report
