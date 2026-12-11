"""Source-bound, descriptive frame comparison of a qualified pulse and every conflict rival."""
import hashlib
import json
import math

def split(lines):
    marks=[i for i,s in enumerate(lines) if s.startswith("LAYER_WITNESS ")]
    if len(marks)!=1:
        raise ValueError("conflict witness marker")
    i=marks[0]
    return lines[:i],lines[i:]

def split_roles(lines):
    markers=[i for i,s in enumerate(lines) if s.startswith("GRID_ROLES ")]
    if len(markers)!=1:
        raise ValueError("single-grid role marker")
    i=markers[0]
    return lines[:i],lines[i:]

def role_changes(proposed,rival):
    if len(proposed)!=4 or len(rival)!=4 or any(not math.isfinite(x) or not 0<=x<=1.00000000001 for x in (*proposed,*rival)):
        raise ValueError("single-grid role score extent")
    winners=[0 if a<=0 or b<=0 else 1 if b<.92*a else -1 if a<.92*b else 0
             for a,b in zip(proposed,rival)]
    return winners[0]!=0 and winners[0]==winners[1] and winners[2]==winners[3] and winners[0]==-winners[2]

def admit_roles(lines,trial,board):
    if trial is None or trial["strict"] is None:
        if lines!=["GRID_ROLES NONE"]:
            raise ValueError("unexpected single-grid role evidence")
        return None
    source=tuple(trial["strict"])
    if source not in board or source[0]!=4:
        raise ValueError("single-grid role proposed source")
    bpm=board[source]
    endpoints={tuple(s) for edge in trial["edges"] for s in edge["sources"]}
    if any(key not in board or key[0]!=4 for key in endpoints):
        raise ValueError("foreign grid role endpoint")
    def octave(key,rate):
        if key[0]!=4 or key==source:
            return False
        ratio=rate/bpm
        return abs(math.log(ratio/2))<=.008 or abs(math.log(ratio*2))<=.008
    scope=[key for key,rate in board.items() if key==source or key in endpoints or octave(key,rate)]
    admitted={tuple(key) for key in trial.get("energy_candidates",[])}
    if any(key not in board or key[0]!=4 for key in admitted):
        raise ValueError("foreign admitted phase competitor")
    expected=[key for key in board if key in scope or key in admitted]
    head=lines[0].split() if lines else []
    if (len(head)!=4 or head[0]!="GRID_ROLES" or (4,*map(int,head[1:3]))!=source or
        int(head[3])!=len(expected) or len(lines)!=1+len(expected)):
        raise ValueError("single-grid role inventory")
    scores={}
    flags={}
    for key,line in zip(expected,lines[1:]):
        fields=line.split()
        if len(fields)!=8 or fields[0]!="GRID_ROLE_SCORE" or (4,*map(int,fields[1:3]))!=key or fields[-1] not in ("0","1"):
            raise ValueError("single-grid role source identity")
        values=list(map(float,fields[3:7]))
        role_changes(values,values)  # finite/bounded/extent validation
        scores[key]=values
        flags[key]=fields[-1]=="1"
    switches=[key for key in expected if octave(key,board[key]) and role_changes(scores[source],scores[key])]
    if any(flags[key]!=(key in switches) for key in expected):
        raise ValueError("single-grid role change replay")
    return {"source":list(source),"profiles":[{"source":list(key),"scores":scores[key]} for key in expected],
            "switches":[list(key) for key in switches],
            "energy_scope":[list(key) for key in scope]}

def split_reselect(lines):
    marks=[i for i,s in enumerate(lines) if s.startswith("GRID_RESELECT ")]
    if len(marks)!=1:
        raise ValueError("grid reselection marker")
    i=marks[0]
    return lines[:i],lines[i:]

def phase_winner(roles):
    # Independent replay of the original two-half competition policy on the
    # newly measured quarter profiles, with the same relative margin.
    import music_pulse_fates as fates
    rows=[]
    for p in roles["profiles"]:
        v=p["scores"]
        role_changes(v,v)
        rows.append({"source":p["source"],"energy":[(v[0]+v[1])*.5,(v[2]+v[3])*.5]})
    _,winner=fates.competition(rows)
    return winner

def admit_reselect(lines,trial,board,frames,roles,original_witness):
    expected=None
    if (trial is not None and trial["strict"] is not None and not trial["preserved_pair"] and
        trial["edges"] and all(e["measured"] and not e["distinct"] for e in trial["edges"])):
        winner=phase_winner(roles)
        if winner is not None and winner!=trial["strict"] and winner in trial["energy_candidates"]:
            ratio=board[tuple(winner)]/board[tuple(trial["strict"])]
            if abs(math.log(ratio/2))<=.008 or abs(math.log(ratio*2))<=.008:
                expected=winner
    if expected is None:
        if lines!=["GRID_RESELECT NONE"]:
            raise ValueError("unexpected grid reselection")
        return None
    head=lines[0].split() if lines else []
    if (len(head)!=4 or head[0]!="GRID_RESELECT" or [4,*map(int,head[1:3])]!=expected or
        head[-1] not in ("0","1")):
        raise ValueError("grid reselection source or qualification")
    qualified=head[-1]=="1"
    if not qualified:
        if len(lines)!=1:
            raise ValueError("unqualified reselection has witness")
        return {"source":expected,"qualified":False}
    witness_rows,role_rows=split_roles(lines[1:])
    alternative=dict(trial,strict=expected)
    witness=admit(witness_rows,alternative,board,frames)
    profile=admit_roles(role_rows,alternative,board)
    # The alternative must refer to the very same original capture. Match
    # inventory hashes by source, not by position in a different witness.
    if original_witness is None or original_witness["source"]!=trial["strict"]:
        raise ValueError("missing original reselection frame inventory")
    if witness["observed_sha256"]!=original_witness["observed_sha256"]:
        raise ValueError("reselection observed frame drift")
    original_frames={tuple(s):h for s,h in original_witness["source_frame_sha256"]}
    alternate_frames={tuple(s):h for s,h in witness["source_frame_sha256"]}
    if any(alternate_frames[s]!=original_frames[s] for s in original_frames.keys()&alternate_frames.keys()):
        raise ValueError("reselection original source frame drift")
    # Both profiles were obtained from the same weighted events and cache.
    old={tuple(p["source"]):p["scores"] for p in roles["profiles"]}
    for p in profile["profiles"]:
        if tuple(p["source"]) in old and old[tuple(p["source"])]!=p["scores"]:
            raise ValueError("reselection phase profile drift")
    return {"source":expected,"qualified":True,"frame_witness":witness,"grid_roles":profile}

