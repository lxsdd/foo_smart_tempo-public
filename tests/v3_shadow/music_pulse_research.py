#!/usr/bin/env python3
"""Read-only measured pulse energy and coexisting-layer research."""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile
from time import perf_counter
import music_matrix as matrix
import music_tactus_research as metric
import music_prospective_matrix as prospective
import music_pulse_fates as fates
import music_layer_conflict_trial as conflicts
import music_conflict_frame_witness as frame_witness
import music_late_trial as late_trial
import music_pause_trial as pause_trial
import music_stationary_floor as stationary_floor
import music_pause_conflict as active_conflict
import music_role_context as roles
import music_terminal_composition as composition

ROOT=Path(__file__).resolve().parent

def parse(text):
    rows=text.splitlines()
    if len(rows)<5 or not rows[-3].startswith("PULSE ") or not rows[-2].startswith("LAYERS "):
        raise ValueError("missing pulse/layer evidence")
    layers=rows.pop(-2).split()
    pulse=rows.pop(-2).split()
    base,old=metric.parse("\n".join(rows))
    def source(fields):
        key=tuple(map(int,fields[:3]))
        bpm=float(fields[3])
        if key[0]!=4 or base[2].get(key)!=bpm:
            raise ValueError("pulse/layer source not on original board")
        return key,bpm
    p=None;l=None;unresolved=False
    if pulse!=["PULSE","NONE"]:
        if len(pulse)!=5:
            raise ValueError("pulse row")
        p=source(pulse[1:])
    if layers==["LAYERS","UNRESOLVED"]:
        unresolved=True
    elif layers!=["LAYERS","NONE"]:
        if len(layers)!=9:
            raise ValueError("layer row")
        l=(source(layers[1:5]),source(layers[5:9]))
        if l[0][0]==l[1][0]:
            raise ValueError("duplicate layer source")
        unresolved=True
    if (p or unresolved) and (base[0] is not None or old is not None or base[1] not in ("base_unchanged","recovery_conflict")):
        raise ValueError("unrelated pulse research")
    if p and unresolved:
        raise ValueError("coexisting layers cannot assert scalar preference")
    return base,old,p,l,unresolved

def evaluate(case,receipt):
    base,old,p,l,unresolved=receipt
    previous=metric.evaluate(case,(base,old))
    a=previous["research"]
    b=a if p is None else matrix.outcome(case,(p[1],"pulse_energy_research",base[2]))
    refs=matrix.reference(case)
    pair=None
    if l:
        # Distinguish correctly recognized coexisting pulses from a scalar
        # accuracy improvement; both actual pulses must match different refs.
        x,y=(q[1] for q in l)
        pair="correct_pair" if len(refs)==2 and any(
            abs(x-u)<=matrix.TOLERANCE and abs(y-v)<=matrix.TOLERANCE
            for u,v in (refs,refs[::-1])) else "unexpected_pair"
    previous.update(pulse_research=b,pulse_source=None if p is None else list(p[0]),
                    layer_sources=None if l is None else [list(q[0]) for q in l],
                    layer_bpms=None if l is None else [q[1] for q in l],
                    layer_outcome=pair,unresolved_layers=unresolved)
    return previous

def parse_strict(text):
    rows=text.splitlines()
    if len(rows)<7 or not rows[-3].startswith("STRICT_PULSE ") or not rows[-2].startswith("STRICT_LAYERS "):
        raise ValueError("missing strict pulse evidence")
    strict_layers=rows.pop(-2)[7:]
    strict_pulse=rows.pop(-2)[7:]
    original=parse("\n".join(rows))
    strict=parse("\n".join(rows[:-3]+[strict_pulse,strict_layers,rows[-1]]))
    if (strict[:2]!=original[:2] or strict[4]!=original[4] or
        (strict[2] is not None and strict[2]!=original[2]) or
        (strict[3] is not None and strict[3]!=original[3])):
        raise ValueError("strict arm must only filter original recommendations")
    return original,strict

def evaluate_strict(case,receipt):
    original,strict=receipt
    row=evaluate(case,original)
    filtered=evaluate(case,strict)
    row["strict_pulse_research"]=filtered["pulse_research"]
    row["strict_pulse_source"]=filtered["pulse_source"]
    row["strict_layer_sources"]=filtered["layer_sources"]
    row["strict_layer_bpms"]=filtered["layer_bpms"]
    row["strict_layer_outcome"]=filtered["layer_outcome"]
    return row

def parse_sections(text):
    """Admit full selected-view profile separately from frozen outcome rows."""
    lines=text.splitlines()
    section_lines=[s.split() for s in lines if s.startswith("SECTION ")]
    original,strict=parse_strict("\n".join(s for s in lines if not s.startswith("SECTION ")))
    board=original[0][2]
    head=lines[0].split()
    if head[0]=="HOLD":
        if section_lines:
            raise ValueError("held section profile")
        return (original,strict),None
    incumbent=tuple(map(int,head[1:4]))
    return (original,strict),parse_profile(section_lines,board,incumbent)

