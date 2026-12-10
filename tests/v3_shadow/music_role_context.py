"""R03 separate projection. Never changes the original terminal decision."""
from collections import Counter, defaultdict
import hashlib
import json
import math
import music_matrix as matrix
import music_pause_trial as pause
import music_pause_conflict as active


def split(text):
    lines=text.splitlines()
    tags=[i for i,line in enumerate(lines) if line.startswith("ROLE_")]
    if not tags:
        return text,None
    i=tags[0]
    if not lines[i].startswith("ROLE_HEADER ") or lines[-1]!=f"COMPLETE {matrix.FRAMES}" or tags!=list(range(i,len(lines)-1)):
        raise ValueError("role receipt chronology")
    return "\n".join(lines[:i]+lines[-1:]),lines[i:-1]


def scoped_metrics(frames,events,span,bpm):
    lo,hi=span
    matches=[t for t in frames if lo<=t<hi]
    n=sum(lo<=t<hi for t in events)
    if len(matches)<3:
        return [0.,0.,0.]
    if n<len(matches):
        raise ValueError("role scope unobserved frames")
    period=60.*matrix.RATE/bpm
    phase=abs(sum(complex(math.cos(2*math.pi*math.fmod(t-lo,period)/period),
                          math.sin(2*math.pi*math.fmod(t-lo,period)/period))
                  for t in matches))/len(matches)
    return [min(1.,len(matches)/max(1.,(hi-lo)/period)),min(1.,phase),len(matches)/n]


def sustained(frames,span,bpm):
    lo,hi=span
    while lo<hi:
        stop=hi if hi-lo<9*matrix.RATE else lo+6*matrix.RATE
        n=sum(lo<=t<stop for t in frames)
        if n<3 or n<.65*(stop-lo)*bpm/(60.*matrix.RATE):
            return False
        lo=stop
    return True


def regional_conflicts(sources,event_frames,spans):
    rows=[]
    for i,span in enumerate(spans):
        scoped=[dict(s,frames=[t for t in s["frames"] if span[0]<=t<span[1]],
                       metrics=scoped_metrics(s["frames"],event_frames,span,s["bpm"])) for s in sources]
        lookup={s["id"]:s for s in scoped}
        for a,b,cover,_,_ in active.topology(scoped):
            if cover is None and active.joint_frames(lookup[a],lookup[b],span)>=.65*(span[1]-span[0]):
                rows.append([i,list(a),list(b)])
    return rows


def admit(lines,trial,board,event_frames,active_lines):
    if not lines:
        raise ValueError("role comparison receipt missing")
    h=lines[0].split()
    if len(h)!=3 or h[0]!="ROLE_HEADER":
        raise ValueError("role comparison header")
    nr,nv=map(int,h[1:])
    if min(nr,nv)<0 or len(lines)!=1+nr+nv:
        raise ValueError("role comparison inventory")
    if trial["source"] is None:
        if nr or nv:
            raise ValueError("role comparison without original proposal")
        return {"regional":[],"rivals":[]}
    spans=pause.spans(trial["gaps"])
    if not spans:
        raise ValueError("role comparison active scope")
    # These exact sources/frames were already admitted by the B1c receiver.
    sources=[]
    for line in active_lines:
        w=line.split()
        if w[0]=="ACTIVE_SOURCE":
            sources.append(dict(id=(4,int(w[1]),int(w[2])),bpm=float(w[3]),frames=list(map(int,w[8:]))))
    expected=regional_conflicts(sources,event_frames,spans)
    regional=[]
    for line in lines[1:1+nr]:
        w=line.split()
        if len(w)!=6 or w[0]!="ROLE_REGION":
            raise ValueError("role regional witness")
        i,a,b,c,d=map(int,w[1:])
        regional.append([i,[4,a,b],[4,c,d]])
    if regional!=expected:
        raise ValueError("role scoped topology replay")
    rivals=[];seen=set();proposed=board[tuple(trial["source"])]
    def ordered(frames):
        return all(0<=t<matrix.FRAMES for t in frames) and all(a<b for a,b in zip(frames,frames[1:]))
    for line in lines[1+nr:]:
        w=line.split()
        if len(w)<7 or w[0]!="ROLE_RIVAL":
            raise ValueError("role rival witness")
        v,a,b,nl,ne,nm=map(int,w[1:7]);key=(v,a,b)
        if (key in seen or key not in board or key==tuple(trial["source"]) or
                abs(math.log(board[key]/proposed))<=.008 or nl!=len(spans) or min(ne,nm)<0 or
                len(w)!=7+2*nl+ne+nm):
            raise ValueError("role rival source/extent")
        seen.add(key);offset=7+2*nl
        locals_=[list(map(int,w[i:i+2])) for i in range(7,offset,2)]
        if any(not a<l[0]<=a+4096 or l[1]<=0 for l in locals_):
            raise ValueError("role local identity domain")
        ev=list(map(int,w[offset:offset+ne]));matches=list(map(int,w[offset+ne:]))
        if not ordered(ev) or not ordered(matches) or not set(matches)<=set(ev):
            raise ValueError("role rival observed frames")
        for span in spans:
            occ,phase,fraction=scoped_metrics(matches,ev,span,board[key])
            if occ<.65 or phase<.8 or fraction<.20 or not sustained(matches,span,board[key]):
                raise ValueError("role rival active support replay")
        rivals.append(dict(source=list(key),bpm=board[key],locals=locals_,matches=matches,events=ev))
    return {"regional":regional,"rivals":rivals}


