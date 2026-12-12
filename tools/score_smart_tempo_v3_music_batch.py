#!/usr/bin/env python3
"""Aggregate only complete, separately audited current-run musical shards."""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import music_matrix_native as bridge
from audit_smart_tempo_v3_probe_receipts import PINNED_ENGINE_SHA, PINNED_FRONTEND_ARM
from audit_smart_tempo_v3_scorecard import FROZEN_LEGACY_SHA
from score_smart_tempo_v3_music_shard import (checked_manifest, score_independent_v3,
    terminal_trial_counts, compare_terminal_trial_rows)
import project_smart_tempo_v3_music_pulse as pulse

MUTATIONS={"missing_v3_case","forged_v3_pcm","wrong_frontend_arm","forged_legacy_frames","stale_legacy_run",
           "frozen_v3_gate_rejects_shard","frozen_legacy_gate_rejects_shard",
           "omitted_metric_phase","forged_metric_source_index","forged_metric_pair_frame",
           "omitted_spectral_cover","omitted_metric_preference"}
OUTCOMES={"correct","held","wrong","non_scalar_hold","non_scalar_accept"}

def aggregate(batch,records,run_id,attempt,qualification_sha,*,schema=bridge.BATCH_SCHEMA):
    if schema!=bridge.BATCH_SCHEMA and (schema!=bridge.EXTENDED_SCHEMA or batch!=1):
        raise ValueError("invalid batch schema scope")
    shards=list(bridge.batch_shards(batch))
    if (re.fullmatch(r"[1-9][0-9]*",run_id) is None or
        re.fullmatch(r"[1-9][0-9]*",attempt) is None or
        re.fullmatch(r"[0-9a-f]{40}",qualification_sha) is None or len(records)!=len(shards)):
        raise ValueError("batch scope/identity")
    seen=set()
    digests=set()
    totals={a:defaultdict(Counter) for a in ("x86","x64")}
    manifest_hashes=[]
    max_pulse_delta=0.
    for shard,(m,sha,report) in zip(shards,records):
        ids=bridge.validate_manifest(m)
        if (m["schema"]!=schema or m["shard"]!=shard or
            re.fullmatch(r"[0-9a-f]{64}",sha) is None or sha in manifest_hashes or seen.intersection(ids)):
            raise ValueError("batch manifest identity or duplicate case")
        if (report["schema"]!="smart_tempo_v3_music_native_shard_v1" or
            report["shard"]!=shard or report["manifest_sha256"]!=sha or
            report["qualification_sha"]!=qualification_sha or report["engine_sha"]!=PINNED_ENGINE_SHA or
            report.get("frontend_arm")!=PINNED_FRONTEND_ARM or
            report["legacy_sha"]!=FROZEN_LEGACY_SHA or report["run_id"]!=run_id or report["attempt"]!=attempt or
            report["cases_per_arch"]!=bridge.COUNT or report["host_observations"]!=4*bridge.COUNT or
            report["v3_architecture_parity"]!=bridge.COUNT or report["legacy_architecture_parity"]!=bridge.COUNT or
            report["research_is_nonterminal"] is not True or report["full_matrix"] is not False or
            set(report["actual_mutations_rejected"])!=MUTATIONS or len(report["actual_mutations_rejected"])!=len(MUTATIONS) or
            set(report["pulse_mutations_rejected"])!=pulse.MUTATIONS or len(report["pulse_mutations_rejected"])!=len(pulse.MUTATIONS)):
            raise ValueError("batch shard proof mismatch")
        if any(row["pcm16_sha256"] in digests for row in ids.values()):
            raise ValueError("batch duplicate PCM")
        seen.update(ids)
        digests.update(row["pcm16_sha256"] for row in ids.values())
        manifest_hashes.append(sha)
        reports=report["reports"]
        if [r["architecture"] for r in reports]!=["x86","x64"]:
            raise ValueError("batch architecture inventory")
        plans=bridge.shard_cases(shard)
        # Compare case-level outcomes and exact source provenance, not merely
        # family totals that can hide compensating errors across architectures.
        parity_fields=("case_id","family","pcm16_sha256","v3_candidate_present",
                       "legacy_outcome","v3_outcome","research_outcome","research_preference_source","pulse_research","pulse_max_bpm_delta")
        if any(len(r["cases"])!=len(plans) for r in reports):
            raise ValueError("batch architecture case extent")
        for a,b in zip(reports[0]["cases"],reports[1]["cases"]):
            if any(a[field]!=b[field] for field in parity_fields):
                raise ValueError("batch per-case architecture mismatch")
        for r in reports:
            arch=r["architecture"]
            cases=r["cases"]
            if [x["case_id"] for x in cases]!=[c[0] for c in plans]:
                raise ValueError("batch case order/coverage")
            for x,case in zip(cases,plans):
                cid,family=case[:2]
                if (x["family"]!=family or x["pcm16_sha256"]!=ids[cid]["pcm16_sha256"] or
                    type(x["v3_candidate_present"]) is not bool):
                    raise ValueError("batch case provenance")
                c=totals[arch][family]
                c["cases"]+=1
                for key in ("legacy","v3","research"):
                    outcome=x[key+"_outcome"]
                    allowed={"correct","held","wrong"} if bridge.matrix.reference(case) else {"non_scalar_hold","non_scalar_accept"}
                    if outcome not in OUTCOMES or outcome not in allowed:
                        raise ValueError("batch outcome/reference kind")
                    c[key+"_"+outcome]+=1
                a,b,l=x["v3_outcome"],x["research_outcome"],x["legacy_outcome"]
                c["research_new_correct"]+=int(a!="correct" and b=="correct")
                c["research_new_wrong"]+=int(a!="wrong" and b=="wrong")
                c["research_new_non_scalar_accept"]+=int(a=="non_scalar_hold" and b=="non_scalar_accept")
                c["research_only_correct_vs_legacy"]+=int(b=="correct" and l!="correct")
                c["legacy_only_correct_vs_research"]+=int(l=="correct" and b!="correct")
                c["research_preferences"]+=int(x["research_preference_source"] is not None)
                c["v3_candidate_present"]+=int(x["v3_candidate_present"])
                pulse.accumulate(c,x["pulse_research"],bool(bridge.matrix.reference(case)))
                delta=x["pulse_max_bpm_delta"]
                if type(delta) not in (int,float) or not math.isfinite(delta) or not 0<=delta<=.20:
                    raise ValueError("batch pulse BPM parity")
                max_pulse_delta=max(max_pulse_delta,delta)
    expected={c[0] for shard in shards for c in bridge.shard_cases(shard)}
    if seen!=expected or len(digests)!=len(expected):
        raise ValueError("batch complete disjoint coverage required")
    reports=[]
    for arch,rows in totals.items():
        total=Counter()
        for family,c in rows.items():
            if c["cases"]!=4*bridge.BATCH_SHARDS:
                raise ValueError("batch rhythm class coverage")
            total.update(c)
        reports.append({"architecture":arch,"by_family":{k:dict(v) for k,v in rows.items()},"totals":dict(total)})
    if reports[0]["by_family"]!=reports[1]["by_family"]:
        raise ValueError("batch outcome architecture mismatch")
    return {"schema":"smart_tempo_v3_music_native_batch_v1","batch":batch,"shards":shards,
            "cases_per_arch":len(expected),"host_observations":4*len(expected),"matrix_total":1000,
            "full_matrix":False,"qualification_sha":qualification_sha,"engine_sha":PINNED_ENGINE_SHA,"frontend_arm":PINNED_FRONTEND_ARM,
            "legacy_sha":FROZEN_LEGACY_SHA,"run_id":run_id,"attempt":attempt,
            "manifest_sha256":manifest_hashes,"reports":reports,
            "v3_architecture_parity":len(expected),"legacy_architecture_parity":len(expected),
            "actual_mutations_rejected_per_shard":len(MUTATIONS),
            "pulse_mutations_rejected_per_shard":len(pulse.MUTATIONS),
            "pulse_max_architecture_bpm_delta":max_pulse_delta,
            "research_is_nonterminal":True,"performance_comparison":"NOT_MEASURED",
            "product_acceptance":"NOT_ATTESTED"}