def parse_profile(section_lines,board,incumbent):
    if incumbent not in board:
        raise ValueError("section anchor not on original board")
    expected=[k for k in board if k[0]==incumbent[0]]
    profiles={}
    for fields in section_lines:
        if len(fields)!=14:
            raise ValueError("section row shape")
        key=tuple(map(int,fields[1:4]))
        if key not in expected:
            raise ValueError("section source identity")
        begin,end,observed,matched,weighted=map(int,fields[4:9])
        total,energy,peak=map(float,fields[9:12])
        first,last=map(int,fields[12:14])
        bins=profiles.setdefault(key,[])
        width=matrix.FRAMES//4
        if (len(bins)>=4 or (begin,end)!=(len(bins)*width,(len(bins)+1)*width)
            or not 0<=weighted<=min(observed,matched)
            or not 0<=observed<=width or not 0<=matched<=width
            or not all(math.isfinite(x) for x in (total,energy,peak))
            or not 0<=energy<=total or not 0<=peak<=total
            or (observed==0)!=(total==0) or (observed==0)!=(peak==0)
            or (weighted==0)!=(energy==0)
            or (matched==0 and (first!=0 or last!=0))
            or (matched>0 and not (begin<=first<=last<end and matched<=last-first+1))
            or (matched==1 and first!=last)):
            raise ValueError("section geometry or energy")
        bins.append([begin,end,observed,matched,weighted,total,energy,peak,first,last])
    if list(profiles)!=expected or any(len(bins)!=4 for bins in profiles.values()):
        raise ValueError("incomplete or reordered selected-view profile")
    for bins in profiles.values():
        for actual,anchor in zip(bins,profiles[incumbent]):
            if [actual[i] for i in (0,1,2,5,7)]!=[anchor[i] for i in (0,1,2,5,7)]:
                raise ValueError("inconsistent shared section observations")
    # Keep all candidates admitted above; only the observed octave alternatives
    # and incumbent are projected to logs. No reference is used in this filter.
    bpm=board[incumbent]
    candidates=[]
    for key,bins in profiles.items():
        ratio=board[key]/bpm
        if key==incumbent or abs(math.log(ratio/2))<=.008 or abs(math.log(ratio*2))<=.008:
            candidates.append({"source":list(key),"bpm":board[key],"bins":bins})
    return {"incumbent":list(incumbent),"candidate_count":len(expected),"candidates":candidates}

def replay_section_scores(profile):
    """Independent arithmetic replay; no case identity, family or reference."""
    if profile is None or len(profile["candidates"])<2:
        return None
    scores=[]
    for c in profile["candidates"]:
        values=[]
        for begin,end,observed,matched,weighted,total,energy,peak,first,last in c["bins"]:
            if observed<3 or weighted<3 or total<=0 or peak<=0:
                return None
            expected=(end-begin)*c["bpm"]/(60.*matrix.RATE)
            values.append((energy/total)*min(1.,energy/(expected*peak)))
        scores.append((c,values))
    return scores

def replay_section_preference(profile):
    scores=replay_section_scores(profile)
    if scores is None:
        return None
    for c,values in scores:
        if all(v>0 and all(other is c or sv[i]<.92*v
                           for other,sv in scores) for i,v in enumerate(values)):
            return None if c["source"]==profile["incumbent"] else (tuple(c["source"]),c["bpm"])
    return None

def replay_transition(profile,active):
    """Reference-free replay of a unique sustained octave-winner change."""
    scores=replay_section_scores(profile)
    if scores is None:
        return None
    winners=[]
    for i in range(len(scores[0][1])):
        winning=[c for c,values in scores if values[i]>0 and
                 all(other is c or other_values[i]<.92*values[i] for other,other_values in scores)]
        if len(winning)!=1:
            return None
        winners.append(winning[0])
    cuts=[i for i in range(1,len(winners)) if winners[i] is not winners[i-1]]
    if len(cuts)!=1 or cuts[0]<2 or len(winners)-cuts[0]<2:
        return None
    first,last=winners[0],winners[-1]
    if list(active) not in (first["source"],last["source"]):
        return None
    ratio=last["bpm"]/first["bpm"]
    if abs(math.log(ratio/2))>.008 and abs(math.log(ratio*2))>.008:
        return None
    return tuple(first["source"]),tuple(last["source"]),first["bins"][cuts[0]][0]

def parse_section_research(text):
    lines=text.splitlines()
    markers=[i for i,line in enumerate(lines) if line.startswith("SECTION_PREFERENCE ")]
    if len(markers)!=1:
        raise ValueError("section recommendation cardinality")
    i=markers[0]
    if i==0 or not lines[i-1].startswith("STRICT_LAYERS ") or i==len(lines)-1:
        raise ValueError("section recommendation chronology")
    fields=lines.pop(i).split()
    receipt,profile=parse_sections("\n".join(lines))
    if fields==["SECTION_PREFERENCE","NONE"]:
        actual=None
    elif len(fields)==5:
        actual=(tuple(map(int,fields[1:4])),float(fields[4]))
    else:
        raise ValueError("section recommendation shape")
    expected=replay_section_preference(profile)
    if actual!=expected:
        raise ValueError("section recommendation source/score replay mismatch")
    return receipt,profile,actual

def parse_transition_research(text):
    lines=text.splitlines()
    markers=[i for i,line in enumerate(lines) if line.startswith("TRANSITION ")]
    if markers!=[len(lines)-2]:
        raise ValueError("transition receipt chronology/cardinality")
    marker=lines.pop(-2).split()
    research_lines=[s.split() for s in lines if s.startswith("RESEARCH_SECTION ")]
    receipt,profile,actual=parse_section_research("\n".join(s for s in lines if not s.startswith("RESEARCH_SECTION ")))
    strict=receipt[1]
    if profile is not None:
        if research_lines:
            raise ValueError("duplicate terminal research profile")
        witness=profile
        active=actual[0] if actual is not None else tuple(profile["incumbent"])
    else:
        pref=strict[2] if strict[2] is not None else strict[1]
        if pref is None:
            if research_lines:
                raise ValueError("research profile without scalar source")
            witness=None
            active=None
        else:
            active=pref[0]
            witness=parse_profile(research_lines,strict[0][2],active)
    expected=replay_transition(witness,active)
    if marker==["TRANSITION","NONE"]:
        observed=None
    elif len(marker)==7:
        view,a,s,b,t,boundary=map(int,marker[1:])
        observed=((view,a,s),(view,b,t),boundary)
    else:
        raise ValueError("transition receipt shape")
    if observed!=expected:
        raise ValueError("transition source/chronology replay mismatch")
    return receipt,profile,actual,witness,observed

def evaluate_transition(case,receipt,section,witness,observed):
    before=section["after"]
    after=before if observed is None else matrix.outcome(case,(None,"section_transition_conflict",receipt[0][0][2]))
    if (witness is None)!=(before["bpm"] is None):
        raise ValueError("transition scalar profile coverage")
    return {"case_id":section["case_id"],"family":section["family"],"pcm_sha256":section["pcm_sha256"],
            "before":before,"after":after,"profile":witness,
            "transition":None if observed is None else {"early":list(observed[0]),"late":list(observed[1]),"boundary":observed[2]}}

