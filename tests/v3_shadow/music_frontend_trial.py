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
import music_late_trial as late_trial
import music_pause_trial as pause_trial
import music_pause_conflict as active_conflict
import music_role_context as roles
import music_role_controls as role_controls
from functools import partial

ROOT=Path(__file__).resolve().parent
ARMS=(("R01",("ST3_TRIAL_PHASE",)),("R02",("ST3_TRIAL_ONSETS",)),
      ("A1",("ST3_TRIAL_PHASE","ST3_TRIAL_ONSETS")),
      ("R03_ROLE_CONTEXT",("ST3_TRIAL_PHASE","ST3_TRIAL_ROLE_CONTEXT")))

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

def summarize(arm,baseline,rows,seconds,*,reference_arm="A0"):
    if reference_arm not in ("A0","R01") or (reference_arm=="R01")!=(arm=="R03_ROLE_CONTEXT_VS_R01"):
        raise ValueError("front-end comparison reference arm")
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
            "reference_arm":reference_arm,
            "paired_vs_"+reference_arm:{k:dict(v) for k,v in paired.items()},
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


def structure_rows(arm,original,stress,projected):
    """Additive pair audit; retain the frozen A0/P4/P6 score-row contract.

    Original native-style parser has already resolved each strict source
    against that arm's actual global board. Do not equate IDs across arms.
    Prospective v1 reports scored pairs only for dual_layer; account for
    every emitted pair here, including unexpected pairs outside that class.
    """
    if arm not in ("A0",*(name for name,_ in ARMS)):
        raise ValueError("structure unknown capture arm")
    if len(original)!=1000 or len(stress)!=300 or len(projected)!=1300:
        raise ValueError("structure exact cohort extent")
    captures=[x[0] for x in original]+[x[0] for x in stress]
    rows=[]
    for i,(row,p) in enumerate(zip(captures,projected)):
        if (row["case_id"],row["family"],row["pcm_sha256"])!=(p["id"],p["family"],p["pcm"]):
            raise ValueError("structure capture identity")
        kind=p["kind"] if i<1000 else (
            "pair_reference" if p["family"]=="dual_layer" else p["kind"])
        sources=row["strict_layer_sources"]
        observed=row["strict_layer_outcome"] if i<1000 else row["strict_pair"]
        if sources is None:
            if observed is not None:
                raise ValueError("structure outcome without source")
            status="missing_pair" if kind=="pair_reference" else "no_pair"
        else:
            if (not isinstance(sources,list) or len(sources)!=2 or
                    any(not isinstance(s,list) or len(s)!=3 or
                        any(type(k) is not int for k in s) or s[0]!=4 or
                        s[1]!=32769 or s[2]<=0 for s in sources) or sources[0]==sources[1]):
                raise ValueError("structure exact pair source")
            if kind=="pair_reference":
                if observed not in ("correct_pair","unexpected_pair"):
                    raise ValueError("structure pair reference outcome missing")
                status=observed
            else:
                if observed not in (None,"unexpected_pair") or (i<1000 and observed!="unexpected_pair"):
                    raise ValueError("structure unexpected pair mislabeled")
                # The prospective historical score omitted non-dual pairs.
                # This is downstream classification, never an engine input.
                status="unexpected_pair"
        rows.append({"id":p["id"],"family":p["family"],"kind":kind,"pcm":p["pcm"],
                     "terminal":p["terminal"],"p4p6":p["p4p6"],
                     "pair_sources":sources,"pair_status":status,
                     "source_arm":arm if sources is not None else None})
    return rows

def paired_structure_identity(baseline,rows):
    keys=("id","family","kind","pcm")
    if len(baseline)!=1300 or len(rows)!=1300 or [
            tuple(x[k] for k in keys) for x in baseline]!=[
            tuple(x[k] for k in keys) for x in rows]:
        raise ValueError("structure paired identity")
    if len({x["id"] for x in rows})!=1300 or len({x["pcm"] for x in rows})!=1300:
        raise ValueError("structure duplicate capture")

def r01_pair_only(baseline,phase):
    """Separate output role, not B1 or a single-pass DSP implementation.

    Keep both A0 scalar paths and existing A0 pair evidence unchanged.
    An otherwise absent pair may be taken from its *own* R01 capture
    only when both captures' terminal and P4/P6 scalar paths abstain.
    Neither the reference kind, pair score, nor family participates in
    the selection predicate. No candidate ID is copied onto an A0 board.
    """
    paired_structure_identity(baseline,phase)
    rows=[]
    for a,b in zip(baseline,phase):
        if a["source_arm"]!=("A0" if a["pair_sources"] is not None else None) or (
                b["source_arm"]!=("R01" if b["pair_sources"] is not None else None)):
            raise ValueError("structure foreign source arm")
        if (a["pair_sources"] is None and b["pair_sources"] is not None and
                all(x[k]["bpm"] is None for x in (a,b) for k in ("terminal","p4p6"))):
            rows.append(dict(a,pair_sources=b["pair_sources"],
                             pair_status=b["pair_status"],source_arm=b["source_arm"]))
        else:
            rows.append(dict(a))
    return rows

