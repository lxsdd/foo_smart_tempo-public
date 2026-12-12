#!/usr/bin/env python3
"""Separate public music shard scorer using original native receipt auditors."""
import argparse
from collections import Counter, defaultdict
import copy
import hashlib
import json
import math
from pathlib import Path
import re
import music_matrix_native as shard
from audit_smart_tempo_v3_probe_receipts import PINNED_FRONTEND_ARM, audit_architecture_pair, audit as audit_v3
from audit_smart_tempo_v3_legacy_probe_receipts import audit as audit_legacy
from generate_smart_tempo_v3_corpus import normalized_float32_pcm_sha256

def checked_manifest(path, expected):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("music shard manifest hash drift")
    m=json.loads(raw)
    ids=shard.validate_manifest(m)
    for row in ids.values():
        wav=(path.parent/"inputs"/row["file"]).read_bytes()
        pcm=wav[44:]
        if (len(wav)!=768044 or hashlib.sha256(wav).hexdigest()!=row["wav_sha256"] or
                hashlib.sha256(pcm).hexdigest()!=row["pcm16_sha256"] or
                normalized_float32_pcm_sha256(pcm)!=row["pcm_sha256"]):
            raise ValueError("music shard actual carrier hash/extent mismatch")
    return m

def outcome(case,bpm):
    ref=shard.matrix.reference(case)
    if not ref:
        return "non_scalar_hold" if bpm is None else "non_scalar_accept"
    if bpm is None:
        return "held"
    return "correct" if any(abs(bpm-t)<=shard.matrix.TOLERANCE for t in ref) else "wrong"

def terminal_trial_category(case,kind,bpm):
    if kind=="pair_reference":
        return "scalar_hold" if bpm is None else "scalar_release"
    return outcome(case,bpm)


def terminal_trial_counts(case,row):
    """Validate the additive experiment independently of the older P4/P6 arm."""
    refs=shard.matrix.reference(case)
    kind="pair_reference" if len(refs)==2 else "scalar" if refs else "non_scalar"
    d=row.get("terminal_grid_trial")
    grid=row.get("grid_research")
    if (not isinstance(d,dict) or set(d)!={"proposal_source","route","bpm","frame_sha256"} or
        not isinstance(grid,dict) or row.get("reference_kind")!=kind):
        raise ValueError("native terminal trial projection shape")
    route,source,bpm,frame=d["route"],d["proposal_source"],d["bpm"],d["frame_sha256"]
    base=row["v3_bpm"]
    for value in (base,bpm):
        if value is not None and (type(value) not in (int,float) or not math.isfinite(value) or value<=0):
            raise ValueError("native terminal trial BPM")
    if route=="base":
        if source is not None or frame is not None or grid["source"] is not None or bpm!=base:
            raise ValueError("native terminal trial changed baseline")
    elif route in ("promote","veto"):
        if (base is not None or not isinstance(source,list) or len(source)!=3 or source[0]!=4 or
            any(type(v) is not int or v<0 for v in source) or
            not isinstance(frame,str) or re.fullmatch(r"[0-9a-f]{64}",frame) is None or
            source!=grid["source"] or frame!=grid["frame_sha256"] or
            (bpm is not None)!=(route=="promote")):
            raise ValueError("native terminal trial proposal/decision binding")
    else:
        raise ValueError("native terminal trial route")
    before=terminal_trial_category(case,kind,base)
    after=terminal_trial_category(case,kind,bpm)
    if row["outcomes"].get("terminal")!=before or row["outcomes"].get("terminal_grid_trial")!=after:
        raise ValueError("native terminal trial outcome mismatch")
    if route!="promote" and before!=after:
        raise ValueError("native terminal trial changed held decision")
    return Counter({"terminal_grid_after_"+after:1,
                    "terminal_grid_route_"+route:1,
                    "terminal_grid_new_correct":int(route=="promote" and kind=="scalar" and after=="correct"),
                    "terminal_grid_new_wrong":int(route=="promote" and after in ("wrong","non_scalar_accept")),
                    "terminal_grid_pair_scalar_release":int(route=="promote" and kind=="pair_reference")})


def compare_terminal_trial_rows(left,right):
    a,b=left["terminal_grid_trial"],right["terminal_grid_trial"]
    if any(a[k]!=b[k] for k in ("proposal_source","route","frame_sha256")):
        raise ValueError("native terminal trial case decision mismatch")
    x,y=a["bpm"],b["bpm"]
    if (x is None)!=(y is None) or (x is not None and (not math.isfinite(x-y) or abs(x-y)>.20)):
        raise ValueError("native terminal trial case BPM mismatch")


