"""Receiver-only projection of shared P7 evidence after original host audits."""
from pathlib import Path
import sys
import copy
import math
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"/"v3_shadow"))
import music_native_research_receipt as native
import music_pulse_research as pulse

MUTATIONS={"missing_pulse_research","omitted_transition_row","foreign_section_source",
           "forged_section_count","missing_section_row",
           "missing_grid_research","forged_grid_recommendation","omitted_grid_recommendation"}
TERMINAL_MUTATIONS=MUTATIONS|{"missing_terminal_grid","forged_terminal_grid","omitted_terminal_marker"}
ARMS=("strict","section","transition")

def signature(result,proof):
    receipt,_,section,_,transition=proof[:5]
    original,strict=receipt
    def key(candidate):
        return None if candidate is None else candidate[0]
    def pair(candidates):
        return None if candidates is None else tuple(key(c) for c in candidates)
    def frames(source):
        if source is None:
            return None
        v,a,s=source
        p=next(x for x in result["receipt"]["views"][v]["board"] if x["id"]==[a,s])
        return (source,tuple(p["matched"]))
    terminal=None if result["source"] is None else (result["receipt"]["terminal_view"],*result["source"])
    selected=[terminal,key(original[1]),key(original[2]),key(strict[2]),key(section)]
    for p in (pair(original[3]),pair(strict[3])):
        if p is not None:
            selected.extend(p)
    if transition is not None:
        selected.extend(transition[:2])
    return (tuple(selected),original[4],strict[4],pair(original[3]),pair(strict[3]),transition,
            tuple(frames(s) for s in selected))

def compare_proofs(left,right,a,b):
    if signature(left,a)!=signature(right,b):
        raise ValueError("pulse research paired source/frame mismatch")
    sources=signature(left,a)[0]
    def measured(result,source):
        v,x,y=source
        return next(p["bpm"] for p in result["receipt"]["views"][v]["board"] if p["id"]==[x,y])
    deltas=[abs(measured(left,s)-measured(right,s)) for s in sources if s is not None]
    # Same frozen 0.20-BPM architecture tolerance as the original host audit.
    # This is not a new decision margin and never alters a candidate BPM.
    if any(not math.isfinite(d) or d>.20 for d in deltas):
        raise ValueError("pulse research paired BPM mismatch")
    return max(deltas,default=0.)

def grid_signature(proof):
    """Compare discrete grid decisions and original frame identities, not raw FP scores."""
    if len(proof)!=7:
        raise ValueError("complete native grid proof required")
    trial=proof[6]
    if trial is None:
        return None
    def roles(value):
        return None if value is None else (value["source"],
            [x["source"] for x in value["profiles"]],value["switches"],value["energy_scope"])
    alt=trial.get("grid_reselect")
    alternative=None if alt is None else (alt["source"],alt["qualified"],
        alt.get("frame_witness"),roles(alt.get("grid_roles")))
    return (trial["energy"],trial["strict"],trial["guarded"],trial["preserved_pair"],
            trial["energy_route"],trial["strict_gate"],trial["energy_candidates"],
            [{k:e[k] for k in ("sources","ratio","measured","distinct","regions")} for e in trial["edges"]],
            trial["frame_witness"],roles(trial["grid_roles"]),alternative,
            pulse.conflicts.guarded_single_grid(trial))

def compare_grid_proofs(left,right,a,b):
    if grid_signature(a)!=grid_signature(b):
        raise ValueError("native grid paired source/frame mismatch")
    delta=compare_proofs(left,right,a,b)
    if a[6] is not None:
        trial=a[6]
        sources={tuple(s) for edge in trial["edges"] for s in edge["sources"]}
        for role in (trial["grid_roles"],(trial.get("grid_reselect") or {}).get("grid_roles")):
            if role is not None:
                sources.update(tuple(row["source"]) for row in role["profiles"])
        for source in (trial["energy"],trial["strict"],trial["guarded"]):
            if source is not None:
                sources.add(tuple(source))
        def measured(result,source):
            v,x,y=source
            return next(p["bpm"] for p in result["receipt"]["views"][v]["board"] if p["id"]==[x,y])
        ds=[abs(measured(left,s)-measured(right,s)) for s in sources]
        if any(not math.isfinite(x) or x>.20 for x in ds):
            raise ValueError("native grid paired BPM mismatch")
        delta=max([delta,*ds])
    return delta

