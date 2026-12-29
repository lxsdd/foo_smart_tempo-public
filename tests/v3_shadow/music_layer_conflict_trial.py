"""Separate, nonterminal counterfactual on actual sustained relation conflicts."""
import hashlib
import json
import math
from collections import Counter,defaultdict
import music_matrix as matrix
import music_pulse_fates as fates

def split_trial(text):
    lines=text.splitlines()
    markers=[i for i,s in enumerate(lines) if s.startswith("LAYER_TRIAL ")]
    if len(markers)!=1 or not lines[-1].startswith("COMPLETE "):
        raise ValueError("layer trial marker")
    i=markers[0]
    return "\n".join(lines[:i]+lines[-1:]),lines[i:-1]

def guard(source,edges,preserved):
    if source is None or preserved or not edges:
        return None
    for e in edges:
        if source not in e["sources"] or e["regions"] is None or len(e["scores"])!=4:
            return None
        i=e["sources"].index(source)
        if not e["regions"][i] or e["regions"][1-i]:
            return None
        if any(s[i]<=0 or s[1-i]>=.92*s[i] for s in e["scores"]):
            return None
    return source

def conflict_topology(source,edges,preserved):
    """Describe admitted relation edges; connectivity never implies pulse equivalence."""
    graph=defaultdict(set)
    pairs=[]
    for e in edges:
        a,b=map(tuple,e["sources"])
        graph[a].add(b);graph[b].add(a);pairs.append((a,b))
    if not pairs:
        raise ValueError("missing conflict graph")
    def component(root):
        seen={root};pending=[root]
        while pending:
            for v in graph[pending.pop()]-seen:
                seen.add(v);pending.append(v)
        return seen
    remaining=set(graph);components=0
    while remaining:
        remaining-=component(next(iter(remaining)));components+=1
    key=None if source is None else tuple(source)
    connected=component(key) if key in graph else set()
    incident=[e for e in edges if source is not None and source in e["sources"]]
    reachable=sum(a in connected and b in connected for a,b in pairs)
    detached=len(edges)-reachable
    if key is None:
        category="no_qualified_source"
    elif not incident:
        category="source_absent"
    elif len(incident)==len(edges):
        category="all_incident"
    elif detached:
        category="detached_component"
    else:
        category="indirect_only"
    return {"category":category,"vertices":len(graph),"components":components,
            "edges":len(edges),"incident_edges":len(incident),
            "reachable_edges":reachable,"detached_edges":detached,
            "indirect_edges":reachable-len(incident),
            "incident_witness_pass":source is not None and bool(incident) and guard(source,incident,preserved)==source,
            "preserved_pair":preserved}