LEGACY_PARITY_REJECTED_EXIT=3

class LegacyTerminalParityError(ValueError):
    """Both original receipt sets were admitted, but frozen Legacy disagrees."""

def require_legacy_terminal_parity(m,maps,run_id,attempt):
    """Report only admitted public synthetic carrier observations before failing.

    The parity predicate is unchanged. No reference BPM, raw trace, file path,
    or invented common Legacy result is used to explain a divergence.
    """
    conflicts=[]
    def terminal(c):
        return {key:c[key] for key in ("held","bpm","source","sdk_returned_frames",
                                      "analysis_consumed_frames","seek_count","unique_covered_seconds")}
    for cid,carrier in shard.validate_manifest(m).items():
        a,b=maps[0][cid],maps[1][cid]
        if a["held"]!=b["held"] or (not a["held"] and abs(a["bpm"]-b["bpm"])>.20):
            conflicts.append({"case_id":cid,"index":carrier["index"],
                              "pcm16_sha256":carrier["pcm16_sha256"],
                              "kind":"hold_state" if a["held"]!=b["held"] else "terminal_bpm",
                              "x86":terminal(a),"x64":terminal(b)})
    if conflicts:
        raise LegacyTerminalParityError("Legacy music shard terminal architecture mismatch: "+
                         json.dumps({"schema":"smart_tempo_v3_legacy_parity_failure_v1",
                                     "shard":m["shard"],"run_id":run_id,"attempt":attempt,
                                     "mismatches":conflicts},sort_keys=True,allow_nan=False))

def admit_original(m,runs,run_id,attempt):
    """Admit all four original receipts without reference labels."""
    if len(runs)!=4:
        raise ValueError("four native runs required")
    w,x,lw,lx=runs
    p=audit_architecture_pair(m,w,x,run_id=run_id,run_attempt=attempt,music_shard=True)
    old=[audit_legacy(m,r,run_id,attempt,a,music_shard=True)
         for r,a in zip((lw,lx),("x86","x64"))]
    maps=[{c["case_id"]:c for c in r["cases"]} for r in old]
    return p,maps

def admit(m,runs,run_id,attempt):
    p,maps=admit_original(m,runs,run_id,attempt)
    require_legacy_terminal_parity(m,maps,run_id,attempt)
    return p,maps

def reject_mutations(m,runs,run_id,attempt,*,v3_only=False):
    if len(runs)!=(2 if v3_only else 4):
        raise ValueError("native mutation run inventory")
    rejected=[]
    def reject(name,fn):
        try:
            fn()
        except (ValueError,TypeError,KeyError):
            rejected.append(name)
        else:
            raise ValueError("music shard mutation accepted: "+name)
    v=copy.deepcopy(runs[0]);v["fixtures"].pop()
    reject("missing_v3_case",lambda:audit_v3(m,v,music_shard=True))
    v=copy.deepcopy(runs[0]);v["fixtures"][0]["pcm_sha256"]="0"*64
    reject("forged_v3_pcm",lambda:audit_v3(m,v,music_shard=True))
    v=copy.deepcopy(runs[0]);v["fixtures"][0]["result"]["frontend_arm"]="A0"
    reject("wrong_frontend_arm",lambda:audit_v3(m,v,music_shard=True))
    if not v3_only:
        v=copy.deepcopy(runs[2]);v["fixtures"][0]["runtime"]["decode_frames"]+=1
        reject("forged_legacy_frames",lambda:audit_legacy(m,v,run_id,attempt,"x86",music_shard=True))
        v=copy.deepcopy(runs[2]);v["run_id"]+="-stale"
        reject("stale_legacy_run",lambda:audit_legacy(m,v,run_id,attempt,"x86",music_shard=True))
    reject("frozen_v3_gate_rejects_shard",lambda:audit_v3(m,runs[0]))
    if not v3_only:
        reject("frozen_legacy_gate_rejects_shard",lambda:audit_legacy(m,runs[2],run_id,attempt,"x86"))
    # Require real native witness coverage on the frozen balanced shard.
    witness=next((i for i,c in enumerate(runs[0]["fixtures"])
                  if c["result"]["tactus_phase_evidence"] is not None and
                     c["result"]["tactus_phase_evidence"]["preference"] is not None),None)
    if witness is None:
        raise ValueError("native metric phase positive witness missing")
    for name,edit in (
        ("omitted_metric_phase",lambda r:r.update(tactus_phase_evidence=None)),
        ("forged_metric_source_index",lambda r:r["tactus_phase_evidence"]["preference"].update(index=99999)),
        ("forged_metric_pair_frame",lambda r:r["tactus_phase_evidence"]["pairs"][0].__setitem__(1,m["frames"])),
        ("omitted_spectral_cover",lambda r:r.update(spectral_cover_conflict_evidence=None)),
        ("omitted_metric_preference",lambda r:r["tactus_phase_evidence"].update(preference=None))):
        v=copy.deepcopy(runs[0]);edit(v["fixtures"][witness]["result"])
        reject(name,lambda:audit_v3(m,v,music_shard=True))
    return rejected