def compare_terminal_grid_proofs(left,right,a,b):
    if len(a)!=8 or len(b)!=8:
        raise ValueError("complete native terminal grid proof required")
    delta=compare_grid_proofs(left,right,a[:7],b[:7])
    x,y=a[7],b[7]
    if (x["source"],x["route"])!=(y["source"],y["route"]):
        raise ValueError("native terminal grid paired decision mismatch")
    bpms=x["bpm"],y["bpm"]
    if (bpms[0] is None)!=(bpms[1] is None):
        raise ValueError("native terminal grid paired BPM presence")
    if bpms[0] is not None:
        d=abs(bpms[0]-bpms[1])
        if not math.isfinite(d) or d>.20:
            raise ValueError("native terminal grid paired BPM mismatch")
        delta=max(delta,d)
    def discrete_sections(result):
        lines=result["terminal_grid_trial_evidence"]["rows"].splitlines()[1:]
        return tuple(tuple(f[1:9]+f[12:14]) for f in map(str.split,lines))
    if discrete_sections(left)!=discrete_sections(right):
        raise ValueError("native terminal grid paired section geometry mismatch")
    return delta


def admit_pair(runs,ids):
    """Historical four-host comparison; preserve its original admission scope."""
    if len(runs)!=4:
        raise ValueError("pulse research four-run inventory")
    return admit_v3_pair(runs[:2],ids)

def admit_v3_pair(runs,ids,*,terminal=False):
    """Call only after original current-run independent V3 native audit."""
    if len(runs)!=2:
        raise ValueError("pulse research two-run inventory")
    maps=[{c["case_id"]:c["result"] for c in run["fixtures"]} for run in runs]
    if any(set(m)!=set(ids) or len(m)!=len(run["fixtures"]) for m,run in zip(maps,runs)):
        raise ValueError("pulse research exact case inventory")
    proofs=[{},{}]
    deltas={}
    for cid in ids:
        audit=native.audit_native_terminal_grid if terminal else native.audit_native_grid_research
        compare=compare_terminal_grid_proofs if terminal else compare_grid_proofs
        pair=[audit(m[cid]) for m in maps]
        try:
            deltas[cid]=compare(maps[0][cid],maps[1][cid],*pair)
        except ValueError as exc:
            raise ValueError(f"{cid}: {exc}") from exc
        for out,p in zip(proofs,pair):
            out[cid]=p
    return proofs,deltas

def actual_mutations(run,*,terminal=False):
    fixtures=run["fixtures"]
    witness=next((x["result"] for x in fixtures if any(
        r.startswith(("SECTION ","RESEARCH_SECTION ")) for r in x["result"]["pulse_research_evidence"]["rows"])),None)
    if witness is None:
        raise ValueError("original host section witness missing")
    def rows(r):
        return r["pulse_research_evidence"]["rows"]
    i=next(i for i,s in enumerate(rows(witness)) if s.startswith(("SECTION ","RESEARCH_SECTION ")))
    def change(r,pos,value):
        f=rows(r)[i].split();f[pos]=value;rows(r)[i]=" ".join(f)
    mutations={
        "missing_pulse_research":lambda r:r.pop("pulse_research_evidence"),
        "omitted_transition_row":lambda r:rows(r).pop(),
        "foreign_section_source":lambda r:change(r,3,"99999999"),
        "forged_section_count":lambda r:change(r,7,str(int(rows(r)[i].split()[7])+1)),
        "missing_section_row":lambda r:rows(r).pop(i)}
    def grid_row(result,forge):
        raw=result["grid_research_evidence"]["rows"]
        lines=raw.splitlines()
        hits=[i for i,line in enumerate(lines) if line.startswith("GRID_NATIVE ")]
        if len(hits)!=1:
            raise ValueError("original grid marker inventory")
        i=hits[0]
        if forge:
            lines[i]="GRID_NATIVE 4 0 0" if lines[i]=="GRID_NATIVE NONE" else "GRID_NATIVE NONE"
        else:
            lines.pop(i)
        result["grid_research_evidence"]["rows"]="\n".join(lines)+"\n"
    mutations.update({"missing_grid_research":lambda r:r.pop("grid_research_evidence"),
                      "forged_grid_recommendation":lambda r:grid_row(r,True),
                      "omitted_grid_recommendation":lambda r:grid_row(r,False)})
    if terminal:
        def terminal_row(result,forge):
            envelope=result["terminal_grid_trial_evidence"]
            lines=envelope["rows"].splitlines()
            if forge:
                lines[0]="GRID_TERMINAL PROMOTE 4 0 0 120" if lines[0]=="GRID_TERMINAL BASE" else "GRID_TERMINAL BASE"
            else:
                lines.pop(0)
            envelope["rows"]="\n".join(lines)+"\n"
        mutations.update({"missing_terminal_grid":lambda r:r.pop("terminal_grid_trial_evidence"),
                          "forged_terminal_grid":lambda r:terminal_row(r,True),
                          "omitted_terminal_marker":lambda r:terminal_row(r,False)})
    audit=native.audit_native_terminal_grid if terminal else native.audit_native_grid_research
    rejected=[]
    for name,edit in mutations.items():
        bad=copy.deepcopy(witness);edit(bad)
        try:
            audit(bad)
        except (ValueError,TypeError,KeyError):
            rejected.append(name)
        else:
            raise ValueError("actual pulse research mutation accepted: "+name)
    return rejected

