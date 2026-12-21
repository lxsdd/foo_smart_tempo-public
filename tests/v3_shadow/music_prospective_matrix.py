#!/usr/bin/env python3
"""Separate public synthetic P4 stress corpus; not a blind or native holdout.

Frozen before measuring this corpus. No case descriptor reaches the analyzer:
the shared original executable receives only 24-second PCM16LE.
"""
from array import array
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import random
import sys
import music_matrix as matrix

SEED = 0x50345332
TEMPI = (77, 95, 117, 137, 153, 177)
FAMILIES = ("accented", "subdivision", "backbeat", "dropout", "syncopated",
            "gain_change", "octave_switch", "tempo_ramp", "dual_layer", "irregular")
NON_SCALAR = frozenset(("octave_switch", "tempo_ramp", "dual_layer", "irregular"))

def cases():
    return [(f"p5_{i:04d}", family, bpm, v)
            for i, (family, bpm, v) in enumerate(
                (f, b, v) for f in FAMILIES for b in TEMPI for v in range(5))]

def score_case(case):
    cid, family, bpm, v = case
    if family not in FAMILIES:
        raise ValueError("unknown prospective family")
    # Reuse original scalar outcome semantics. The generator's varying
    # or simultaneous tempo schedules are explicitly non-scalar controls.
    return cid, "tempo_change" if family in NON_SCALAR else "straight", bpm, v

def render(case,*,secondary_offset=None):
    cid, family, bpm, v = case
    if secondary_offset is not None and (family!="dual_layer" or not math.isfinite(secondary_offset) or not 0<=secondary_offset<=.14):
        raise ValueError("prospective secondary phase control")
    if family not in FAMILIES or bpm not in TEMPI or not 0 <= v < 5:
        raise ValueError("prospective fixture")
    rng = random.Random(SEED ^ int(cid[3:]))
    rate, frames = matrix.RATE, matrix.FRAMES
    signal = [0.] * frames
    phase = .21 + .031*v
    period = 60./bpm
    # Different envelopes, timbres, and phase offsets from original matrix.
    def hit(t, gain, freq, seconds, kind):
        start = round(t*rate)
        width = round(seconds*rate)
        for j in range(width):
            at = start+j
            if 0 <= at < frames:
                u = j/width
                env = min(1.,u*18.)*(1.-u)**2
                a = 2*math.pi*freq*j/rate
                if kind == 0:
                    wave = .75*math.sin(a)+.25*math.sin(1.47*a)
                elif kind == 1:
                    wave = .60*math.sin(a)+.40*rng.uniform(-1.,1.)
                else:
                    wave = rng.uniform(-1.,1.)
                signal[at] += gain*env*wave

    def beat(t, n, p):
        if family == "dropout" and ((4.7+v*.45 <= t < 7.6+v*.55) or
                                    (15.1-v*.25 <= t < 18.4-v*.15)):
            return
        if family == "syncopated":
            if n%8 == 6:
                return
            if n%4 == 2:
                t += (.17+.025*v)*p
        meter = (3, 4, 5, 6, 7)[v]
        amp = .46*(1. if n%meter==0 else .72)
        if family == "backbeat":
            amp = .43*(1. if n%2==0 else .68+.055*v)
        if family == "gain_change":
            amp *= (1., .30+.05*v, .72, .40+.05*v)[min(3,int(t/6))]
        hit(t, amp, 95+17*v, .038+.006*v, 0)
        if n%2 == 1:
            hit(t, amp*.32, 510+43*v, .027, 1)
        if family != "dual_layer":
            sub = (.17+.035*v) if family=="subdivision" else (.055+.018*v)
            if family=="gain_change":
                sub *= (1., .30+.05*v, .72, .40+.05*v)[min(3,int(t/6))]
            offset = (.46+.025*v) if family=="subdivision" else .5
            hit(t+p*offset, sub, 1250+90*v, .018, 2)
            if family=="subdivision" and n%3==0:
                hit(t+p*.25, sub*.60, 810+30*v, .014, 1)

    if family == "irregular":
        t=phase
        while t<24:
            hit(t, rng.uniform(.10,.52),rng.uniform(85,2500),rng.uniform(.016,.09),rng.randrange(3))
            t+=rng.uniform(.13,1.22)
    else:
        t=phase
        n=0
        while t<24:
            p=period
            if family=="octave_switch" and t>=12:
                p=period*(.5 if v%2==0 else 2.)
            elif family=="tempo_ramp":
                p=period/(.80+.45*t/24.)
            beat(t+rng.uniform(-.0025,.0025),n,p)
            t+=p
            n+=1
        if family=="dual_layer":
            t=phase+(.07 if secondary_offset is None else secondary_offset)
            while t<24:
                hit(t,.25+.05*v,690+55*v,.049,1)
                t+=period*1.5
    noise=.0007*(v+1)
    pcm=array("h",(round(max(-.94,min(.94,x+rng.uniform(-noise,noise)))*32767) for x in signal))
    if pcm.itemsize!=2:
        raise RuntimeError("PCM16 unavailable")
    if sys.byteorder!="little":
        pcm.byteswap()
    return pcm.tobytes()

