"""Local productivity metadata and conservative, recoverable file transactions."""
from __future__ import annotations
import fnmatch
import os
import re
import stat
import time
from pathlib import Path, PureWindowsPath, PurePosixPath
from datetime import datetime
from .state import atomic_write, read, uid
from .organizer import fingerprint, protected_path, load_settings

def absolute(p):
    return isinstance(p,str) and len(p)<=32768 and (PureWindowsPath(p).is_absolute() or PurePosixPath(p).is_absolute())

def validate_tools(s):
    t=s.setdefault("Tools",{"collections":[],"mappings":[]})
    if not isinstance(t,dict):raise ValueError("Invalid productivity metadata")
    for k in ("collections","mappings"):
        rows=t.setdefault(k,[])
        if not isinstance(rows,list) or len(rows)>200:raise ValueError("Too many productivity settings")
        for r in rows:
            if not isinstance(r,dict):raise ValueError("Invalid setting")
            if k=="collections":
                if not isinstance(r.get("name"),str) or not r["name"].strip() or not absolute(r.get("root")) or not isinstance(r.get("pattern"),str) or not r["pattern"] or len(r["pattern"])>256 or type(r.get("days")) is not int or not 0<=r["days"]<=36500:raise ValueError("Invalid smart collection")
            elif not absolute(r.get("source")) or not absolute(r.get("target")):raise ValueError("Invalid path mapping")
    for w in s["Workspaces"]:
        if "SplitPath" in w and not absolute(w["SplitPath"]):raise ValueError("Invalid split path")
        if "SplitEnabled" in w and type(w["SplitEnabled"]) is not bool:raise ValueError("Invalid split state")
        if "Terminal" in w:
            x=w["Terminal"]
            if not isinstance(x,dict) or x.get("kind") not in ("PowerShell","VS Code","WSL") or not absolute(x.get("folder")):raise ValueError("Invalid terminal shortcut")
    return t

def remap(path,mappings):
    # Match whole path components, longest prefix wins; one hop only.
    matches=[]
    for r in mappings:
        cls=PureWindowsPath if PureWindowsPath(r["source"]).is_absolute() else PurePosixPath
        try:tail=cls(path).relative_to(cls(r["source"]))
        except ValueError:continue
        dst=PureWindowsPath(r["target"]) if PureWindowsPath(r["target"]).is_absolute() else PurePosixPath(r["target"])
        matches.append((len(cls(r["source"]).parts),str(dst.joinpath(*tail.parts))))
    return max(matches,key=lambda x:x[0])[1] if matches else path

def collection_scan(root,pattern,days,protected=(),limit=5000):
    """Immediate children only, no recursive traversal, content, or symlink following."""
    out=[];count=0;cutoff=time.time()-days*86400
    with os.scandir(root) as entries:
        for e in entries:
            count+=1
            if count>limit:break
            if not fnmatch.fnmatch(e.name.casefold(),pattern.casefold()):continue
            if protected_path(e.path,protected) or e.is_symlink():continue
            try:
                st=e.stat(follow_symlinks=False)
                if not stat.S_ISREG(st.st_mode) or (days and st.st_mtime<cutoff):continue
                out.append((e.path,st.st_size,st.st_mtime))
            except OSError:continue
    return sorted(out,key=lambda r:r[0].casefold()),count>limit

def safe_filename(name):
    if not name or name in (".","..") or name[-1] in " ." or any(c in name for c in '/\\:*?"<>|') or any(ord(c)<32 for c in name) or re.match(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)",name,re.I):
        raise ValueError("Invalid Windows filename: "+name)
    return name

def rename_plan(paths,prefix,suffix,find,replace,number=False):
    result=[]
    for i,p in enumerate(paths,1):
        p=Path(p);stem=p.stem.replace(find,replace) if find else p.stem
        name=safe_filename(prefix+(f"{i:03d}_" if number else "")+stem+suffix+p.suffix)
        dst=p.with_name(name)
        if str(p)!=str(dst):result.append((p,dst))
    # No cycles / case-only renames / replacement; no filesystem access for preview.
    keys=[os.path.normcase(str(b)).casefold() for a,b in result]
    sources={os.path.normcase(str(a)).casefold() for a,b in result}
    if len(keys)!=len(set(keys)) or any(k in sources for k in keys):raise ValueError("Conflicting or case-only names; choose distinct unused names")
    return result