def r03_pair_only(baseline,phase,context):
    """Extend R01's pair-only projection with exact R03 source witnesses.

    Keep A0 terminal/P4P6 results and all incumbent A0/R01 pair objects.
    Only a missing pair may be filled from the separate R03 capture;
    every scalar path in all three captures must abstain. No reference
    label, correctness, family or matching BPM decides whether to fill.
    This is a downstream research projection, not a single-pass engine.
    """
    rows=r01_pair_only(baseline,phase)
    paired_structure_identity(baseline,context)
    for a,b,c,r in zip(baseline,phase,context,rows):
        if c["source_arm"]!=("R03_ROLE_CONTEXT" if c["pair_sources"] is not None else None):
            raise ValueError("structure foreign source arm")
        if (r["pair_sources"] is None and c["pair_sources"] is not None and
                all(x[k]["bpm"] is None for x in (a,b,c) for k in ("terminal","p4p6"))):
            r.update(pair_sources=c["pair_sources"],pair_status=c["pair_status"],
                     source_arm=c["source_arm"])
    return rows

def summarize_structure(arm,baseline,rows,*,reference_arm="A0"):
    if reference_arm not in ("A0","R01") or (reference_arm=="R01")!=(arm=="R03_ROLE_CONTEXT_VS_R01"):
        raise ValueError("structure comparison reference arm")
    paired_structure_identity(baseline,rows)
    counts=defaultdict(Counter)
    paired=defaultdict(Counter)
    for a,b in zip(baseline,rows):
        cohort="original" if b["id"].startswith("m1_") else "prospective"
        group=cohort+"/"+b["kind"]
        for label in (group,group+"/"+b["family"]):
            c=counts[label];t=paired[label]
            c["cases"]+=1
            c[b["pair_status"]]+=1
            t[a["pair_status"]+"_to_"+b["pair_status"]]+=1
            if b["pair_sources"] is not None:
                c["source_"+b["source_arm"]]+=1
                c["pair_with_scalar"]+=int(any(b[k]["bpm"] is not None for k in ("terminal","p4p6")))
    expected={"original/scalar":600,"original/pair_reference":200,"original/non_scalar":200,
              "prospective/scalar":180,"prospective/pair_reference":30,"prospective/non_scalar":90}
    if any(counts[k]["cases"]!=n for k,n in expected.items()):
        raise ValueError("structure denominator mismatch")
    if arm in ("R01_PAIR_ONLY","R03_PAIR_ONLY") and any(a[k]!=b[k] for a,b in zip(baseline,rows) for k in ("terminal","p4p6")):
        raise ValueError("structure scalar projection drift")
    # Preserve case-level changed-source witnesses without relabeling them
    # as a single capture. Only public, deterministic synthetic inputs.
    for a,b in zip(baseline,rows):
        if (b["pair_status"]=="unexpected_pair" or
                (arm in ("R01_PAIR_ONLY","R03_PAIR_ONLY") and b["source_arm"] in ("R01","R03_ROLE_CONTEXT"))):
            print(json.dumps({"schema":"v3_frontend_structure_role_witness_v1",
                              "arm":arm,"id":b["id"],"family":b["family"],
                              "pcm":b["pcm"],"pair_status":b["pair_status"],
                              "pair_sources":b["pair_sources"],"source_arm":b["source_arm"],
                              "baseline_pair_status":a["pair_status"]},
                             sort_keys=True,allow_nan=False))
    digest=hashlib.sha256("\n".join(json.dumps(x,sort_keys=True,allow_nan=False)
                                    for x in rows).encode("ascii")).hexdigest()
    report={"schema":"v3_frontend_structure_roles_v1","arm":arm,"cases":len(rows),
            "counts":{k:dict(v) for k,v in counts.items()},
            "reference_arm":reference_arm,
            "paired_vs_"+reference_arm:{k:dict(v) for k,v in paired.items()},
            "pcm_manifest_sha256":hashlib.sha256("\n".join(x["pcm"] for x in rows).encode("ascii")).hexdigest(),
            "result_sha256":digest,"capture_scope":"separate_source_boards_same_pcm",
            "timing_scope":"projection_only_not_single_pass_DSP",
            "native":"NOT_RUN","blind_holdout":"NO","product_change":"NONE",
            "acceptance":"NOT_ATTESTED"}
    print(json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    return report

def strict_pause_layer_controls(binary, analyze_pcm):
    """Negative decoded-PCM controls for strict interrupted-grid recovery.

    The secondary layer is independently timed, not part of the clean
    case's intended subdivision. These fixtures were held by the parent;
    a superficially complete attack grid must not promote them.
    """
    from array import array
    import random
    import sys
    cases = {c[0]: c for c in matrix.cases()}
    controls = (
        ("smooth", "m1_0556", 1.5, 0., .18),
        ("smooth", "m1_0556", 1.5, .25, .32),
        ("smooth", "m1_0558", 1.5, 0., .18),
        ("smooth", "m1_0558", 1.5, .25, .18),
        ("short", "m1_0556", 1.5, 0., .18),
        ("short", "m1_0556", 1.5, .5, .32),
        ("short", "m1_0558", 2.5, 0., .18),
        ("noise", "m1_0556", 2.5, .5, .18),
        ("noise", "m1_0558", 2.5, 0., .18),
    )
    from collections import Counter
    risk = Counter()
    for shape, cid, ratio, phase, gain in controls:
        case = cases[cid]
        pcm = array("h")
        original_pcm = matrix.render(case)
        pcm.frombytes(original_pcm)
        if sys.byteorder != "little":
            pcm.byteswap()
        rng = random.Random(3232)
        period = 60. / case[2]
        t = .12 + case[3] * .013 + period * phase
        length = 720 if shape == "smooth" else 480
        while t < 24:
            if not 8 <= t < 12:
                start = round(t * matrix.RATE)
                for j in range(min(length, matrix.FRAMES - start)):
                    u = j / length
                    envelope = math.sin(math.pi * u)**2 if shape == "smooth" else math.exp(-5*u)
                    tone = (rng.uniform(-1, 1) if shape == "noise" else
                            .75*math.sin(2*math.pi*2200*j/matrix.RATE) +
                            .25*math.sin(2*math.pi*835*j/matrix.RATE))
                    pcm[start+j] = round(max(-32768, min(32767, pcm[start+j]+32767*gain*envelope*tone)))
            t += period * ratio
        # Diagnostic only: known injection grid, never passed to the selector.
        # Compare upper-band energy against same-role neighbours separately
        # on each side of the break, including the unmodified control.
        from statistics import median
        clean = array("h")
        clean.frombytes(original_pcm)
        if sys.byteorder != "little":
            clean.byteswap()

        def contrast(audio, start):
            def energy(i):
                return sum((audio[j]-2*audio[j-1]+audio[j-2])**2
                           for j in range(i+2, i+length))
            step = round(period*matrix.RATE)
            return energy(start)/max(1, (energy(start-step)+energy(start+step))/2)

        for lo, hi in ((0, 8), (12, 24)):
            for parity in (0, 1):
                times = [.12 + case[3]*.013 + period*(phase+k*ratio)
                         for k in range(parity, 1+int(24/(period*ratio)), 2)]
                starts = [round(t*matrix.RATE) for t in times
                          if lo+period < t < hi-period-length/matrix.RATE]
                if starts:
                    print("V3_ROLE_CONTRAST", shape, cid, ratio, phase, gain, lo, parity,
                          len(starts), *(round(median(contrast(a, i) for i in starts), 3)
                                         for a in (clean, pcm)))
        if sys.byteorder != "little":
            pcm.byteswap()
        result = subprocess.run([str(binary)], input=pcm.tobytes(), capture_output=True,
                                check=True, timeout=90)
        lines = [line for line in result.stdout.splitlines() if line.startswith(b"PREVIEW ")]
        if result.stderr or lines != [b"PREVIEW base HOLD"]:
            raise ValueError(f"strict pause independent layer promoted: {shape}, {cid}, {ratio}, {phase}, {gain}, {lines}")
        # Observe rather than alter the detector. The synthetic timing is
        # used exclusively here after inference to label masked attacks.
        from unittest.mock import patch
        import music_terminal_composition as comp
        trace = []
        detector = comp.recurring_tonal_tail
        with patch.object(comp, "recurring_tonal_tail",
                          side_effect=lambda *args: detector(*args, trace=trace)):
            probe = analyze_pcm(binary, pcm.tobytes(), case)[-1]
        print("V3_TRANSFER_MIX", cid, shape, ratio, phase, gain, probe["role_transfer"])
        flags = probe.get("shadow_bass_guards")
        if flags and not flags[3]:
            for n, late, onset, score, lag, power, floor in trace:
                origin = .12 + case[3]*.013 + period*phase
                tick = round((onset/matrix.RATE-origin)/(period*ratio))
                expected = round((origin+tick*period*ratio)*matrix.RATE)
                print("V3_TAIL_TRACE", shape, cid, n, late, onset-expected,
                      score, lag, power, floor)
        from music_terminal_composition import clock_class
        print('V3_MIXED_CLOCK', shape, ratio, phase, gain, clock_class(probe.get('shadow_clock') or []))
        print('V3_BOUND_MIXED', shape, cid, ratio, phase, gain, probe.get('shadow_bound'))
        print('V3_SHORT_MIXED', shape, cid, ratio, phase, gain, probe.get('shadow_short'))
        print('V3_MIXED_DELTA', shape, cid, ratio, phase, gain, probe.get('shadow_agreement'))
        print("V3_MIXED_ROLE", shape, ratio, phase, gain, flags)
        risk["".join(str(int(v)) for v in flags) if flags else "abstain"] += 1
    print("V3_MIXED_BASS_SHADOW", sorted(risk.items()))
    print(f"STRICT_PAUSE_LAYER_CONTROLS {len(controls)}/{len(controls)} PASS")


def pair_disposition(row):
    decision = row["verified_preview"]
    state = row["shadow_probe_state"]
    flags = row.get("shadow_bass_guards")
    if decision["bpm"] is not None:
        kind = "scalar"
    elif row["terminal_pair"] is not None:
        kind = "layers"
    else:
        kind = "hold"
        if (state == "proposed") != (flags is not None):
            raise ValueError("incomplete held proposal evidence")
    return (kind, decision["route"], state, decision["bpm"])


# Public synthetic held cases from native run 50769774073. Test scope only.
FOCUS = frozenset("m1_%04d" % i for i in (
    207,225,269,500,503,544,548,555,570,573,577,584,585,588,592,595,596,599))


def matched_summary(records):
    """Report only after inference. Count sources separately from correlated variants."""
    expected = {(cid,r,p,t) for cid in FOCUS for r in (1.5,2.5)
                for p in (0.,.5) for t in ("soft_pair","moving_pair")}
    if set(records) != expected:
        raise ValueError("unpaired timing inventory")
    strata = Counter()
    for cid in sorted(FOCUS):
        counts = Counter()
        changes = Counter()
        errors = [[],[]]
        for key in sorted(k for k in records if k[0] == cid):
            family, bpm, clean, regular, irregular = records[key]
            if clean[0] != "hold":
                raise ValueError("focus baseline changed: requalify paired cohort")
            counts[regular[0],irregular[0]] += 1
            changes[regular[1],irregular[1]] += 1
            strata[family,clean[1],regular[0],irregular[0]] += 1
            for values,decision in zip(errors,(regular,irregular)):
                value = decision[3]
                if (decision[0]=="scalar") != (value is not None):
                    raise ValueError("inconsistent scalar receipt")
                if value is not None:
                    if not math.isfinite(value):
                        raise ValueError("nonfinite scalar")
                    values.append(abs(value-bpm))
        print("V3_TIMING_DELTA", cid, sorted(counts.items()), sorted(changes.items()),
              [(len(v),max(v,default=None)) for v in errors])
    print("V3_TIMING_STRATA", sorted(strata.items()))
    return strata


def rotation_audit(case, context, row):
    """Post-score only. Bind expected phase to the actual measured origin."""
    from v3_event_ledger import blind_rotation
    blind = blind_rotation(row["role_transfer"])
    print("V3_BLIND_PHASE",case[0],context,blind)
    print("V3_CYCLE_PAIR",case[0],context,row.get("compound_cycles"))
    print("V3_RESIDUAL",case[0],context,row.get("residual_trains"))
    print("V3_LEVEL",case[0],context,row.get("level_stability",[]))
    print("V3_DECAY", case[0],context,row.get("decay_stability",[]))
    print("V3_DELETE_BEAT",case[0],context,row.get("beat_stability",[]))
    if context == "clean":
        return
    ratio, phase, timbre = context[-3:]
    mode = context[0] if len(context)==4 else "regular"
    record = row["role_transfer"]
    origin = row.get("transfer_origin")
    stride = round(2*ratio)
    status = "missing"
    detail = ()
    if origin is not None and record[0] in ("held","scalar"):
        period = matrix.RATE*60/case[2]
        offset = 2*((.12+case[3]*.013)*matrix.RATE-origin)/period+2*phase
        target = round(offset) % stride
        values = {p:(x,y) for s,p,x,y in record[3] if s==stride}
        if abs(record[2]-case[2]) > matrix.TOLERANCE:
            status = "other_grid"
        elif abs(offset-round(offset)) > .08:
            status = "unaligned"
        elif len(values)==stride:
            print("V3_BLIND_CHECK",case[0],mode,ratio,phase,timbre,blind[0],
                  blind[2]==(stride,target),blind[3],blind[4])
            cross,same = values[target]
            rival = max(v[0] for k,v in values.items() if k!=target)
            status = ("tie" if cross==rival else "shifted" if cross<rival else
                      "nonpositive" if cross<=0 else "joint" if same>0 else "cross_only")
            detail = (target,cross,same,rival)
    print("V3_ROTATION",case[0],mode,ratio,phase,timbre,record[0],status,detail)
    return status


def paired_clock_stress(binary, analyze_pcm, originals, render_pcm):
    """Shadow only. No injected clock or clean result enters inference."""
    from array import array
    from collections import Counter
    import math
    import sys
    import random

    from music_terminal_composition import clock_class
    def signature(case, data, context):
        row = original_rows[case[0]] if context == "clean" else analyze_pcm(binary, data, case)[-1]
        disposition = pair_disposition(row)
        rotation_audit(case, context, row)
        print("V3_COMPARE_PAIR", case[0], context, row.get("contrast_trial"))
        print("V3_TRANSFER_PAIR", case[0], context, disposition, row["role_transfer"])
        flags = row.get("shadow_bass_guards")
        print('V3_BOUND_PAIR', case[0], context, flags, row.get('shadow_bound'))
        print('V3_SHORT_PAIR', case[0], context, flags, row.get('shadow_short'))
        print("V3_PAIR_DELTA", case[0], context, flags, row.get("shadow_agreement"))
        if flags == (False, True, True, False):
            print("V3_PAIR_BANK", case[0], row.get("shadow_contrast"))
        return ("".join(str(int(v)) for v in flags) if flags else "-",
                clock_class(row.get("shadow_clock") or []), row.get("shadow_profile") or "absent", disposition)
    blind = Counter()
    chord = Counter()
    additional = Counter()
    counts = Counter()
    original_rows = {r[-1]["case_id"]: r[-1] for r in originals}
    compound_seen = set()
    focus = Counter()
    records = {}
    placebo = Counter()
    seen = set()
    for case in matrix.cases():
        cid, family, tempo, variation = case
        focus_case = cid in FOCUS
        fresh = family == "breaks" and tempo in (102,132,156) and variation in (3,7)
        legacy = family == "breaks" and tempo in (92,144,168) and variation in (5,9)
        if not (focus_case or fresh or legacy):
            continue
        clean = render_pcm(case)
        if hashlib.sha256(clean).hexdigest() != original_rows[cid]["pcm_sha256"]:
            raise ValueError("unpaired clean stimulus")
        baseline, clean_role, clean_profile, before = signature(case, clean, "clean")
        if focus_case:
            # Secondary layer continues through a primary break. Timing
            # controls reuse identical bursts, including their noise samples.
            period = 60*matrix.RATE/tempo
            for phase in (0., .217):
                for noise in (False,True):
                    for shifted in (False,True):
                        buf = array("h",clean)
                        if sys.byteorder!="little":
                            buf.byteswap()
                        carrier = random.Random(901)
                        timing = random.Random(643)
                        start = (.12+variation*.013)*matrix.RATE + phase*period
                        k = 0
                        while start + (4*k/3+.28)*period + 400 < len(buf):
                            delta = timing.uniform(-.27,.27) if shifted and k else 0.
                            pos = round(start + (4*k/3+delta)*period)
                            for j in range(400):
                                wave = (carrier.uniform(-1,1) if noise else
                                        math.sin(math.tau*1043*j/matrix.RATE))
                                value = buf[pos+j]+round(8500*math.exp(-j/90)*wave)
                                buf[pos+j] = max(-32768,min(32767,value))
                            k += 1
                        if sys.byteorder!="little":
                            buf.byteswap()
                        probe = analyze_pcm(binary,buf.tobytes(),case)[-1]
                        compound_seen.add((cid,phase,noise,shifted))
                        print("V3_COMPARE_CONTROL",cid,phase,noise,shifted,probe.get("contrast_trial"))
                        print("V3_COMPOUND_CONTROL",cid,phase,noise,shifted,k,
                              pair_disposition(probe),probe["compound_cycles"],
                              probe["residual_trains"],probe.get("shadow_bass_guards"),probe["grid_audit"])
        for ratio in (1.5, 2.5):
            for phase in ((0., .125, .375, .5, .625, .875, 1.) if legacy else (0., .5)):
                timbres = ("chirp", "burst", "decaying_chord") if legacy else ()
                if (focus_case or fresh) and phase in (0., .5):
                    timbres += ("soft_pair", "moving_pair")
                for timbre in timbres:
                    dyad = timbre in ("soft_pair", "moving_pair")
                    pcm = array("h", clean)
                    if sys.byteorder != "little":
                        pcm.byteswap()
                    rng = random.Random(17791)
                    tick = .12 + variation*.013 + phase*60/tempo
                    # Exact same bursts and counts, shuffled spacing in the same
                    # active section. Do not copy or subtract the clean decision.
                    matched = focus_case and dyad
                    if matched:
                        control = array("h", pcm)
                        aligned = array("h", pcm)
                        previous = -560
                        moves = 0
                        jitter = random.Random(42017)
                        scheduled = []
                    while tick < 24:
                        if not 8 <= tick < 12:
                            pos = round(tick*matrix.RATE)
                            if matched:
                                end = round((8 if tick < 8 else 24)*matrix.RATE)
                                start = 0 if tick < 8 else 12*matrix.RATE
                                width = min(560, len(pcm)-pos)
                                offset = round(jitter.choice((-1,1))*jitter.uniform(.14,.37)*60/tempo*matrix.RATE)
                                shifted = max(start, min(end-width, pos+offset))
                                if scheduled and shifted < scheduled[-1]+560:
                                    raise ValueError("colliding control bursts")
                                # Move alternating bursts by one full beat. Keep
                                # nominal beat/offbeat role, order and section.
                                target = pos
                                if len(scheduled) % 2:
                                    step = round(60*matrix.RATE/tempo)
                                    for candidate in (pos+step,pos-step):
                                        if start <= candidate and candidate+width <= end:
                                            target = candidate
                                            moves += 1
                                            break
                                if target < previous+560:
                                    raise ValueError("colliding aligned events")
                                previous = target
                                scheduled.append(shifted)
                            for j in range(min(560, len(pcm)-pos)):
                                t = j/matrix.RATE
                                carrier = (math.sin(math.tau*(1300*t+12000*t*t))
                                           if timbre == "chirp" else rng.uniform(-1, 1))
                                if timbre == "decaying_chord":
                                    carrier = (.6*math.sin(math.tau*1560*t) +
                                               .4*math.sin(math.tau*910*t))
                                if dyad:
                                    sweep = 2500 if timbre == "moving_pair" else 0
                                    carrier = (.55*math.sin(math.tau*(1190*t+sweep*t*t)) +
                                               .45*math.sin(math.tau*1870*t))
                                addition = 7600*math.exp(-120*t)*carrier
                                if matched:
                                    shifted_value = aligned[target+j]+addition
                                    aligned[target+j] = max(-32768,min(32767,round(shifted_value)))
                                    alternate = control[shifted+j]+addition
                                    control[shifted+j] = max(-32768,min(32767,round(alternate)))
                                value = pcm[pos+j]+addition
                                pcm[pos+j] = max(-32768, min(32767, round(value)))
                        tick += ratio*60/tempo
                    if sys.byteorder != "little":
                        pcm.byteswap()
                    mixed, mixed_role, mixed_profile, after = signature(case, pcm.tobytes(), (ratio, phase, timbre))
                    if phase in (.125,.375,.625,.875):
                        print("V3_EIGHTH_PATH",cid,ratio,phase,timbre,before,after)
                    if phase in (.125,.625,.875):
                        continue
                    if mixed == "0110":
                        print("V3_PAIR_LEDGER", tempo, variation, ratio, phase, timbre,
                              baseline, clean_role, clean_profile, mixed, mixed_role, mixed_profile)
                    print("V3_CLOCK_PAIR", tempo, variation, ratio, phase, timbre,
                          baseline, clean_role, mixed, mixed_role)
                    print("V3_PAIR_PATH", cid, ratio, phase, timbre, before, after, mixed)
                    if focus_case and dyad:
                        if sys.byteorder != "little":
                            control.byteswap()
                        if not scheduled or control == pcm:
                            raise ValueError("invalid matched control")
                        _, _, _, shuffled = signature(
                            case, control.tobytes(), ("jitter", ratio, phase, timbre))
                        print("V3_MATCHED_PATH", cid, ratio, phase, timbre,
                              len(scheduled), before, after, shuffled)
                        placebo[after[0], shuffled[0], shuffled[1]] += 1
                        if sys.byteorder != "little":
                            aligned.byteswap()
                        if moves < 2 or aligned == pcm:
                            raise ValueError("missing on-grid contrast")
                        _, _, _, on_grid = signature(
                            case, aligned.tobytes(), ("on_grid", ratio, phase, timbre))
                        print("V3_ON_GRID", cid, ratio, phase, timbre, moves, after, shuffled, on_grid)
                        key = (cid, ratio, phase, timbre)
                        if key in records:
                            raise ValueError("duplicate timing control")
                        records[key] = (family, tempo, before, after, shuffled)
                        seen.add(key)
                        focus[before[0], after[0], after[2], mixed] += 1
                        if not fresh:
                            continue
                    if fresh:
                        blind[(mixed, mixed_role)] += 1
                        continue
                    if timbre == 'decaying_chord':
                        chord[(mixed, mixed_role)] += 1
                        continue
                    if phase in (.5, 1.):
                        additional[(mixed, mixed_role)] += 1
                        continue
                    counts[baseline, mixed] += 1
                    print("V3_PAIRED_CLOCK", tempo, variation, ratio, phase, timbre,
                          baseline, mixed)
    if len(seen) != 144 or sum(focus.values()) != 144:
        raise ValueError("missing focused challenge")
    if sum(placebo.values()) != 144:
        raise ValueError("missing matched controls")
    if len(compound_seen)!=144:
        raise ValueError("incomplete compound challenge")
    matched_summary(records)
    print("V3_MATCHED_COUNTS", sorted(placebo.items()))
    print("V3_FOCUS_PATHS", sorted(focus.items()))
    if sum(blind.values()) != 48:
        raise ValueError('incomplete independent pairs')
    print('V3_BLIND_RISK', sorted(blind.items()))
    if sum(chord.values()) != 48:
        raise ValueError('incomplete decaying chord controls')
    print('V3_CHORD_RISK', sorted(chord.items()))
    if sum(additional.values()) != 48:
        raise ValueError('incomplete aligned controls')
    print('V3_ALIGNED_RISK', sorted(additional.items()))
    if sum(counts.values()) != 48:
        raise ValueError("incomplete paired clock stress")
    print("V3_PAIRED_SUMMARY", sorted(counts.items()))
    # Report unsafe mixed proposals and the subset absent on clean audio.
    print("V3_PAIRED_RISK", sum(n for (_, mixed), n in counts.items()
                               if mixed in ("0010", "0110")),
          "new_proposals", sum(n for (clean, mixed), n in counts.items()
                               if clean == "-" and mixed in ("0010", "0110")))


def displaced_compound_pcm():
    """Fixed public synthetic 5:2 fixture and unmodified control."""

    from array import array
    import sys
    case = matrix.cases()[236]
    original = matrix.render(case)
    samples = array("h")
    samples.frombytes(original)
    if sys.byteorder != "little":
        samples.byteswap()
    period = 60. / case[2]
    t = .125 * period + .093
    while t < 24:
        start = round(t * matrix.RATE)
        for j in range(min(720, matrix.FRAMES-start)):
            envelope = .50 * math.sin(math.pi*j/720)**2
            tone = (.75*math.sin(2*math.pi*2200*j/matrix.RATE) +
                    .25*math.sin(2*math.pi*835*j/matrix.RATE))
            samples[start+j] = round(max(-32768,min(32767,samples[start+j]+32767*envelope*tone)))
        t += 2.5 * period
    if sys.byteorder != "little":
        samples.byteswap()
    mixed = samples.tobytes()
    if hashlib.sha256(mixed).hexdigest() != "b6a02a5f31f2e75a50bf5d6bd80dce41af67595a0910560345899a8ce50b6450":
        raise ValueError("displaced compound input identity")
    return original, mixed


def displaced_compound_control(binary, analyze_pcm):
    """Only PCM reaches the engine; selection and scoring remain separate."""
    case = matrix.cases()[236]
    original, mixed = displaced_compound_pcm()
    for pcm, layered in ((original, False), (mixed, True)):
        row = analyze_pcm(binary, pcm, case)[-1]["verified_preview"]
        if layered:
            if row["bpm"] is not None or row["route"] != "cross_band_layers":
                raise ValueError("displaced independent clock promoted")
        elif row["bpm"] is None or abs(row["bpm"]-case[2]) > matrix.TOLERANCE:
            raise ValueError("displaced compound veto rejected single clock")
    print("DISPLACED_COMPOUND_CONTROL 2/2 PASS")


def run(cxx,jobs,original,stress,baseline_seconds,analyze_pcm,render_pcm=matrix.render,render_stress=None):
    baseline=project(original,stress)
    summarize("A0",baseline,baseline,baseline_seconds)
    baseline_structure=structure_rows("A0",original,stress,baseline)
    summarize_structure("A0",baseline_structure,baseline_structure)
    with tempfile.TemporaryDirectory(prefix="st-v3-frontend-") as work:
        for arm,defines in ARMS:
            binary=Path(work)/arm
            extra=("ST3_TRIAL_LATE",) if arm in ("R01","R03_ROLE_CONTEXT") else ()
            capture=partial(analyze_pcm,role_context_expected=True) if arm=="R03_ROLE_CONTEXT" else analyze_pcm
            subprocess.run([cxx,"-std=c++17","-O2","-Wall","-Wextra","-Wpedantic","-Werror",
                            *("-D"+name for name in defines+extra),str(ROOT/"music_pulse_analyzer.cpp"),"-o",str(binary)],
                           check=True,timeout=300)
            start=perf_counter()
            with ThreadPoolExecutor(max_workers=jobs) as pool:
                rows=list(pool.map(lambda c:capture(binary,render_pcm(c),c),matrix.cases()))
            prospective_rows=prospective.evaluate(binary,capture,jobs,render_pcm=render_stress)
            seconds=perf_counter()-start
            print('V3_MATRIX_SECONDS', arm, round(seconds, 2), flush=True)
            projected=project(rows,prospective_rows)
            summarize(arm,baseline,projected,seconds)
            structured=structure_rows(arm,rows,prospective_rows,projected)
            summarize_structure(arm,baseline_structure,structured)
            if arm=="R03_ROLE_CONTEXT":
                summarize("R03_ROLE_CONTEXT_VS_R01",r01_projected,projected,seconds,reference_arm="R01")
                summarize_structure("R03_ROLE_CONTEXT_VS_R01",r01_structure,structured,reference_arm="R01")
                pair_only=r03_pair_only(baseline_structure,r01_structure,structured)
                summarize_structure("R03_PAIR_ONLY",baseline_structure,pair_only)
                del pair_only
                r03_roles=roles.project(rows,prospective_rows,projected,structured,guarded=True)
                roles.summarize(r01_roles,r03_roles)
                roles.summarize_hold_consensus(r01_roles,r03_roles,baseline_structure)
                roles.summarize_hold_blockers(r01_roles,r03_roles,baseline_structure,
                                              r01_trace,roles.pause_trace(rows,prospective_rows))
                del r03_roles,r01_trace
                active_conflict.evaluate_controls(binary,capture,jobs,projected,arm="R03",baseline=r01_controls)
                role_controls.summarize(r01_new_controls,role_controls.evaluate(binary,capture,jobs,True))
            if arm=="R01":
                strict_pause_layer_controls(binary, analyze_pcm)
                from v3_event_ledger import report_roles
                for group in (rows,prospective_rows):
                    for capture_row in group:
                        item = capture_row[-1]
                        ref = item.get("terminal_pair_reference",item["pair_reference"])
                        print("V3_COMPARE_BOARD",item["case_id"],ref,item.get("contrast_trial"),item.get("shadow_bass_outcome"))
                        print("V3_GRID_AUDIT",item["case_id"],item.get("grid_audit"))
                        print("V3_COMPOUND",item["case_id"],item["role_transfer"][0],
                              ref,item["compound_cycles"],item["residual_trains"])
                        print("V3_RESIDUAL_JOIN",item["case_id"],item["role_transfer"][0],
                              ref,item.get("shadow_bass_outcome"),item["residual_trains"],
                              item.get("residual_cost"))
                        print("V3_RESIDUAL_BOARD",item["case_id"],item["role_transfer"][0],
                              item["residual_trains"])
                        print("V3_STABILITY_BOARD",item["case_id"],item["role_transfer"][0],
                              item["beat_stability"],item["decay_stability"],item["level_stability"])
                report_roles("original", [x[5] for x in rows], 1000)
                report_roles("prospective", [x[3] for x in prospective_rows], 300)
                paired_clock_stress(binary, analyze_pcm, rows, render_pcm)
                displaced_compound_control(binary, analyze_pcm)
                from music_pulse_research import summarize_terminal_grid
                summarize_terminal_grid("R01","original",[x[5] for x in rows])
                summarize_terminal_grid("R01","prospective",[x[3] for x in prospective_rows])
                from music_terminal_composition import summarize as summarize_composition, summarize_density, summarize_preview
                summarize_composition("R01","original",[x[5] for x in rows])
                summarize_composition("R01","prospective",[x[3] for x in prospective_rows])
                summarize_preview("original",[x[5] for x in rows])
                summarize_preview("prospective",[x[3] for x in prospective_rows])
                from music_terminal_composition import summarize_bass
                summarize_bass("original", [x[5] for x in rows])
                summarize_bass("prospective", [x[3] for x in prospective_rows])
                summarize_density("R01","original",[x[5] for x in rows])
                summarize_density("R01","prospective",[x[3] for x in prospective_rows])
                r01_projected=projected
                r01_structure=structured
                late_trial.summarize(rows,prospective_rows,projected)
                pause_trial.summarize(rows,prospective_rows,projected)
                active_conflict.summarize(rows,prospective_rows)
                r01_controls=active_conflict.evaluate_controls(binary,analyze_pcm,jobs,projected,return_rows=True)
                r01_roles=roles.project(rows,prospective_rows,projected,structured)
                r01_trace=roles.pause_trace(rows,prospective_rows)
                r01_new_controls=role_controls.evaluate(binary,analyze_pcm,jobs,False)
                pair_only=r01_pair_only(baseline_structure,structured)
                summarize_structure("R01_PAIR_ONLY",baseline_structure,pair_only)
                del pair_only
            del rows,prospective_rows,projected,structured
