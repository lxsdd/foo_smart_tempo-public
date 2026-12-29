"""B1a raw-view late candidate trial; exact PCM, downstream labels only."""
from collections import Counter, defaultdict
import hashlib
import json
import math
import music_matrix as matrix

GATES=("global_unqualified","path_unqualified","rate_variation","section_unqualified","eligible")
REASONS=("no_unique_role","tempo_structure_conflict","layer_structure_conflict",
         "covering_layer_conflict","unique_role")

def split(text):
    lines=text.splitlines()
    markers=[i for i,line in enumerate(lines) if line.startswith("LATE_HEADER ")]
    tagged=[i for i,line in enumerate(lines) if line.startswith("LATE_")]
    if not tagged:
        return text,None
    if len(markers)!=1 or not lines[-1].startswith("COMPLETE "):
        raise ValueError("late receipt marker")
    i=markers[0]
    if tagged!=list(range(i,len(lines)-1)):
        raise ValueError("late receipt chronology")
    return "\n".join(lines[:i]+lines[-1:]),lines[i:-1]

def ownership():
    # Independently reconstruct the original 24s / 6s / 3s local geometry.
    rate=matrix.RATE
    centers=list(range(3*rate,matrix.FRAMES-3*rate+1,3*rate))
    edges=[0]+[(a+b)//2 for a,b in zip(centers,centers[1:])]+[matrix.FRAMES]
    return [b-a for a,b in zip(edges,edges[1:])]

def winner(roles):
    if any(r["gate"]=="section_unqualified" for r in roles):
        return None
    eligible=[r for r in roles if r["gate"]=="eligible"]
    if not eligible:
        return None
    chosen=None
    for i in range(len(eligible[0]["sections"])):
        best=max(eligible,key=lambda r:r["sections"][i])
        score=best["sections"][i]
        if score<=0 or any(r is not best and r["sections"][i]>=.92*score for r in eligible):
            return None
        if chosen is not None and chosen!=best["source"]:
            return None
        chosen=best["source"]
    return chosen

def admit(lines,board):
    if not lines:
        raise ValueError("late receipt missing")
    header=lines[0].split()
    if len(header)!=5 or header[0]!="LATE_HEADER" or header[1] not in REASONS:
        raise ValueError("late header")
    reason=header[1]
    count=int(header[2])
    a,b=map(int,header[3:5])
    chosen=None if (a,b)==(0,0) else [4,a,b]
    expected=[k for k in board if k[0]==4]
    if count!=len(expected) or len(lines)!=count+1:
        raise ValueError("late complete original board")
    widths=ownership()
    roles=[]
    for key,line in zip(expected,lines[1:]):
        f=line.split()
        if len(f)<11 or f[0]!="LATE_ROLE":
            raise ValueError("late role row")
        source=(4,int(f[1]),int(f[2]))
        bpm=float(f[3])
        gate=f[4]
        if source!=key or bpm!=board[key] or gate not in GATES:
            raise ValueError("late exact global source")
        cover,interval,score=map(float,f[5:8])
        splits,nlocal,nbin=map(int,f[8:11])
        if nlocal not in (0,len(widths)) or nbin not in (0,4) or len(f)!=11+2*nlocal+nbin:
            raise ValueError("late witness extent")
        if not (all(math.isfinite(x) for x in (cover,interval,score)) and
                0<=cover<=1 and 0<=interval<=cover+1e-12 and
                0<=score<=cover*matrix.FRAMES/(3*matrix.RATE)*.42000000002+1e-12 and
                0<=splits<=max(0,nlocal-1)):
            raise ValueError("late path metrics")
        local=[]
        for i in range(nlocal):
            a,b=map(int,f[11+2*i:13+2*i])
            if (a,b)==(0,0):
                local.append(None)
            elif a==key[1]+i+1 and b>0:
                local.append([a,b])
            else:
                raise ValueError("late local source scope")
        if abs(cover-sum(w for w,x in zip(widths,local) if x is not None)/matrix.FRAMES)>1e-12:
            raise ValueError("late owned coverage")
        if splits>sum(a is not None and b is not None for a,b in zip(local,local[1:])):
            raise ValueError("late split without adjacent sources")
        sections=list(map(float,f[11+2*nlocal:]))
        if any(not math.isfinite(x) or not 0<=x<=1.00000000001 for x in sections):
            raise ValueError("late section values")
        path_ok=cover>=.95 and interval>=.5
        if gate=="global_unqualified":
            if nlocal or nbin or cover or interval or score or splits:
                raise ValueError("late global rejection with path")
        elif nlocal!=len(widths) or (gate=="path_unqualified")==path_ok or (gate=="eligible")!=(nbin==4):
            raise ValueError("late gate witness")
        roles.append({"source":list(source),"bpm":bpm,"gate":gate,"coverage":cover,
                      "interval_fraction":interval,"path_score":score,"phase_splits":splits,
                      "local":local,"sections":sections})
    replay=winner(roles)
    if reason=="unique_role":
        if chosen is None or chosen!=replay:
            raise ValueError("late unique role replay")
    elif chosen is not None or (reason=="no_unique_role" and replay is not None) or (
            reason=="covering_layer_conflict" and replay is None):
        raise ValueError("late hold/choice binding")
    # Only the section choice and original global board membership are
    # independently replayed here; native local/energy observations are not.
    return {"source":chosen,"reason":reason,"roles":roles}

def score_case(case,trial,board):
    key=trial["source"]
    value=None if key is None else board[tuple(key)]
    return dict(trial,outcome=matrix.outcome(case,(value,"b1a_"+trial["reason"],board)))

def summarize(original,stress,projected):
    if (len(original),len(stress),len(projected))!=(1000,300,1300):
        raise ValueError("late exact cohort extent")
    captures=[x[0] for x in original]+[x[0] for x in stress]
    counts=defaultdict(Counter)
    paired=defaultdict(Counter)
    discrete=[]
    manifest=[]
    def category(out,kind):
        if kind=="pair_reference":
            return "scalar_hold" if out["bpm"] is None else "scalar_release"
        s=out["result"]
        return "held" if s.startswith("held_") else "wrong" if s.startswith("wrong_") else s
    for p,row in zip(projected,captures):
        if (row["case_id"],row["family"],row["pcm_sha256"])!=(p["id"],p["family"],p["pcm"]):
            raise ValueError("late paired identity")
        t=row["late_trial"]
        out=t["outcome"]
        if (out["case_id"],out["family"])!=(p["id"],p["family"]):
            raise ValueError("late result identity")
        kind="pair_reference" if p["family"]=="dual_layer" else p["kind"]
        group=("original" if p["id"].startswith("m1_") else "prospective")+"/"+kind
        for label in (group,group+"/"+p["family"]):
            c=counts[label];trans=paired[label];c["cases"]+=1
            old,new=category(p["p4p6"],kind),category(out,kind)
            c["p4p6_"+old]+=1;c["b1a_"+new]+=1
            trans[old+"_to_"+new]+=1
            c["b1a_octave_error"]+=int(out["octave_error"])
            c["p4p6_octave_error"]+=int(p["p4p6"]["octave_error"])
            c["reason_"+t["reason"]]+=1
            c["roles"]+=len(t["roles"])
            c["eligible_roles"]+=sum(r["gate"]=="eligible" for r in t["roles"])
            c["cases_with_phase_split"]+=int(any(r["phase_splits"] for r in t["roles"]))
        if category(p["p4p6"],kind)!=category(out,kind):
            print(json.dumps({"schema":"v3_b1a_transition_v1","id":p["id"],"family":p["family"],
                              "pcm":p["pcm"],"before":p["p4p6"],"after":out,
                              "source":t["source"],"reason":t["reason"]},
                             sort_keys=True,allow_nan=False))
        discrete.append({"id":p["id"],"pcm":p["pcm"],"source":t["source"],"reason":t["reason"],
                         "outcome":category(out,kind),"roles":[{k:r[k] for k in ("source","gate","local","phase_splits")} for r in t["roles"]]})
        manifest.append(p["pcm"])
    expected={"original/scalar":600,"original/pair_reference":200,"original/non_scalar":200,
              "prospective/scalar":180,"prospective/pair_reference":30,"prospective/non_scalar":90}
    if any(counts[k]["cases"]!=n for k,n in expected.items()) or len(set(manifest))!=1300:
        raise ValueError("late denominator/PCM")
    report={"schema":"v3_b1a_raw_late_selection_v1","cases":len(discrete),
            "baseline":"R01_P4P6_same_capture","counts":{k:dict(v) for k,v in counts.items()},
            "paired":{k:dict(v) for k,v in paired.items()},
            "discrete_sha256":hashlib.sha256("\n".join(json.dumps(r,sort_keys=True,allow_nan=False) for r in discrete).encode("ascii")).hexdigest(),
            "pcm_manifest_sha256":hashlib.sha256("\n".join(manifest).encode("ascii")).hexdigest(),
            "scope":"raw_view_only_same_observations_original_DP_cost_section_role_comparison",
            "local_witness_replay":"shape_only","timing":"NOT_MEASURED","native":"NOT_RUN",
            "blind_holdout":"NO","product_change":"NONE","acceptance":"NOT_ATTESTED"}
    print(json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    return report
