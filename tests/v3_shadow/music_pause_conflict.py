"""Active-region conflict witness and separately transformed public controls."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import music_matrix as matrix
import music_prospective_matrix as prospective
import music_pause_trial as pause
import music_pcm_flux_replay as pcm_flux

def split(text):
    lines=text.splitlines()
    tags=[i for i,line in enumerate(lines) if line.startswith("ACTIVE_")]
    if not tags:
        return text,None
    i=tags[0]
    if not lines[i].startswith("ACTIVE_HEADER ") or lines[-1]!=f"COMPLETE {matrix.FRAMES}" or tags!=list(range(i,len(lines)-1)):
        raise ValueError("active conflict chronology")
    return "\n".join(lines[:i]+lines[-1:]),lines[i:-1]

def topology(sources):
    eligible=[s for s in sources if s["metrics"][0]>=.75 and s["metrics"][1]>=.8 and s["metrics"][2]>=.20]
    rows=[]
    for a in eligible:
        for b in eligible:
            if a["bpm"]<=b["bpm"]:
                continue
            err=.015;ratio=None
            for n in range(3,6):
                for d in range(2,n):
                    delta=abs(math.log((a["bpm"]/b["bpm"])/(n/d)))
                    if math.gcd(n,d)==1 and delta<err:
                        err=delta;ratio=(n,d)
            if ratio is None:
                continue
            x,y=set(a["frames"]),set(b["frames"])
            union=x|y;shared=len(x&y)
            if not x or not y or 1-shared/len(x)<.35 or 1-shared/len(y)<.35:
                continue
            cover=next((c["id"] for c in eligible if c is not a and c is not b and
                        len(c["frames"])>=max(len(x),len(y)) and len(union&set(c["frames"]))/len(union)>=.90),None)
            rows.append((a["id"],b["id"],cover,*ratio))
    return rows

def joint_frames(a,b,span):
    start,end=span;total=0
    while start<end:
        stop=end if end-start<9*matrix.RATE else start+6*matrix.RATE
        x={t for t in a["frames"] if start<=t<stop}
        y={t for t in b["frames"] if start<=t<stop}
        shared=len(x&y)
        def supports(s,src):
            n=len(s)
            return n>=3 and n>=.65*float(stop-start)*src["bpm"]/(60.*matrix.RATE) and 1.-shared/n>=.35
        if supports(x,a) and supports(y,b):
            total+=stop-start
        start=stop
    return total

def spectral_replay(a,b,span,spectra):
    # Independent held-out-half classification on exact exclusive events.
    # No event in both grids contributes to either training class. Preserve
    # chronology and ordinary sequential floating point accumulation.
    begin,end=span;mid=begin+(end-begin)//2
    x,y=set(a["frames"]),set(b["frames"])
    groups=[[[],[]],[[],[]]]
    for lane,exclusive in enumerate((x-y,y-x)):
        for t in sorted(exclusive):
            if not begin<=t<end:
                continue
            flux=spectra[t]
            peak=max(flux)
            if peak<=1e-12:
                continue
            row=[v/peak for v in flux]
            total=0.
            for v in row:
                total+=v
            groups[int(t>=mid)][lane].append([v/total for v in row])
    if any(len(g)<4 for half in groups for g in half):
        return False,False
    means=[]
    for half in groups:
        centers=[]
        for g in half:
            center=[0.]*6
            for row in g:
                for i,v in enumerate(row):
                    center[i]+=v
            centers.append([v/len(g) for v in center])
        means.append(centers)
    def distance(x,y):
        total=0.
        for u,v in zip(x,y):
            total+=abs(u-v)
        return .5*total
    distinct=True
    for h in range(2):
        distinct=distinct and distance(*means[h])>=.20
        for lane in range(2):
            own,other=means[1-h][lane],means[1-h][1-lane]
            hits=sum(distance(row,own)+1e-12<distance(row,other) for row in groups[h][lane])
            distinct=distinct and hits/len(groups[h][lane])>=.80
    return True,distinct

def _admit(lines,trial,board,event_frames):
    if not lines:
        raise ValueError("active conflict receipt missing")
    h=lines[0].split()
    if len(h)!=7 or h[0]!="ACTIVE_HEADER" or h[1] not in ("0","1") or h[2] not in ("0","1"):
        raise ValueError("active conflict header")
    strict,pulse=map(int,h[1:3])
    fusion,ns,ne,nf=map(int,h[3:])
    if min(fusion,ns,ne,nf)<0 or len(lines)!=1+nf+ns+ne:
        raise ValueError("active conflict inventory")
    active=pause.spans(trial["gaps"])
    expected_frames=event_frames if active else []
    if nf!=len(expected_frames):
        raise ValueError("active complete spectral event inventory")
    spectra={}
    for frame,line in zip(expected_frames,lines[1:1+nf]):
        w=line.split()
        if len(w)!=8 or w[0]!="ACTIVE_EVENT" or int(w[1])!=frame:
            raise ValueError("active spectral event source")
        flux=list(map(float,w[2:]))
        if any(not math.isfinite(x) or x<0 for x in flux):
            raise ValueError("active spectral values")
        spectra[frame]=flux
    expected=[k for k in board if k[0]==4] if active else []
    if ns!=len(expected):
        raise ValueError("active complete source board")
    sources=[];events=set(event_frames)
    offset=1+nf
    for key,line in zip(expected,lines[offset:offset+ns]):
        w=line.split()
        if len(w)<8 or w[0]!="ACTIVE_SOURCE":
            raise ValueError("active source row")
        k=(4,int(w[1]),int(w[2]));bpm=float(w[3])
        metrics=list(map(float,w[4:7]));count=int(w[7]);frames=list(map(int,w[8:]))
        if (k!=key or bpm!=board[key] or count!=len(frames) or
                any(not math.isfinite(m) or not 0<=m<=1 for m in metrics) or
                any(t not in events for t in frames) or any(a>=b for a,b in zip(frames,frames[1:])) or
                (len(frames)<3 and any(metrics))):
            raise ValueError("active source witness")
        # Raw onsets in events_range have strictly positive strength:
        # max >= 1e-4 and each admitted onset >= .12 * max. Consequently
        # three observed matches suffice for the original measure branch.
        if len(frames)>=3:
            period=60.*matrix.RATE/bpm
            occupancy=min(1.,len(frames)/max(1.,matrix.FRAMES/period))
            fraction=len(frames)/len(events)
            phase=abs(sum(complex(math.cos(2*math.pi*math.fmod(t,period)/period),
                                  math.sin(2*math.pi*math.fmod(t,period)/period)) for t in frames))/len(frames)
            if any(not math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-12)
                   for x,y in zip(metrics,(occupancy,min(1.,phase),fraction))):
                raise ValueError("active source measurement replay")
        sources.append(dict(id=k,bpm=bpm,metrics=metrics,frames=frames))
    expected_edges=topology(sources)
    if ne!=len(expected_edges):
        raise ValueError("active complete topology")
    lookup={s["id"]:s for s in sources}
    edges=[]
    for line,expected_edge in zip(lines[offset+ns:],expected_edges):
        w=line.split()
        if len(w)<10 or w[0]!="ACTIVE_EDGE":
            raise ValueError("active edge row")
        a,b,c=(tuple([4]+list(map(int,w[i:i+2]))) for i in (1,3,5))
        cover=None if c==(4,0,0) else c
        num,den,n=map(int,w[7:10])
        if (a,b,cover,num,den)!=expected_edge or n!=len(active) or len(w)!=10+3*n:
            raise ValueError("active exact edge source/extent")
        regions=[]
        for i,span in enumerate(active):
            joint,m,d=map(int,w[10+3*i:13+3*i])
            if joint!=joint_frames(lookup[a],lookup[b],span) or m not in (0,1) or d not in (0,1) or d>m:
                raise ValueError("active joint support replay")
            if (bool(m),bool(d))!=spectral_replay(lookup[a],lookup[b],span,spectra):
                raise ValueError("active spectral classification replay")
            regions.append(dict(joint_frames=joint,measured=bool(m),distinct=bool(d),
                                sustained=joint>=.65*(span[1]-span[0])))
        edges.append(dict(a=list(a),b=list(b),cover=None if cover is None else list(cover),
                          ratio=[num,den],regions=regions))
    uncovered=sum(e["cover"] is None for e in edges)
    flags=bool(strict or pulse or fusion or uncovered)
    if trial["reason"]=="layer_structure_conflict" and not flags:
        raise ValueError("active missing layer veto witness")
    if trial["reason"]=="unique_role" and flags:
        raise ValueError("active contradicted layer veto")
    return dict(strict=bool(strict),pulse=bool(pulse),fusion=fusion,uncovered=uncovered,edges=edges,
                active_regions=len(active)),spectra

def admit(lines,trial,board,event_frames):
    """Structural fixture admission, without a claim of PCM validation."""
    return _admit(lines,trial,board,event_frames)[0]

def admit_capture(lines,trial,board,event_frames,pcm):
    """Production of a portable research report requires actual PCM replay."""
    report,spectra=_admit(lines,trial,board,event_frames)
    if report["active_regions"]:
        count=pcm_flux.verify(pcm,spectra,matrix.RATE,matrix.FRAMES)
        if count!=len(event_frames) or not count:
            raise ValueError("active PCM flux coverage")
        report.update(pcm_flux_replay="PASS_RELATIVE_TO_EMITTED_RAW_EVENTS",pcm_flux_events=count)
    else:
        report.update(pcm_flux_replay="NOT_APPLICABLE",pcm_flux_events=0)
    return report

def summarize(original,stress):
    counts=Counter()
    for row in [x[0] for x in original]+[x[0] for x in stress]:
        t=row["pause_trial"];d=row["active_conflict"]
        counts["cases"]+=1
        if d["active_regions"] and (d["pcm_flux_replay"]!="PASS_RELATIVE_TO_EMITTED_RAW_EVENTS" or d["pcm_flux_events"]<=0):
            raise ValueError("active PCM flux evidence missing")
        counts["pcm_flux_events"]+=d["pcm_flux_events"]
        if not t["gaps"]:
            continue
        counts["observed_pause"]+=1
        counts["active_geometry"]+=int(d["active_regions"]>0)
        if t["reason"]!="layer_structure_conflict":
            continue
        counts["vetoed"]+=1
        for flag in ("strict","pulse","fusion","uncovered"):
            counts["veto_"+flag]+=int(bool(d[flag]))
        counts["veto_sustained_region"]+=int(any(r["sustained"] for e in d["edges"] for r in e["regions"]))
        counts["veto_distinct_sustained_region"]+=int(any(r["sustained"] and r["distinct"] for e in d["edges"] for r in e["regions"]))
        print(json.dumps({"schema":"v3_active_conflict_witness_v1","id":row["case_id"],
                          "pcm":row["pcm_sha256"],"proposal":t["proposed"],**d},sort_keys=True,allow_nan=False))
    if counts["cases"]!=1300:
        raise ValueError("active exact cohort")
    print(json.dumps({"schema":"v3_active_conflict_summary_v1","counts":dict(counts),
                      "scope":"original_topology_and_active_region_support",
                      "spectral_replay":"PASS_RELATIVE_TO_EMITTED_FLUX","pcm_flux_replay":"PASS_RELATIVE_TO_EMITTED_RAW_EVENTS",
                      "onset_replay":"NOT_RUN","selection_change":"NONE"},
                     sort_keys=True,allow_nan=False))

def controls():
    # Separate fixed, balanced transformations; no case is selected from
    # a failed output. Silence positions are determined before analysis.
    return [(kind,c) for kind,items,families in (
        ("original",matrix.cases(),("straight","poly32","poly43","tempo_change")),
        ("prospective",prospective.cases(),("dual_layer","octave_switch","irregular")))
        for c in items if c[1] in families and c[3] in (0,1)]

def mute(pcm,variant):
    if len(pcm)!=matrix.FRAMES*2 or variant not in (0,1):
        raise ValueError("compound PCM extent/variant")
    out=bytearray(pcm)
    intervals=((8,12),) if variant==0 else ((5,8),(16,19))
    # Exactly zero samples inside; keep every other source byte unchanged.
    for a,b in intervals:
        lo,hi=2*matrix.RATE*a,2*matrix.RATE*b
        out[lo:hi]=bytes(hi-lo)
    return bytes(out)

def evaluate_controls(binary,analyze_pcm,jobs,projected,*,arm="R01",baseline=None,return_rows=False):
    base={p["id"]:p for p in projected}
    expected=controls()
    if len(expected)!=116 or len({c[0] for _,c in expected})!=116:
        raise ValueError("compound control inventory")
    def run(item):
        kind,c=item
        pcm=(matrix.render(c) if kind=="original" else prospective.render(c))
        before=hashlib.sha256(pcm).hexdigest()
        if base[c[0]]["pcm"]!=before:
            raise ValueError("compound original PCM binding")
        altered=mute(pcm,c[3]);digest=hashlib.sha256(altered).hexdigest()
        score=c if kind=="original" else prospective.score_case(c)
        row,_,_,transition,_,capture_trial=analyze_pcm(binary,altered,score)
        if (digest==before or row["pcm_sha256"]!=digest or transition["pcm_sha256"]!=digest or
                row["case_id"]!=c[0] or transition["case_id"]!=c[0]):
            raise ValueError("compound transformed PCM binding")
        t=row["pause_trial"];d=row["active_conflict"]
        if d["active_regions"] and (d["pcm_flux_replay"]!="PASS_RELATIVE_TO_EMITTED_RAW_EVENTS" or d["pcm_flux_events"]<=0):
            raise ValueError("compound active PCM flux evidence missing")
        result=t["outcome"] if t["source"] is not None else transition["after"]
        if arm=="R03":
            from music_role_context import outcome
            result=outcome(transition["after"],t,row["role_guard"])
        scalar=c[1]=="straight"
        # Pair and changing-tempo cases have no unique scalar target.
        # Any accepted scalar is counted as unsafe even if it matches one layer.
        def category(x):
            if not scalar:
                return "hold" if x["bpm"] is None else "unsafe_scalar"
            return "hold" if x["bpm"] is None else ("correct" if x["result"]=="correct" else "wrong")
        result_row=dict(id=c[0],family=c[1],variant=c[3],base_pcm=before,pcm=digest,
                    base=category(base[c[0]]["p4p6"]),before=category(transition["after"]),
                    after=category(result),observed_pause=bool(t["gaps"]),
                    reason=t["reason"],source=t["source"],proposal=t["proposed"],
                    proposal_outcome=None if t["proposal_outcome"] is None else category(t["proposal_outcome"]),
                    active_conflict=d)
        comp_row=None
        density_row=None
        if arm=="R03":
            result_row["role_guard"]=row["role_guard"]
        elif arm=="R01":
            comp=capture_trial["terminal_composition"]
            def comp_category(x):
                return category({"bpm":x["bpm"],"result":x["outcome"]})
            comp_row=dict(id=c[0],family=c[1],pcm=digest,pause_gate=comp["pause_gate"],
                          p4p6=comp_category(comp["p4p6"]),grid=comp_category(comp["p4p6_grid"]),
                          corrected=comp_category(comp["pause_correction"]),
                          source=comp["pause_correction"]["source"])
            if comp_row["p4p6"]!=result_row["before"]:
                raise ValueError("compound composition original P4/P6 mismatch")
            if comp_row["grid"]=="hold" and comp_row["corrected"]!="hold":
                raise ValueError("compound forbidden pause release")
            density=capture_trial["density_transition_trial"]
            after=comp_category(density["decision"])
            if density["reason"] in ("density_switch_up","density_switch_down"):
                if after!="hold" or comp_row["corrected"]=="hold" or density["witness"]["source"]!=comp_row["source"]:
                    raise ValueError("compound density veto binding")
            elif after!=comp_row["corrected"] or density["decision"]["source"]!=comp_row["source"]:
                raise ValueError("compound density unrelated change")
            density_row=dict(id=c[0],family=c[1],pcm=digest,before=comp_row["corrected"],after=after,
                             reason=density["reason"],witness=density["witness"],
                             before_source=comp_row["source"],after_source=density["decision"]["source"])
        return result_row,comp_row,density_row,capture_trial if arm=="R01" else None
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        captures=list(pool.map(run,expected))
    rows=[r for r,_,_,_ in captures]
    digests={r["pcm"] for r in rows}
    if len(digests)!=len(rows) or digests&{p["pcm"] for p in projected}:
        raise ValueError("compound duplicate PCM")
    if arm=="R03" and (baseline is None or [(r["id"],r["pcm"]) for r in rows]!=[(r["id"],r["pcm"]) for r in baseline]):
        raise ValueError("role compound paired input mismatch")
    prior={r["id"]:r["after"] for r in (baseline or [])}
    counts=defaultdict(Counter)
    for r in rows:
        c=counts[r["family"]];c["cases"]+=1;c["observed_pause"]+=int(r["observed_pause"])
        c["reason_"+r["reason"]]+=1;c["before_"+r["before"]]+=1;c["after_"+r["after"]]+=1
        c["paired_"+r["before"]+"_to_"+r["after"]]+=1
        c["new_unsafe_scalar"]+=int(r["before"]!="unsafe_scalar" and r["after"]=="unsafe_scalar")
        c["proposal_unsafe_scalar"]+=int(r["proposal_outcome"]=="unsafe_scalar")
        if arm=="R03":
            c["b1b_to_r03_"+prior[r["id"]]+"_to_"+r["after"]]+=1
        print(json.dumps({"schema":"v3_compound_pause_case_v1" if arm=="R01" else "v3_r03_compound_case_v1",**r},sort_keys=True,allow_nan=False))
    if {k:v["cases"] for k,v in counts.items()}!={"straight":20,"poly32":20,"poly43":20,"tempo_change":20,
                                               "dual_layer":12,"octave_switch":12,"irregular":12}:
        raise ValueError("compound denominator mismatch")
    report=dict(schema="v3_compound_pause_controls_v1" if arm=="R01" else "v3_r03_compound_controls_v1",cases=len(rows),
                counts={k:dict(v) for k,v in counts.items()},
                pcm_manifest_sha256=hashlib.sha256("\n".join(r["pcm"] for r in rows).encode("ascii")).hexdigest(),
                result_sha256=hashlib.sha256("\n".join(json.dumps(r,sort_keys=True) for r in rows).encode("ascii")).hexdigest(),
                scope="separate_development_controls_not_frozen_1300_or_blind_holdout",
                native="NOT_RUN",product_change="NONE")
    print(json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    if arm=="R01":
        comp_rows=[c for _,c,_,_ in captures]
        if len(comp_rows)!=116 or [(c["id"],c["pcm"]) for c in comp_rows]!=[(r["id"],r["pcm"]) for r in rows]:
            raise ValueError("compound composition exact case/PCM scope")
        comp_counts=defaultdict(Counter)
        for c in comp_rows:
            for key in ("all",c["family"]):
                n=comp_counts[key];n["cases"]+=1
                for name in ("p4p6","grid","corrected"):
                    n[name+"_"+c[name]]+=1
                n["grid_new_unsafe"]+=int(c["p4p6"]!="unsafe_scalar" and c["grid"]=="unsafe_scalar")
                n["pause_new_unsafe"]+=int(c["grid"]!="unsafe_scalar" and c["corrected"]=="unsafe_scalar")
                n["pause_lost_correct"]+=int(c["grid"]=="correct" and c["corrected"]!="correct")
                n["pause_gate_"+c["pause_gate"]]+=1
            print(json.dumps({"schema":"v3_terminal_composition_control_row_v1",**c},sort_keys=True,allow_nan=False))
        print(json.dumps({"schema":"v3_terminal_composition_controls_v1","cases":len(comp_rows),
                          "counts":{k:dict(v) for k,v in comp_counts.items()},
                          "result_sha256":hashlib.sha256(json.dumps(comp_rows,sort_keys=True,allow_nan=False).encode("ascii")).hexdigest(),
                          "scope":"SEPARATE_COMPOUND_DEVELOPMENT_CONTROLS","native":"NOT_RUN","product_change":"NONE"},
                         sort_keys=True,allow_nan=False),flush=True)
        density_rows=[d for _,_,d,_ in captures]
        if [(d["id"],d["pcm"]) for d in density_rows]!=[(r["id"],r["pcm"]) for r in rows]:
            raise ValueError("compound density inventory")
        density_counts=defaultdict(Counter)
        for d in density_rows:
            for key in ("all",d["family"]):
                n=density_counts[key];n["cases"]+=1
                n["before_"+d["before"]]+=1;n["after_"+d["after"]]+=1
                n["reason_"+d["reason"]]+=1
                n["lost_correct"]+=int(d["before"]=="correct" and d["after"]!="correct")
                n["removed_unsafe"]+=int(d["before"]=="unsafe_scalar" and d["after"]=="hold")
                n["removed_wrong"]+=int(d["before"]=="wrong" and d["after"]=="hold")
            if d["reason"] in ("density_switch_up","density_switch_down"):
                print(json.dumps({"schema":"v3_density_transition_control_row_v1",**d},sort_keys=True,allow_nan=False))
        print(json.dumps({"schema":"v3_density_transition_controls_v1","cases":len(density_rows),
                          "counts":{k:dict(v) for k,v in density_counts.items()},
                          "result_sha256":hashlib.sha256(json.dumps(density_rows,sort_keys=True,allow_nan=False).encode("ascii")).hexdigest(),
                          "scope":"SEPARATE_COMPOUND_DEVELOPMENT_CONTROLS","native":"NOT_RUN","product_change":"NONE"},
                         sort_keys=True,allow_nan=False),flush=True)
        from music_terminal_composition import summarize_spectral
        spectral_rows=[s for _,_,_,s in captures]
        if [(s["case_id"],s["pcm_sha256"]) for s in spectral_rows]!=[(r["id"],r["pcm"]) for r in rows]:
            raise ValueError("compound spectral inventory")
        summarize_spectral(spectral_rows,"compound")
        # Keep every experimental ledger separate. Score the verified menu
        # decision against the guarded grid, counting either layer as unsafe.
        totals = Counter()
        decisions = []
        for prior_row, capture, witness in zip(comp_rows, spectral_rows, rows):
            decision = capture["verified_preview"]
            before = prior_row["grid"]
            if decision["source"] is None:
                after = "hold"
            elif prior_row["family"] != "straight":
                after = "unsafe_scalar"
            else:
                after = "correct" if decision["outcome"] == "correct" else "wrong"
            prior_grid = capture["terminal_composition"]["p4p6_grid"]
            if decision["route"] == "pause_consensus":
                if (before != "hold" or prior_grid["route"] != "base" or after != "correct" or
                        witness["id"] != prior_row["id"] or witness["pcm"] != prior_row["pcm"] or
                        witness["reason"] != "unique_role" or witness["source"] != decision["source"] or
                        prior_row["pause_gate"] != "hold_preserved"):
                    raise ValueError("compound pause consensus lacked an exact held source")
            elif decision["route"] == "syncopated_clock":
                # A separately replayed temporal proof may recover a held
                # straight-clock control, never a compound or wrong scalar.
                if (before != "hold" or prior_grid["route"] != "base" or after != "correct"):
                    raise ValueError("compound displaced-clock decision lacked safe recovery")
            elif ((before == "correct" and after != "correct") or
                    (decision["source"] is not None and
                     (decision["source"], decision["bpm"]) != (prior_grid["source"], prior_grid["bpm"]))):
                raise ValueError("compound preview lost a correct decision or substituted a source")
            totals["before_" + before] += 1
            totals["after_" + after] += 1
            decisions.append([prior_row["id"], prior_row["pcm"], decision])
        if totals["after_unsafe_scalar"] or totals["after_wrong"]:
            raise ValueError("compound preview accepted a conflicting pulse or wrong tempo")
        if totals["after_unsafe_scalar"] >= totals["before_unsafe_scalar"]:
            raise ValueError("no demonstrated safety gain on compound controls")
        print(json.dumps({"schema": "v3_preview_compound_v1", "cases": len(decisions),
                          "counts": totals, "scope": "PORTABLE_SYNTHETIC",
                          "decision_sha256": hashlib.sha256(json.dumps(decisions, sort_keys=True,
                              allow_nan=False).encode("ascii")).hexdigest()}, sort_keys=True), flush=True)
    return rows if return_rows else report
