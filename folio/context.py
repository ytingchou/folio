"""Local, explicit context metadata. References never move or duplicate files."""
from __future__ import annotations
from copy import deepcopy
from datetime import datetime, date
import json
import os
from pathlib import Path
import re
from .state import uid
from .organizer import key, protected_path, blocked_file

LIFECYCLE=("Inbox","Active","Waiting","Reference","Archived")
MAX_RECORDS=5000
MAX_SNAPSHOTS=60
MAX_SNAPSHOT_BYTES=2*1024*1024
MAX_CONTEXT_BYTES=6*1024*1024


def empty():
    return {"version":1,"files":{},"lenses":{},"focus":{},"relations":[],"snapshots":[]}


def text(v, limit=32768):
    if not isinstance(v,str) or len(v)>limit:raise ValueError("Invalid context text")
    return v


def validate_context(c):
    if not isinstance(c,dict) or c.get("version")!=1:raise ValueError("Invalid context version")
    files=c.get("files")
    if not isinstance(files,dict) or len(files)>MAX_RECORDS:raise ValueError("Invalid context file records")
    seen=set()
    for fid,r in files.items():
        if not isinstance(fid,str) or not fid or not isinstance(r,dict):raise ValueError("Invalid file record")
        path=text(r.get("path"))
        if not path or not Path(path).is_absolute():
            # Portable backups may contain Windows paths on Linux or vice versa.
            from pathlib import PureWindowsPath,PurePosixPath
            if not (PureWindowsPath(path).is_absolute() or PurePosixPath(path).is_absolute()):raise ValueError("Context path must be absolute")
        k=key(path)
        if k in seen:raise ValueError("Duplicate context path")
        seen.add(k)
        if r.get("status") not in LIFECYCLE:raise ValueError("Invalid lifecycle")
        for field in ("why","next","memo","due","tags"):
            r[field]=text(r.get(field,""),8000)
        if r["due"]:date.fromisoformat(r["due"])
    for section in ("lenses","focus"):
        mapping=c.get(section)
        if not isinstance(mapping,dict) or len(mapping)>1000:raise ValueError("Invalid context memberships")
        for wid,ids in mapping.items():
            if not isinstance(wid,str) or not isinstance(ids,list) or len(ids)>MAX_RECORDS or any(not isinstance(x,str) or x not in files for x in ids):raise ValueError("Invalid context member")
            mapping[wid]=list(dict.fromkeys(ids))
    for wid,ids in c["focus"].items():
        c["focus"][wid]=[x for x in ids if x in c["lenses"].get(wid,[])]
    relations=c.get("relations")
    if not isinstance(relations,list) or len(relations)>10000:raise ValueError("Invalid relationship list")
    for r in relations:
        if not isinstance(r,dict) or r.get("a") not in files or r.get("b") not in files or r["a"]==r["b"]:raise ValueError("Invalid relationship")
        text(r["label"],200)
    snapshots=c.get("snapshots")
    if not isinstance(snapshots,list) or len(snapshots)>MAX_SNAPSHOTS:raise ValueError("Invalid snapshot list")
    for snap in snapshots:
        for field in ("id","workspace_id","label","at"):text(snap[field],200)
        datetime.fromisoformat(snap["at"])
        # Validate workspace data independently without recursing through context.
        from .state import validate_workspace
        validate_workspace(snap["workspace"])
        for field in ("members","focus"):
            if not isinstance(snap[field],list) or any(x not in files for x in snap[field]):raise ValueError("Invalid snapshot membership")
    if len(json.dumps(c,ensure_ascii=False).encode("utf-8"))>MAX_CONTEXT_BYTES:raise ValueError("Context metadata exceeds 6 MiB")
    return c


def record_for(c,path):
    k=key(path)
    return next(((fid,r) for fid,r in c["files"].items() if key(r["path"])==k),(None,None))


def safe_reference(path,protected=()):
    p=Path(path).absolute()
    if protected_path(p,protected) or not p.exists() or p.is_symlink():raise ValueError("Protected, missing or linked path; not added")
    if p.is_file() and blocked_file(p):raise ValueError("Protected or unsupported file")
    if not(p.is_dir() or p.is_file()):raise ValueError("Not a regular file or folder")
    return str(p)


def add(c,wid,path,protected=()):
    path=safe_reference(path,protected)
    fid,r=record_for(c,path)
    if not fid:
        if len(c["files"])>=MAX_RECORDS:raise ValueError("Context record limit reached")
        fid=uid();c["files"][fid]={"path":path,"status":"Inbox","why":"","next":"","memo":"","due":"","tags":""}
    lens=c["lenses"].setdefault(wid,[])
    if fid not in lens:lens.append(fid)
    return fid


def remove(c,wid,fid):
    if fid in c["lenses"].get(wid,[]):c["lenses"][wid].remove(fid)
    if fid in c["focus"].get(wid,[]):c["focus"][wid].remove(fid)


