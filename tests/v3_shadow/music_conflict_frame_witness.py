"""Source-bound, descriptive frame comparison of a qualified pulse and every conflict rival."""
import hashlib
import json

def split(lines):
    marks=[i for i,s in enumerate(lines) if s.startswith("LAYER_WITNESS ")]
    if len(marks)!=1:
        raise ValueError("conflict witness marker")
    i=marks[0]
    return lines[:i],lines[i:]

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
    return {"source":list(proposed),"frame_sha256":digest,"observed":len(observed),"pairs":pairs}