def admit(lines,receipt,trace):
    original,strict=receipt
    if not original[4]:
        if lines!=["LAYER_TRIAL NONE"]:
            raise ValueError("unexpected layer trial")
        return None
    if trace["route"]!="layer_conflict":
        raise ValueError("trial without original conflict")
    head=lines[0].split()
    if len(head)!=8 or head[0]!="LAYER_TRIAL":
        raise ValueError("missing layer trial")
    board=original[0][2]
    def source(fields):
        a,b=map(int,fields)
        if (a,b)==(0,0):
            return None
        k=(4,a,b)
        if k not in board:
            raise ValueError("layer trial source")
        return list(k)
    energy,qualified,guarded=[source(head[i:i+2]) for i in (1,3,5)]
    expected_edges=int(head[7])
    raw_count=sum(k[0]==4 for k in board)
    if not 1<=expected_edges<=raw_count*(raw_count-1)//2:
        raise ValueError("layer trial edge count")
    if (qualified is not None and qualified!=energy) or (guarded is not None and guarded!=qualified):
        raise ValueError("layer trial projection")
    if len(lines)<3 or not lines[1].startswith("TRY_FATE_ROUTE "):
        raise ValueError("layer trial fate missing")
    first_edge=next((i for i,s in enumerate(lines) if s.startswith("LAYER_EDGE ")),len(lines))
    if first_edge<2 or first_edge==len(lines) or any(not s.startswith("TRY_FATE ") for s in lines[2:first_edge]):
        raise ValueError("layer trial row chronology")
    # Replay the existing energy/strict branch separately, with the original
    # actual board and original Hold reason. This derived tuple is only the
    # explicit counterfactual projection, never the admitted original receipt.
    def pref(k):
        return None if k is None else (tuple(k),board[tuple(k)])
    counterfactual=((original[0],None,pref(energy),None,False),
                    (original[0],None,pref(qualified),None,False))
    energy_trace=fates.admit([s[4:] for s in lines[1:first_edge]],counterfactual)
    edges=[]
    seen=set()
    for line in lines[first_edge:]:
        f=line.split()
        if len(f)<12 or f[0]!="LAYER_EDGE":
            raise ValueError("layer conflict edge shape")
        a,b=source(f[1:3]),source(f[3:5])
        n,d,measured,distinct=map(int,f[5:9])
        if (a is None or b is None or a==b or (tuple(a),tuple(b)) in seen or
            not 3<=n<=5 or not 2<=d<n or math.gcd(n,d)!=1 or
            abs(math.log((board[tuple(a)]/board[tuple(b)])/(n/d)))>=.015 or
            measured not in (0,1) or distinct not in (0,1) or distinct>measured):
            raise ValueError("layer conflict exact relation")
        seen.add((tuple(a),tuple(b)))
        regions=None if f[9:11]==["-","-"] else list(map(int,f[9:11]))
        count=int(f[11])
        if count not in (0,4) or len(f)!=12+2*count or (regions is None)!=(qualified is None) or (regions is None and count):
            raise ValueError("layer conflict witness extent")
        if regions is not None and any(not 0<=m<=7 for m in regions):
            raise ValueError("layer conflict region mask")
        scores=[list(map(float,f[i:i+2])) for i in range(12,len(f),2)]
        if any(not math.isfinite(x) or not 0<=x<=1.00000000001 for row in scores for x in row):
            raise ValueError("layer conflict section score")
        edges.append({"sources":[a,b],"ratio":[n,d],"measured":bool(measured),
                      "distinct":bool(distinct),"regions":regions,"scores":scores})
    if len(edges)!=expected_edges:
        raise ValueError("layer conflict ledger incomplete")
    if original[3] is not None:
        pair=[list(x[0]) for x in original[3]]
        if not any(e["sources"]==pair and e["distinct"] for e in edges):
            raise ValueError("original layer pair missing from trial")
    if guarded!=guard(qualified,edges,strict[3] is not None):
        raise ValueError("layer conflict guard replay")
    return {"energy":energy,"strict":qualified,"guarded":guarded,
            "preserved_pair":strict[3] is not None,"edges":edges,
            "energy_route":energy_trace["route"],"strict_gate":energy_trace["strict"],
            "energy_candidates":[r["source"] for r in energy_trace["candidates"] if r["gate"]=="admitted"]}

def single_grid(trial,*,energy=False):
    """Research-only alternative using complete, admitted raw-frame witnesses.

    Require exclusive regional corroboration and strict observed-event dominance
    in every chronological quarter against every conflict endpoint, including
    rivals not directly connected to the proposed source. Measured independent
    spectral layers and preserved pairs are never overridden. No family,
    reference BPM, source rank, or synthesized BPM enters this decision.
    The separate energy trial replaces only the per-quarter count dominance
    with positive phase-local energy dominance and minimum actual match
    support; the original strict admission, regions and pair veto remain.
    """
    if trial is None or trial["strict"] is None or trial["preserved_pair"]:
        return None
    source=trial["strict"]
    edges=trial["edges"]
    if not edges or any(not e["measured"] or e["distinct"] for e in edges):
        return None
    witness=trial.get("frame_witness")
    if witness is None or witness["source"]!=source:
        return None
    rivals={tuple(s) for edge in edges for s in edge["sources"]}-{tuple(source)}
    pairs=witness["pairs"]
    if not rivals or len(pairs)!=len(rivals) or {tuple(p["rival"]) for p in pairs}!=rivals:
        return None
    if energy:
        roles=trial.get("grid_roles")
        if roles is None or roles["source"]!=source or roles["switches"]:
            return None
        profiles={tuple(p["source"]):p["scores"] for p in roles["profiles"]}
        key=tuple(source)
        if (len(profiles)!=len(roles["profiles"]) or key not in profiles or
            not rivals<=set(profiles) or any(len(v)!=4 or any(not math.isfinite(x) or
                not 0<=x<=1.00000000001 for x in v) for v in profiles.values())):
            return None
        # Compare with every admitted conflict endpoint AND octave rival.
        # Neither an unobserved fit nor an ambiguous quarter is dominance.
        scope={tuple(s) for s in roles["energy_scope"]}
        if not rivals<=scope or key not in scope or not scope<=set(profiles):
            return None
        if any(a<=0 or b<=0 or b>=.92*a
               for rival,v in profiles.items() if rival!=key and rival in scope
               for a,b in zip(profiles[key],v)):
            return None
    for p in pairs:
        if not p["regions"][0] or p["regions"][1] or p["separate_regions"]:
            return None
        bins=p["bins"]
        if len(bins)!=4 or any(len(row)!=4 or any(type(n) is not int or n<0 for n in row)
                               for row in bins):
            return None
        if (sum(row[0] for row in bins)!=p["shared"] or
            sum(row[1] for row in bins)!=p["proposed_only"] or
            sum(row[2] for row in bins)!=p["rival_only"] or
            sum(sum(row) for row in bins)!=witness["observed"]):
            return None
        if energy:
            if any(row[0]+row[1]<3 for row in bins):
                return None
        elif any(row[1]<=row[2] for row in bins):
            return None
    return source