def score(m,runs,run_id,attempt,qualification_sha):
    ids=shard.validate_manifest(m)
    if re.fullmatch(r"[0-9a-f]{40}",qualification_sha) is None:
        raise ValueError("qualification SHA")
    parity,old=admit(m,runs,run_id,attempt)
    rejected=reject_mutations(m,runs,run_id,attempt)
    import project_smart_tempo_v3_music_pulse as pulse
    proofs,pulse_deltas=pulse.admit_pair(runs,ids)
    pulse_mutations=pulse.actual_mutations(runs[0])
    reports=[]
    # Only now use reference labels. Both engines have already completed.
    for arch,raw,legacy,proof in zip(("x86","x64"),runs[:2],old,proofs):
        vm={r["case_id"]:r["result"] for r in raw["fixtures"]}
        counts=defaultdict(Counter)
        cases=[]
        for case in shard.shard_cases(m["shard"]):
            cid,family,_,_=case
            v,l=vm[cid],legacy[cid]
            a,b=outcome(case,v["bpm"]),outcome(case,l["bpm"])
            assessment=v["tactus_phase_evidence"]
            preference=None if assessment is None else assessment["preference"]
            research_bpm=v["bpm"] if preference is None else preference["bpm"]
            research=outcome(case,research_bpm)
            ref=shard.matrix.reference(case)
            candidates=[p["bpm"] for view in v["receipt"]["views"] for p in view["board"]]
            recall=bool(ref) and any(abs(p-t)<=shard.matrix.TOLERANCE for p in candidates for t in ref)
            row=counts[family]
            row["cases"]+=1
            row["v3_"+a]+=1
            row["research_"+research]+=1
            row["research_new_correct"]+=int(a!="correct" and research=="correct")
            row["research_new_wrong"]+=int(a!="wrong" and research=="wrong")
            row["research_preferences"]+=int(preference is not None)
            row["legacy_"+b]+=1
            row["v3_candidate_present"]+=int(recall)
            row["v3_only_correct"]+=int(a=="correct" and b!="correct")
            row["legacy_only_correct"]+=int(b=="correct" and a!="correct")
            cases.append({"case_id":cid,"family":family,"v3_bpm":v["bpm"],
                          "legacy_bpm":l["bpm"],"v3_reason":v["reason"],
                          "v3_outcome":a,"legacy_outcome":b,"v3_candidate_present":recall,
                          "research_bpm":research_bpm,"research_outcome":research,
                          "research_preference_source":None if preference is None else preference["source"],
                          "pcm16_sha256":ids[cid]["pcm16_sha256"],
                          "pulse_research":pulse.score(case,proof[cid],ids[cid]["pcm16_sha256"]),
                          "pulse_max_bpm_delta":pulse_deltas[cid]})
        reports.append({"architecture":arch,"by_family":{k:dict(v) for k,v in counts.items()},"cases":cases})
    return {"schema":"smart_tempo_v3_music_native_shard_v1","shard":m["shard"],
            "cases_per_arch":len(ids),"host_observations":4*len(ids),"matrix_total":1000,
            "full_matrix":False,"frontend_arm":PINNED_FRONTEND_ARM,"qualification_sha":qualification_sha,
            "run_id":run_id,"attempt":attempt,"engine_sha":runs[0]["engine_sha"],
            "legacy_sha":runs[2]["engine_sha"],"v3_architecture_parity":parity["paired_cases"],
            "legacy_architecture_parity":len(ids),"reports":reports,
            "actual_mutations_rejected":rejected,"pulse_mutations_rejected":pulse_mutations,
            "research_is_nonterminal":True,"performance_comparison":"NOT_MEASURED","product_acceptance":"NOT_ATTESTED"}


