"""Admit original first-decisive pulse fates, then evaluate reference coverage."""
from collections import Counter,defaultdict
import hashlib
import json
import math
import music_matrix as matrix

EARLY={"terminal","ineligible","layer_conflict"}
ENERGY={"no_support","zero_score","half_tie","half_change","region_missing","recommended"}
FATES={"range","occupancy","coherence","event_fraction","bins","half_energy","admitted"}

def split_trace(text):
    lines=text.splitlines()
    markers=[i for i,s in enumerate(lines) if s.startswith("FATE_ROUTE ")]
    if len(markers)!=1:
        raise ValueError("pulse fate route cardinality")
    i=markers[0]
    if i==0 or i>=len(lines)-1 or not lines[i-1].startswith("TRANSITION ") or not lines[-1].startswith("COMPLETE "):
        raise ValueError("pulse fate chronology")
    if any(not s.startswith("FATE ") for s in lines[i+1:-1]):
        raise ValueError("pulse fate row chronology")
    return "\n".join(lines[:i]+lines[-1:]),lines[i:-1]

def competition(rows):
    if not rows:
        return "no_support",None
    winners=[]
    for h in range(2):
        winner=max(rows,key=lambda r:r["energy"][h])
        score=winner["energy"][h]
        if score<=0:
            return "zero_score",None
        if any(r is not winner and r["energy"][h]>=.92*score for r in rows):
            return "half_tie",None
        winners.append(winner)
    if winners[0] is not winners[1]:
        return "half_change",None
    return "unique",winners[0]["source"]

def admit(lines,receipt):
    original,strict=receipt
    head=lines[0].split()
    if len(head) not in (4,5) or head[0]!="FATE_ROUTE":
        raise ValueError("pulse fate route shape")
    route,strict_gate=head[1:3]
    winner=None if head[3:]==["NONE"] else [4,*map(int,head[3:])]
    if route not in EARLY|ENERGY or (winner is not None and len(winner)!=3):
        raise ValueError("pulse fate route value")
    board=original[0][2]
    raw=[(list(k),v) for k,v in board.items() if k[0]==4]
    rows=[]
    def values(items):
        if all(x=="-" for x in items):
            return None
        a=list(map(float,items))
        if any(not math.isfinite(x) or not 0<=x<=1.00000000001 for x in a):
            raise ValueError("pulse fate numeric domain")
        return a
    for line in lines[1:]:
        f=line.split()
        if len(f)!=11 or f[0]!="FATE":
            raise ValueError("pulse fate row shape")
        source=list(map(int,f[1:4]));bpm=float(f[4]);gate=f[5]
        if gate not in FATES or board.get(tuple(source))!=bpm or source[0]!=4:
            raise ValueError("pulse fate original identity")
        measured=values(f[6:9]);energy=values(f[9:11])
        if gate=="range":
            if 30<=bpm<=360 or measured is not None or energy is not None:
                raise ValueError("pulse range fate")
        else:
            if measured is None or not 30<=bpm<=360:
                raise ValueError("missing pulse measurement")
            occupancy,phase,fraction=measured
            expected="occupancy" if occupancy<.65 else "coherence" if phase<.8 else "event_fraction" if fraction<.20 else None
            if (expected is not None and gate!=expected) or (expected is None and gate not in ("bins","half_energy","admitted")):
                raise ValueError("pulse first decisive evidence mismatch")
            if (gate=="admitted")!=(energy is not None):
                raise ValueError("pulse energy admission")
        rows.append({"source":source,"bpm":bpm,"gate":gate,"measured":measured,"energy":energy})
    if route in EARLY:
        if rows or winner is not None or original[2] is not None:
            raise ValueError("early pulse fate fabricated candidate")
        if (route=="terminal")!=(original[0][0] is not None) or (route=="layer_conflict")!=original[4]:
            raise ValueError("early pulse fate original decision")
    else:
        if original[0][0] is not None or original[4] or [(r["source"],r["bpm"]) for r in rows]!=raw:
            raise ValueError("pulse fate full raw board coverage")
        expected,source=competition([r for r in rows if r["gate"]=="admitted"])
        if winner!=source or (expected!="unique" and route!=expected) or (expected=="unique" and route not in ("region_missing","recommended")):
            raise ValueError("pulse fate competition replay")
        actual=original[2]
        if (route=="recommended")!=(actual is not None) or (actual is not None and winner!=list(actual[0])):
            raise ValueError("pulse fate recommendation provenance")
    if original[3] is not None:
        allowed={"layer_qualified"} if strict[3] is not None else {"layer_rejected"}
    elif original[2] is not None:
        allowed={"qualified"} if strict[2] is not None else {"local_missing","region_missing"}
    else:
        allowed={"not_applicable"}
    if strict_gate not in allowed:
        raise ValueError("pulse strict fate original projection")
    return {"route":route,"strict":strict_gate,"winner":winner,"candidates":rows}

