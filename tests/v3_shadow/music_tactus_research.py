#!/usr/bin/env python3
"""Measure isolated metric-layer preference on the immutable public matrix."""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import music_matrix as matrix

ROOT=Path(__file__).resolve().parent
BASELINE_PCM="60fc2d332e8ddacb33e30ffed89cccbe62fd3ba67b52376250587510e750463c"

def parse(output):
    lines=output.splitlines()
    if len(lines)<3 or not lines[-2].startswith("PREFERENCE "):
        raise ValueError("missing research preference")
    row=lines.pop(-2).split()
    baseline=matrix.parse_receipt("\n".join(lines))
    if row==["PREFERENCE","NONE"]:
        return baseline,None
    if len(row)!=5 or baseline[0] is not None or baseline[1]!="spectral_cover_grid_conflict":
        raise ValueError("unrelated research preference")
    key=tuple(map(int,row[1:4]))
    bpm=float(row[4])
    if key[0]!=4 or baseline[2].get(key)!=bpm:
        raise ValueError("research preference lacks exact measured source")
    return baseline,(key,bpm)

def evaluate(case,receipt):
    base,pref=receipt
    a=matrix.outcome(case,base)
    b=a if pref is None else matrix.outcome(case,(pref[1],"metric_phase_research",base[2]))
    return {"case_id":case[0],"family":case[1],"baseline":a,"research":b,
            "preference_source":None if pref is None else list(pref[0])}

def run_case(binary,case):
    pcm=matrix.render(case)
    p=subprocess.run([str(binary)],input=pcm,capture_output=True,timeout=90)
    if p.returncode or p.stderr:
        raise RuntimeError(f"{case[0]} analyzer failed: {p.stderr[-500:]!r}")
    row=evaluate(case,parse(p.stdout.decode("ascii")))
    row["pcm_sha256"]=hashlib.sha256(pcm).hexdigest()
    return row

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx",default="g++")
    p.add_argument("--jobs",type=int,choices=(1,2,3,4),default=2)
    a=p.parse_args()
    expected=matrix.cases()
    with tempfile.TemporaryDirectory(prefix="st-v3-tactus-") as work:
        binary=Path(work)/"analyzer"
        subprocess.run([a.cxx,"-std=c++17","-O2","-Wall","-Wextra","-Wpedantic","-Werror",
                        str(ROOT/"music_tactus_analyzer.cpp"),"-o",str(binary)],check=True,timeout=300)
        with ThreadPoolExecutor(max_workers=a.jobs) as pool:
            rows=list(pool.map(lambda c:run_case(binary,c),expected))
    if [r["case_id"] for r in rows]!=[c[0] for c in expected]:
        raise ValueError("matrix coverage")
    digest=hashlib.sha256("\n".join(r["pcm_sha256"] for r in rows).encode("ascii")).hexdigest()
    if digest!=BASELINE_PCM:
        raise ValueError("baseline PCM manifest drift")
    counts=defaultdict(Counter)
    for row in rows:
        c=counts[row["family"]]
        b,r=row["baseline"]["result"],row["research"]["result"]
        c["cases"]+=1
        c["baseline_"+b]+=1
        c["research_"+r]+=1
        c["preferences"]+=int(row["preference_source"] is not None)
        c["new_correct"]+=int(b!="correct" and r=="correct")
        c["new_wrong"]+=int(not b.startswith("wrong_") and r.startswith("wrong_"))
        print(json.dumps(row,sort_keys=True,allow_nan=False))
    print(json.dumps({"schema":"v3_music_metric_phase_research_v1","cases":len(rows),
                      "by_family":{k:dict(v) for k,v in counts.items()},
                      "pcm_manifest_sha256":digest,"product_change":"NONE",
                      "native":"NOT_RUN","legacy":"NOT_RUN","acceptance":"NOT_ATTESTED"},
                     sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
