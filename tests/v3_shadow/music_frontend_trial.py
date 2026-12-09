"""Isolated A0/R01/R02/A1 comparison on the same public PCM manifests.

No change to the terminal product or P4/P6 rules. No blind-holdout claim.
Existing full A0 capture is reused rather than running a second baseline.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
import math
from pathlib import Path
import subprocess
import tempfile
from time import perf_counter
import music_matrix as matrix
import music_prospective_matrix as prospective

ROOT=Path(__file__).resolve().parent
ARMS=(("R01",("ST3_TRIAL_PHASE",)),("R02",("ST3_TRIAL_ONSETS",)),
      ("A1",("ST3_TRIAL_PHASE","ST3_TRIAL_ONSETS")))

def project(original,stress):
    result=[]
    def admit(case,row,transition,kind):
        cid,family=case[:2]
        if (row["case_id"],row["family"])!=(cid,family) or (transition["case_id"],transition["family"])!=(cid,family):
            raise ValueError("front-end capture identity")
        if (not re.fullmatch(r"[0-9a-f]{64}",row["pcm_sha256"]) or
                transition["pcm_sha256"]!=row["pcm_sha256"]):
            raise ValueError("front-end capture PCM binding")
        if "reference_kind" in row and row["reference_kind"]!=kind:
            raise ValueError("front-end reference kind")
    for case,(row,_,_,transition,_,_) in zip(matrix.cases(),original):
        refs=matrix.reference(case)
        kind="pair_reference" if len(refs)==2 else "scalar" if refs else "non_scalar"
        admit(case,row,transition,kind)
        result.append({"id":case[0],"family":case[1],
                       "kind":kind,
                       "pcm":row["pcm_sha256"],"terminal":row["baseline"],
                       "p4p6":transition["after"],"pair":row["strict_layer_outcome"]})
    for case,(row,transition,_,_) in zip(prospective.cases(),stress):
        kind="non_scalar" if case[1] in prospective.NON_SCALAR else "scalar"
        admit(case,row,transition,kind)
        result.append({"id":case[0],"family":case[1],"kind":row["reference_kind"],
                       "pcm":row["pcm_sha256"],"terminal":row["baseline"],
                       "p4p6":transition["after"],"pair":row["strict_pair"]})
    expected=[c[0] for c in matrix.cases()+prospective.cases()]
    if len(original)!=1000 or len(stress)!=300 or [x["id"] for x in result]!=expected:
        raise ValueError("front-end exact cohort extent")
    if len({x["pcm"] for x in result})!=len(result):
        raise ValueError("front-end duplicate PCM")
    for x in result:
        if x["pair"] not in (None,"correct_pair","unexpected_pair"):
            raise ValueError("front-end layer outcome")
        for name in ("terminal","p4p6"):
            outcome=x[name]
            if outcome["case_id"]!=x["id"] or outcome["family"]!=x["family"]:
                raise ValueError("front-end result identity")
            status=category(outcome)
            if (status.startswith("non_scalar_"))!=(x["kind"]=="non_scalar"):
                raise ValueError("front-end result reference kind")
            held=status in ("held","non_scalar_hold")
            bpm=outcome["bpm"]
            if held!=(bpm is None) or (not held and
                    (type(bpm) not in (int,float) or not math.isfinite(bpm) or bpm<=0)):
                raise ValueError("front-end result BPM binding")
    return result

def category(r):
    s=r["result"]
    if s.startswith("held_"):
        return "held"
    if s.startswith("wrong_"):
        return "wrong"
    if s in ("correct","non_scalar_hold","non_scalar_accept"):
        return s
    raise ValueError("unknown front-end outcome")

def summarize(arm,baseline,rows,seconds):
    keys=("id","family","kind","pcm")
    if [tuple(x[k] for k in keys) for x in baseline]!=[tuple(x[k] for k in keys) for x in rows]:
        raise ValueError("front-end paired PCM or inventory drift")
    counts=defaultdict(Counter)
    paired=defaultdict(Counter)
    for a,b in zip(baseline,rows):
        cohort="original" if b["id"].startswith("m1_") else "prospective"
        group=cohort+"/"+b["kind"]
        for label in (group,group+"/"+b["family"]):
            c=counts[label];p=paired[label];c["cases"]+=1
            for name in ("terminal","p4p6"):
                old,new=category(a[name]),category(b[name])
                c[name+"_"+new]+=1
                p[name+"_"+old+"_to_"+new]+=1
                if b["kind"]!="non_scalar":
                    c[name+"_candidate_recall"]+=int(b[name]["result"]=="correct" or b[name]["result"].endswith("_candidate_present"))
            if b["pair"] is not None:
                c["pair_"+b["pair"]]+=1
            p["terminal_to_p4p6_"+category(b["terminal"])+"_to_"+category(b["p4p6"])]+=1
    # Pair-reference scalar outcomes are deliberately not counted as ordinary
    # single-Tactus successes; separate layer output remains visible.
    expected={"original/scalar":600,"original/pair_reference":200,"original/non_scalar":200,
              "prospective/scalar":180,"prospective/non_scalar":120}
    if any(counts[k]["cases"]!=v for k,v in expected.items()):
        raise ValueError("front-end denominator mismatch")
    digest=hashlib.sha256("\n".join(json.dumps(x,sort_keys=True,allow_nan=False) for x in rows).encode("ascii")).hexdigest()
    report={"schema":"v3_frontend_ablation_v1","arm":arm,"cases":len(rows),
            "pcm_manifest_sha256":hashlib.sha256("\n".join(x["pcm"] for x in rows).encode("ascii")).hexdigest(),
            "result_sha256":digest,"counts":{k:dict(v) for k,v in counts.items()},
            "paired_vs_A0":{k:dict(v) for k,v in paired.items()},
            "matrix_wall_seconds":seconds,"timing_scope":"render_capture_admission_scoring_parallel_not_DSP",
            "native":"NOT_RUN","blind_holdout":"NO","product_change":"NONE","acceptance":"NOT_ATTESTED"}
    # Log paired category changes with actual BPMs, not an unexplained net
    # hit count. References remain strictly downstream of the analyzer.
    if arm!="A0":
        for a,b in zip(baseline,rows):
            if a["pair"]!=b["pair"] or any(category(a[k])!=category(b[k]) for k in ("terminal","p4p6")):
                print(json.dumps({"schema":"v3_frontend_ablation_change_v1","arm":arm,
                                  "id":b["id"],"family":b["family"],"kind":b["kind"],
                                  "pcm":b["pcm"],
                                  "before":{k:a[k] for k in ("terminal","p4p6","pair")},
                                  "after":{k:b[k] for k in ("terminal","p4p6","pair")}},
                                 sort_keys=True,allow_nan=False))
    print(json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    return report

def run(cxx,jobs,original,stress,baseline_seconds,analyze_pcm):
    baseline=project(original,stress)
    summarize("A0",baseline,baseline,baseline_seconds)
    with tempfile.TemporaryDirectory(prefix="st-v3-frontend-") as work:
        for arm,defines in ARMS:
            binary=Path(work)/arm
            subprocess.run([cxx,"-std=c++17","-O2","-Wall","-Wextra","-Wpedantic","-Werror",
                            *("-D"+name for name in defines),str(ROOT/"music_pulse_analyzer.cpp"),"-o",str(binary)],
                           check=True,timeout=300)
            start=perf_counter()
            with ThreadPoolExecutor(max_workers=jobs) as pool:
                rows=list(pool.map(lambda c:analyze_pcm(binary,matrix.render(c),c),matrix.cases()))
            prospective_rows=prospective.evaluate(binary,analyze_pcm,jobs)
            seconds=perf_counter()-start
            summarize(arm,baseline,project(rows,prospective_rows),seconds)
            del rows,prospective_rows
