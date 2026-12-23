"""Review II additional predeclared synthetic development controls, not blind audio."""
from array import array
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import hashlib
import json
import math
import random
import sys
import music_matrix as matrix
import music_prospective_matrix as prospective
import music_role_context as roles

PHASE_IDS=("m1_0600","m1_0708","p5_0240","p5_0241","p5_0245","p5_0255","p5_0256")
OFFSETS=(0.,.035,.070,.140)
# New 96-BPM generator inspired by the documented causal factors. The
# review's exact external PCM generator was not supplied; do not identify
# these new bytes as its 847e... fixture.
ACCENT_CASES=(
    ("weak_no_noise_no_pause",96.,.045,False,False,False),
    ("weak_no_noise_pause",96.,.045,False,True,False),
    ("weak_noise_pause_018",96.,.018,True,True,False),
    ("weak_noise_pause_045",96.,.045,True,True,False),
    ("weak_noise_pause_110",96.,.11,True,True,False),
    ("reversed_noise_pause",96.,.045,True,True,True),
    ("reversed_noise_no_pause",96.,.045,True,False,True),
    ("genuine_192",192.,0.,True,True,False),
)

def accent_pcm(bpm,sub,noise,paused,reverse):
    rng=random.Random(20261210)
    rate=matrix.RATE;buf=[0.]*matrix.FRAMES
    period=60./bpm
    def hit(t,gain,hz,width):
        first=round(t*rate)
        for j in range(width):
            at=first+j
            if 0<=at<len(buf):
                buf[at]+=gain*math.exp(-5*j/width)*math.sin(2*math.pi*hz*j/rate)
    n=0
    while .21+n*period<24.:
        t=.21+n*period
        main=.44*(1. if n%4==0 else .72)
        a,b=(sub,main) if reverse else (main,sub)
        hit(t,a,95.,720)
        if b:
            hit(t+period/2,b,1250.,240)
        n+=1
    pcm=array("h",(round(max(-.94,min(.94,x+(rng.uniform(-.0007,.0007) if noise else 0.)))*32767) for x in buf))
    if sys.byteorder!="little":
        pcm.byteswap()
    out=bytearray(pcm.tobytes())
    if paused:
        for a,b in ((4.6,7.9),(16.4,19.3)):
            lo,hi=2*round(a*rate),2*round(b*rate)
            out[lo:hi]=bytes(hi-lo)
    return bytes(out)


def fixtures():
    plans={c[0]:c for c in matrix.cases()+prospective.cases()}
    for cid in PHASE_IDS:
        c=plans[cid];original=cid.startswith("m1_")
        for offset in OFFSETS:
            pcm=(matrix.render if original else prospective.render)(c,secondary_offset=offset)
            refs=matrix.reference(c) if original else (c[2],c[2]*2/3)
            yield (f"{cid}_phase_{round(offset*1000):03d}",c if original else prospective.score_case(c),
                   pcm,"pair_reference",refs)
    for i,(name,bpm,sub,noise,paused,reverse) in enumerate(ACCENT_CASES):
        yield ("role96_"+name,(f"role96_{i:02d}","straight",bpm,0),
               accent_pcm(bpm,sub,noise,paused,reverse),"scalar",(bpm,))


def evaluate(binary,analyze_pcm,jobs,guarded):
    planned=list(fixtures())
    if len(planned)!=36 or len({q[0] for q in planned})!=36:
        raise ValueError("role controls extent")
    def run(item):
        cid,case,pcm,kind,refs=item
        row,_,_,transition,_,capture=analyze_pcm(binary,pcm,case)
        digest=hashlib.sha256(pcm).hexdigest()
        if row["pcm_sha256"]!=digest or transition["pcm_sha256"]!=digest:
            raise ValueError("role control PCM provenance")
        guard=row["role_guard"] if guarded else {"regional":[],"rivals":[]}
        result=roles.outcome(transition["after"],row["pause_trial"],guard)
        def category(out):
            if out["bpm"] is None:
                return "hold"
            if kind=="pair_reference":
                return "unsafe_scalar"
            return "correct" if out["result"]=="correct" else "wrong"
        layer=row["strict_layer_bpms"]
        pair="no_pair"
        if layer is not None:
            pair="correct_pair" if kind=="pair_reference" and any(all(abs(a-b)<=matrix.TOLERANCE for a,b in zip(layer,r)) for r in (refs,refs[::-1])) else "unexpected_pair"
        report=dict(id=cid,kind=kind,pcm=digest,p4p6=category(transition["after"]),
                    result=category(result),bpm=result["bpm"],pair=pair,pair_sources=row["strict_layer_sources"],guard=guard)
        if guarded:
            return report, None
        decision=capture["verified_preview"]
        outcome=category({"bpm":decision["bpm"],"result":decision["outcome"]})
        if outcome in ("wrong", "unsafe_scalar") or (report["p4p6"]=="correct" and outcome!="correct"):
            raise ValueError("role preview unsafe scalar, wrong octave or lost correct decision")
        return report, (cid, digest, kind, outcome, decision)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        results=list(pool.map(run,planned))
    if not guarded:
        preview=[v for _,v in results]
        counts=Counter(kind+"_"+outcome for _,_,kind,outcome,_ in preview)
        print(json.dumps(dict(schema="v3_preview_roles_v1", cases=len(preview), counts=counts,
              decision_sha256=hashlib.sha256(json.dumps(preview,sort_keys=True,allow_nan=False).encode("ascii")).hexdigest(),
              scope="PORTABLE_SYNTHETIC"),sort_keys=True),flush=True)
    return [r for r,_ in results]


def summarize(before,after):
    if len(before)!=36 or len(after)!=36 or [(r["id"],r["pcm"],r["kind"]) for r in before]!=[(r["id"],r["pcm"],r["kind"]) for r in after]:
        raise ValueError("role control pair identity")
    counts=Counter()
    for a,b in zip(before,after):
        counts[b["kind"]+"_scalar_"+a["result"]+"_to_"+b["result"]]+=1
        counts[b["kind"]+"_pair_"+a["pair"]+"_to_"+b["pair"]]+=1
        print(json.dumps(dict(schema="v3_r03_new_control_v1",before=a,after=b),sort_keys=True,allow_nan=False))
    report=dict(schema="v3_r03_new_controls_v1",cases=len(after),counts=dict(counts),
                pcm_manifest_sha256=hashlib.sha256("\n".join(r["pcm"] for r in after).encode("ascii")).hexdigest(),
                scope="28_phase_controls_and_8_new_accent_controls_not_exact_external_generator",
                product_change="NONE",native="NOT_RUN")
    print(json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    return report