def summarize_transitions(corpus,rows,baseline_rows):
    if [(r["case_id"],r["family"],r["pcm_sha256"],r["before"]) for r in rows]!=[
            (r["case_id"],r["family"],r["pcm_sha256"],r["after"]) for r in baseline_rows]:
        raise ValueError("transition paired baseline coverage")
    counts=defaultdict(Counter)
    for r in rows:
        a,b=r["before"]["result"],r["after"]["result"]
        c=counts[r["family"]]
        c["cases"]+=1
        c["before_"+a]+=1
        c["after_"+b]+=1
        c["conflicts"]+=int(r["transition"] is not None)
        c["lost_correct"]+=int(a=="correct" and b!="correct")
        c["removed_wrong"]+=int(a.startswith("wrong_") and not b.startswith("wrong_"))
        c["removed_non_scalar_accept"]+=int(a=="non_scalar_accept" and b=="non_scalar_hold")
        if r["transition"] is not None and (r["before"]["bpm"] is None or r["after"]["bpm"] is not None):
            raise ValueError("transition is veto-only")
        print(json.dumps({"schema":"v3_music_section_transition_row_v1","corpus":corpus,**r},sort_keys=True,allow_nan=False))
    digest=hashlib.sha256("\n".join(json.dumps(r,sort_keys=True,allow_nan=False) for r in rows).encode("ascii")).hexdigest()
    frozen={"original":"930382dacacffd6629b5637d1929ede4ae6ce2cca7109a0d4c189b70531f4e2e",
            "prospective":"865938bebe38c173921fce278e740f094de970323518ee24508bf4cb6a25f513"}
    if digest!=frozen.get(corpus):
        raise ValueError("qualified P6 transition evidence drift: "+digest)
    print(json.dumps({"schema":"v3_music_section_transition_v1","corpus":corpus,"cases":len(rows),
                      "by_family":{k:dict(v) for k,v in counts.items()},
                      "result_rows_sha256":digest,
                      "product_change":"NONE","native":"NOT_RUN","acceptance":"NOT_ATTESTED"},sort_keys=True,allow_nan=False))

def evaluate_section(case,receipt,row,actual):
    previous=row["strict_pulse_research"]
    candidate=previous
    if actual is not None:
        # Source is independently validated before references are consulted.
        candidate=matrix.outcome(case,(actual[1],"section_energy_research",receipt[0][0][2]))
    return {"case_id":row["case_id"],"family":row["family"],"source":None if actual is None else list(actual[0]),
            "before":previous,"after":candidate,"pcm_sha256":row["pcm_sha256"]}

def admit_grid_research(text):
    """Shared reference-free replay of the exact portable/native grid receipt."""
    original,trial_rows=conflicts.split_trial(text)
    trial_rows,reselect_rows=frame_witness.split_reselect(trial_rows)
    if not trial_rows or not trial_rows[-1].startswith("GRID_NATIVE "):
        raise ValueError("missing original C++ grid recommendation")
    native_grid=trial_rows[-1]
    trial_rows=trial_rows[:-1]
    trial_rows,witness_rows=frame_witness.split(trial_rows)
    witness_rows,grid_role_rows=frame_witness.split_roles(witness_rows)
    original,trace_rows=fates.split_trace(original)
    receipt,profile,actual,transition_witness,observed=parse_transition_research(original)
    trace=fates.admit(trace_rows,receipt)
    trial=conflicts.admit(trial_rows,receipt,trace)
    conflict_witness=frame_witness.admit(witness_rows,trial,receipt[0][0][2],matrix.FRAMES)
    grid_roles=frame_witness.admit_roles(grid_role_rows,trial,receipt[0][0][2])
    reselect=frame_witness.admit_reselect(reselect_rows,trial,receipt[0][0][2],matrix.FRAMES,grid_roles,conflict_witness)
    if trial is not None:
        trial["frame_witness"]=conflict_witness
        trial["grid_roles"]=grid_roles
        trial["grid_reselect"]=reselect
    replay=conflicts.guarded_single_grid(trial)
    expected_grid="GRID_NATIVE NONE" if replay is None else "GRID_NATIVE "+" ".join(map(str,replay))
    if native_grid!=expected_grid:
        raise ValueError("original C++ grid recommendation disagrees with independent frame replay")
    return receipt,profile,actual,transition_witness,observed,trace,trial


def split_terminal_grid(text):
    lines=text.splitlines()
    marks=[i for i,line in enumerate(lines) if line.startswith("GRID_TERMINAL ")]
    if len(marks)!=1:
        raise ValueError("terminal grid marker inventory")
    i=marks[0];end=i+1
    while end<len(lines) and lines[end].startswith("GRID_SECTION "):
        end+=1
    if any(line.startswith("GRID_SECTION ") for line in lines[:i]+lines[end:]):
        raise ValueError("terminal grid section chronology")
    return "\n".join(lines[:i]+lines[end:]),lines[i:end]