def aggregate_two_batches(records,run_id,attempt,qualification_sha):
    # Neither a partial cohort nor duplicated carrier content can stand in
    # for the predeclared two disjoint batches in this exact runner attempt.
    if len(records)!=2*bridge.BATCH_SHARDS:
        raise ValueError("two-batch inventory")
    slots=set();ids=set();manifest_hashes=set()
    hashes={k:set() for k in ("wav_sha256","pcm_sha256","pcm16_sha256")}
    for m,sha,report in records:
        admitted=bridge.validate_manifest(m)
        if sha in manifest_hashes or ids.intersection(admitted):
            raise ValueError("two-batch duplicate manifest/case")
        manifest_hashes.add(sha);ids.update(admitted)
        for row in admitted.values():
            if row["index"] in slots:
                raise ValueError("two-batch duplicate compiled slot")
            slots.add(row["index"])
            for key,seen in hashes.items():
                if row[key] in seen:
                    raise ValueError("two-batch duplicate carrier hash")
                seen.add(row[key])
    n=2*bridge.COUNT*bridge.BATCH_SHARDS
    if slots!=set(range(bridge.OFFSET,bridge.OFFSET+n)) or len(ids)!=n:
        raise ValueError("two-batch exact compiled slot coverage")
    reports=[aggregate(batch,records[batch*bridge.BATCH_SHARDS:(batch+1)*bridge.BATCH_SHARDS],
                       run_id,attempt,qualification_sha,schema=schema)
             for batch,schema in ((0,bridge.BATCH_SCHEMA),(1,bridge.EXTENDED_SCHEMA))]
    combined=[]
    for arch in ("x86","x64"):
        families=defaultdict(Counter)
        for report in reports:
            row=next(x for x in report["reports"] if x["architecture"]==arch)
            for family,counts in row["by_family"].items():
                families[family].update(counts)
        total=Counter()
        for counts in families.values():
            if counts["cases"]!=8*bridge.BATCH_SHARDS:
                raise ValueError("two-batch rhythm class coverage")
            total.update(counts)
        if total["cases"]!=n:
            raise ValueError("two-batch total coverage")
        combined.append({"architecture":arch,"by_family":{k:dict(v) for k,v in families.items()},
                         "totals":dict(total)})
    if combined[0]["by_family"]!=combined[1]["by_family"]:
        raise ValueError("two-batch architecture parity")
    return {"schema":"smart_tempo_v3_music_native_two_batches_v1","batches":[0,1],
            "shards":list(range(2*bridge.BATCH_SHARDS)),"cases_per_arch":n,
            "matrix_total":1000,"full_matrix":False,"host_observations":4*n,
            "qualification_sha":qualification_sha,"engine_sha":PINNED_ENGINE_SHA,"frontend_arm":PINNED_FRONTEND_ARM,
            "legacy_sha":FROZEN_LEGACY_SHA,"run_id":run_id,"attempt":attempt,
            "manifest_sha256":[sha for _,sha,_ in records],
            "v3_architecture_parity":n,"legacy_architecture_parity":n,
            "actual_mutations_rejected_per_shard":len(MUTATIONS),
            "pulse_mutations_rejected_per_shard":len(pulse.MUTATIONS),
            "pulse_max_architecture_bpm_delta":max(r["pulse_max_architecture_bpm_delta"] for r in reports),
            "batch_reports":reports,"reports":combined,"research_is_nonterminal":True,
            "performance_comparison":"NOT_MEASURED","product_acceptance":"NOT_ATTESTED"}