def diagnose_rejected_v3(m,runs,run_id,attempt,qualification_sha):
    """V3-only development evidence, never a paired comparison receipt.

    This distinct action requires the original four-receipt admission and
    an actual typed Legacy parity rejection. It does NOT turn that shard
    into an admissible score, and does not score either Legacy result.
    """
    ids=shard.validate_manifest(m)
    if re.fullmatch(r"[0-9a-f]{40}",qualification_sha) is None:
        raise ValueError("qualification SHA")
    parity,old=admit_original(m,runs,run_id,attempt)
    try:
        require_legacy_terminal_parity(m,old,run_id,attempt)
    except LegacyTerminalParityError:
        pass
    else:
        raise ValueError("V3-only diagnostic requires rejected Legacy parity")
    rejected=reject_mutations(m,runs,run_id,attempt)
    import project_smart_tempo_v3_music_pulse as pulse
    proofs,deltas=pulse.admit_pair(runs,ids)
    mutations=pulse.actual_mutations(runs[0])
    reports=project_v3_reports(m,runs[:2],ids,parity,proofs,deltas)
    return {"schema":"smart_tempo_v3_music_rejected_legacy_diagnostic_v1",
            "shard":m["shard"],"cases_per_arch":len(ids),"v3_host_observations":2*len(ids),
            "matrix_total":1000,"full_matrix":False,"frontend_arm":PINNED_FRONTEND_ARM,"qualification_sha":qualification_sha,
            "engine_sha":runs[0]["engine_sha"],"legacy_sha":runs[2]["engine_sha"],
            "run_id":run_id,"attempt":attempt,"v3_architecture_parity":parity["paired_cases"],
            "qualification_admission":"REJECTED_FROZEN_LEGACY_PARITY",
            "legacy_score":"NOT_COMPUTED","reports":reports,
            "actual_mutations_rejected":rejected,"pulse_mutations_rejected":mutations,
            "research_is_nonterminal":True,"performance_comparison":"NOT_MEASURED",
            "product_acceptance":"NOT_ATTESTED"}

def project_v3_reports(m,runs,ids,parity,proofs,deltas,*,grid=False,terminal_trial=False):
    """Shared original V3 projection, independent of the comparator state."""
    import project_smart_tempo_v3_music_pulse as pulse
    if len(runs)!=2 or len(proofs)!=2 or (terminal_trial and not grid):
        raise ValueError("V3 projection exact architecture inventory")
    if parity["paired_cases"]!=len(ids) or set(deltas)!=set(ids) or any(set(p)!=set(ids) for p in proofs):
        raise ValueError("diagnostic V3 proof extent")
    reports=[]
    # Labels enter only here, after original native receipt and source admission.
    for arch,raw,proof in zip(("x86","x64"),runs[:2],proofs):
        vm={r["case_id"]:r["result"] for r in raw["fixtures"]}
        counts=defaultdict(Counter)
        cases=[]
        for case in shard.shard_cases(m["shard"]):
            cid,family=case[:2]
            v=vm[cid]
            refs=shard.matrix.reference(case)
            kind="pair_reference" if len(refs)==2 else "scalar" if refs else "non_scalar"
            projection=pulse.score(case,proof[cid],ids[cid]["pcm16_sha256"])
            def category(value):
                if kind=="pair_reference":
                    return "scalar_hold" if value=="held" or value.startswith("held_") else "scalar_release"
                if value.startswith("held_"):
                    return "held"
                if value.startswith("wrong_"):
                    return "wrong"
                return value
            values={"terminal":category(outcome(case,v["bpm"])),
                    "strict":category(projection["strict"]),
                    "p4p6":category(projection["transition"])}
            grid_row=pulse.score_grid(case,proof[cid],ids[cid]["pcm16_sha256"]) if grid else None
            if grid:
                values["grid_guarded"]=category(grid_row["outcome"])
                if grid_row["source"] is None and values["grid_guarded"]!=values["p4p6"]:
                    raise ValueError("grid outcome changed without measured source")
            pair=projection["strict_layer_outcome"]
            for key in (kind,kind+"/"+family):
                c=counts[key];c["cases"]+=1
                for arm,result in values.items():
                    c[arm+"_"+result]+=1
                c["pair_"+(pair or ("missing_pair" if kind=="pair_reference" else "no_pair"))]+=1
                if grid:
                    selected=grid_row["source"] is not None
                    c["grid_recommendations"]+=int(selected)
                    c["grid_new_correct"]+=int(kind=="scalar" and selected and values["p4p6"]!="correct" and values["grid_guarded"]=="correct")
                    c["grid_new_wrong"]+=int(selected and values["grid_guarded"] in ("wrong","non_scalar_accept"))
                    c["grid_pair_scalar_release"]+=int(kind=="pair_reference" and selected)
            cases.append({"case_id":cid,"family":family,"reference_kind":kind,
                          "pcm16_sha256":ids[cid]["pcm16_sha256"],
                          "v3_bpm":v["bpm"],"v3_reason":v["reason"],
                          "v3_source":v["source"],"outcomes":values,
                          "pulse_research":projection,"pulse_max_bpm_delta":deltas[cid]})
            if grid:
                cases[-1]["grid_research"]=grid_row
            if terminal_trial:
                d=pulse.terminal_trial(proof[cid])
                cases[-1]["terminal_grid_trial"]=d
                values["terminal_grid_trial"]=terminal_trial_category(case,kind,d["bpm"])
                trial_counts=terminal_trial_counts(case,cases[-1])
                for key in (kind,kind+"/"+family):
                    counts[key].update(trial_counts)
        reports.append({"architecture":arch,"by_kind":{k:dict(v) for k,v in counts.items()},"cases":cases})
    # Audit source/frame parity above; also require the downstream discrete
    # outcomes to match case by case, not just compensating family totals.
    fields=("case_id","family","reference_kind","pcm16_sha256","v3_reason","v3_source",
            "outcomes","pulse_research","pulse_max_bpm_delta") + (("grid_research",) if grid else ())
    for a,b in zip(reports[0]["cases"],reports[1]["cases"]):
        if any(a[k]!=b[k] for k in fields):
            raise ValueError("V3-only diagnostic case outcome/source mismatch")
        if terminal_trial:
            compare_terminal_trial_rows(a,b)
    return reports