def evaluate(case,receipt,trace,pcm_sha,outcome):
    refs=matrix.reference(case)
    board=receipt[0][0][2]
    match=lambda bpm:any(abs(bpm-x)<=matrix.TOLERANCE for x in refs)
    # The analyzer has already completed and the complete trace is admitted.
    # No family or expected BPM enters C++ assessment.
    matching=[list(k) for k,bpm in board.items() if match(bpm)]
    matching_raw=[r for r in trace["candidates"] if match(r["bpm"])]
    return {"case_id":case[0],"family":case[1],"pcm_sha256":pcm_sha,
            "outcome":outcome,"route":trace["route"],"strict":trace["strict"],
            "winner":trace["winner"],"reference_sources":matching,
            "raw_reference_fates":[dict(r) for r in matching_raw],
            "raw_reference_present":any(k[0]==4 for k in matching),
            "raw_reference_admitted":any(r["gate"]=="admitted" for r in matching_raw)}

def summarize(corpus,rows,baseline):
    if [(r["case_id"],r["family"],r["pcm_sha256"],r["outcome"]) for r in rows]!=[
            (r["case_id"],r["family"],r["pcm_sha256"],r["after"]["result"]) for r in baseline]:
        raise ValueError("pulse fate exact paired cohort")
    totals=defaultdict(Counter)
    discrete=[]
    for r in rows:
        c=totals[r["family"]];c["cases"]+=1
        c["route_"+r["route"]]+=1;c["strict_"+r["strict"]]+=1
        if r["outcome"].startswith("held_"):
            c["held"]+=1
            c["held_reference_present"]+=int(bool(r["reference_sources"]))
            c["held_raw_reference_present"]+=int(r["raw_reference_present"])
            c["held_raw_reference_admitted"]+=int(r["raw_reference_admitted"])
            for fate in {x["gate"] for x in r["raw_reference_fates"]}:
                c["held_raw_fate_"+fate]+=1
        # Exact source and gate parity separate from descriptive FP values.
        discrete.append(dict(r,raw_reference_fates=[{"source":x["source"],"gate":x["gate"]} for x in r["raw_reference_fates"]]))
        if r["family"] in ("syncopation","syncopated"):
            print(json.dumps({"schema":"v3_music_pulse_fate_row_v1","corpus":corpus,**r},sort_keys=True,allow_nan=False))
    digest=hashlib.sha256("\n".join(json.dumps(r,sort_keys=True,allow_nan=False) for r in discrete).encode("ascii")).hexdigest()
    frozen={"original":"12f326a82fe0a96325c617cb0b14a6fd60f968d398189737166f4593113e3ec2",
            "prospective":"602dc8ce082f4cfc7cef86e5b55c31982ba922b78e5e595488ded625026d8b18"}
    if digest!=frozen.get(corpus):
        raise ValueError("qualified P8 fate drift: "+digest)
    print(json.dumps({"schema":"v3_music_pulse_fate_v1","corpus":corpus,"cases":len(rows),
        "by_family":{k:dict(v) for k,v in totals.items()},
        "discrete_sha256":digest,
        "scope":"original_gate_observation_only","native":"NOT_RUN","product_change":"NONE","acceptance":"NOT_ATTESTED"},
        sort_keys=True,allow_nan=False))
