"""B1b separate pause-conditioned comparison, exact public synthetic PCM."""
from array import array
from collections import Counter, defaultdict
import hashlib
import json
import math
import sys
import music_matrix as matrix

REASONS=("no_observed_pause","insufficient_active","no_unique_role","local_missing",
         "tempo_structure_conflict","layer_structure_conflict","covering_layer_conflict","unique_role")

def split(text):
    lines=text.splitlines()
    tags=[i for i,line in enumerate(lines) if line.startswith("PAUSE_")]
    if not tags:
        return text,None
    i=tags[0]
    if not lines[i].startswith("PAUSE_HEADER ") or not lines[-1].startswith("COMPLETE ") or tags!=list(range(i,len(lines)-1)):
        raise ValueError("pause receipt chronology")
    return "\n".join(lines[:i]+lines[-1:]),lines[i:-1]

def pcm_peak(pcm,begin,end):
    # Independent RMS of the same complete, half-open FFT windows, not a
    # replay of onset extraction. At fixed 16 kHz, n=512 and hop=80.
    if len(pcm)!=matrix.FRAMES*2:
        raise ValueError("pause PCM extent")
    n=256
    while n<matrix.RATE*.025:
        n*=2
    hop=max(1,matrix.RATE//200)
    first=max(0,(begin-n//2+hop-1)//hop)
    last=min((matrix.FRAMES-n)//hop,(end-1-n//2)//hop)
    if first>last:
        raise ValueError("pause missing observed PCM")
    samples=array("h");samples.frombytes(pcm)
    if sys.byteorder!="little":
        samples.byteswap()
    # PCM16 / 32768 is exactly representable; integer squares avoid
    # accumulating floating point rounding before the final square root.
    total=sum(x*x for x in samples[first*hop:first*hop+n])
    peak=total
    for i in range(first+1,last+1):
        a=(i-1)*hop
        total-=sum(x*x for x in samples[a:a+hop])
        total+=sum(x*x for x in samples[a+n:a+n+hop])
        peak=max(peak,total)
    return math.sqrt(peak/n)/32768

def context_reference(events,pcm,lo,hi,radius):
    # Independent PCM replay, no engine-produced loudness anchor is trusted.
    peaks=sorted(((-pcm_peak(pcm,max(0,t-radius),min(matrix.FRAMES,t+radius+1)),t)
                  for t in events if lo<=t<=hi))
    selected=[]
    for neg,t in peaks:
        if -neg<=1e-12 or any(abs(t-u)<=2*radius for _,u in selected):
            continue
        selected.append((neg,t))
        if len(selected)==3:
            return -selected[1][0]
    return None

def replay_gaps(events,pcm,*,allow_contextual=False):
    # Replay every adjacent pair on the emitted original raw event clock.
    # This proves gap completeness relative to that clock, not independent
    # onset extraction. All acoustic RMS values come from the input PCM.
    radius=int(.045*matrix.RATE);guard=2*radius
    gaps=[];contextual=[]
    for a,b in zip(events,events[1:]):
        if b-a<2*matrix.RATE+2*guard:
            continue
        lo,hi=a+guard,b-guard
        left=pcm_peak(pcm,max(0,a-radius),min(matrix.FRAMES,a+radius+1))
        right=pcm_peak(pcm,max(0,b-radius),min(matrix.FRAMES,b+radius+1))
        if min(left,right)<=1e-12:
            continue
        peak=pcm_peak(pcm,lo,hi)
        if peak<=.1*min(left,right):
            gaps.append((a,b,lo,hi,peak,left,right,False))
        elif allow_contextual:
            before=context_reference(events,pcm,max(0,a-2*matrix.RATE),a,radius)
            after=context_reference(events,pcm,b,min(matrix.FRAMES,b+2*matrix.RATE),radius)
            if before is not None and after is not None and peak<=.1*min(before,after):
                contextual.append((a,b,lo,hi,peak,before,after,True))
    return gaps or contextual

def spans(gaps):
    if not gaps:
        return []
    active=[];start=0
    for g in gaps:
        if g["begin"]-start<3*matrix.RATE:
            return []
        active.append((start,g["begin"]));start=g["end"]
    if matrix.FRAMES-start<3*matrix.RATE:
        return []
    active.append((start,matrix.FRAMES))
    return active if sum(b-a for a,b in active)>=matrix.FRAMES//2 else []

def bin_count(active):
    n=0
    for a,b in active:
        while a<b:
            a+=b-a if b-a<9*matrix.RATE else 6*matrix.RATE
            n+=1
    return n

def choose(roles):
    board=[r for r in roles if r["gate"]=="eligible"]
    if not board:
        return None
    source=None
    for i in range(len(board[0]["scores"])):
        best=max(board,key=lambda r:r["scores"][i])
        score=best["scores"][i]
        if score<=0 or any(r is not best and r["scores"][i]>=.92*score for r in board):
            return None
        if source is not None and source!=best["source"]:
            return None
        source=best["source"]
    return source

def admit(lines,board,pcm,*,allow_contextual=False):
    if not lines:
        raise ValueError("pause receipt missing")
    h=lines[0].split()
    if len(h)!=8 or h[0]!="PAUSE_HEADER" or h[1] not in REASONS:
        raise ValueError("pause header")
    reason=h[1];ng,nr=map(int,h[2:4])
    def source(fields):
        a,b=map(int,fields)
        if (a,b)==(0,0):
            return None
        key=(4,a,b)
        if key not in board:
            raise ValueError("pause foreign global source")
        return list(key)
    proposed=source(h[4:6]);chosen=source(h[6:8])
    if ng<0 or nr<0 or len(lines)!=2+ng+nr:
        raise ValueError("pause receipt extent")
    e=lines[1].split()
    if len(e)<2 or e[0]!="PAUSE_EVENTS":
        raise ValueError("pause raw event inventory missing")
    count=int(e[1]);events=list(map(int,e[2:]))
    if (count!=len(events) or count>matrix.FRAMES or
            any(not 0<=f<matrix.FRAMES for f in events) or
            any(a>=b for a,b in zip(events,events[1:]))):
        raise ValueError("pause raw event clock")
    expected_gaps=replay_gaps(events,pcm,allow_contextual=allow_contextual)
    if ng!=len(expected_gaps):
        raise ValueError("pause complete quiet gap inventory")
    gaps=[];previous=-1
    radius=int(.045*matrix.RATE);guard=2*radius
    for line,expected_gap in zip(lines[2:2+ng],expected_gaps):
        f=line.split()
        tag="PAUSE_CONTEXT_GAP" if expected_gap[7] else "PAUSE_GAP"
        if len(f)!=8 or f[0]!=tag:
            raise ValueError("pause gap row")
        a,b,lo,hi=map(int,f[1:5]);peak,left,right=map(float,f[5:8])
        if not (0<=a<b<matrix.FRAMES and a>=previous and lo==a+guard and hi==b-guard and hi-lo>=2*matrix.RATE and
                all(math.isfinite(x) for x in (peak,left,right)) and 0<=peak<=.1*min(left,right) and min(left,right)>1e-12):
            raise ValueError("pause gap geometry or energy")
        if (a,b,lo,hi)!=expected_gap[:4]:
            raise ValueError("pause adjacent raw event source")
        if any(not math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-12) for x,y in zip(expected_gap[4:7],(peak,left,right))):
            raise ValueError("pause PCM energy mismatch")
        gap=dict(before=a,after=b,begin=lo,end=hi,peak=peak,left=left,right=right)
        if expected_gap[7]:
            gap["contextual"]=True
        gaps.append(gap);previous=b
    active=spans(gaps)
    expected=[k for k in board if k[0]==4] if active else []
    if nr!=len(expected):
        raise ValueError("pause complete raw board")
    roles=[]
    for key,line in zip(expected,lines[2+ng:]):
        f=line.split()
        if len(f)<7 or f[0]!="PAUSE_ROLE":
            raise ValueError("pause role row")
        k=(4,int(f[1]),int(f[2]));bpm=float(f[3]);gate=f[4]
        if k!=key or bpm!=board[key] or gate not in ("eligible","active_unqualified") or f[5] not in ("0","1"):
            raise ValueError("pause exact role source")
        count=int(f[6]);scores=list(map(float,f[7:]));local=f[5]=="1"
        if count!=len(scores) or any(not math.isfinite(x) or not 0<=x<=1.00000000001 for x in scores):
            raise ValueError("pause score shape")
        if (gate=="eligible" and count!=bin_count(active)) or (gate!="eligible" and (count or local)):
            raise ValueError("pause gate witness")
        roles.append(dict(source=list(k),bpm=bpm,gate=gate,local=local,scores=scores))
    if proposed!=choose(roles):
        raise ValueError("pause pre-veto selection replay")
    if not gaps:
        expected_reason="no_observed_pause"
    elif not active:
        expected_reason="insufficient_active"
    elif proposed is None:
        expected_reason="no_unique_role"
    elif not next(r for r in roles if r["source"]==proposed)["local"]:
        expected_reason="local_missing"
    else:
        expected_reason=None
    if expected_reason is not None:
        if reason!=expected_reason or chosen is not None:
            raise ValueError("pause hold reason binding")
    elif reason=="unique_role":
        if chosen!=proposed:
            raise ValueError("pause selected source mismatch")
    elif reason not in ("tempo_structure_conflict","layer_structure_conflict","covering_layer_conflict") or chosen is not None:
        raise ValueError("pause structural veto binding")
    return dict(gaps=gaps,roles=roles,proposed=proposed,source=chosen,reason=reason)

def score_case(case,trial,board):
    def score(key):
        if key is None:
            return None
        return matrix.outcome(case,(board[tuple(key)],"b1b_pause_research",board))
    return dict(trial,proposal_outcome=score(trial["proposed"]),outcome=score(trial["source"]))

def summarize(original,stress,projected):
    if (len(original),len(stress),len(projected))!=(1000,300,1300):
        raise ValueError("pause cohort extent")
    captures=[x[0] for x in original]+[x[0] for x in stress]
    counts=defaultdict(Counter);paired=defaultdict(Counter);rows=[]
    def category(out,kind):
        if kind=="pair_reference":
            return "scalar_hold" if out["bpm"] is None else "scalar_release"
        s=out["result"]
        return "held" if s.startswith("held_") else "wrong" if s.startswith("wrong_") else s
    for p,r in zip(projected,captures):
        if (r["case_id"],r["family"],r["pcm_sha256"])!=(p["id"],p["family"],p["pcm"]):
            raise ValueError("pause capture identity")
        t=r["pause_trial"];kind="pair_reference" if p["family"]=="dual_layer" else p["kind"]
        before=p["p4p6"];after=t["outcome"] if t["source"] is not None else before
        # The overlay is label-blind and never substitutes the pre-veto
        # proposal. Retain the incumbent when this experiment abstains.
        for value in (t["proposal_outcome"],t["outcome"]):
            if value is not None and (value["case_id"],value["family"])!=(p["id"],p["family"]):
                raise ValueError("pause result identity")
        group=("original" if p["id"].startswith("m1_") else "prospective")+"/"+kind
        for label in (group,group+"/"+p["family"]):
            c=counts[label];c["cases"]+=1
            c["observed_pause"]+=int(bool(t["gaps"]))
            c["reason_"+t["reason"]]+=1
            c["qualified_roles"]+=sum(x["gate"]=="eligible" for x in t["roles"])
            c["proposal"]+=int(t["proposed"] is not None)
            c["selection"]+=int(t["source"] is not None)
            if t["proposal_outcome"] is not None:
                c["proposal_"+category(t["proposal_outcome"],kind)]+=1
            old,new=category(before,kind),category(after,kind)
            c["p4p6_"+old]+=1;c["b1b_"+new]+=1
            paired[label][old+"_to_"+new]+=1
        if t["gaps"]:
            print(json.dumps({"schema":"v3_b1b_pause_witness_v1","id":p["id"],"family":p["family"],"pcm":p["pcm"],
                              "gaps":t["gaps"],"proposed":t["proposed"],"source":t["source"],"reason":t["reason"],
                              "before":before,"proposal_outcome":t["proposal_outcome"],"after":after},sort_keys=True,allow_nan=False))
        rows.append(dict(id=p["id"],pcm=p["pcm"],gaps=[(g["before"],g["after"],g["begin"],g["end"]) for g in t["gaps"]],
                         roles=[(x["source"],x["gate"],x["local"]) for x in t["roles"]],reason=t["reason"],
                         proposed=t["proposed"],source=t["source"],outcome=category(after,kind)))
    if len({r["pcm"] for r in rows})!=1300 or len({r["id"] for r in rows})!=1300:
        raise ValueError("pause distinct PCM/case inventory")
    expected={"original/scalar":600,"original/pair_reference":200,"original/non_scalar":200,
              "prospective/scalar":180,"prospective/pair_reference":30,"prospective/non_scalar":90}
    if any(counts[k]["cases"]!=n for k,n in expected.items()):
        raise ValueError("pause denominator mismatch")
    report={"schema":"v3_b1b_pause_overlay_v1","cases":1300,"baseline":"R01_P4P6_same_capture",
            "counts":{k:dict(v) for k,v in counts.items()},"paired":{k:dict(v) for k,v in paired.items()},
            "discrete_sha256":hashlib.sha256("\n".join(json.dumps(r,sort_keys=True) for r in rows).encode("ascii")).hexdigest(),
            "pcm_manifest_sha256":hashlib.sha256("\n".join(r["pcm"] for r in rows).encode("ascii")).hexdigest(),
            "scope":"observed_quiet_interior_raw_active_regions","pcm_rms_replay":"PASS",
            "gap_inventory_replay":"PASS_RELATIVE_TO_EMITTED_RAW_EVENTS",
            "local_and_onset_replay":"NOT_RUN","native":"NOT_RUN","timing":"NOT_MEASURED",
            "blind_holdout":"NO","product_change":"NONE","acceptance":"NOT_ATTESTED"}
    print(json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    return report
