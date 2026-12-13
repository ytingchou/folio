"""Local-only, non-recursive file triage and recoverable, no-overwrite moves."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
import hashlib
import os
from pathlib import Path
import re
import stat
import time
import uuid
from .state import atomic_write, read

CATEGORIES = {
    "Meetings": "01_Work/Meetings",
    "Projects": "01_Work/Projects",
    "Work notes": "01_Work/Working_Notes",
    "Logs": "02_Logs",
    "Temporary": "03_Temporary",
    "Reference": "04_Reference",
    "Personal": "05_Personal",
    "Media": "06_Media",
    "Archive": "99_Archive",
}
SENSITIVE = re.compile(r"credential|password|passwd|passphrase|secret|token|api[-_ ]?key|private[-_ ]?key|帳[號号密]|密[碼码]|登入資訊|金鑰|憑證", re.I)
SENSITIVE_EXT = {".pem", ".key", ".pfx", ".p12", ".kdbx", ".keystore", ".env"}
MEET = re.compile(r"meeting|minutes|mom(?:[_ .-]|$)|會議|会议|紀要|纪要|會談|meeting[-_ ]?note", re.I)
TEMP = re.compile(r"(?:^|[ _.-])(?:tmp|temp|scratch|draft|throwaway)(?:[ _.-]|$)|暫存|临时|草稿", re.I)
LOG = re.compile(r"(?:^|[ _.-])(?:log|trace|debug|dump)(?:[ _.-]|$)|日誌|日志", re.I)
WORK = re.compile(r"work[-_ ]?note|note[s]?[-_ ]|工作紀錄|工作記錄|工作筆記|交接|todo|memo", re.I)
SKIP = {".lnk", ".url", ".exe", ".msi", ".bat", ".cmd", ".ps1", ".reg", ".sys", ".dll", ".desktop"}
REFERENCE = {".pdf", ".docx", ".pptx", ".xlsx", ".doc", ".ppt", ".xls", ".odt"}
MEDIA = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".mov", ".mp3", ".wav", ".heic"}
TEXTLIKE = {".txt", ".md", ".markdown", ".csv", ".json", ".yaml", ".yml", ".ini", ".conf", ".xml", ".properties", ".toml", ".rtf"}


def key(path):
    return os.path.normcase(os.path.abspath(os.fspath(path)))


def sensitive_name(path):
    p = Path(path)
    return bool(SENSITIVE.search(p.name) or p.suffix.lower() in SENSITIVE_EXT or p.name.lower().startswith(".env") or p.name.lower() in {"id_rsa", "id_ed25519", "known_hosts"})


def protected_path(path, protected=()):
    p = Path(path)
    keys = {key(x) for x in protected}
    return any(sensitive_name(x) or key(x) in keys for x in (p, *p.parents))


def blocked_file(p):
    st = p.lstat()
    return (not stat.S_ISREG(st.st_mode) or p.is_symlink()
            or bool(getattr(st, "st_file_attributes", 0) & (0x400 | 0x2 | 0x4))
            or p.name.startswith(".") or p.name.lower() in {"desktop.ini", "thumbs.db", "ntuser.dat"}
            or p.suffix.lower() in SKIP or protected_path(p))


@dataclass
class Item:
    path: Path
    category: str
    reason: str
    age: float
    size: int
    mtime_ns: int
    hold: bool = False
    recent: bool = False
    checked: bool = False
    project: str = ""
    # Suggestions are never automatic permission to move.
    confident: bool = False


def classify(p, st, protected, now=None):
    age = max(0, ((time.time() if now is None else now) - st.st_mtime)/86400)
    name = p.name
    ext = p.suffix.lower()
    if protected_path(p, protected):
        cat, reason, hold, confident = "Protected", "Credential-like name or manually protected; never moved", True, False
    elif stat.S_ISDIR(st.st_mode):
        cat, reason, hold, confident = "Active folder", "Folders stay in place; open to review individual files", True, False
    elif blocked_file(p):
        cat, reason, hold, confident = "Protected", "System, shortcut, hidden, executable or link", True, False
    elif MEET.search(name):
        cat, reason, hold, confident = "Meetings", "Meeting keyword", False, True
    elif ext == ".log" or LOG.search(name):
        cat, reason, hold, confident = "Logs", "Log / trace filename", False, True
    elif ext in {".tmp", ".bak", ".swp", ".temp"} or TEMP.search(name):
        cat, reason, hold, confident = "Temporary", "Temporary filename or extension", False, True
    elif WORK.search(name):
        cat, reason, hold, confident = "Work notes", "Working-note filename", False, True
    elif ext in REFERENCE:
        cat, reason, hold, confident = "Reference", "Document extension; confirm purpose", False, False
    elif ext in MEDIA:
        cat, reason, hold, confident = "Media", "Media extension", False, False
    else:
        cat, reason, hold, confident = "Review", "Unknown purpose; choose category manually", False, False
    if ext in TEXTLIKE:
        # Ambiguous text files may contain credentials even if their names look ordinary.
        confident = False
        reason += "; text may contain credentials — individually review"
    return Item(p,cat,reason,age,st.st_size,st.st_mtime_ns,hold,age<7,False,"",confident)


def scan(source, protected=(), limit=10000):
    source = Path(source)
    protected = {key(x) for x in protected}
    rows = []
    skipped = 0
    with os.scandir(source) as entries:
        for e in entries:
            if len(rows) >= limit:
                skipped += 1
                break
            try:
                p = Path(e.path)
                rows.append(classify(p, e.stat(follow_symlinks=False), protected))
            except OSError:
                skipped += 1
    rows.sort(key=lambda i: (not i.hold, i.recent, i.category, i.path.name.casefold()))
    return rows, skipped


def destination(root, item):
    if item.category not in CATEGORIES:
        raise ValueError("Choose a destination category")
    root = Path(root).resolve()
    path = root / CATEGORIES[item.category]
    if item.category == "Projects":
        label = item.project.strip()
        if not label or label in {".",".."} or any(c in label for c in '/\\:*?"<>|') or label.endswith((".", " ")):
            raise ValueError("Projects require a safe project name")
        path /= label
    if item.category in {"Meetings", "Logs", "Temporary"}:
        date = datetime.fromtimestamp(item.mtime_ns / 1e9)
        path /= date.strftime("%Y")
        path /= date.strftime("%Y-%m")
    dest = path / item.path.name
    if not dest.resolve().is_relative_to(root):
        raise ValueError("Destination escapes library root")
    return dest


def fingerprint(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        while chunk := f.read(1024*1024):
            h.update(chunk)
    return h.hexdigest()


def _copy_verified(src, dst, expected_size, expected_mtime, record, persist, expected_hash=None):
    src, dst = Path(src), Path(dst)
    st = src.lstat()
    if blocked_file(src) or st.st_size != expected_size or st.st_mtime_ns != expected_mtime:
        raise ValueError("File changed since scan or is protected; rescan")
    if dst.exists() or dst.is_symlink():
        raise FileExistsError("Destination already exists")
    dst.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation: even if a collision appears after review, never overwrite.
    h = hashlib.sha256()
    with src.open("rb") as f, dst.open("xb") as out:
        while chunk := f.read(1024*1024):
            h.update(chunk)
            out.write(chunk)
        out.flush()
        os.fsync(out.fileno())
    digest = h.hexdigest()
    if fingerprint(dst) != digest or (expected_hash and digest != expected_hash):
        raise IOError("Copy verification failed; source retained")
    current = src.lstat()
    if (current.st_size,current.st_mtime_ns,current.st_ino) != (st.st_size,st.st_mtime_ns,st.st_ino) or fingerprint(src) != digest:
        raise IOError("Source changed during copy; both copies retained")
    os.utime(dst, ns=(st.st_atime_ns,st.st_mtime_ns))
    record["sha256"] = digest
    record["status"] = "verified"
    persist()
    src.unlink()
    record["status"] = "moved"
    persist()


def execute(root, source, rows, journal_dir, protected=()):
    root, source = Path(root).resolve(), Path(source).resolve()
    if root == source or root.is_relative_to(source) or source.is_relative_to(root):
        raise ValueError("Source and destination library must be separate")
    if not root.parent.is_dir() and not root.is_dir():
        raise ValueError("Destination drive or parent unavailable")
    rows = [i for i in rows if i.checked]
    if not rows:
        raise ValueError("No files selected")
    protected = {key(x) for x in protected}
    records = []
    for i in rows:
        if i.hold or protected_path(i.path, protected) or i.path.parent.resolve() != source:
            raise ValueError("Protected or out-of-scope file selected")
        dest = destination(root,i)
        records.append({"source":str(i.path.absolute()),"destination":str(dest),"size":i.size,"mtime_ns":i.mtime_ns,"status":"planned"})
    journal = Path(journal_dir) / (datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8]+".json")
    batch = {"version":1,"created":datetime.now().isoformat(timespec="seconds"),"root":str(root),"records":records}
    def persist():
        atomic_write(journal,batch)
    persist()
    for r in records:
        try:
            dst=Path(r["destination"])
            if not dst.resolve().is_relative_to(root):
                raise ValueError("Destination escaped library root")
            _copy_verified(r["source"],dst,r["size"],r["mtime_ns"],r,persist)
        except Exception as exc:
            # Preserve a verified record if interruption happens after copy or unlink.
            if r["status"] != "verified":
                r["status"] = "failed"
            r["error"] = str(exc)
            persist()
    return journal,batch


def undo(journal, protected=()):
    batch = read(journal)
    if batch.get("version") != 1:
        raise ValueError("Invalid journal")
    def persist():
        atomic_write(journal,batch)
    for r in reversed(batch["records"]):
        if r.get("status") not in {"moved","verified"}:
            continue
        src,dst=Path(r["source"]),Path(r["destination"])
        try:
            if protected_path(src, protected) or protected_path(dst, protected):
                raise ValueError("Protected path; no undo")
            if src.exists() or src.is_symlink():
                raise FileExistsError("Original path already exists; no overwrite")
            if blocked_file(dst) or not dst.is_file() or not r.get("sha256") or fingerprint(dst)!=r["sha256"]:
                raise ValueError("Destination changed or protected; no undo")
            st=dst.stat()
            # Original parent must still exist; don't rebuild deleted project directories.
            if not src.parent.is_dir():
                raise ValueError("Original folder no longer exists")
            if src.resolve()==dst.resolve():
                raise ValueError("Invalid journal paths")
            def save_reverse():
                persist()
            temp={"status":"planned"}
            _copy_verified(dst,src,st.st_size,st.st_mtime_ns,temp,save_reverse,r["sha256"])
            r["status"]="undone"
            r.pop("error",None)
        except Exception as exc:
            r["error"]="Undo: "+str(exc)
        persist()
    return batch


def settings_path(session_path):
    return Path(session_path).with_name("organizer-settings.json")


def load_settings(session_path):
    try:
        d=read(settings_path(session_path))
        if not isinstance(d,dict):
            return {}
        return d
    except (OSError,ValueError,TypeError):
        return {}
