"""Unified JSON metadata backup. No user file contents, no imported code execution."""
from __future__ import annotations
from copy import deepcopy
from datetime import datetime,date
import hashlib
import json
import os
from pathlib import Path,PureWindowsPath,PurePosixPath
import shutil
import tempfile
from .state import read,atomic_write,validate,export_scope,import_scope,MAX_BYTES
from .context import validate_context,empty
from .living import DocumentStore,CADENCES,STATUSES,normalize_version,version_key,render_name
from .organizer import load_settings,key
FORMAT="FolioBackup"
SCOPES={
 "Complete backup (all modules)":"all",
 "Workspace session (legacy JSON)":"session",
 "Current workspace":"workspace",
 "Tab groups":"groups",
 "Bookmarks":"bookmarks",
 "Quick Locations":"quick",
 "Context Center metadata":"context",
 "Living Documents metadata":"living",
 "Organizer settings & history":"organizer",
 "Productivity rules & path mappings":"productivity",
}
DOC_FIELDS={
 "families":("id","name","template","cadence","custom_days","anchor_day"),
 "documents":("id","family_id","occurrence","version","path","path_key","status","notes","parent_id","created","state"),
 "events":("id","document_id","at","kind","detail"),
}


def absolute(s):
    return isinstance(s,str) and len(s)<=32768 and (PureWindowsPath(s).is_absolute() or PurePosixPath(s).is_absolute())


def docs_export(session_path):
    db=Path(session_path).with_name("living-documents.sqlite3")
    if not db.exists():return {t:[] for t in DOC_FIELDS}
    store=DocumentStore(session_path)
    with store.connect() as c:
        return {t:[dict(r) for r in c.execute("SELECT "+",".join(fields)+" FROM "+t+" ORDER BY id")] for t,fields in DOC_FIELDS.items()}


def organizer_export(session_path):
    folder=Path(session_path).with_name("organizer-history")
    histories=[]
    for p in sorted(folder.glob("*.json")):
        try:
            data=read(p)
            if isinstance(data,dict) and data.get("version")==1:histories.append(data)
        except (OSError,ValueError):continue
    return {"settings":load_settings(session_path),"history":histories}


def workspace_bundle(state,snap=None):
    c=state["Context"];w=deepcopy(snap["workspace"] if snap else state["Workspaces"][state["ActiveWorkspace"]])
    wid=w["Id"]
    members=list(snap["members"] if snap else c["lenses"].get(wid,[]))
    focus=list(snap["focus"] if snap else c["focus"].get(wid,[]))
    selected=set(members)
    subset=empty()
    subset["files"]={fid:deepcopy(c["files"][fid]) for fid in selected if fid in c["files"]}
    subset["lenses"][wid]=members;subset["focus"][wid]=focus
    subset["relations"]=[deepcopy(r) for r in c["relations"] if r["a"] in selected and r["b"] in selected]
    validate_context(subset)
    return {"format":FORMAT,"version":1,"scope":"workspace","created":datetime.now().isoformat(timespec="seconds"),"data":{"workspace":w,"context":subset}}


def merge_workspace(state,data):
    from .state import uid,validate_workspace
    from .context import record_for
    out=deepcopy(state)
    w=validate_workspace(deepcopy(data["workspace"]))
    imported=validate_context(deepcopy(data["context"]))
    old=w["Id"];wid=uid();w["Id"]=wid
    local=out["Context"];mapping={}
    for fid,r in imported["files"].items():
        existing,_=record_for(local,r["path"])
        if existing:mapping[fid]=existing
        else:
            nid=uid();local["files"][nid]=r;mapping[fid]=nid
    local["lenses"][wid]=[mapping[fid] for fid in imported["lenses"].get(old,[])]
    local["focus"][wid]=[mapping[fid] for fid in imported["focus"].get(old,[])]
    for r in imported["relations"]:
        item={"a":mapping[r["a"]],"b":mapping[r["b"]],"label":r["label"]}
        if item["a"]!=item["b"] and item not in local["relations"]:local["relations"].append(item)
    out["Workspaces"].append(w);out["ActiveWorkspace"]=len(out["Workspaces"])-1
    return validate(out)


