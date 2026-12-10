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
           "forged_section_count","missing_section_row"}
ARMS=("strict","section","transition")

def signature(result,proof):
    receipt,_,section,_,transition=proof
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

def admit_pair(runs,ids):
    """Historical four-host comparison; preserve its original admission scope."""
    if len(runs)!=4:
        raise ValueError("pulse research four-run inventory")
    return admit_v3_pair(runs[:2],ids)

def admit_v3_pair(runs,ids):
    """Call only after original current-run independent V3 native audit."""
    if len(runs)!=2:
        raise ValueError("pulse research two-run inventory")
    maps=[{c["case_id"]:c["result"] for c in run["fixtures"]} for run in runs]
    if any(set(m)!=set(ids) or len(m)!=len(run["fixtures"]) for m,run in zip(maps,runs)):
        raise ValueError("pulse research exact case inventory")
    proofs=[{},{}]
    deltas={}
    for cid in ids:
        pair=[native.audit_native_research(m[cid]) for m in maps]
        try:
            deltas[cid]=compare_proofs(maps[0][cid],maps[1][cid],*pair)
        except ValueError as exc:
            raise ValueError(f"{cid}: {exc}") from exc
        for out,p in zip(proofs,pair):
            out[cid]=p
    return proofs,deltas

def actual_mutations(run):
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
    rejected=[]
    for name,edit in mutations.items():
        bad=copy.deepcopy(witness);edit(bad)
        try:
            native.audit_native_research(bad)
        except (ValueError,TypeError,KeyError):
            rejected.append(name)
        else:
            raise ValueError("actual pulse research mutation accepted: "+name)
    return rejected

def score(case,proof,pcm_sha):
    receipt,_,actual,witness,observed=proof
    row=pulse.evaluate_strict(case,receipt);row["pcm_sha256"]=pcm_sha
    section=pulse.evaluate_section(case,receipt,row,actual)
    transition=pulse.evaluate_transition(case,receipt,section,witness,observed)
    return {"strict":row["strict_pulse_research"]["result"],
            "section":section["after"]["result"],"transition":transition["after"]["result"],
            "strict_source":row["strict_pulse_source"],"strict_layer_sources":row["strict_layer_sources"],
            "strict_layer_outcome":row["strict_layer_outcome"],"section_source":section["source"],
            "transition_conflict":transition["transition"]}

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