def score(case,proof,pcm_sha):
    receipt,_,actual,witness,observed=proof[:5]
    row=pulse.evaluate_strict(case,receipt);row["pcm_sha256"]=pcm_sha
    section=pulse.evaluate_section(case,receipt,row,actual)
    transition=pulse.evaluate_transition(case,receipt,section,witness,observed)
    return {"strict":row["strict_pulse_research"]["result"],
            "section":section["after"]["result"],"transition":transition["after"]["result"],
            "strict_source":row["strict_pulse_source"],"strict_layer_sources":row["strict_layer_sources"],
            "strict_layer_outcome":row["strict_layer_outcome"],"section_source":section["source"],
            "transition_conflict":transition["transition"]}

def score_grid(case,proof,pcm_sha):
    """Score only the guarded original C++ recommendation after both host audits."""
    if len(proof) not in (7,8):
        raise ValueError("complete native grid proof required")
    receipt,_,actual,witness,observed,_,trial=proof[:7]
    row=pulse.evaluate_strict(case,receipt);row["pcm_sha256"]=pcm_sha
    section=pulse.evaluate_section(case,receipt,row,actual)
    transition=pulse.evaluate_transition(case,receipt,section,witness,observed)
    decision=pulse.conflicts.evaluate(case,receipt,trial,transition)["single_grid_role"]
    source=decision["source"]
    frame=None if source is None else trial["frame_witness"]["frame_sha256"]
    return {"source":source,"outcome":decision["result"],"frame_sha256":frame}

def terminal_trial(proof):
    if len(proof)!=8:
        raise ValueError("complete native terminal grid proof required")
    d=proof[7]
    source=d["source"]
    frame=None if source is None else proof[6]["frame_witness"]["frame_sha256"]
    return {"proposal_source":source,"route":d["route"],"bpm":d["bpm"],"frame_sha256":frame}


def accumulate(counts,row,scalar):
    allowed={"correct","held_candidate_present","held_candidate_missing","wrong_candidate_present","wrong_candidate_missing"} if scalar else {"non_scalar_hold","non_scalar_accept"}
    if set(row)!={"strict","section","transition","strict_source","strict_layer_sources","strict_layer_outcome","section_source","transition_conflict"}:
        raise ValueError("pulse research projection shape")
    for arm in ARMS:
        if row[arm] not in allowed:
            raise ValueError("pulse research outcome/reference kind")
        counts["pulse_"+arm+"_"+row[arm]]+=1
    if row["strict_layer_outcome"] not in (None,"correct_pair","unexpected_pair"):
        raise ValueError("pulse research layer outcome")
    if row["strict_layer_outcome"] is not None:
        counts["pulse_"+row["strict_layer_outcome"]]+=1
    counts["pulse_section_changes"]+=int(row["section_source"] is not None)
    counts["pulse_transition_conflicts"]+=int(row["transition_conflict"] is not None)
    def wrong(value):
        return value.startswith("wrong_") or value=="non_scalar_accept"
    for before,after in (("strict","section"),("section","transition")):
        a,b=row[before],row[after]
        counts["pulse_"+after+"_new_correct"]+=int(a!="correct" and b=="correct")
        counts["pulse_"+after+"_lost_correct"]+=int(a=="correct" and b!="correct")
        counts["pulse_"+after+"_new_wrong"]+=int(not wrong(a) and wrong(b))
        counts["pulse_"+after+"_removed_wrong"]+=int(wrong(a) and not wrong(b))
        counts["pulse_"+after+"_removed_non_scalar_accept"]+=int(a=="non_scalar_accept" and b=="non_scalar_hold")
    if row["section_source"] is None and row["strict"]!=row["section"]:
        raise ValueError("section outcome changed without measured source")
    if row["transition_conflict"] is None and row["section"]!=row["transition"]:
        raise ValueError("transition outcome changed without measured conflict")
    if row["transition_conflict"] is not None and (row["section"] in ("held_candidate_present","held_candidate_missing","non_scalar_hold") or row["transition"] not in ("held_candidate_present","held_candidate_missing","non_scalar_hold")):
        raise ValueError("transition arm is veto-only")