def update(c,fid,status,why,next_action,memo,due,tags):
    if status not in LIFECYCLE:raise ValueError("Unknown lifecycle state")
    if due:date.fromisoformat(due)
    c["files"][fid].update(status=status,why=text(why,8000),next=text(next_action,8000),memo=text(memo,8000),due=due,tags=text(tags,8000))


def relink(c,fid,path,protected=()):
    path=safe_reference(path,protected)
    other,_=record_for(c,path)
    if other and other!=fid:raise ValueError("This path already has a context record")
    c["files"][fid]["path"]=path


def set_focus(c,wid,ids):
    c["focus"][wid]=[x for x in dict.fromkeys(ids) if x in c["lenses"].get(wid,[])]


def relation(c,a,b,label):
    if a==b or a not in c["files"] or b not in c["files"] or not label.strip():raise ValueError("Select two different file records and a relationship")
    item={"a":a,"b":b,"label":text(label.strip(),200)}
    if item not in c["relations"]:c["relations"].append(item)


def snapshot(c,w,label,automatic=False):
    wid=w["Id"]
    content={"workspace":deepcopy(w),"members":list(c["lenses"].get(wid,[])),"focus":list(c["focus"].get(wid,[]))}
    if automatic:
        old=next((x for x in reversed(c["snapshots"]) if x["workspace_id"]==wid),None)
        if old and all(old[k]==v for k,v in content.items()):return None
    snap=dict(content,id=uid(),workspace_id=wid,label=text(label,200),at=datetime.now().isoformat(timespec="seconds"))
    if len(json.dumps(snap).encode())>MAX_SNAPSHOT_BYTES:raise ValueError("Workspace too large for snapshot")
    c["snapshots"].append(snap)
    while len(c["snapshots"])>MAX_SNAPSHOTS or len(json.dumps(c["snapshots"]).encode())>MAX_SNAPSHOT_BYTES:c["snapshots"].pop(0)
    return snap


def diff_snapshot(snap,w,c):
    a={t["Path"] for t in snap["workspace"]["Tabs"]};b={t["Path"] for t in w["Tabs"]}
    return {"only_snapshot":sorted(a-b),"only_current":sorted(b-a),"snapshot_tabs":len(snap["workspace"]["Tabs"]),"current_tabs":len(w["Tabs"]),
            "snapshot_members":len(snap["members"]),"current_members":len(c["lenses"].get(w["Id"],[]))}


def restore(c,state,snap,replace=False):
    from .state import validate_workspace
    w=deepcopy(snap["workspace"])
    current=state["Workspaces"][state["ActiveWorkspace"]]
    if replace:
        snapshot(c,current,"Before restore")
        wid=current["Id"];w["Id"]=wid;state["Workspaces"][state["ActiveWorkspace"]]=w
    else:
        if len(state["Workspaces"])>=200:raise ValueError("Workspace limit reached")
        wid=uid();w["Id"]=wid;w["Name"]+=" · "+snap["label"]
        state["Workspaces"].append(w);state["ActiveWorkspace"]=len(state["Workspaces"])-1
    validate_workspace(w)
    c["lenses"][wid]=[x for x in snap["members"] if x in c["files"]]
    c["focus"][wid]=[x for x in snap["focus"] if x in c["lenses"][wid]]
    return wid


def due_records(c,today=None):
    today=today or date.today().isoformat()
    return [(fid,r) for fid,r in c["files"].items() if r.get("due") and r["due"]<=today and r["status"] not in ("Archived","Reference")]


def family_key(path):
    stem=Path(path).stem.casefold()
    stem=re.sub(r"(?<!\d)20\d{2}[-_]?\d{2}[-_]?\d{2}(?!\d)"," ",stem)
    stem=re.sub(r"(?<![a-z0-9])v\d+(?:\.\d+){0,2}(?!\d)"," ",stem)
    stem=re.sub(r"(?<![a-z0-9])(?:final|revised|draft|copy|review|approved)(?![a-z0-9])"," ",stem)
    stem=re.sub(r"\s*\(\d+\)$","",stem)
    return re.sub(r"[_ .-]+"," ",stem).strip()


def radar(source,protected=()):
    from .organizer import scan
    rows,skipped=scan(source,protected)
    eligible=[r for r in rows if not r.hold]
    groups={}
    for row in eligible:
        k=family_key(row.path)
        if k:groups.setdefault(k,[]).append(row)
    groups={k:sorted(v,key=lambda r:r.mtime_ns,reverse=True) for k,v in groups.items() if len(v)>1}
    return {"rows":rows,"skipped":skipped,"old":sum(r.age>=30 for r in eligible),
            "review":sum(r.category=="Review" for r in rows),"protected":sum(r.category=="Protected" for r in rows),"families":groups}