def aggregate_independent_v3(records,run_id,attempt,qualification_sha):
    """Consume only the original two V3 host runs per shard, never score.json.

    All ten mandatory shards, all compiled slots and carrier identities must
    be present in this attempt. Independent V3 qualification evidence cannot
    satisfy the historical four-host gate or the protected release comparison.
    """
    if (re.fullmatch(r"[1-9][0-9]*",run_id) is None or
        re.fullmatch(r"[1-9][0-9]*",attempt) is None or
        re.fullmatch(r"[0-9a-f]{40}",qualification_sha) is None):
        raise ValueError("independent V3 batch identity")
    shard_count=2*bridge.BATCH_SHARDS
    slots=set();ids=set();manifest_hashes=[]
    hashes={k:set() for k in ("wav_sha256","pcm_sha256","pcm16_sha256")}
    totals={a:defaultdict(Counter) for a in ("x86","x64")}
    receipts=[]
    required=MUTATIONS-{"forged_legacy_frames","stale_legacy_run","frozen_legacy_gate_rejects_shard"}
    for index,(m,sha,runs) in enumerate(records):
        if index>=shard_count:
            raise ValueError("independent V3 excess shard")
        admitted=bridge.validate_manifest(m)
        schema=bridge.BATCH_SCHEMA if index<bridge.BATCH_SHARDS else bridge.EXTENDED_SCHEMA
        if (m["schema"]!=schema or m["shard"]!=index or
            re.fullmatch(r"[0-9a-f]{64}",sha) is None or sha in manifest_hashes or
            ids.intersection(admitted)):
            raise ValueError("independent V3 shard manifest identity")
        manifest_hashes.append(sha);ids.update(admitted)
        for row in admitted.values():
            if row["index"] in slots:
                raise ValueError("independent V3 duplicate compiled slot")
            slots.add(row["index"])
            for key,seen in hashes.items():
                if row[key] in seen:
                    raise ValueError("independent V3 duplicate carrier")
                seen.add(row[key])
        report=score_independent_v3(m,runs,run_id,attempt,qualification_sha)
        if (report["schema"]!="smart_tempo_v3_independent_music_shard_v1" or
            report["shard"]!=index or report["engine_sha"]!=PINNED_ENGINE_SHA or
            report["frontend_arm"]!=PINNED_FRONTEND_ARM or report["run_id"]!=run_id or
            report["attempt"]!=attempt or report["qualification_sha"]!=qualification_sha or
            report["cases_per_arch"]!=bridge.COUNT or report["v3_host_observations"]!=2*bridge.COUNT or
            report["v3_architecture_parity"]!=bridge.COUNT or
            set(report["actual_mutations_rejected"])!=required or
            len(report["actual_mutations_rejected"])!=len(required) or
            set(report["pulse_mutations_rejected"])!=pulse.TERMINAL_MUTATIONS or
            len(report["pulse_mutations_rejected"])!=len(pulse.TERMINAL_MUTATIONS) or
            report.get("terminal_grid_trial_scope")!="NATIVE_COUNTERFACTUAL_TERMINAL" or
            report["historical_legacy_comparison"]!="NOT_EVALUATED" or
            report["original_release_comparison"]!="NOT_RUN"):
            raise ValueError("independent V3 shard proof mismatch")
        if [r["architecture"] for r in report["reports"]]!=["x86","x64"]:
            raise ValueError("independent V3 architecture inventory")
        plans=bridge.shard_cases(index)
        for arch_report in report["reports"]:
            arch=arch_report["architecture"]
            if [x["case_id"] for x in arch_report["cases"]]!=[case[0] for case in plans]:
                raise ValueError("independent V3 case order")
            grid_counts=defaultdict(Counter)
            terminal_counts=defaultdict(Counter)
            for x,case in zip(arch_report["cases"],plans):
                ref=bridge.matrix.reference(case)
                kind="pair_reference" if len(ref)==2 else "scalar" if ref else "non_scalar"
                if (x["reference_kind"]!=kind or x["family"]!=case[1] or
                    x["pcm16_sha256"]!=admitted[case[0]]["pcm16_sha256"]):
                    raise ValueError("independent V3 case provenance")
                grid=x.get("grid_research")
                values=x.get("outcomes",{})
                if not isinstance(grid,dict) or set(grid)!={"source","outcome","frame_sha256"}:
                    raise ValueError("independent V3 grid proof shape")
                source=grid["source"];selected=source is not None
                if selected:
                    if (not isinstance(source,list) or len(source)!=3 or source[0]!=4 or
                        any(type(v) is not int or v<0 for v in source) or
                        not isinstance(grid["frame_sha256"],str) or
                        re.fullmatch(r"[0-9a-f]{64}",grid["frame_sha256"]) is None):
                        raise ValueError("independent V3 grid source/frame identity")
                elif grid["frame_sha256"] is not None:
                    raise ValueError("grid frame proof without recommendation")
                raw=grid["outcome"]
                allowed={"correct","held_candidate_present","held_candidate_missing","wrong_candidate_present","wrong_candidate_missing"} if ref else {"non_scalar_hold","non_scalar_accept"}
                if raw not in allowed:
                    raise ValueError("independent V3 grid outcome/reference kind")
                if kind=="pair_reference":
                    outcome="scalar_hold" if raw.startswith("held_") else "scalar_release"
                else:
                    outcome="held" if raw.startswith("held_") else "wrong" if raw.startswith("wrong_") else raw
                if (values.get("grid_guarded")!=outcome or "p4p6" not in values or
                    (not selected and outcome!=values["p4p6"]) or
                    (selected and outcome in ("held","scalar_hold","non_scalar_hold"))):
                    raise ValueError("independent V3 grid outcome/source mismatch")
                trial_counts=terminal_trial_counts(case,x)
                for key in (kind,kind+"/"+case[1]):
                    terminal_counts[key].update(trial_counts)
                    c=grid_counts[key]
                    c["grid_guarded_"+outcome]+=1
                    c["grid_recommendations"]+=int(selected)
                    c["grid_new_correct"]+=int(kind=="scalar" and selected and values["p4p6"]!="correct" and outcome=="correct")
                    c["grid_new_wrong"]+=int(selected and outcome in ("wrong","non_scalar_accept"))
                    c["grid_pair_scalar_release"]+=int(kind=="pair_reference" and selected)
            if set(grid_counts)!=set(arch_report["by_kind"]):
                raise ValueError("independent V3 grid family coverage")
            for kind,counts in arch_report["by_kind"].items():
                actual={k:v for k,v in counts.items() if k.startswith("grid_")}
                if actual!=dict(grid_counts[kind]):
                    raise ValueError("independent V3 grid aggregate mismatch")
                if {k:v for k,v in counts.items() if k.startswith("terminal_grid_")}!=dict(terminal_counts[kind]):
                    raise ValueError("independent V3 terminal grid aggregate mismatch")
                totals[arch][kind].update(counts)
        for left,right in zip(*(r["cases"] for r in report["reports"])):
            compare_terminal_trial_rows(left,right)
            if left["outcomes"]["terminal_grid_trial"]!=right["outcomes"]["terminal_grid_trial"]:
                raise ValueError("independent V3 terminal grid outcome parity")
        report["manifest_sha256"]=sha
        receipts.append(report)
    n=shard_count*bridge.COUNT
    expected={case[0] for index in range(shard_count) for case in bridge.shard_cases(index)}
    if (len(receipts)!=shard_count or ids!=expected or len(ids)!=n or
        slots!=set(range(bridge.OFFSET,bridge.OFFSET+n)) or any(len(s)!=n for s in hashes.values())):
        raise ValueError("independent V3 complete disjoint coverage required")
    if totals["x86"]!=totals["x64"]:
        raise ValueError("independent V3 architecture outcome totals")
    for arch,rows in totals.items():
        if sum(rows[k]["cases"] for k in ("scalar","pair_reference","non_scalar"))!=n:
            raise ValueError("independent V3 reference-kind extent")
        if sum(c["cases"] for k,c in rows.items() if "/" in k)!=n:
            raise ValueError("independent V3 family extent")
    digest=lambda row:hashlib.sha256(json.dumps(row,separators=(",",":"),sort_keys=True,allow_nan=False).encode("ascii")).hexdigest()
    return {"schema":"smart_tempo_v3_independent_music_batch_v1","shards":list(range(shard_count)),
            "cases_per_arch":n,"v3_host_observations":2*n,"v3_architecture_parity":n,
            "matrix_total":1000,"full_matrix":False,"qualification_sha":qualification_sha,
            "engine_sha":PINNED_ENGINE_SHA,"frontend_arm":PINNED_FRONTEND_ARM,"run_id":run_id,"attempt":attempt,
            "manifest_sha256":manifest_hashes,"shard_receipt_sha256":[digest(row) for row in receipts],
            "reports":[{"architecture":arch,"by_kind":{k:dict(v) for k,v in rows.items()}}
                       for arch,rows in totals.items()],
            "historical_legacy_comparison":"NOT_EVALUATED","original_release_comparison":"NOT_RUN",
            "native_evidence":"SYNTHETIC_400_CASES_ONLY","research_is_nonterminal":True,
            "terminal_grid_trial_scope":"NATIVE_COUNTERFACTUAL_TERMINAL",
            "performance_comparison":"NOT_MEASURED","product_acceptance":"NOT_ATTESTED",
            "shard_receipts":receipts}