def admit_terminal_grid(rows,receipt,trial):
    """Independent label-free replay on the original candidate board."""
    base=receipt[0][0]
    source=conflicts.guarded_single_grid(trial)
    if source is None:
        if rows!=["GRID_TERMINAL BASE"]:
            raise ValueError("terminal grid proposal without guarded source")
        return {"source":None,"bpm":base[0],"route":"base"}
    if base[0] is not None or base[1] not in ("base_unchanged","recovery_conflict"):
        raise ValueError("terminal grid original hold required")
    if not rows:
        raise ValueError("terminal grid missing proposal")
    marker=rows[0].split()
    if len(marker)!=6 or marker[:1]!=["GRID_TERMINAL"] or marker[1] not in ("VETO","PROMOTE"):
        raise ValueError("terminal grid proposal shape")
    key=tuple(map(int,marker[2:5]));bpm=float(marker[5])
    if list(key)!=source or base[2].get(key)!=bpm or not math.isfinite(bpm):
        raise ValueError("terminal grid exact measured source")
    section_lines=[line.split() for line in rows[1:]]
    if any(fields[:1]!=["GRID_SECTION"] for fields in section_lines):
        raise ValueError("terminal grid section marker")
    profile=parse_profile(section_lines,base[2],key)
    # The previously admitted frame witness retains exact quarter counts.
    # Bind the additional section pass to its original observed/matched
    # inventory. Weighted energy itself is replayed, not re-extracted.
    witness=trial["frame_witness"]
    if witness["source"]!=source or not witness["pairs"]:
        raise ValueError("terminal grid original frame witness missing")
    by_source=defaultdict(list)
    for section in section_lines:
        by_source[tuple(map(int,section[1:4]))].append(tuple(map(int,section[6:8])))
    for pair in witness["pairs"]:
        rival=tuple(pair["rival"])
        for i,(shared,own,other,neither) in enumerate(pair["bins"]):
            extent=shared+own+other+neither
            for candidate,matched in ((key,shared+own),(rival,shared+other)):
                observed,actual=by_source[candidate][i]
                if observed>extent or actual!=matched:
                    raise ValueError("terminal grid original section frame mismatch")
    veto=bool(replay_section_preference(profile) or replay_transition(profile,key))
    if (marker[1]=="VETO")!=veto:
        raise ValueError("terminal grid section veto replay mismatch")
    return {"source":list(key),"bpm":None if veto else bpm,"route":"veto" if veto else "promote"}

def summarize_terminal_grid(arm,corpus,rows):
    """Compare explicit trial decisions against the original terminal, not P4/P6."""
    counts=defaultdict(Counter);ids=set();digests=set();decisions=[]
    for row in rows:
        cid=row["case_id"];pcm=row["pcm_sha256"]
        if cid in ids or pcm in digests:
            raise ValueError("terminal grid duplicate case or PCM")
        ids.add(cid);digests.add(pcm)
        d=row["terminal_grid"];before=d["before"];after=d["after"]
        c=counts[row["family"]];c["cases"]+=1
        c["before_"+before]+=1;c["after_"+after]+=1;c[d["route"]]+=1
        # Prospective dual-layer labels are projected as non-scalar by the
        # historical scalar scorer. Preserve that ledger, but independently
        # count a scalar release on every actual pair-reference family here.
        pair_reference=row.get("terminal_pair_reference",row["pair_reference"])
        c["new_correct"]+=int(not pair_reference and before!="correct" and after=="correct")
        c["new_wrong"]+=int(d["route"]=="promote" and (after.startswith("wrong_") or after=="non_scalar_accept"))
        c["pair_scalar_release"]+=int(d["route"]=="promote" and pair_reference)
        if d["route"]!="promote" and before!=after:
            raise ValueError("terminal grid changed baseline without promotion")
        decisions.append({"case_id":cid,"pcm_sha256":pcm,**d})
    print(json.dumps({"schema":"v3_terminal_grid_trial_v1","arm":arm,"corpus":corpus,
          "cases":len(rows),"by_family":{k:dict(v) for k,v in counts.items()},
          "decision_sha256":hashlib.sha256(json.dumps(decisions,sort_keys=True,allow_nan=False).encode("ascii")).hexdigest(),
          "scope":"PORTABLE_COUNTERFACTUAL_TERMINAL","product_change":"NONE","native":"NOT_RUN"},sort_keys=True,allow_nan=False))