def guarded_single_grid(trial):
    source=single_grid(trial)
    if source is None:
        return None
    roles=trial.get("grid_roles")
    if roles is None or roles["source"]!=source:
        raise ValueError("missing source-bound single-grid role proof")
    return None if roles["switches"] else source

def energy_single_grid(trial):
    """Additive, nonterminal trial; do not replace an admitted incumbent."""
    incumbent=guarded_single_grid(trial)
    return incumbent if incumbent is not None else single_grid(trial,energy=True)

def reselect_single_grid(trial):
    """Preserve the accepted incumbent; evaluate only the independently
    qualified alternative using its OWN frame and regional witnesses."""
    incumbent=guarded_single_grid(trial)
    if incumbent is not None:
        return incumbent
    alt=None if trial is None else trial.get("grid_reselect")
    if alt is None or not alt["qualified"]:
        return None
    from music_conflict_frame_witness import phase_winner
    candidate=dict(trial,strict=alt["source"],frame_witness=alt["frame_witness"],
                   grid_roles=alt["grid_roles"])
    scores=next((p["scores"] for p in alt["grid_roles"]["profiles"] if p["source"]==alt["source"]),[])
    if len(scores)!=4 or any(s<=0 for s in scores) or phase_winner(alt["grid_roles"])!=alt["source"]:
        return None
    return guarded_single_grid(candidate)

def evaluate(case,receipt,trial,transition):
    before=transition["after"]
    result={"case_id":case[0],"family":case[1],"pcm_sha256":transition["pcm_sha256"],
            "before":before["result"],"trial":trial,"pair_reference":len(matrix.reference(case))==2}
    for arm in ("energy","strict","guarded","single_grid","single_grid_role","single_grid_energy","single_grid_reselect"):
        key=(reselect_single_grid(trial) if arm=="single_grid_reselect" else
             energy_single_grid(trial) if arm=="single_grid_energy" else
             guarded_single_grid(trial) if arm=="single_grid_role" else
             single_grid(trial) if arm=="single_grid" else None if trial is None else trial[arm])
        if key is not None and before["bpm"] is not None:
            raise ValueError("layer trial cannot replace earlier scalar")
        bpm=None if key is None else receipt[0][0][2][tuple(key)]
        outcome=before["result"] if key is None else matrix.outcome(case,(bpm,"layer_conflict_trial",receipt[0][0][2]))["result"]
        # The original matrix's two-reference families count any matching
        # scalar as correct; report every scalar release on those separately.
        result[arm]={"source":key,"bpm":bpm,"result":outcome}
    return result