def run_case(binary, case, analyze_pcm, *, render_pcm=None):
    pcm=(render_pcm or render)(case)
    if len(pcm)!=matrix.FRAMES*2:
        raise ValueError("prospective PCM extent")
    row,profile,section,transition,fate,trial=analyze_pcm(binary,pcm,score_case(case))
    digest=hashlib.sha256(pcm).hexdigest()
    if row["pcm_sha256"]!=digest or section["pcm_sha256"]!=digest or transition["pcm_sha256"]!=digest or fate["pcm_sha256"]!=digest or trial["pcm_sha256"]!=digest:
        raise ValueError("prospective PCM binding")
    cid,family,bpm,_=case
    pair=None
    if family=="dual_layer" and row["strict_layer_bpms"] is not None:
        x,y=row["strict_layer_bpms"]
        pair="correct_pair" if any(abs(x-a)<=matrix.TOLERANCE and abs(y-b)<=matrix.TOLERANCE
            for a,b in ((bpm,bpm*2/3),(bpm*2/3,bpm))) else "unexpected_pair"
    result={"case_id":cid,"family":family,"reference_kind":"non_scalar" if family in NON_SCALAR else "scalar",
            "pcm_sha256":digest,"baseline":dict(row["baseline"],family=family),
            "before":dict(section["before"],family=family),"after":dict(section["after"],family=family),
            "section_source":section["source"],"strict_pair":pair,
            "strict_layer_sources":row["strict_layer_sources"],
            "selected_profile":profile is not None}
    if "late_trial" in row:
        late=row["late_trial"]
        result["late_trial"]=dict(late,outcome=dict(late["outcome"],family=family))
    if "pause_trial" in row:
        result["active_conflict"]=row["active_conflict"]
        if "role_guard" in row:
            result["role_guard"]=row["role_guard"]
        pause=row["pause_trial"]
        result["pause_trial"]=dict(pause,**{k:None if pause[k] is None else dict(pause[k],family=family)
                                           for k in ("proposal_outcome","outcome")})
    # Preserve the admitted grid receipt alongside, not in place of, the
    # separate R01 late decision. Only the new terminal trial consumes this
    # reference classification; historical scalar/P9 labels stay unchanged.
    conflict=dict(trial,family=family)
    if "terminal_grid" in conflict:
        conflict["terminal_pair_reference"]=family=="dual_layer"
    return result,dict(transition,family=family,before=dict(transition["before"],family=family),
                       after=dict(transition["after"],family=family)),dict(fate,family=family),conflict

def evaluate(binary, analyze_pcm, jobs, *, render_pcm=None):
    expected=cases()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(lambda c:run_case(binary,c,analyze_pcm,render_pcm=render_pcm),expected))

def summarize(rows, original_digests):
    expected=cases()
    if [(r["case_id"],r["family"]) for r in rows]!=[(c[0],c[1]) for c in expected]:
        raise ValueError("prospective exact case coverage")
    digests=[r["pcm_sha256"] for r in rows]
    if len(set(digests))!=len(rows) or set(digests)&set(original_digests):
        raise ValueError("prospective duplicate or original PCM overlap")
    counts=defaultdict(Counter)
    for row in rows:
        a,b=row["before"]["result"],row["after"]["result"]
        c=counts[row["family"]]
        c["cases"]+=1
        for arm in ("baseline","before","after"):
            c[arm+"_"+row[arm]["result"]]+=1
            c[arm+"_octave_error"]+=int(row[arm]["octave_error"])
        c["changes"]+=int(row["section_source"] is not None)
        c["new_correct"]+=int(a!="correct" and b=="correct")
        c["lost_correct"]+=int(a=="correct" and b!="correct")
        wrong=lambda s:s.startswith("wrong_") or s=="non_scalar_accept"
        c["new_wrong"]+=int(not wrong(a) and wrong(b))
        c["removed_wrong"]+=int(wrong(a) and not wrong(b))
        if row["section_source"] is None and row["before"]!=row["after"]:
            raise ValueError("unrelated prospective change")
        if not row["selected_profile"] and row["section_source"] is not None:
            raise ValueError("held input recommendation")
        if row["strict_pair"] is not None:
            c[row["strict_pair"]]+=1
    return {"schema":"v3_music_prospective_stress_v1","cases":len(rows),
            "by_family":{k:dict(v) for k,v in counts.items()},
            "pcm_manifest_sha256":hashlib.sha256("\n".join(digests).encode("ascii")).hexdigest(),
            "result_rows_sha256":hashlib.sha256("\n".join(json.dumps(r,sort_keys=True,allow_nan=False)
                                              for r in rows).encode("ascii")).hexdigest(),
            "original_overlap":0,"product_change":"NONE","native":"NOT_RUN",
            "blind_holdout":"NO","acceptance":"NOT_ATTESTED"}