def score_independent_v3(m,runs,run_id,attempt,qualification_sha):
    """Axis A: original V3 hosts only. Neither historical nor release score."""
    ids=shard.validate_manifest(m)
    if len(runs)!=2 or re.fullmatch(r"[0-9a-f]{40}",qualification_sha) is None:
        raise ValueError("independent V3 run scope")
    parity=audit_architecture_pair(m,*runs,run_id=run_id,run_attempt=attempt,music_shard=True)
    rejected=reject_mutations(m,runs,run_id,attempt,v3_only=True)
    import project_smart_tempo_v3_music_pulse as pulse
    proofs,deltas=pulse.admit_v3_pair(runs,ids,terminal=True)
    mutations=pulse.actual_mutations(runs[0],terminal=True)
    reports=project_v3_reports(m,runs,ids,parity,proofs,deltas,grid=True,terminal_trial=True)
    return {"schema":"smart_tempo_v3_independent_music_shard_v1",
            "shard":m["shard"],"cases_per_arch":len(ids),"v3_host_observations":2*len(ids),
            "matrix_total":1000,"full_matrix":False,"frontend_arm":PINNED_FRONTEND_ARM,
            "qualification_sha":qualification_sha,"engine_sha":runs[0]["engine_sha"],
            "run_id":run_id,"attempt":attempt,"v3_architecture_parity":parity["paired_cases"],
            "reports":reports,"actual_mutations_rejected":rejected,"pulse_mutations_rejected":mutations,
            "historical_legacy_comparison":"NOT_EVALUATED","original_release_comparison":"NOT_RUN",
            "terminal_grid_trial_scope":"NATIVE_COUNTERFACTUAL_TERMINAL",
            "research_is_nonterminal":True,"performance_comparison":"NOT_MEASURED",
            "product_acceptance":"NOT_ATTESTED"}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for action in ("validate","score","diagnose-v3"):
        a=sub.add_parser(action)
        a.add_argument("--manifest",type=Path,required=True)
        a.add_argument("--sha",required=True)
        if action in ("score","diagnose-v3"):
            for name in ("v3-win32","v3-x64","legacy-win32","legacy-x64"):
                a.add_argument("--"+name,type=Path,required=True)
            for name in ("run-id","attempt","qualification-sha"):
                a.add_argument("--"+name,required=True)
    a=p.parse_args(argv)
    m=checked_manifest(a.manifest,a.sha)
    if a.action in ("score","diagnose-v3"):
        runs=[json.loads(path.read_text(encoding="utf-8-sig")) for path in
              (a.v3_win32,a.v3_x64,a.legacy_win32,a.legacy_x64)]
        if a.action=="diagnose-v3":
            report=diagnose_rejected_v3(m,runs,a.run_id,a.attempt,a.qualification_sha)
        else:
            try:
                report=score(m,runs,a.run_id,a.attempt,a.qualification_sha)
            except LegacyTerminalParityError as exc:
                # The comparison itself never emits a score or accesses labels.
                print(str(exc))
                return LEGACY_PARITY_REJECTED_EXIT
        report["manifest_sha256"]=a.sha
        print(json.dumps(report,sort_keys=True,allow_nan=False))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