def summarize(corpus,rows,baseline):
    if [(r["case_id"],r["family"],r["pcm_sha256"],r["before"]) for r in rows]!=[
            (r["case_id"],r["family"],r["pcm_sha256"],r["after"]["result"]) for r in baseline]:
        raise ValueError("layer trial paired cohort")
    totals=defaultdict(Counter)
    topology=defaultdict(Counter)
    frame_totals=defaultdict(Counter)
    frame_rows=[]
    discrete=[]
    for r in rows:
        c=totals[r["family"]];c["cases"]+=1
        trial=r["trial"]
        c["conflicts"]+=int(trial is not None)
        topo=topology[r["family"]]
        topo["cases"]+=1
        if trial:
            graph=conflict_topology(trial["strict"],trial["edges"],trial["preserved_pair"])
            topo["conflicts"]+=1
            topo[graph["category"]]+=1
            for key in ("vertices","components","edges","incident_edges","reachable_edges","detached_edges","indirect_edges"):
                topo[key]+=graph[key]
            if graph["incident_witness_pass"]:
                topo["incident_witness_pass"]+=1
                topo["incident_witness_"+r["strict"]["result"]]+=1
                topo["incident_witness_pair_reference"]+=int(r["pair_reference"])
            if trial["strict"] is not None:
                topo[graph["category"]+"_"+r["strict"]["result"]]+=1
        frame=frame_totals[r["family"]]
        frame["cases"]+=1
        witness=None if trial is None else trial["frame_witness"]
        frame_rows.append({"case_id":r["case_id"],"pcm_sha256":r["pcm_sha256"],
                           "frame_sha256":None if witness is None else witness["frame_sha256"]})
        if witness is not None:
            pairs=witness["pairs"]
            frame["qualified_cases"]+=1
            frame["qualified_"+r["strict"]["result"]]+=1
            frame["compared_rivals"]+=len(pairs)
            frame["rivals_exact_subset"]+=sum(x["rival_only"]==0 for x in pairs)
            frame["rivals_exact_duplicate"]+=sum(x["rival_only"]==x["proposed_only"]==0 for x in pairs)
            frame["rivals_with_region"]+=sum(bool(x["regions"][1]) for x in pairs)
            frame["rivals_with_separate_region"]+=sum(x["separate_regions"] for x in pairs)
            for name,predicate in (("all_rivals_subset",all(x["rival_only"]==0 for x in pairs)),
                                  ("rival_region",any(x["regions"][1] for x in pairs)),
                                  ("separate_region",any(x["separate_regions"] for x in pairs))):
                if predicate:
                    frame["case_"+name]+=1
                    frame["case_"+name+"_"+r["strict"]["result"]]+=1
                    frame["case_"+name+"_pair_reference"]+=int(r["pair_reference"])
        if trial:
            c["energy_route_"+trial["energy_route"]]+=1
            c["strict_gate_"+trial["strict_gate"]]+=1
            c["preserved_pairs"]+=int(trial["preserved_pair"])
        for arm in ("energy","strict","guarded"):
            row=r[arm]
            selected=row["source"] is not None
            c[arm+"_"+row["result"]]+=1
            c[arm+"_releases"]+=int(selected)
            c[arm+"_pair_scalar_release"]+=int(selected and r["pair_reference"])
            c[arm+"_new_correct"]+=int(r["before"]!="correct" and row["result"]=="correct" and not r["pair_reference"])
            c[arm+"_new_wrong"]+=int(selected and (row["result"].startswith("wrong_") or row["result"]=="non_scalar_accept"))
        # Preserve stable discrete identity without requiring compiler FP byte equality.
        discrete.append({"case_id":r["case_id"],"pcm_sha256":r["pcm_sha256"],"before":r["before"],
                         **{arm:{"source":r[arm]["source"],"result":r[arm]["result"]} for arm in ("energy","strict","guarded")},
                         "edges":None if trial is None else [{k:e[k] for k in ("sources","ratio","measured","distinct","regions")} for e in trial["edges"]]})
        if trial and (r["family"] in ("syncopation","syncopated") or r["guarded"]["source"] is not None):
            print(json.dumps({"schema":"v3_music_layer_trial_row_v1","corpus":corpus,**r},sort_keys=True,allow_nan=False))
    digest=hashlib.sha256("\n".join(json.dumps(r,sort_keys=True,allow_nan=False) for r in discrete).encode("ascii")).hexdigest()
    frozen={"original":"15b6bbd4b1cc810ebbd37dc11cb862b765b036581659b4322695611d0abe3336",
            "prospective":"cf21f9c6df7b8d04b5d53ce0448e6999d890d39656cb73efe1d5af0b62c1518b"}
    if digest!=frozen.get(corpus):
        raise ValueError("qualified P9 outcome drift: "+digest)
    print(json.dumps({"schema":"v3_music_layer_trial_v1","corpus":corpus,"cases":len(rows),
         "by_family":{k:dict(v) for k,v in totals.items()},
         "discrete_sha256":digest,
         "native":"NOT_RUN","product_change":"NONE","acceptance":"NOT_ATTESTED"},sort_keys=True,allow_nan=False))

    print(json.dumps({"schema":"v3_music_layer_topology_v1","corpus":corpus,"cases":len(rows),
         "by_family":{k:dict(v) for k,v in topology.items()},
         "scope":"admitted_edge_connectivity_and_incident_witness_only",
         "decision_change":"NONE","equivalence":"NOT_INFERRED","native":"NOT_RUN"},
         sort_keys=True,allow_nan=False))

    print(json.dumps({"schema":"v3_music_conflict_frames_v1","corpus":corpus,"cases":len(rows),
         "by_family":{k:dict(v) for k,v in frame_totals.items()},
         "frame_identity_sha256":hashlib.sha256(json.dumps(frame_rows,separators=(",",":"),sort_keys=True).encode("ascii")).hexdigest(),
         "scope":"original raw matched-frame sets and existing exclusive regional witness",
         "region_reextraction":"NOT_INDEPENDENT","decision_change":"NONE","native":"NOT_RUN"},
         sort_keys=True,allow_nan=False))

    summarize_single_grid(corpus,rows)
    summarize_single_grid(corpus,rows,"single_grid_role","v3_single_grid_role_selection")
    summarize_single_grid(corpus,rows,"single_grid_energy","v3_single_grid_energy_selection")
    summarize_single_grid(corpus,rows,"single_grid_reselect","v3_single_grid_reselect_selection")

