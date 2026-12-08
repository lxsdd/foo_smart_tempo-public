#!/usr/bin/env python3
"""Paired development-only spectral-cover-veto ablation; no product change."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import music_matrix as matrix

GATES=(
    " if(apply_covering_layer_conflict(out,*base,0,vs[4].global,rate,checkpoint,&measured.board(4,checkpoint))){out.decision_witnesses={base->id};return done();}",
    " if(apply_covering_layer_conflict(out,w,w.view,vs[4].global,rate,checkpoint,&measured.board(4,checkpoint))){out.decision_witnesses={w.id,proposal.raw,proposal.other};return done();}",
)
ROOT=Path(__file__).resolve().parent

def ablate(text):
    for gate in GATES:
        if text.count(gate+"\n")!=1:
            raise ValueError("exact spectral gate source drift")
        text=text.replace(gate+"\n","",1)
    return text

def compile_variant(cxx,root,binary):
    subprocess.run([cxx,"-std=c++17","-O2","-Wall","-Wextra","-Wpedantic","-Werror",
                    str(root/"music_matrix_analyzer.cpp"),"-o",str(binary)],
                   check=True,timeout=300)

def analyze(binary,pcm,case):
    p=subprocess.run([str(binary)],input=pcm,capture_output=True,timeout=90)
    if p.returncode or p.stderr:
        raise RuntimeError(f"{case[0]} analyzer failed: {p.returncode}: {p.stderr[-500:]!r}")
    receipt=matrix.parse_receipt(p.stdout.decode("ascii"))
    return matrix.outcome(case,receipt), receipt

def paired_case(binaries,case):
    pcm=matrix.render(case)
    if len(pcm)!=2*matrix.FRAMES:
        raise ValueError("PCM extent")
    (a,ar),(b,br)=[analyze(binary,pcm,case) for binary in binaries]
    # The veto sits downstream of candidate creation. Disabling only the
    # veto may not alter a single measured board identity or BPM.
    if ar[2]!=br[2]:
        raise ValueError("ablation changed measured candidate board")
    # If the baseline did not take this veto, removing it cannot affect
    # any subsequent control flow. This is a causal negative control.
    if a["reason"]!="spectral_cover_grid_conflict" and (a!=b or ar!=br):
        raise ValueError("ablation affected an unrelated decision")
    return {"case_id":case[0],"family":case[1],
            "pcm_sha256":hashlib.sha256(pcm).hexdigest(),
            "baseline":a,"without_spectral_cover_veto":b}

def summarize(rows,expected):
    if [r["case_id"] for r in rows]!=[c[0] for c in expected]:
        raise ValueError("paired case coverage")
    if len({r["pcm_sha256"] for r in rows})!=len(rows):
        raise ValueError("duplicate PCM")
    counts=defaultdict(Counter)
    for row in rows:
        a,b=row["baseline"],row["without_spectral_cover_veto"]
        c=counts[row["family"]]
        c["cases"]+=1
        c["baseline_"+a["result"]]+=1
        c["ablation_"+b["result"]]+=1
        c["veto_taken"]+=int(a["reason"]=="spectral_cover_grid_conflict")
        c["new_correct"]+=int(a["result"]!="correct" and b["result"]=="correct")
        c["lost_correct"]+=int(a["result"]=="correct" and b["result"]!="correct")
        wrong=lambda r:r["result"].startswith("wrong_") or r["result"]=="non_scalar_accept"
        c["new_wrong"]+=int(not wrong(a) and wrong(b))
        c["removed_wrong"]+=int(wrong(a) and not wrong(b))
        c["changed_decision"]+=int(a["result"]!=b["result"] or a["bpm"]!=b["bpm"])
    return {f:dict(v) for f,v in counts.items()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx",default="g++")
    p.add_argument("--jobs",type=int,choices=(1,2,3,4),default=2)
    a=p.parse_args()
    expected=matrix.cases()
    with tempfile.TemporaryDirectory(prefix="st-v3-veto-ablation-") as work:
        work=Path(work)
        h=ROOT/"rhythm_fusion.hpp"
        before=h.read_bytes()
        variant=work/"variant"
        shutil.copytree(ROOT,variant,ignore=shutil.ignore_patterns("__pycache__"))
        altered=ablate(before.decode("utf-8"))
        (variant/"rhythm_fusion.hpp").write_bytes(altered.encode("utf-8"))
        binaries=(work/"baseline",work/"ablation")
        compile_variant(a.cxx,ROOT,binaries[0])
        compile_variant(a.cxx,variant,binaries[1])
        with ThreadPoolExecutor(max_workers=a.jobs) as pool:
            rows=list(pool.map(lambda c:paired_case(binaries,c),expected))
        if h.read_bytes()!=before:
            raise ValueError("original fusion source changed")
    for row in rows:
        print(json.dumps(row,sort_keys=True,allow_nan=False))
    print(json.dumps({"schema":"v3_music_spectral_cover_ablation_v1",
                      "cases":len(rows),"by_family":summarize(rows,expected),
                      "pcm_manifest_sha256":hashlib.sha256("\n".join(r["pcm_sha256"] for r in rows).encode("ascii")).hexdigest(),
                      "original_fusion_sha256":hashlib.sha256(before).hexdigest(),
                      "ablation_fusion_sha256":hashlib.sha256(altered.encode("utf-8")).hexdigest(),
                      "native":"NOT_RUN","legacy":"NOT_RUN",
                      "product_change":"NONE","acceptance":"NOT_ATTESTED"},
                     sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
