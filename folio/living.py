"""Local document families, version/occurrence planning, and no-overwrite copying."""
from __future__ import annotations
import calendar
from contextlib import contextmanager
from datetime import date, datetime, timedelta
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import string
from .organizer import blocked_file, key, protected_path, fingerprint
from .organizer import load_settings

STATUSES = ("Draft", "Ready for Review", "Under Review", "Revision", "Approved")
CADENCES = ("Version only", "Daily", "Weekly", "Biweekly", "Monthly", "Custom days")
TEMPLATES = ("{name}_{date}_{version}", "{name}_{date_iso}_{version}", "{name}_{week_year}_W{week}_{version}", "{name}_{date}", "{name}_{version}_{status}")
TOKENS = {"name","date","date_iso","year","week_year","week","version","status","time"}
VERSION_RE = re.compile(r"^v?(\d+)\.(\d+)(?:\.(\d+))?$",re.I)
RESERVED = re.compile(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)",re.I)


def normalize_version(value):
    m=VERSION_RE.fullmatch(value.strip())
    if not m:
        raise ValueError("Use v1.0 or v1.0.1")
    nums=[int(v) for v in m.groups() if v is not None]
    if any(v>999999 for v in nums):
        raise ValueError("Version component too large")
    return "v"+".".join(map(str,nums))


def version_key(v):
    nums=list(map(int,normalize_version(v)[1:].split(".")))
    return tuple((nums+[0,0,0])[:3])


def bump_version(v, kind):
    a,b,c=version_key(v)
    if kind=="Major":return f"v{a+1}.0"
    if kind=="Minor":return f"v{a}.{b+1}"
    if kind=="Patch":return f"v{a}.{b}.{c+1}"
    raise ValueError("Unknown version increment")


def infer(path):
    p=Path(path)
    stem=p.stem
    m=re.search(r"(?<!\d)(20\d{2})[-_]?(\d{2})[-_]?(\d{2})(?!\d)",stem)
    stamp=date.today()
    if m:
        try:stamp=date(*map(int,m.groups()))
        except ValueError:m=None
    v=re.search(r"(?<![a-z0-9])v(\d+\.\d+(?:\.\d+)?)(?!\d)",stem,re.I)
    ver=normalize_version(v.group(0)) if v else "v1.0"
    if m:stem=stem.replace(m.group(0),"")
    if v:stem=stem.replace(v.group(0),"")
    name=re.sub(r"[_ -]{2,}","_",stem).strip(" _-.") or p.stem
    return name,stamp.isoformat(),ver


def next_date(previous, cadence, custom_days=7, anchor_day=None):
    d=date.fromisoformat(previous)
    if cadence=="Monthly":
        y,m=(d.year+1,1) if d.month==12 else (d.year,d.month+1)
        return date(y,m,min(anchor_day or d.day,calendar.monthrange(y,m)[1])).isoformat()
    days={"Daily":1,"Weekly":7,"Biweekly":14,"Custom days":int(custom_days)}.get(cadence)
    if not days or not 1<=days<=366:
        raise ValueError("Choose a recurring cadence")
    return (d+timedelta(days=days)).isoformat()


def render_name(template,name,stamp,version,status,suffix,now=None):
    d=date.fromisoformat(stamp)
    v=normalize_version(version)
    iso=d.isocalendar()
    if not name.strip() or not template.strip() or len(template)>240:
        raise ValueError("Name and template are required")
    for _,field,spec,conversion in string.Formatter().parse(template):
        if field is not None and (field not in TOKENS or spec or conversion):
            raise ValueError("Unsupported template token: "+field)
    values=dict(name=name,date=d.strftime("%Y%m%d"),date_iso=d.isoformat(),year=str(d.year),week_year=str(iso.year),week=f"{iso.week:02}",version=v,status=status.replace(" ","_"),time=(now or datetime.now()).strftime("%H%M"))
    stem=template.format(**values)
    if not stem or stem in (".","..") or stem.endswith((".", " ")) or any(c in stem for c in '/\\:*?"<>|' ) or any(ord(c)<32 for c in stem) or RESERVED.match(stem):
        raise ValueError("Generated filename is not Windows-safe")
    result=stem+suffix
    if len(result)>240:
        raise ValueError("Generated filename is too long")
    return result