def frame_list(fields,frames):
    if not fields:
        raise ValueError("missing frame count")
    n=int(fields[0])
    values=list(map(int,fields[1:]))
    if n!=len(values) or not 0<=n<=frames or any(not 0<=v<frames for v in values) or any(a>=b for a,b in zip(values,values[1:])):
        raise ValueError("invalid original frame inventory")
    return values

def admit(lines,trial,board,frames):
    if type(frames) is not int or frames<=0 or frames%4:
        raise ValueError("conflict witness extent")
    if trial is None or trial["strict"] is None:
        if lines!=["LAYER_WITNESS NONE"]:
            raise ValueError("unexpected frame witness")
        return None
    def source(fields):
        if len(fields)!=2:
            raise ValueError("witness source shape")
        key=(4,*map(int,fields))
        if key not in board:
            raise ValueError("foreign witness source")
        return key
    head=lines[0].split() if lines else []
    if len(head)<4 or head[0]!="LAYER_WITNESS":
        raise ValueError("missing qualified frame witness")
    proposed=source(head[1:3])
    if proposed!=tuple(trial["strict"]):
        raise ValueError("witness proposal mismatch")
    observed=frame_list(head[3:],frames)
    if not observed:
        raise ValueError("missing observed raw events")
    all_events=set(observed)
    endpoints={tuple(s) for edge in trial["edges"] for s in edge["sources"]}
    expected=[s for s in board if s in endpoints or s==proposed]
    rivals=[s for s in expected if s!=proposed]
    if not rivals or len(lines)!=1+len(expected)+len(rivals):
        raise ValueError("incomplete conflict witness inventory")
    by_source={}
    for key,line in zip(expected,lines[1:1+len(expected)]):
        f=line.split()
        if len(f)<4 or f[0]!="WITNESS_SOURCE" or source(f[1:3])!=key:
            raise ValueError("conflict frame source order")
        values=frame_list(f[3:],frames)
        if not values or not set(values)<=all_events:
            raise ValueError("unobserved matched frame")
        by_source[key]=values
    pairs=[]
    for key,line in zip(rivals,lines[1+len(expected):]):
        f=line.split()
        if len(f)!=5 or f[0]!="WITNESS_REGIONS" or source(f[1:3])!=key:
            raise ValueError("conflict regional source order")
        own,other=map(int,f[3:5])
        if not 0<=own<=7 or not 0<=other<=7:
            raise ValueError("invalid witness region")
        a,b=set(by_source[proposed]),set(by_source[key])
        if (len(a-b)<6 and own) or (len(b-a)<6 and other):
            raise ValueError("region without minimum exclusive frame support")
        for edge in trial["edges"]:
            x,y=map(tuple,edge["sources"])
            if {x,y}=={proposed,key}:
                masks=edge["regions"]
                if masks is None or [own,other]!=(masks if x==proposed else masks[::-1]):
                    raise ValueError("direct edge regional witness mismatch")
        bins=[]
        width=frames//4
        for i in range(4):
            observed_bin={v for v in all_events if i*width<=v<(i+1)*width}
            bins.append([len(observed_bin&a&b),len(observed_bin&(a-b)),
                         len(observed_bin&(b-a)),len(observed_bin-(a|b))])
        pairs.append({"rival":list(key),"regions":[own,other],"bins":bins,
                      "shared":len(a&b),"proposed_only":len(a-b),"rival_only":len(b-a),
                      "separate_regions":any(i!=j and own&(1<<i) and other&(1<<j) for i in range(3) for j in range(3))})
    identity={"proposed":list(proposed),"observed":observed,
              "sources":[[list(s),by_source[s]] for s in expected],
              "regions":[[x["rival"],x["regions"]] for x in pairs]}
    digest=hashlib.sha256(json.dumps(identity,separators=(",",":"),sort_keys=True).encode("ascii")).hexdigest()
    def frame_digest(values):
        return hashlib.sha256(json.dumps(values,separators=(",",":")).encode("ascii")).hexdigest()
    return {"source":list(proposed),"frame_sha256":digest,"observed":len(observed),"pairs":pairs,
            "observed_sha256":frame_digest(observed),
            "source_frame_sha256":[[list(s),frame_digest(by_source[s])] for s in expected]}
