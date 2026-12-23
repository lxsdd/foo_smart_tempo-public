"""Replay P4/P6 from admitted original 24s native host receipts.

The caller must first run the full original host, identity, PCM and no-write
auditors. This adapter does not replace them or re-extract discarded RMS.
No labels are read here. Only exact source IDs, actual observed frame
membership and independent section arithmetic are admitted.
"""
from bisect import bisect_left
import math
import music_matrix as matrix
import music_pulse_research as pulse

def audit_native_grid_research(result):
    """Return the complete independently admitted capture, including the grid trial.

    This is still a nonterminal research proof; the caller must compare both
    architectures and score only after admission of original host receipts.
    """
    receipt=result["receipt"]
    if (result["rate"]!=matrix.RATE or result["decoded"]!=matrix.FRAMES or
        receipt["rate"]!=matrix.RATE or receipt["frames"]!=matrix.FRAMES or receipt["channels"]!=1):
        raise ValueError("native research extent")
    envelope=result["pulse_research_evidence"]
    if set(envelope)!={"schema","rows"} or envelope["schema"]!="rhythm-pulse-research-rows-v1":
        raise ValueError("native research schema")
    views=receipt["views"]
    events=result["decision_evidence"]["views"]
    if [v["view"] for v in views]!=list(range(8)) or [v["view"] for v in events]!=list(range(8)):
        raise ValueError("native research view coverage")
    board={}
    event_frames={}
    candidate_lines=[]
    for view,ev in zip(views,events):
        v=view["view"]
        frames=[x[0] for x in ev["events"]]
        if (any(type(x) is not int or not 0<=x<matrix.FRAMES for x in frames) or
            any(a>=b for a,b in zip(frames,frames[1:]))):
            raise ValueError("native research event geometry")
        event_frames[v]=frames
        for i,p in enumerate(view["board"]):
            if (p["index"]!=i or len(p["id"])!=2 or any(type(x) is not int for x in p["id"]) or
                isinstance(p["bpm"],bool) or not math.isfinite(p["bpm"])):
                raise ValueError("native research board index/shape")
            key=(v,*p["id"])
            if key in board:
                raise ValueError("native research duplicate source")
            matched=p["matched"]
            if (any(type(x) is not int or not 0<=x<matrix.FRAMES for x in matched) or
                any(a>=b for a,b in zip(matched,matched[1:])) or not set(matched)<=set(frames)):
                raise ValueError("native research matched frames")
            board[key]=p
            candidate_lines.append("CANDIDATE %d %d %d %s"%(*key,repr(p["bpm"])))
    def admitted_source(view,index,identity,bpm):
        if type(view) is not int or not 0<=view<8 or type(index) is not int or not 0<=index<len(views[view]["board"]):
            raise ValueError("native research source index")
        candidate=views[view]["board"][index]
        if candidate["id"]!=identity or candidate["bpm"]!=bpm:
            raise ValueError("native research exact source")
        return "%d %d %d %s"%(view,*identity,repr(bpm))
    source=result["source"]
    reason=result["reason"]
    if source is None:
        if result["bpm"] is not None or receipt["terminal_source"] is not None or receipt["terminal_index"] is not None:
            raise ValueError("native research held terminal")
        head="HOLD "+reason
    else:
        if receipt["terminal_source"]!=source or receipt["terminal_bpm"]!=result["bpm"]:
            raise ValueError("native research terminal provenance")
        head="SELECT "+admitted_source(receipt["terminal_view"],receipt["terminal_index"],source,result["bpm"])+" "+reason
    tactus=result["tactus_phase_evidence"]
    pref=None if tactus is None else tactus["preference"]
    metric="PREFERENCE NONE" if pref is None else "PREFERENCE "+admitted_source(pref["view"],pref["index"],pref["source"],pref["bpm"])
    rows=envelope["rows"]
    if (type(rows) is not list or not 6<=len(rows)<=6+4*len(board) or
        any(type(s) is not str or len(s)>1024 or not s.isascii() or "\n" in s or "\r" in s or "\t" in s for s in rows)):
        raise ValueError("native research row budget/shape")
    if ([s.split(" ",1)[0] for s in rows[:5]]!=["PULSE","LAYERS","STRICT_PULSE","STRICT_LAYERS","SECTION_PREFERENCE"] or
        not rows[-1].startswith("TRANSITION ") or
        any(not s.startswith(("SECTION ","RESEARCH_SECTION ")) for s in rows[5:-1])):
        raise ValueError("native research row chronology")
    for line in rows[5:-1]:
        fields=line.split()
        if len(fields)!=14:
            raise ValueError("native research section shape")
        key=tuple(map(int,fields[1:4]))
        if key not in board:
            raise ValueError("native research section source")
        start,end,observed,matched,weighted=map(int,fields[4:9])
        if not 0<=start<end<=matrix.FRAMES:
            raise ValueError("native research section extent")
        times=board[key]["matched"]
        lo,hi=bisect_left(times,start),bisect_left(times,end)
        ev=event_frames[key[0]]
        n=bisect_left(ev,end)-bisect_left(ev,start)
        if (matched!=hi-lo or int(fields[12])!=(times[lo] if hi>lo else 0) or
            int(fields[13])!=(times[hi-1] if hi>lo else 0) or
            not 0<=weighted<=min(observed,matched) or not 0<=observed<=n):
            raise ValueError("native research observed/matched frame provenance")
    grid=result["grid_research_evidence"]
    if set(grid)!={"schema","rows"} or grid["schema"]!="rhythm-grid-research-rows-v1":
        raise ValueError("native grid research schema")
    raw=grid["rows"]
    if (type(raw) is not str or not raw.endswith("\n") or len(raw)>8*1024*1024 or
        any(not (32<=ord(c)<=126 or c=="\n") for c in raw)):
        raise ValueError("native grid research row budget/shape")
    # Bind BOTH conflict witness inventories to the actual original host
    # raw-view event list and candidate matched frames, not just each other.
    for line in raw.splitlines():
        fields=line.split()
        if fields[:1]==["LAYER_WITNESS"] and fields[1:]!=["NONE"]:
            if len(fields)<4 or list(map(int,fields[4:]))!=event_frames[4] or int(fields[3])!=len(event_frames[4]):
                raise ValueError("native grid original event inventory")
        if fields[:1]==["WITNESS_SOURCE"]:
            if len(fields)<4:
                raise ValueError("native grid witness shape")
            candidate=board.get((4,*map(int,fields[1:3])))
            if candidate is None or list(map(int,fields[4:]))!=candidate["matched"] or int(fields[3])!=len(candidate["matched"]):
                raise ValueError("native grid original source frames")
    admitted=pulse.admit_grid_research("\n".join([head]+candidate_lines+[metric]+rows+raw.splitlines()+[f"COMPLETE {matrix.FRAMES}"]))
    return admitted