def read_independent_v3_records(root):
    for index in range(2*bridge.BATCH_SHARDS):
        folder=root/f"shard-{index:02d}"
        path=folder/"input_manifest.json"
        sha=hashlib.sha256(path.read_bytes()).hexdigest()
        manifest=checked_manifest(path,sha)
        runs=[json.loads((folder/f"music-v3-{arch}.json").read_text(encoding="utf-8-sig"))
              for arch in ("Win32","x64")]
        yield manifest,sha,runs

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    choice=p.add_mutually_exclusive_group(required=True)
    choice.add_argument("--batch",type=int)
    choice.add_argument("--two-batches",action="store_true")
    choice.add_argument("--v3-only",action="store_true")
    for name in ("run-id","attempt","qualification-sha"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args()
    if a.v3_only:
        result=aggregate_independent_v3(read_independent_v3_records(a.root),a.run_id,a.attempt,a.qualification_sha)
        for row in result.pop("shard_receipts"):
            print(json.dumps(row,sort_keys=True,allow_nan=False))
        print(json.dumps(result,sort_keys=True,allow_nan=False))
        return
    records=[]
    shards=range(2*bridge.BATCH_SHARDS) if a.two_batches else bridge.batch_shards(a.batch)
    for shard in shards:
        root=a.root/f"shard-{shard:02d}"
        path=root/"input_manifest.json"
        sha=hashlib.sha256(path.read_bytes()).hexdigest()
        manifest=checked_manifest(path,sha)
        report=json.loads((root/"score.json").read_text(encoding="utf-8-sig"))
        records.append((manifest,sha,report))
    report=aggregate_two_batches(records,a.run_id,a.attempt,a.qualification_sha) if a.two_batches else aggregate(a.batch,records,a.run_id,a.attempt,a.qualification_sha)
    print(json.dumps(report,sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