def bundle(state,session_path,scope="all"):
    if scope=="workspace":return workspace_bundle(state)
    if scope in ("groups","bookmarks","quick"):
        return export_scope(deepcopy(state),scope)
    if scope=="session":return deepcopy(state)
    data={}
    if scope=="all":data["session"]=deepcopy(state)
    if scope=="productivity":data["tools"]=deepcopy(state.get("Tools",{"collections":[],"mappings":[]}))
    if scope=="context":
        data["context"]=deepcopy(state["Context"])
        data["workspaces"]=[{"id":w["Id"],"name":w["Name"]} for w in state["Workspaces"]]
    if scope in ("all","living"):data["living"]=docs_export(session_path)
    if scope in ("all","organizer"):data["organizer"]=organizer_export(session_path)
    return {"format":FORMAT,"version":1,"scope":scope,"created":datetime.now().isoformat(timespec="seconds"),"data":data}


def validate_organizer(obj):
    if not isinstance(obj,dict):raise ValueError("Invalid organizer settings")
    s=obj.get("settings",{});h=obj.get("history",[])
    if not isinstance(s,dict) or not isinstance(h,list) or len(h)>10000:raise ValueError("Invalid organizer backup")
    if s.get("root") and not absolute(s["root"]):raise ValueError("Invalid library path")
    protected=s.get("protected",[])
    if not isinstance(protected,list) or any(not absolute(p) for p in protected):raise ValueError("Invalid protected path")
    choices=s.get("choices",{})
    from .organizer import CATEGORIES
    if not isinstance(choices,dict) or any(not absolute(p) or not isinstance(v,dict) or v.get("category") not in CATEGORIES or not isinstance(v.get("project",""),str) for p,v in choices.items()):raise ValueError("Invalid category choice")
    for batch in h:
        if not isinstance(batch,dict) or batch.get("version")!=1 or not absolute(batch.get("root")) or not isinstance(batch.get("records"),list):raise ValueError("Invalid move history")
        for r in batch["records"]:
            if not isinstance(r,dict) or not absolute(r.get("source")) or not absolute(r.get("destination")) or r.get("status") not in ("planned","verified","moved","failed","undone"):raise ValueError("Invalid move record")
            if "sha256" in r and (not isinstance(r["sha256"],str) or len(r["sha256"])!=64):raise ValueError("Invalid move hash")
    return deepcopy(s),deepcopy(h)


def stage_docs(obj,stage):
    if not isinstance(obj,dict) or set(obj)!=set(DOC_FIELDS):raise ValueError("Invalid document backup")
    for t,rows in obj.items():
        if not isinstance(rows,list) or len(rows)>50000:raise ValueError("Document backup too large")
        for r in rows:
            if not isinstance(r,dict) or set(r)!=set(DOC_FIELDS[t]) or type(r["id"]) is not int or r["id"]<=0:raise ValueError("Invalid document row")
    store=DocumentStore(stage/"session.json")
    families={r["id"]:r for r in obj["families"]}
    seen=set()
    with store.connect() as c:
        for t in ("families","documents","events"):
            fields=DOC_FIELDS[t]
            for r in sorted(obj[t],key=lambda row:row["id"]):
                r=dict(r)
                if t=="families":
                    if r["cadence"] not in CADENCES or not 1<=r["custom_days"]<=366 or not 1<=r["anchor_day"]<=31:raise ValueError("Invalid recurrence")
                    render_name(r["template"],r["name"],date.today().isoformat(),"v1.0","Draft",".pptx")
                elif t=="documents":
                    if r["family_id"] not in families or not absolute(r["path"]) or r["status"] not in STATUSES or r["state"] not in ("ready","pending","failed"):raise ValueError("Invalid document")
                    date.fromisoformat(r["occurrence"]);datetime.fromisoformat(r["created"])
                    r["version"]=normalize_version(r["version"])
                    v=(r["family_id"],r["occurrence"],version_key(r["version"]))
                    if v in seen:raise ValueError("Duplicate document version")
                    seen.add(v);r["path_key"]=key(r["path"])
                else:datetime.fromisoformat(r["at"])
                c.execute("INSERT INTO "+t+"("+",".join(fields)+") VALUES("+",".join("?" for _ in fields)+")",tuple(r[f] for f in fields))
        if c.execute("PRAGMA foreign_key_check").fetchone():raise ValueError("Document relationships invalid")
    return store.path