def outcome(prior,trial,guard):
    # A new override is allowed only if the existing B1b gate and the
    # same-support comparison permit it. The prior is not deleted.
    if trial["source"] is None or guard["regional"] or guard["rivals"]:
        return prior
    return trial["outcome"]


def project(original,stress,projected,structure,*,guarded=False):
    captures=[x[0] for x in original]+[x[0] for x in stress]
    if len(captures)!=1300 or len(projected)!=1300 or len(structure)!=1300:
        raise ValueError("role projection extent")
    rows=[]
    for r,p,s in zip(captures,projected,structure):
        if (r["case_id"],r["pcm_sha256"])!=(p["id"],p["pcm"]) or (s["id"],s["pcm"])!=(p["id"],p["pcm"]):
            raise ValueError("role projection input identity")
        guard=r["role_guard"] if guarded else {"regional":[],"rivals":[]}
        scalar=outcome(p["p4p6"],r["pause_trial"],guard)
        rows.append(dict(id=p["id"],family=p["family"],kind=s["kind"],pcm=p["pcm"],
                         p4p6=p["p4p6"],scalar=scalar,pair=s["pair_status"],pair_sources=s["pair_sources"],
                         proposal=r["pause_trial"]["source"],guard=guard))
    if len(rows)!=1300 or len({r["pcm"] for r in rows})!=1300:
        raise ValueError("role projection extent")
    return rows