def identity(p):
    st=Path(p).lstat()
    if not stat.S_ISREG(st.st_mode) or p.is_symlink() or getattr(st,"st_file_attributes",0)&1024:raise ValueError("Only regular non-reparse files are supported")
    return [st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns]

def rename_exclusive(src,dst):
    if os.name=="nt":os.rename(src,dst) # Windows rename refuses existing target
    else:
        os.link(src,dst,follow_symlinks=False)
        src.unlink()

def journal_dir(session):return Path(session).with_name("file-journal")
def journals(session):return sorted(journal_dir(session).glob("*.json"),reverse=True)

def transact(session,plans):
    """Same-volume regular-file moves/renames only. Durable local intent before mutation."""
    plans=[(Path(a).absolute(),Path(b).absolute()) for a,b in plans]
    if not plans or len(plans)>1000:raise ValueError("Select 1–1000 files")
    protected=load_settings(session).get("protected",[])
    records=[];seen=set();sources={str(a).casefold() for a,b in plans}
    for a,b in plans:
        safe_filename(b.name)
        if protected_path(a,protected) or protected_path(b,protected):raise ValueError("Protected file; use approved handling")
        if str(b).casefold() in seen or str(b).casefold() in sources or os.path.lexists(b):raise FileExistsError(str(b))
        seen.add(str(b).casefold())
        ident=identity(a)
        if b.parent.stat().st_dev!=ident[0]:raise ValueError("Cross-volume move: use Desktop Organizer or copy manually")
        digest=fingerprint(a)
        if identity(a)!=ident:raise ValueError("Source changed during review")
        records.append({"source":str(a),"destination":str(b),"identity":ident,"sha256":digest,"status":"planned"})
    p=journal_dir(session)/(datetime.now().strftime("%Y%m%d-%H%M%S-%f")+"-"+uid()+".json")
    batch={"version":1,"records":records}
    atomic_write(p,batch)
    for r in records:
        a,b=Path(r["source"]),Path(r["destination"])
        try:
            if identity(a)!=r["identity"] or fingerprint(a)!=r["sha256"]:raise ValueError("Source changed")
            r["status"]="moving";atomic_write(p,batch)
            rename_exclusive(a,b)
            r["status"]="moved"
        except Exception as exc:r["error"]=str(exc)
        atomic_write(p,batch)
        if r["status"]!="moved":break
    return p,batch

def undo(session,p):
    p=Path(p)
    if p not in journals(session):raise ValueError("Unknown local journal")
    batch=read(p);protected=load_settings(session).get("protected",[])
    for r in reversed(batch["records"]):
        if r["status"] not in ("moved","moving","undoing"):continue
        a,b=Path(r["source"]),Path(r["destination"])
        try:
            if protected_path(a,protected) or protected_path(b,protected):raise ValueError("Protected path")
            if os.path.lexists(a):raise FileExistsError("Original path occupied; no overwrite")
            if identity(b)!=r["identity"] or fingerprint(b)!=r["sha256"]:raise ValueError("Destination changed; no undo")
            r["status"]="undoing";atomic_write(p,batch)
            rename_exclusive(b,a);r["status"]="undone";r.pop("error",None)
        except Exception as e:r["error"]=str(e)
        atomic_write(p,batch)
    return batch

def network_path(p):
    if str(p).startswith(("\\\\","//")):return True
    if os.name=="nt":
        import ctypes
        drive=PureWindowsPath(p).drive
        if drive:
            # Unknown/disconnected drives also use probe.
            return ctypes.windll.kernel32.GetDriveTypeW(drive+"\\") in (0,1,4)
    return False
