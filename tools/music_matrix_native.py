#!/usr/bin/env python3
"""Versioned input-only bridge for public native music matrix; no host invocation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import music_matrix_v1 as matrix
from generate_smart_tempo_v3_corpus import input_header, normalized_float32_pcm_sha256, wav_for, write_json

SCHEMA="smart_tempo_v3_music_shard_inputs_v1"
BATCH_SCHEMA="smart_tempo_v3_music_shard_inputs_v2"
EXTENDED_SCHEMA="smart_tempo_v3_music_shard_inputs_v3"
SHARDS=25
COUNT=40
OFFSET=12
BATCH_SHARDS=5

def batch_shards(batch):
    if type(batch) is not int or not 0<=batch<SHARDS//BATCH_SHARDS:
        raise ValueError("invalid batch")
    return range(batch*BATCH_SHARDS,(batch+1)*BATCH_SHARDS)

def index_base(shard,schema):
    shard_cases(shard)
    if schema==SCHEMA:
        return OFFSET
    if schema==BATCH_SCHEMA:
        return OFFSET+COUNT*(shard%BATCH_SHARDS)
    if schema==EXTENDED_SCHEMA and BATCH_SHARDS<=shard<2*BATCH_SHARDS:
        return OFFSET+COUNT*shard
    raise ValueError("unknown music shard schema")

def shard_cases(shard):
    if type(shard) is not int or not 0<=shard<SHARDS:
        raise ValueError("invalid shard")
    cases=matrix.cases()
    return [cases[100*f+((4*shard+j)*37)%100] for f in range(10) for j in range(4)]

def validate_manifest(m):
    if type(m) is not dict or set(m)!={"schema","shard","sample_rate","channels","bits_per_sample","frames","fixture_count","fixtures"} or m["schema"] not in (SCHEMA,BATCH_SCHEMA,EXTENDED_SCHEMA) or (m["sample_rate"],m["channels"],m["bits_per_sample"],m["frames"],m["fixture_count"])!=(16000,1,16,384000,COUNT):
        raise ValueError("music shard manifest contract")
    rows=m["fixtures"]
    if not isinstance(rows,list) or len(rows)!=COUNT:
        raise ValueError("music shard inventory")
    hashes=[set(),set(),set()]
    ids={}
    for i,(row,case) in enumerate(zip(rows,shard_cases(m["shard"])),index_base(m["shard"],m["schema"])):
        if type(row) is not dict or set(row)!={"index","case_id","file","wav_sha256","pcm_sha256","pcm16_sha256"} or type(row["index"]) is not int or row["index"]!=i or row["case_id"]!=case[0] or row["file"]!=f"fixture_{i:03d}.wav":
            raise ValueError("music shard identity or non-input field")
        for key,seen in zip(("wav_sha256","pcm_sha256","pcm16_sha256"),hashes):
            value=row[key]
            if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}",value) is None or value in seen:
                raise ValueError("music shard hash")
            seen.add(value)
        ids[row["case_id"]]=row
    return ids

def load_frozen(root,frozen,header):
    from audit_smart_tempo_v3_scorecard import validate_inputs
    old=json.loads(frozen.read_text(encoding="utf-8-sig"))
    validate_inputs(old)
    if root.exists() or header.read_text(encoding="utf-8-sig")!=input_header(old):
        raise ValueError("fresh shard directory and exact frozen header required")
    return old

def render_shard(root,shard,schema):
    planned=shard_cases(shard)
    (root/"inputs").mkdir(parents=True)
    rows=[]
    for i,case in enumerate(planned,index_base(shard,schema)):
        pcm=matrix.render(case)
        if len(pcm)!=768000:
            raise ValueError("PCM extent")
        wav=wav_for(pcm)
        name=f"fixture_{i:03d}.wav"
        (root/"inputs"/name).write_bytes(wav)
        rows.append({"index":i,"case_id":case[0],"file":name,
                     "wav_sha256":hashlib.sha256(wav).hexdigest(),
                     "pcm_sha256":normalized_float32_pcm_sha256(pcm),
                     "pcm16_sha256":hashlib.sha256(pcm).hexdigest()})
    m={"schema":schema,"shard":shard,"sample_rate":16000,"channels":1,
       "bits_per_sample":16,"frames":384000,"fixture_count":COUNT,"fixtures":rows}
    validate_manifest(m)
    write_json(root/"input_manifest.json",m)
    print(json.dumps({"schema":schema,"shard":shard,"cases":COUNT,
                      "manifest_sha256":hashlib.sha256((root/"input_manifest.json").read_bytes()).hexdigest(),
                      "native":"NOT_RUN"}))
    return rows

def write_header(root,rows):
    if len(rows)>1000 or [r["index"] for r in rows]!=list(range(len(rows))):
        raise ValueError("compiled fixture slot inventory")
    for key in ("wav_sha256","pcm_sha256"):
        if len({r[key] for r in rows})!=len(rows):
            raise ValueError("duplicate compiled carrier hash")
    (root/"qualification_fixture_specs.hpp").write_text(
        input_header({"fixtures":rows}),encoding="utf-8")

def generate(root,frozen,header,shard):
    old=load_frozen(root,frozen,header)
    rows=render_shard(root,shard,SCHEMA)
    write_header(root,old["fixtures"]+rows)

def generate_batch(root,frozen,header,batch):
    old=load_frozen(root,frozen,header)
    shards=batch_shards(batch)
    rows=list(old["fixtures"])
    for shard in shards:
        rows.extend(render_shard(root/f"shard-{shard:02d}",shard,BATCH_SCHEMA))
    write_header(root,rows)
    print(json.dumps({"schema":"smart_tempo_v3_music_batch_plan_v1","batch":batch,
                      "shards":list(shards),"cases":COUNT*BATCH_SHARDS,
                      "compiled_slots":len(rows),"native":"NOT_RUN"}))

def generate_two_batches(root,frozen,header):
    # Keep the qualified first batch byte-compatible. Only the second
    # disjoint batch has new global carrier slots, not a new audio corpus.
    old=load_frozen(root,frozen,header)
    rows=list(old["fixtures"])
    for batch,schema in ((0,BATCH_SCHEMA),(1,EXTENDED_SCHEMA)):
        for shard in batch_shards(batch):
            rows.extend(render_shard(root/f"shard-{shard:02d}",shard,schema))
    write_header(root,rows)
    print(json.dumps({"schema":"smart_tempo_v3_music_two_batch_plan_v1",
                      "batches":[0,1],"shards":list(range(2*BATCH_SHARDS)),
                      "cases":2*COUNT*BATCH_SHARDS,"compiled_slots":len(rows),
                      "native":"NOT_RUN"}))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("root","frozen","header"):
        p.add_argument("--"+name,type=Path,required=True)
    choice=p.add_mutually_exclusive_group(required=True)
    choice.add_argument("--shard",type=int)
    choice.add_argument("--batch",type=int)
    choice.add_argument("--two-batches",action="store_true")
    a=p.parse_args()
    if a.shard is not None:
        generate(a.root,a.frozen,a.header,a.shard)
    elif a.two_batches:
        generate_two_batches(a.root,a.frozen,a.header)
    else:
        generate_batch(a.root,a.frozen,a.header,a.batch)

if __name__=="__main__":
    main()