def summarize(before,after):
    keys=("id","family","kind","pcm")
    if len(before)!=1300 or len(after)!=1300 or [tuple(r[k] for k in keys) for r in before]!=[tuple(r[k] for k in keys) for r in after]:
        raise ValueError("role paired inventory")
    def category(r,field):
        value=r[field]
        if r["kind"]!="scalar":
            return "hold" if value["bpm"] is None else "unsafe_scalar"
        return "hold" if value["bpm"] is None else "correct" if value["result"]=="correct" else "wrong"
    counts=defaultdict(Counter)
    for a,b in zip(before,after):
        old=category(a,"scalar");new=category(b,"scalar");base=category(a,"p4p6")
        for label in (b["kind"],b["kind"]+"/"+b["family"]):
            c=counts[label];c["cases"]+=1
            c["p4p6_"+base]+=1;c["b1b_"+old]+=1;c["r03_"+new]+=1
            c["p4p6_to_r03_"+base+"_to_"+new]+=1;c["b1b_to_r03_"+old+"_to_"+new]+=1
            c["pair_"+a["pair"]+"_to_"+b["pair"]]+=1
            c["r03_regional_conflict"]+=int(bool(b["guard"]["regional"]))
            c["r03_cross_view_rival"]+=int(bool(b["guard"]["rivals"]))
        if (a["scalar"]!=b["scalar"] or a["pair"]!=b["pair"] or b["guard"]["regional"] or b["guard"]["rivals"]):
            print(json.dumps(dict(schema="v3_r03_role_change_v1",before=a,after=b),sort_keys=True,allow_nan=False))
    expected={"scalar":780,"pair_reference":230,"non_scalar":290}
    if any(counts[k]["cases"]!=v for k,v in expected.items()):
        raise ValueError("role reference denominator")
    report=dict(schema="v3_r03_role_comparison_v1",cases=len(after),counts={k:dict(v) for k,v in counts.items()},
                pcm_manifest_sha256=hashlib.sha256("\n".join(r["pcm"] for r in after).encode("ascii")).hexdigest(),
                result_sha256=hashlib.sha256("\n".join(json.dumps(r,sort_keys=True,allow_nan=False) for r in after).encode("ascii")).hexdigest(),
                product_change="NONE",native="NOT_RUN",blind_holdout="NO",local_witness_replay="NOT_RUN")
    print(json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    return report


def hold_consensus_decision(before, after, baseline):
    """Research only: recover a hold without changing an incumbent value.

    R01 and R03 each retain their own source boards. A newly proposed
    scalar needs both admitted pause proposals, no competing pair evidence
    in any of the three captures, no role guard, and matching measured
    tempos. No score, family, reference kind or harmonic folding is used.
    R01 remains the only source of the returned scalar.
    """
    prior=before["p4p6"]
    if prior["bpm"] is not None:
        return prior,"incumbent_unchanged"
    if any(row["pair_sources"] is not None for row in (baseline,before,after)):
        return prior,"pair_evidence"
    if before["proposal"] is None or after["proposal"] is None:
        return prior,"missing_paired_proposal"
    if any(row["guard"]["regional"] or row["guard"]["rivals"] for row in (before,after)):
        return prior,"role_conflict"
    first,second,context=(before["scalar"]["bpm"],after["scalar"]["bpm"],after["p4p6"]["bpm"])
    for value in (first,second,context):
        if value is not None and (type(value) not in (int,float) or not math.isfinite(value) or value<=0):
            raise ValueError("hold consensus invalid BPM evidence")
    if first is None or second is None:
        return prior,"proposal_not_selected"
    # Same existing relative distinction as the role receiver, not an
    # octave-normalized or reference-dependent agreement criterion.
    def agrees(a,b):
        return abs(math.log(a)-math.log(b))<=.008
    if not agrees(first,second) or (context is not None and not agrees(second,context)):
        return prior,"tempo_disagreement"
    return before["scalar"],"hold_recovered"


def summarize_hold_consensus(before,after,baseline):
    """Evaluate the same 1,300 PCM captures without an extra DSP pass."""
    keys=("id","family","kind","pcm")
    identity=lambda rows:[tuple(r[k] for k in keys) for r in rows]
    if (len(before)!=1300 or identity(before)!=identity(after) or
            identity(before)!=identity(baseline) or
            len({r["id"] for r in before})!=1300 or len({r["pcm"] for r in before})!=1300):
        raise ValueError("hold consensus paired inventory")
    counts=defaultdict(Counter)
    results=[]
    def category(kind,value):
        if value["bpm"] is None:
            return "hold"
        if kind!="scalar":
            return "unsafe_scalar"
        return "correct" if value["result"]=="correct" else "wrong"
    for a,b,base in zip(before,after,baseline):
        result,reason=hold_consensus_decision(a,b,base)
        owner="R01_PAUSE" if reason=="hold_recovered" else "R01_P4P6"
        # Score labels are downstream only; source IDs stay on their boards.
        row=dict(id=a["id"],family=a["family"],kind=a["kind"],pcm=a["pcm"],
                 outcome=result,reason=reason,source_arm=owner,
                 source=a["proposal"] if owner=="R01_PAUSE" else None)
        results.append(row)
        old,new=category(a["kind"],a["p4p6"]),category(a["kind"],result)
        prior=category(a["kind"],a["scalar"])
        context=category(a["kind"],b["scalar"])
        for label in (a["kind"],a["kind"]+"/"+a["family"]):
            c=counts[label];c["cases"]+=1
            c["p4p6_"+old]+=1;c["b1b_"+prior]+=1;c["r03_"+context]+=1;c["consensus_"+new]+=1
            c["p4p6_to_consensus_"+old+"_to_"+new]+=1
            c["b1b_to_consensus_"+prior+"_to_"+new]+=1
            c["reason_"+reason]+=1
        if a["p4p6"]["bpm"] is None and (a["proposal"] is not None or b["proposal"] is not None):
            print(json.dumps(dict(schema="v3_r04_hold_consensus_witness_v1",result=row,
                                  r01_proposal=a["proposal"],r03_proposal=b["proposal"],
                                  r01_bpm=a["scalar"]["bpm"],r03_bpm=b["scalar"]["bpm"],
                                  r03_incumbent=b["p4p6"]["bpm"],
                                  pair_sources={k:v["pair_sources"] for k,v in
                                                (("A0",base),("R01",a),("R03",b))},
                                  regional_conflict=bool(b["guard"]["regional"]),
                                  rival_conflict=bool(b["guard"]["rivals"])),
                             sort_keys=True,allow_nan=False))
    expected={"scalar":780,"pair_reference":230,"non_scalar":290}
    if any(counts[k]["cases"]!=v for k,v in expected.items()):
        raise ValueError("hold consensus reference denominator")
    report=dict(schema="v3_r04_hold_consensus_v1",cases=len(results),
                counts={k:dict(v) for k,v in counts.items()},
                pcm_manifest_sha256=hashlib.sha256("\n".join(r["pcm"] for r in results).encode("ascii")).hexdigest(),
                result_sha256=hashlib.sha256("\n".join(json.dumps(r,sort_keys=True,allow_nan=False)
                                                        for r in results).encode("ascii")).hexdigest(),
                scope="separate_capture_research_hold_recovery_only",product_change="NONE",
                native="NOT_RUN",blind_holdout="NO",performance="NOT_MEASURED")
    print(json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    return report


def pause_trace(original,stress):
    """Retain admitted pause gate evidence, not a second selector."""
    traces=[]
    for r in [x[0] for x in original]+[x[0] for x in stress]:
        t=r["pause_trial"]
        traces.append(dict(id=r["case_id"],pcm=r["pcm_sha256"],reason=t["reason"],
                           proposed=t["proposed"],selected=t["source"],
                           gap_count=len(t["gaps"]),role_count=len(t["roles"]),
                           eligible_count=sum(x["gate"]=="eligible" for x in t["roles"]),
                           local_count=sum(x["local"] for x in t["roles"])))
    return traces


def summarize_hold_blockers(before,after,baseline,r01_trace,r03_trace):
    """Explain R04 unresolved scalar holds and changed B1b outputs.

    Both pause receipts were already admitted from their own capture.
    This downstream audit changes no decision, threshold or source board.
    Reference classes are used exclusively to stratify the report.
    """
    keys=("id","family","kind","pcm")
    identity=lambda rows:[tuple(r[k] for k in keys) for r in rows]
    if (len(before)!=1300 or identity(before)!=identity(after) or
            identity(before)!=identity(baseline) or
            len({r["id"] for r in before})!=1300 or
            len({r["pcm"] for r in before})!=1300 or
            len(r01_trace)!=1300 or len(r03_trace)!=1300):
        raise ValueError("hold blocker paired inventory")
    counts=defaultdict(Counter)
    witnesses=[]
    for a,b,base,t1,t3 in zip(before,after,baseline,r01_trace,r03_trace):
        for row,t in ((a,t1),(b,t3)):
            if (t["id"],t["pcm"])!=(row["id"],row["pcm"]):
                raise ValueError("hold blocker capture identity")
            if (t["reason"] not in pause.REASONS or
                    t["selected"]!=row["proposal"] or
                    (t["reason"]=="unique_role")!=(t["selected"] is not None) or
                    (t["selected"] is not None and t["selected"]!=t["proposed"])):
                raise ValueError("hold blocker pause source/reason")
            extent=[t[k] for k in ("gap_count","role_count","eligible_count","local_count")]
            if (any(type(n) is not int or n<0 for n in extent) or
                    not extent[3]<=extent[2]<=extent[1]):
                raise ValueError("hold blocker pause inventory")
        result,reason=hold_consensus_decision(a,b,base)
        issues=[]
        if a["kind"]=="scalar" and result["bpm"] is None:
            issues.append("scalar_hold")
        if result["bpm"]!=a["scalar"]["bpm"]:
            issues.append("b1b_output_changed")
        if a["kind"]!="scalar" and result["bpm"] is not None:
            issues.append("non_scalar_output")
        pair=t1["reason"]+"__"+t3["reason"]
        for label in (a["kind"],a["kind"]+"/"+a["family"]):
            c=counts[label];c["cases"]+=1
            for issue in issues:
                c[issue]+=1
                c[issue+"_pause_"+pair]+=1
                c[issue+"_consensus_"+reason]+=1
        if issues:
            witnesses.append(dict(schema="v3_r05_hold_blocker_witness_v1",
                                  id=a["id"],family=a["family"],kind=a["kind"],pcm=a["pcm"],
                                  issues=issues,consensus_reason=reason,
                                  p4p6_bpm=a["p4p6"]["bpm"],b1b_bpm=a["scalar"]["bpm"],
                                  r03_bpm=b["scalar"]["bpm"],consensus_bpm=result["bpm"],
                                  r01_pause=t1,r03_pause=t3,
                                  pair_sources={k:v["pair_sources"] for k,v in
                                                (("A0",base),("R01",a),("R03",b))},
                                  r01_guard=dict(regional=bool(a["guard"]["regional"]),
                                                 rivals=bool(a["guard"]["rivals"])),
                                  r03_guard=dict(regional=bool(b["guard"]["regional"]),
                                                 rivals=bool(b["guard"]["rivals"]))))
    expected={"scalar":780,"pair_reference":230,"non_scalar":290}
    if any(counts[k]["cases"]!=v for k,v in expected.items()):
        raise ValueError("hold blocker reference denominator")
    encoded=[json.dumps(w,sort_keys=True,allow_nan=False) for w in witnesses]
    for line in encoded:
        print(line)
    report=dict(schema="v3_r05_hold_blockers_v1",cases=len(before),
                counts={k:dict(v) for k,v in counts.items()},witnesses=len(witnesses),
                pcm_manifest_sha256=hashlib.sha256("\n".join(r["pcm"] for r in before).encode("ascii")).hexdigest(),
                witness_sha256=hashlib.sha256("\n".join(encoded).encode("ascii")).hexdigest(),
                scope="admitted_pause_gate_diagnostics_only",product_change="NONE",
                native="NOT_RUN",blind_holdout="NO",performance="NOT_MEASURED")
    print(json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    return report