def analyze_pcm(binary,pcm,case,*,role_context_expected=False):
    if len(pcm)!=matrix.FRAMES*2:
        raise ValueError("analysis PCM extent")
    p=subprocess.run([str(binary)],input=pcm,capture_output=True,timeout=90)
    if p.returncode or p.stderr:
        raise RuntimeError(f"{case[0]} analyzer failed: {p.stderr[-500:]!r}")
    output=p.stdout.decode("ascii").splitlines()
    partial=output.pop(1) if len(output)>1 and output[1].startswith("BASE_PARTIAL ") else None
    preview=output.pop(1) if len(output)>1 and output[1].startswith("PREVIEW ") else None
    pair_line=output.pop(1) if preview is not None else None
    floor_line=output.pop(1) if len(output)>1 and output[1].startswith("FLOOR_WITNESS ") else None
    if (preview is None)!=(floor_line is None):
        raise ValueError("stationary floor capture scope")
    frame_clean,frame_rows=composition.split_spectral_frames("\n".join(output)+"\n")
    clean,terminal_rows=split_terminal_grid(frame_clean)
    text,role_rows=roles.split(clean)
    if (role_rows is not None)!=role_context_expected:
        raise ValueError("role comparison arm receipt mismatch")
    text,late_rows=late_trial.split(text)
    text,active_rows=active_conflict.split(text)
    text,pause_rows=pause_trial.split(text)
    if (late_rows is None)!=(pause_rows is None) or (pause_rows is None)!=(active_rows is None):
        raise ValueError("incomplete R01 structural trial pair")
    receipt,profile,actual,transition_witness,observed,trace,trial=admit_grid_research(text)
    terminal=admit_terminal_grid(terminal_rows,receipt,trial)
    late=None if late_rows is None else late_trial.admit(late_rows,receipt[0][0][2])
    pause=None;active=None;role=None;floor=None
    if pause_rows is not None:
        base,metric,preference,_,unresolved=receipt[1]
        context=(not role_context_expected and partial=="BASE_PARTIAL 1" and
                 base[0] is None and base[1]=="base_unchanged" and
                 metric is None and preference is None and
                 not unresolved and not receipt[0][4])
        pause=pause_trial.admit(pause_rows,receipt[0][0][2],pcm,allow_contextual=context)
        if floor_line is not None:
            eligible=base[0] is None and base[1]=="base_unchanged" and not pause["gaps"]
            floor={"eligible":eligible,"witness":stationary_floor.admit_floor(
                floor_line,pcm,list(map(int,pause_rows[1].split()[2:])),
                matrix.RATE,matrix.FRAMES,eligible)}
        active=active_conflict.admit_capture(active_rows,pause,receipt[0][0][2],
                                             list(map(int,pause_rows[1].split()[2:])),pcm)
        if role_rows is not None:
            role=roles.admit(role_rows,pause,receipt[0][0][2],list(map(int,pause_rows[1].split()[2:])),active_rows)
    elif role_rows is not None:
        raise ValueError("role comparison requires original pause receipt")
    views={}
    clock=None
    if late_rows is not None and not role_context_expected:
        clock=list(map(int,pause_rows[1].split()[2:]))
    frames=composition.admit_spectral_frames(frame_rows,receipt[0][0][2],active,active_rows,
                                              frames=matrix.FRAMES,preview_clock=clock,views=views)
    # Label-free composition happens before any matrix outcome evaluation.
    composed=None if role_context_expected else composition.compose(
        receipt,profile,actual,transition_witness,observed,terminal,pause=pause,active=active)
    if late_rows is not None and not role_context_expected:
        if partial not in ("BASE_PARTIAL 0","BASE_PARTIAL 1") or (
                partial=="BASE_PARTIAL 1" and receipt[0][0][0] is not None):
            raise ValueError("missing or inconsistent preview baseline state")
        # Replay the exact product path before applying any reference labels.
        expected_preview=composition.density_transition(
            receipt[0][0][2],transition_witness,composed["p4p6_grid"],
            rate=matrix.RATE,frames=matrix.FRAMES)["decision"]
        expected_preview=composition.pause_octave_guard(expected_preview,composed)
        expected_preview=composition.pause_consensus(expected_preview,receipt,pause,composed,
            partial=="BASE_PARTIAL 1",frames,views,matrix.RATE,matrix.FRAMES)
        expected_preview=composition.contextual_grid_recovery(expected_preview,receipt,pause,composed,
            partial=="BASE_PARTIAL 1",frames,views,matrix.RATE,matrix.FRAMES,active_rows,pcm)
        expected_preview=composition.syncopated_clock(expected_preview,receipt,trial,pause,
            partial=="BASE_PARTIAL 1",frames,views,matrix.RATE,matrix.FRAMES,pcm)
        expected_preview=composition.preview_conflicts(expected_preview,profile,pause,active,
            receipt[0][0][2],frames,active_rows,matrix.RATE,matrix.FRAMES)
        expected_preview=composition.band_conflict(expected_preview,receipt[0][0][2],frames,
            views,matrix.RATE,matrix.FRAMES,active_rows if active["active_regions"] else None)
        expected_preview=composition.promoted_layer_conflict(expected_preview,receipt[0][0][2],frames,
            views,matrix.RATE,matrix.FRAMES,pcm)
        expected_preview=composition.guard_phrases(expected_preview,receipt[0][0][2],frames,
            views,matrix.RATE,matrix.FRAMES)
        expected_preview=composition.restart_guard(expected_preview,receipt[0][0][2],views,matrix.RATE)
        composition.verify_preview(preview,expected_preview)
        from v3_event_ledger import verify_pair, audit_roles
        terminal_pair = verify_pair(pair_line, expected_preview, receipt[1][3])
        # Read-only counterfactual; never fed back into the terminal composition.
        alternatives = []
        bass = composition.bass_trial(receipt[0][0][2], frames, views[1], matrix.RATE, matrix.FRAMES,
                                      alternatives=alternatives)
        if bass and bass["proposed"] and expected_preview["bpm"] is None:
            bass['clock'] = composition.clock_provenance(receipt[0][0][2], frames, tuple(bass['source']), matrix.RATE, matrix.FRAMES, detailed=True)
            from v3_event_ledger import ledger_roles, event_profile
            ledger = ledger_roles(tuple(bass["source"]), bass["bpm"], bass["clock"],
                                  frames, views, matrix.RATE, matrix.FRAMES)
            bass["profile"] = event_profile(ledger)
            bass['agreement'] = []
            bass['short'] = []
            bass["contrast"] = composition.role_spectrum(pcm, frames[tuple(bass["source"])],
                                                        matrix.RATE, bass["bpm"], agreement=bass["agreement"], short=bass["short"])
            bass["bound"] = composition.witness_phase_audit(
                frames[tuple(bass["source"])], matrix.RATE*60/bass["bpm"], matrix.FRAMES,
                matrix.RATE, bass["clock"], frames, views[1], bass["short"])
            bass["guards"] = composition.bass_guards(
                bass, receipt, frames, views, matrix.RATE, matrix.FRAMES, pcm)
    elif preview is not None or partial is not None:
        raise ValueError("unexpected preview arm")
    density=None
    spectral=None
    if composed is not None:
        prior=composed["pause_correction"] or composed["p4p6_grid"]
        density=composition.density_transition(receipt[0][0][2],transition_witness,prior,
                                               rate=matrix.RATE,frames=matrix.FRAMES)
        if active is not None:
            spectral=composition.spectral_layer_veto(receipt[0][0][2],active,density["decision"],
                                                      frames=frames,rate=matrix.RATE)
    row=evaluate_strict(case,receipt)
    if late is not None:
        row["late_trial"]=late_trial.score_case(case,late,receipt[0][0][2])
    if pause is not None:
        row["pause_trial"]=pause_trial.score_case(case,pause,receipt[0][0][2])
        row["active_conflict"]=active
        if role is not None:
            row["role_guard"]=role
    row["pcm_sha256"]=hashlib.sha256(pcm).hexdigest()
    section=evaluate_section(case,receipt,row,actual)
    transition=evaluate_transition(case,receipt,section,transition_witness,observed)
    result=conflicts.evaluate(case,receipt,trial,transition)
    base=receipt[0][0]
    outcome=matrix.outcome(case,(terminal["bpm"],"grid_terminal_trial" if terminal["route"]=="promote" else base[1],base[2]))
    if preview is not None:
        if floor is None:
            raise ValueError("missing stationary floor replay")
        result["stationary_floor"]=floor
        result["terminal_pair"] = terminal_pair
        grid_source = expected_preview["source"]
        if grid_source is None and terminal_pair is None and bass and bass["proposed"]:
            grid_source = bass["source"]
        if grid_source is not None and frames[tuple(grid_source)]:
            result["transfer_origin"] = frames[tuple(grid_source)][0]
        result["role_transfer"] = audit_roles(
            pcm, expected_preview, terminal_pair, bass, frames, matrix.RATE, stability=result.setdefault("beat_stability", []),
            decay=result.setdefault("decay_stability", []), level=result.setdefault("level_stability", []))
        from v3_event_ledger import residual_trains
        grid = expected_preview if expected_preview["source"] is not None else bass
        from time import thread_time_ns
        from v3_event_ledger import check_residual_cost
        start_cost = thread_time_ns()
        result["residual_trains"] = (residual_trains(
            views[4],result.get("transfer_origin"),grid["bpm"],matrix.RATE,matrix.FRAMES)
            if grid else None)
        if result["residual_trains"] is not None:
            baseline_ns = thread_time_ns()-start_cost
            indexed_ns = check_residual_cost(views[4],result["transfer_origin"],grid["bpm"],
                matrix.RATE,matrix.FRAMES,result["residual_trains"])
            result["residual_cost"] = (baseline_ns,indexed_ns)
        from v3_event_ledger import compound_cycles
        result["compound_cycles"] = None
        if result.get("transfer_origin") is not None:
            args = views[4],result["transfer_origin"],grid["bpm"],matrix.RATE,matrix.FRAMES
            first = bool(int(row["pcm_sha256"][-1], 16) & 1)
            costs, evidence = {}, {}
            for bounded in (first, not first, not first, first):
                started = thread_time_ns()
                evidence[bounded] = compound_cycles(*args, bounded=bounded)
                costs[bounded] = costs.get(bounded, 0) + (thread_time_ns() - started)
                if len(evidence) == 2 and evidence[False] != evidence[True]:
                    raise ValueError("crossover mismatch")
            if evidence[False] != evidence[True]:
                raise ValueError("bounded cycle mismatch")
            print("V3_BOUND_COST", int(first), costs[False], costs[True])
            result["compound_cycles"] = evidence[False]
        # Shadow only: a withheld bass measurement is not a release proposal.
        # Keep the original grid and all terminal decisions untouched.
        shadow = result["compound_cycles"]
        source = "primary" if shadow is not None else "absent"
        if shadow is None and bass and bass.get("source") is not None and bass.get("bpm"):
            anchors = frames.get(tuple(bass["source"]), ())
            if anchors and bass["bpm"] > 0:
                source = "pair_bass" if terminal_pair is not None else "withheld_bass"
                shadow = compound_cycles(views[4], anchors[0], bass["bpm"],
                                         matrix.RATE, matrix.FRAMES)
        rival_cycles = None
        if alternatives and (shadow is None or shadow[0] < 2):
            support, value, key = alternatives[0]
            if frames[key] and value > 0:
                rival_cycles = compound_cycles(views[4], frames[key][0], value,
                                                matrix.RATE, matrix.FRAMES)
        result["grid_audit"] = (source, shadow, rival_cycles)
        result["shadow_probe_state"] = (
            "no_raw" if not bass else "proposed" if bass["proposed"] else
            "low_support" if bass["support"] < .8 else "close_rival")
        if bass and bass["proposed"]:
            result['shadow_clock'] = bass.get('clock')
            result['shadow_profile'] = bass.get('profile')
            result['shadow_contrast'] = bass.get('contrast')
            result['shadow_agreement'] = bass.get('agreement')
            result['shadow_short'] = bass.get('short')
            result['shadow_bound'] = bass.get('bound')
            result['shadow_bass_guards'] = bass.get('guards')
            result["shadow_bass_outcome"] = matrix.outcome(case, (
                bass["bpm"], "shadow_bass", base[2]))["result"]
        # Counterfactual only. Never read a reference, case id or outcome.
        verdict = "ineligible"
        if (expected_preview["bpm"] is None and terminal_pair is None
                and bass and bass["proposed"] and bass.get("guards")):
            _, independent, subdivision, attacks = bass["guards"]
            trains = result["residual_trains"]
            if not subdivision or not attacks:
                verdict = "weak"
            elif trains is None or shadow is None or source != "primary":
                verdict = "missing"
            elif any(train[2] >= 2 for train in trains[1:]):
                verdict = "repeated"
            elif any(c and c[0] >= 2 for c in (shadow, rival_cycles)):
                verdict = "compound"
            else:
                verdict = "contrast" if independent else "uncontested"
        result["contrast_trial"] = verdict
        result["verified_preview"]={**expected_preview,"outcome":matrix.outcome(case,(
            expected_preview["bpm"],expected_preview["route"],base[2]))["result"]}
    result["terminal_grid"]={**terminal,"before":row["baseline"]["result"],"after":outcome["result"]}
    if composed is not None:
        for name in ("baseline","p4p6","p4p6_grid","pause_correction"):
            d=composed[name]
            if d is not None:
                d["outcome"]=matrix.outcome(case,(d["bpm"],d["route"],base[2]))["result"]
        if (composed["baseline"]["bpm"]!=base[0] or
            composed["p4p6"]["bpm"]!=transition["after"]["bpm"] or
            composed["p4p6"]["outcome"]!=transition["after"]["result"]):
            raise ValueError("composition disagrees with original P4/P6 ledger")
        result["terminal_composition"]=composed
        decision=density["decision"]
        decision["outcome"]=matrix.outcome(case,(decision["bpm"],decision["route"],base[2]))["result"]
        result["density_transition_trial"]=density
        if spectral is not None:
            decision=spectral["decision"]
            decision["outcome"]=matrix.outcome(case,(decision["bpm"],decision["route"],base[2]))["result"]
            result["spectral_layer_trial"]=spectral
    return row,profile,section,transition,fates.evaluate(case,receipt,trace,row["pcm_sha256"],transition["after"]["result"]),result