def audit_native_terminal_grid(result):
    """Admit the actual opt-in terminal experiment after the original host audit.

    Keep the historical seven-element grid projection untouched. The extra
    decision is source-bound and replayed before any reference is consulted;
    acoustic weights are not re-extracted from discarded PCM.
    """
    proof=audit_native_grid_research(result)
    envelope=result["terminal_grid_trial_evidence"]
    if set(envelope)!={"schema","rows"} or envelope["schema"]!="rhythm-grid-terminal-trial-rows-v1":
        raise ValueError("native terminal grid schema")
    raw=envelope["rows"]
    if (type(raw) is not str or not raw.endswith("\n") or len(raw)>8*1024*1024 or
        any(not (32<=ord(c)<=126 or c=="\n") for c in raw)):
        raise ValueError("native terminal grid row shape")
    remaining,rows=pulse.split_terminal_grid(raw)
    if remaining or not rows or rows[0]!=raw.splitlines()[0]:
        raise ValueError("native terminal grid chronology")
    board={(4,*p["id"]):p for p in result["receipt"]["views"][4]["board"]}
    events=[e[0] for e in result["decision_evidence"]["views"][4]["events"]]
    if len(rows)>1+4*len(board):
        raise ValueError("native terminal grid section budget")
    for line in rows[1:]:
        f=line.split()
        if len(f)!=14 or f[0]!="GRID_SECTION":
            raise ValueError("native terminal grid section shape")
        key=tuple(map(int,f[1:4]))
        if key not in board:
            raise ValueError("native terminal grid original board")
        start,end,observed,matched,weighted=map(int,f[4:9])
        if not 0<=start<end<=matrix.FRAMES:
            raise ValueError("native terminal grid section extent")
        times=board[key]["matched"]
        lo,hi=bisect_left(times,start),bisect_left(times,end)
        n=bisect_left(events,end)-bisect_left(events,start)
        if (matched!=hi-lo or int(f[12])!=(times[lo] if hi>lo else 0) or
            int(f[13])!=(times[hi-1] if hi>lo else 0) or
            not 0<=weighted<=min(observed,matched) or not 0<=observed<=n):
            raise ValueError("native terminal grid original section frames")
    decision=pulse.admit_terminal_grid(rows,proof[0],proof[6])
    return (*proof,decision)


def audit_native_research(result):
    """Preserve the existing P4/P6 projection while requiring grid admission."""
    return audit_native_grid_research(result)[:5]