class DocumentStore:
    def __init__(self,session_path):
        self.session_path=Path(session_path)
        self.path=self.session_path.with_name("living-documents.sqlite3")
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS families(
              id INTEGER PRIMARY KEY,name TEXT NOT NULL,template TEXT NOT NULL,
              cadence TEXT NOT NULL,custom_days INTEGER NOT NULL,anchor_day INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS documents(
              id INTEGER PRIMARY KEY,family_id INTEGER NOT NULL REFERENCES families(id),
              occurrence TEXT NOT NULL,version TEXT NOT NULL,path TEXT NOT NULL,
              path_key TEXT NOT NULL UNIQUE,status TEXT NOT NULL,notes TEXT NOT NULL DEFAULT '',
              parent_id INTEGER REFERENCES documents(id),created TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'ready',
              UNIQUE(family_id,occurrence,version));
            CREATE TABLE IF NOT EXISTS events(
              id INTEGER PRIMARY KEY,document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
              at TEXT NOT NULL,kind TEXT NOT NULL,detail TEXT NOT NULL);
            """)
    @contextmanager
    def connect(self):
        c=sqlite3.connect(self.path,timeout=10)
        c.row_factory=sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        try:
            with c:yield c
        finally:c.close()

    def _row(self,query,args=()):
        with self.connect() as c:
            r=c.execute(query,args).fetchone()
            return dict(r) if r else None

    def _rows(self,query,args=()):
        with self.connect() as c:return [dict(r) for r in c.execute(query,args)]

    def families(self):
        return self._rows("SELECT * FROM families ORDER BY name COLLATE NOCASE,id")

    def family(self,fid):
        return self._row("SELECT * FROM families WHERE id=?",(fid,))

    def documents(self,fid):
        return self._rows("SELECT * FROM documents WHERE family_id=? ORDER BY occurrence DESC,id DESC",(fid,))

    def document(self,did):
        return self._row("SELECT * FROM documents WHERE id=?",(did,))

    def for_path(self,p):
        return self._row("SELECT * FROM documents WHERE path_key=?",(key(p),))

    def events(self,did):
        return self._rows("SELECT * FROM events WHERE document_id=? ORDER BY id DESC",(did,))

    def _event(self,c,did,kind,detail):
        c.execute("INSERT INTO events(document_id,at,kind,detail) VALUES(?,?,?,?)",(did,datetime.now().isoformat(timespec="seconds"),kind,detail))

    def _safe_source(self,path):
        p=Path(path).absolute()
        protected=load_settings(self.session_path).get("protected",[])
        if not p.is_file() or blocked_file(p) or protected_path(p,protected):
            raise ValueError("Choose an existing, unprotected regular document; credential-like files and links are excluded")
        return p

    def _family_fields(self,name,template,cadence,days,stamp):
        if cadence not in CADENCES or not 1<=int(days)<=366:raise ValueError("Invalid recurrence")
        if not name.strip() or len(name)>160:raise ValueError("Document family name required")
        render_name(template,name,stamp,"v1.0","Draft",".pptx")
        return name.strip(),template,cadence,int(days),date.fromisoformat(stamp).day

    def _insert(self,c,fid,path,occ,ver,status="Draft",notes="",parent=None,state="ready"):
        date.fromisoformat(occ)
        ver=normalize_version(ver)
        if status not in STATUSES:raise ValueError("Invalid review status")
        # Compare numeric components too, so v1.0 and v1.0.0 cannot coexist.
        for r in c.execute("SELECT version FROM documents WHERE family_id=? AND occurrence=?",(fid,occ)):
            if version_key(r["version"])==version_key(ver):raise ValueError("This occurrence already has that version")
        cur=c.execute("INSERT INTO documents(family_id,occurrence,version,path,path_key,status,notes,parent_id,created,state) VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (fid,occ,ver,str(path),key(path),status,notes,parent,datetime.now().isoformat(timespec="seconds"),state))
        return cur.lastrowid

    def create_family(self,path,name,template,cadence,days,occ,ver):
        p=self._safe_source(path)
        fields=self._family_fields(name,template,cadence,days,occ)
        with self.connect() as c:
            fid=c.execute("INSERT INTO families(name,template,cadence,custom_days,anchor_day) VALUES(?,?,?,?,?)",fields).lastrowid
            did=self._insert(c,fid,p,occ if cadence!="Version only" else "0001-01-01",ver)
            self._event(c,did,"Registered","Existing source registered; no file changes")
        return fid,did

    def register(self,fid,path,occ,ver):
        p=self._safe_source(path);f=self.family(fid)
        if not f:raise ValueError("Family missing")
        with self.connect() as c:
            did=self._insert(c,fid,p,occ if f["cadence"]!="Version only" else "0001-01-01",ver)
            self._event(c,did,"Registered","Existing version registered")
        return did

    def settings(self,fid,name,template,cadence,days):
        f=self.family(fid)
        if not f:raise ValueError("Family missing")
        # Do not change the grouping semantics from a revision-only family to a recurrence or vice versa.
        if (f["cadence"]=="Version only")!=(cadence=="Version only"):
            raise ValueError("Create a separate family to change between version-only and recurring modes")
        fields=self._family_fields(name,template,cadence,days,date.today().isoformat())
        with self.connect() as c:c.execute("UPDATE families SET name=?,template=?,cadence=?,custom_days=? WHERE id=?",(*fields[:4],fid))

    def set_review(self,did,status,notes):
        if status not in STATUSES:raise ValueError("Invalid review status")
        d=self.document(did)
        if not d:raise ValueError("Version missing")
        with self.connect() as c:
            c.execute("UPDATE documents SET status=?,notes=? WHERE id=?",(status,notes,did))
            self._event(c,did,"Review",f"{d['status']} → {status}"+("\n"+notes if notes else ""))

    def latest(self,fid,occ=None):
        rows=[d for d in self.documents(fid) if d["state"]=="ready" and (occ is None or d["occurrence"]==occ)]
        return max(rows,key=lambda d:(d["occurrence"],version_key(d["version"]),d["id"])) if rows else None

    def plan_version(self,did,kind,stamp):
        d=self.document(did)
        if not d:raise ValueError("Source version missing")
        f=self.family(d["family_id"])
        if d["state"]!="ready":raise ValueError("Choose a ready source version")
        rows=[r for r in self.documents(f["id"]) if r["occurrence"]==d["occurrence"]]
        ver=bump_version(max(rows,key=lambda x:version_key(x["version"]))["version"],kind)
        return self._plan(d,f,d["occurrence"],stamp if f["cadence"]=="Version only" else d["occurrence"],ver)

    def plan_occurrence(self,fid,stamp=None,source_id=None):
        f=self.family(fid)
        if not f or f["cadence"]=="Version only":raise ValueError("This family is not recurring")
        current=self.latest(fid)
        if not current:raise ValueError("No ready source")
        target=stamp or next_date(current["occurrence"],f["cadence"],f["custom_days"],f["anchor_day"])
        if date.fromisoformat(target)<=date.fromisoformat(current["occurrence"]):
            raise ValueError("Next occurrence must be later than the latest occurrence")
        d=self.document(source_id) if source_id else current
        if not d or d["family_id"]!=fid or d["state"]!="ready":raise ValueError("Invalid source")
        return self._plan(d,f,target,target,"v1.0")

    def _plan(self,d,f,occ,stamp,ver):
        src=self._safe_source(d["path"])
        filename=render_name(f["template"],f["name"],stamp,ver,"Draft",src.suffix)
        dst=src.with_name(filename)
        if protected_path(dst,load_settings(self.session_path).get("protected",[])):
            raise ValueError("Generated destination is protected")
        if dst.exists() or dst.is_symlink() or self.for_path(dst):
            raise FileExistsError("Destination already exists. Choose another template/date; no overwrite.")
        return dict(source_id=d["id"],family_id=f["id"],source=str(src),destination=str(dst),occurrence=occ,version=ver,stamp=stamp)

    def copy(self,plan,notes=""):
        # Plan from user-confirmed fields; verify source and target again. Journaling keeps
        # interrupted copies identifiable without ever deleting/overwriting an original.
        src=self._safe_source(plan["source"]);dst=Path(plan["destination"])
        d=self.document(plan["source_id"]);f=self.family(plan["family_id"])
        if not d or not f or d["family_id"]!=f["id"] or key(d["path"])!=key(src) or d["state"]!="ready":
            raise ValueError("Source changed. Reopen the preview.")
        if dst.parent!=src.parent or dst.exists() or dst.is_symlink() or protected_path(dst,load_settings(self.session_path).get("protected",[])):
            raise ValueError("Destination changed or is protected")
        with self.connect() as c:
            did=self._insert(c,f["id"],dst,plan["occurrence"],plan["version"],notes=notes,parent=d["id"],state="pending")
            self._event(c,did,"Copy planned",f"From version {d['version']}")
        try:
            st=src.stat();h=hashlib.sha256()
            with src.open("rb") as inp,dst.open("xb") as out:
                while chunk:=inp.read(1024*1024):
                    h.update(chunk);out.write(chunk)
                out.flush();os.fsync(out.fileno())
            current=src.stat()
            if (st.st_size,st.st_mtime_ns,st.st_ino)!=(current.st_size,current.st_mtime_ns,current.st_ino) or fingerprint(dst)!=h.hexdigest() or fingerprint(src)!=h.hexdigest():
                raise IOError("Source changed or copy verification failed; original preserved")
            with self.connect() as c:
                c.execute("UPDATE documents SET state='ready' WHERE id=?",(did,))
                self._event(c,did,"Created","Verified copy; original preserved")
        except Exception as exc:
            with self.connect() as c:
                c.execute("UPDATE documents SET state='failed' WHERE id=?",(did,))
                self._event(c,did,"Copy failed",str(exc))
            raise RuntimeError("Copy not verified. Original retained; inspect failed record and any partial destination.") from exc
        return self.document(did)

    def relink(self,did,path):
        p=self._safe_source(path)
        d=self.document(did)
        if not d or d["state"]!="ready":raise ValueError("Only ready records can be relinked")
        with self.connect() as c:
            c.execute("UPDATE documents SET path=?,path_key=? WHERE id=?",(str(p),key(p),did))
            self._event(c,did,"Relinked","User selected new path")

    def forget_failed(self,did):
        d=self.document(did)
        if not d or d["state"]=="ready":raise ValueError("Only incomplete records can be removed")
        with self.connect() as c:c.execute("DELETE FROM documents WHERE id=?",(did,))