def import_backup(state,session_path,obj,scope="all"):
    """Validate and stage first; archive current metadata before replacing. No real-file operations."""
    path=Path(session_path);path.parent.mkdir(parents=True,exist_ok=True)
    if not isinstance(obj,dict) or obj.get("format")!=FORMAT:
        legacy="all" if scope in ("all","session") else scope
        if legacy not in ("all","workspace","groups","bookmarks","quick"):raise ValueError("Select a matching Folio backup")
        return import_scope(state,legacy,obj),None
    if obj.get("version")!=1 or obj.get("scope") not in ("all","context","living","organizer","workspace","productivity") or not isinstance(obj.get("data"),dict):raise ValueError("Unsupported Folio backup")
    actual=obj["scope"];data=obj["data"]
    if scope!=actual:raise ValueError(f"Backup is {actual}; choose the corresponding import scope")
    candidate=deepcopy(state)
    if actual=="workspace":candidate=merge_workspace(state,data)
    if actual=="all":candidate=validate(deepcopy(data["session"]))
    if actual=="productivity":
        candidate["Tools"]=deepcopy(data["tools"]);validate(candidate)
    if actual=="context":
        context=validate_context(deepcopy(data["context"]))
        # Map saved workspace identities by exact ID or unique matching name. Keep
        # unmatched metadata and snapshots accessible in the all-timeline view.
        by_name={}
        for w in candidate["Workspaces"]:by_name.setdefault(w["Name"],[]).append(w["Id"])
        ids={w["Id"] for w in candidate["Workspaces"]}
        mapping={}
        for w in data.get("workspaces",[]):
            if w["id"] in ids:mapping[w["id"]]=w["id"]
            elif len(by_name.get(w["name"],[]))==1:mapping[w["id"]]=by_name[w["name"]][0]
        for field in ("lenses","focus"):
            original=context[field]
            for old,new in mapping.items():
                if old!=new and old in original:original[new]=list(dict.fromkeys(original.get(new,[])+original.pop(old)))
        candidate["Context"]=context
        validate(candidate)
    with tempfile.TemporaryDirectory(prefix=".folio-import-",dir=path.parent) as d:
        stage=Path(d);changes=[]
        if actual in ("all","living"):
            db=stage_docs(data["living"],stage)
            changes.append((db,path.with_name("living-documents.sqlite3")))
        if actual in ("all","organizer"):
            settings,histories=validate_organizer(data["organizer"])
            p=stage/"organizer-settings.json";atomic_write(p,settings);changes.append((p,path.with_name(p.name)))
            # Imported history is for audit only; never arm Undo from an external backup.
            hdir=path.with_name("organizer-history");hdir.mkdir(exist_ok=True)
            known=set()
            for existing in hdir.glob("*.json"):
                try:
                    old=read(existing);old.pop("imported_archive",None);known.add(hashlib.sha256(json.dumps(old,sort_keys=True).encode()).hexdigest())
                except Exception:pass
            for batch in histories:
                batch.pop("imported_archive",None)
                digest=hashlib.sha256(json.dumps(batch,sort_keys=True).encode()).hexdigest()
                if digest in known:continue
                known.add(digest);batch["imported_archive"]=True
                name="imported-"+digest+".json";p=stage/name;atomic_write(p,batch);changes.append((p,hdir/name))
        if actual in ("all","context","workspace","productivity"):
            p=stage/"new-session.json";atomic_write(p,candidate);changes.append((p,path))
        # Save a complete pre-import recovery bundle before any replacements.
        recovery=path.with_name("pre-import-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")+".json")
        atomic_write(recovery,bundle(state,path,"all"))
        originals=[]
        try:
            for i,(src,dst) in enumerate(changes):
                old=stage/f"original-{i}"
                if dst.exists():shutil.copy2(dst,old)
                originals.append((dst,old if old.exists() else None))
                os.replace(src,dst)
        except Exception:
            for dst,old in reversed(originals):
                if old and old.exists():os.replace(old,dst)
                elif dst.exists():dst.unlink()
            raise
    return candidate,recovery