def run_case(binary,case,render_pcm=None):
    return analyze_pcm(binary,(render_pcm or matrix.render)(case),case)

class FixtureStore:
    """One temporary directory per corpus and compiler. Never cache decisions."""
    def __init__(self, path, render):
        self.path = path
        path.mkdir()
        self.render = render
        self.digests = {}

    def file(self, case):
        return self.path / hashlib.sha256(json.dumps(case).encode()).hexdigest()

    def create(self, case):
        pcm = self.render(case)
        if len(pcm) != matrix.FRAMES*2:
            raise ValueError("fixture PCM extent")
        with self.file(case).open("xb") as stream:
            stream.write(pcm)
        self.digests[case] = hashlib.sha256(pcm).digest()
        return pcm

    def read(self, case):
        expected = self.digests[case]
        pcm = self.file(case).read_bytes()
        if hashlib.sha256(pcm).digest() != expected:
            raise ValueError("fixture PCM digest mismatch")
        return pcm


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx",default="g++")
    p.add_argument("--jobs",type=int,choices=(1,2,3,4),default=2)
    p.add_argument("--frontend-trial",action="store_true",help="separate A0/R01/R02/A1 research comparison")
    options=p.parse_args()
    expected=matrix.cases()
    with tempfile.TemporaryDirectory(prefix="st-v3-pulse-") as work:
        binary=Path(work)/"analyzer"
        subprocess.run([options.cxx,"-std=c++17","-O2","-Wall","-Wextra","-Wpedantic","-Werror",
                        str(ROOT/"music_pulse_analyzer.cpp"),"-o",str(binary)],check=True,timeout=300)
        original = FixtureStore(Path(work)/"original", matrix.render) if options.frontend_trial else None
        stress = FixtureStore(Path(work)/"stress", prospective.render) if options.frontend_trial else None
        render = original.create if original else matrix.render
        started=perf_counter()
        with ThreadPoolExecutor(max_workers=options.jobs) as pool:
            captures=list(pool.map(lambda c:run_case(binary,c,render),expected))
        prospective_captures=prospective.evaluate(binary,analyze_pcm,options.jobs,
                                                  render_pcm=stress.create if stress else None)
        baseline_seconds=perf_counter()-started
        report_baseline(captures,prospective_captures,expected)
        if options.frontend_trial:
            import music_frontend_trial as frontend
            print("V3_FIXTURE_STORE", len(original.digests), len(stress.digests),
                  "baseline_seconds", round(baseline_seconds, 2), flush=True)
            frontend.run(options.cxx,options.jobs,captures,prospective_captures,baseline_seconds,
                         analyze_pcm, original.read, stress.read)