def summarize_single_grid(corpus,rows,arm="single_grid",schema="v3_single_grid_selection"):
    """Score only after selection; retain the frozen P9 ledger independently."""
    totals=defaultdict(Counter)
    discrete=[]
    for r in rows:
        c=totals[r["family"]]
        c["cases"]+=1
        decision=r[arm]
        selected=decision["source"] is not None
        c["releases"]+=int(selected)
        c["new_correct"]+=int(selected and not r["pair_reference"] and
                              r["before"]!="correct" and decision["result"]=="correct")
        c["new_wrong"]+=int(selected and (decision["result"].startswith("wrong_") or
                                          decision["result"]=="non_scalar_accept"))
        c["pair_scalar_release"]+=int(selected and r["pair_reference"])
        c["after_"+decision["result"]]+=1
        item={"case_id":r["case_id"],"pcm_sha256":r["pcm_sha256"],"before":r["before"],
              "source":decision["source"],"result":decision["result"],
              "frame_sha256":None if not selected else r["trial"]["frame_witness"]["frame_sha256"]}
        blocked=arm=="single_grid_role" and r["single_grid"]["source"] is not None and not selected
        if arm=="single_grid_role":
            c["role_vetoes"]+=int(blocked)
            item["role_switches"]=r["trial"]["grid_roles"]["switches"] if blocked else []
        if arm=="single_grid_energy":
            recovered=selected and r["single_grid_role"]["source"] is None
            c["energy_recoveries"]+=int(recovered)
            item["energy_recovery"]=recovered
        if arm=="single_grid_reselect":
            changed=selected and r["single_grid_role"]["source"] is None
            c["octave_reselections"]+=int(changed)
            item["octave_reselection"]=changed
            if changed:
                item["frame_sha256"]=r["trial"]["grid_reselect"]["frame_witness"]["frame_sha256"]
        discrete.append(item)
        if selected or blocked:
            print(json.dumps({"schema":schema+"_row_v1","corpus":corpus,
                              "family":r["family"],"bpm":decision["bpm"],**item},sort_keys=True,allow_nan=False))
    result_sha256=hashlib.sha256(json.dumps(discrete,separators=(",",":"),sort_keys=True).encode("ascii")).hexdigest()
    unsafe=sum(c["new_wrong"]+c["pair_scalar_release"] for c in totals.values())
    print(json.dumps({"schema":schema+"_v1","corpus":corpus,
                      "cases":len(rows),"by_family":{k:dict(v) for k,v in totals.items()},
                      "result_sha256":result_sha256,"unsafe_releases":unsafe,
                      "status":"REJECTED" if unsafe else "DEVELOPMENT_ONLY_REVIEW_REQUIRED",
                      "product_change":"NONE","native":"NOT_RUN","blind_holdout":"NO"},
                     sort_keys=True,allow_nan=False))