def report_baseline(captures,prospective_captures,expected):
    """Retained exact P11a gates; no CLI state or research-arm dispatch."""
    prospective_rows=[row for row,_,_,_ in prospective_captures]
    rows=[row for row,_,_,_,_,_ in captures]
    if [r["case_id"] for r in rows]!=[c[0] for c in expected]:
        raise ValueError("matrix coverage")
    digest=hashlib.sha256("\n".join(r["pcm_sha256"] for r in rows).encode("ascii")).hexdigest()
    if digest!=metric.BASELINE_PCM:
        raise ValueError("baseline PCM manifest drift")
    # Exact same qualified terminal and nonterminal results from both earlier
    # compiler logs. Temporary consolidation regression, not an accuracy target.
    row_digest=hashlib.sha256("\n".join(json.dumps(r,sort_keys=True,allow_nan=False) for r in rows).encode("ascii")).hexdigest()
    if row_digest!="9ef15e85f1faa6c9f15ebcdb5a1ff715f9192bce7180f75fde29a4f04f225a60":
        raise ValueError("consolidation changed measured outcome rows: "+row_digest)
    diagnostics=[]
    for row,profile,_,_,_,_ in captures:
        if profile is not None:
            diagnostics.append(dict(profile,case_id=row["case_id"],family=row["family"],
                                    pcm_sha256=row["pcm_sha256"],baseline=row["baseline"]))
    if len(diagnostics)!=sum(r["baseline"]["bpm"] is not None for r in rows):
        raise ValueError("section profile coverage")
    profile_digest=hashlib.sha256("\n".join(json.dumps(r,sort_keys=True,allow_nan=False) for r in diagnostics).encode("ascii")).hexdigest()
    if profile_digest!="d1cc2e5ab09620a488c01a8ac5589ed8b622256a1374d58297395ced73d22f89":
        raise ValueError("original section profiles drift")
    section_rows=[item for _,_,item,_,_,_ in captures]
    section_digest=hashlib.sha256("\n".join(json.dumps(r,sort_keys=True,allow_nan=False) for r in section_rows).encode("ascii")).hexdigest()
    if section_digest!="516a00a6131c44ace7988ad5757642c6a61e80397ac8719cb48a1606ed2883c0":
        raise ValueError("qualified P4 comparison drift")
    section_counts=defaultdict(Counter)
    for item in section_rows:
        a,b=item["before"]["result"],item["after"]["result"]
        c=section_counts[item["family"]]
        c["cases"]+=1
        c["before_"+a]+=1
        c["after_"+b]+=1
        c["changes"]+=int(item["source"] is not None)
        c["new_correct"]+=int(a!="correct" and b=="correct")
        c["lost_correct"]+=int(a=="correct" and b!="correct")
        wrong=lambda s:s.startswith("wrong_") or s=="non_scalar_accept"
        c["new_wrong"]+=int(not wrong(a) and wrong(b))
        c["removed_wrong"]+=int(wrong(a) and not wrong(b))
        if item["source"] is not None:
            print(json.dumps({"schema":"v3_music_section_research_row_v1",**item},sort_keys=True,allow_nan=False))
    print(json.dumps({"schema":"v3_music_section_research_v1","cases":len(section_rows),
                      "by_family":{k:dict(v) for k,v in section_counts.items()},
                      "result_rows_sha256":section_digest,
                      "pcm_manifest_sha256":digest,"profile_sha256":profile_digest,
                      "product_change":"NONE","native":"NOT_RUN","acceptance":"NOT_ATTESTED"},sort_keys=True,allow_nan=False))
    prospective_report=prospective.summarize(prospective_rows,{r["pcm_sha256"] for r in rows})
    if (prospective_report["pcm_manifest_sha256"]!="357d2b8d1336c7537340b43519f3f83ccb4cef3629eb7c190f7a0cb28bcce494" or
        prospective_report["result_rows_sha256"]!="1e72682383d10803e0eb6fa26020d4897c200f502584a49d304897d30accf6a7"):
        raise ValueError("qualified P5 corpus or comparison drift")
    original_transitions=[item for _,_,_,item,_,_ in captures]
    prospective_transitions=[item for _,item,_,_ in prospective_captures]
    summarize_transitions("original",original_transitions,section_rows)
    summarize_transitions("prospective",prospective_transitions,prospective_rows)
    fates.summarize("original",[item for _,_,_,_,item,_ in captures],original_transitions)
    fates.summarize("prospective",[item for _,_,item,_ in prospective_captures],prospective_transitions)
    conflicts.summarize("original",[item for _,_,_,_,_,item in captures],original_transitions)
    conflicts.summarize("prospective",[item for _,_,_,item in prospective_captures],prospective_transitions)
    summarize_terminal_grid("A0","original",[item for _,_,_,_,_,item in captures])
    summarize_terminal_grid("A0","prospective",[item for _,_,_,item in prospective_captures])
    composition.summarize("A0","original",[item for _,_,_,_,_,item in captures])
    composition.summarize("A0","prospective",[item for _,_,_,item in prospective_captures])
    composition.summarize_density("A0","original",[item for _,_,_,_,_,item in captures])
    composition.summarize_density("A0","prospective",[item for _,_,_,item in prospective_captures])
    for item in prospective_rows:
        print(json.dumps({"schema":"v3_music_prospective_stress_row_v1",**item},sort_keys=True,allow_nan=False))
    print(json.dumps(prospective_report,sort_keys=True,allow_nan=False))
    for item in diagnostics:
        print(json.dumps({"schema":"v3_music_section_profile_row_v1",**item},sort_keys=True,allow_nan=False))
    print(json.dumps({"schema":"v3_music_section_profile_v1","selected_cases":len(diagnostics),
                      "with_octave_alternative":sum(len(r["candidates"])>1 for r in diagnostics),
                      "octave_errors":sum(r["baseline"]["octave_error"] for r in diagnostics),
                      "profile_sha256":profile_digest,
                      "pcm_manifest_sha256":digest,"product_change":"NONE","native":"NOT_RUN",
                      "acceptance":"NOT_ATTESTED"},sort_keys=True,allow_nan=False))
    terminal=[dict(r["baseline"],pcm_sha256=r["pcm_sha256"]) for r in rows]
    terminal_report=matrix.summarize(terminal,expected)
    metric_counts=defaultdict(Counter)
    for row in rows:
        c=metric_counts[row["family"]]
        b,r=row["baseline"]["result"],row["research"]["result"]
        c["cases"]+=1
        c["baseline_"+b]+=1
        c["research_"+r]+=1
        c["preferences"]+=int(row["preference_source"] is not None)
        c["new_correct"]+=int(b!="correct" and r=="correct")
        c["new_wrong"]+=int(not b.startswith("wrong_") and r.startswith("wrong_"))
    # All three reports share one original analysis per case; existing
    # standalone programs remain available for focused verification.
    print(json.dumps({"schema":"v3_public_music_matrix_v1","scope":"FULL_PORTABLE_DEVELOPMENT",
                      "cases":len(rows),"pcm_manifest_sha256":digest,"by_family":terminal_report,
                      "native":"NOT_RUN","legacy":"NOT_RUN","musical_acceptance":"NOT_ATTESTED"},sort_keys=True,allow_nan=False))
    print(json.dumps({"schema":"v3_music_metric_phase_research_v1","cases":len(rows),
                      "by_family":{k:dict(v) for k,v in metric_counts.items()},
                      "pcm_manifest_sha256":digest,"product_change":"NONE",
                      "native":"NOT_RUN","legacy":"NOT_RUN","acceptance":"NOT_ATTESTED"},sort_keys=True,allow_nan=False))
    counts=defaultdict(Counter)
    for row in rows:
        c=counts[row["family"]]
        a,b=row["research"]["result"],row["pulse_research"]["result"]
        c["cases"]+=1
        c["metric_"+a]+=1
        c["pulse_"+b]+=1
        c["new_correct"]+=int(a!="correct" and b=="correct")
        c["new_wrong"]+=int(not a.startswith("wrong_") and b.startswith("wrong_"))
        c["new_non_scalar_accept"]+=int(a=="non_scalar_hold" and b=="non_scalar_accept")
        c["preferences"]+=int(row["pulse_source"] is not None)
        c["unresolved_layers"]+=int(row["unresolved_layers"])
        if row["layer_outcome"] is not None:
            c[row["layer_outcome"]]+=1
        strict=row["strict_pulse_research"]["result"]
        c["strict_"+strict]+=1
        c["strict_new_correct"]+=int(a!="correct" and strict=="correct")
        c["strict_new_wrong"]+=int(not a.startswith("wrong_") and strict.startswith("wrong_"))
        c["strict_new_non_scalar_accept"]+=int(a=="non_scalar_hold" and strict=="non_scalar_accept")
        c["strict_preferences"]+=int(row["strict_pulse_source"] is not None)
        if row["strict_layer_outcome"] is not None:
            c["strict_"+row["strict_layer_outcome"]]+=1
        print(json.dumps(row,sort_keys=True,allow_nan=False))
    print(json.dumps({"schema":"v3_music_pulse_layer_research_v1","cases":len(rows),"result_rows_sha256":row_digest,
                      "by_family":{k:dict(v) for k,v in counts.items()},
                      "pcm_manifest_sha256":digest,"product_change":"NONE",
                      "native":"NOT_RUN","legacy":"NOT_RUN","acceptance":"NOT_ATTESTED"},
                     sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
