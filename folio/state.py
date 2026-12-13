"""Versioned session storage. Compatible with the original .NET JSON format."""
from __future__ import annotations
import json
import os
import shutil
import tempfile
import uuid
from pathlib import Path

HOME = str(Path.home())
COLORS = ("#3B82F6", "#16A34A", "#9333EA", "#D97706", "#DB2777", "#64748B")
MAX_BYTES = 16 * 1024 * 1024


def uid():
    return str(uuid.uuid4())


def tab(path=HOME, group=None):
    return {"Id": uid(), "Path": str(path), "GroupId": group, "Back": [], "Forward": []}


def workspace(name, path=HOME):
    t = tab(path)
    return {"Id": uid(), "Name": name, "Tabs": [t], "Groups": [], "ActiveTab": t["Id"]}


def fresh():
    return {"Version": 1, "ActiveWorkspace": 0, "Workspaces": [workspace("Personal")],
            "Bookmarks": [], "Quick": [{"Name": n, "Path": str(Path.home() / n)} for n in ("Desktop", "Downloads", "Documents")] + [{"Name": "Home", "Path": HOME}]}


def state_path():
    return Path(os.getenv("LOCALAPPDATA") or (Path.home() / ".local" / "share")) / "Folio" / "session.json"


def read(path):
    p = Path(path)
    if p.stat().st_size > MAX_BYTES:
        raise ValueError("File exceeds 16 MB")
    return json.loads(p.read_text(encoding="utf-8-sig"))


def _name(v):
    if not isinstance(v, str) or not v.strip() or len(v) > 32768:
        raise ValueError("Invalid name or path")
    return v


def validate_workspace(w):
    _name(w["Name"])
    ts, gs = w["Tabs"], w["Groups"]
    if not isinstance(ts, list) or len(ts) > 2000 or not isinstance(gs, list) or len(gs) > 2000:
        raise ValueError("Invalid tabs or groups")
    ids = set()
    for g in gs:
        gid = _name(g["Id"])
        if gid in ids:
            raise ValueError("Duplicate group ID")
        ids.add(gid)
        _name(g["Name"])
        if g.get("Color") not in COLORS:
            g["Color"] = COLORS[(len(ids)-1) % len(COLORS)]
    for g in gs:
        g["Collapsed"] = bool(g.get("Collapsed", False))
    if not ts:
        ts.append(tab())
    tabids = set()
    for t in ts:
        tid = _name(t["Id"])
        if tid in tabids:
            raise ValueError("Duplicate tab ID")
        tabids.add(tid)
        _name(t["Path"])
        for key in ("Back", "Forward"):
            seq = t.get(key, [])
            if not isinstance(seq, list):
                raise ValueError("Invalid history")
            t[key] = [_name(p) for p in seq[-100:]]
        if t.get("GroupId") not in ids:
            t["GroupId"] = None
    from .tabs import units
    units(w)
    if w.get("ActiveTab") not in tabids:
        w["ActiveTab"] = ts[0]["Id"]
    if not isinstance(w.get("Id"),str) or not w["Id"]:
        w["Id"]=uid()
    return w


def validate(s):
    if not isinstance(s, dict) or s.get("Version") != 1:
        raise ValueError("Unsupported session version")
    ws = s.get("Workspaces")
    if not isinstance(ws, list) or not 1 <= len(ws) <= 200:
        raise ValueError("Invalid workspaces")
    seen_workspaces=set()
    for w in ws:
        validate_workspace(w)
        if w["Id"] in seen_workspaces:w["Id"]=uid()
        seen_workspaces.add(w["Id"])
    from .context import empty, validate_context
    if "Context" not in s:s["Context"]=empty()
    validate_context(s["Context"])
    for k in ("Bookmarks", "Quick"):
        values = s.get(k)
        if not isinstance(values, list) or len(values) > 10000:
            raise ValueError("Invalid locations")
        for item in values:
            _name(item["Name"])
            _name(item["Path"])
    i = s.get("ActiveWorkspace", 0)
    s["ActiveWorkspace"] = min(max(i, 0), len(ws)-1) if type(i) is int else 0
    from .productivity import validate_tools
    validate_tools(s)
    return s


def atomic_write(path, data, backup=False):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    if len(payload) > MAX_BYTES:
        raise ValueError("Session exceeds 16 MB")
    def replace(dest, content):
        fd, temp = tempfile.mkstemp(dir=p.parent, prefix=".folio-")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(content)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, dest)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)
    if backup and p.exists():
        try:
            old = p.read_bytes()
            validate(json.loads(old))
            replace(p.with_suffix(p.suffix + ".bak"), old)
        except (ValueError, KeyError, TypeError):
            pass  # Don't overwrite a good backup with corrupt primary state.
    replace(p, payload)
    if os.name != "nt":
        fd = os.open(p.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def load(path):
    p = Path(path)
    for candidate in (p, p.with_suffix(p.suffix + ".bak")):
        try:
            return validate(read(candidate)), "Session restored" if candidate == p else "Recovered previous session"
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            pass
    return fresh(), "Ready" if not p.exists() else "Session unavailable; new workspace"


def export_scope(s, scope):
    w = s["Workspaces"][s["ActiveWorkspace"]]
    if scope == "all":
        return s
    if scope == "workspace":
        return w
    if scope == "groups":
        return {"Name": w["Name"], "Groups": w["Groups"], "Tabs": [t for t in w["Tabs"] if t["GroupId"]], "ActiveTab": w["ActiveTab"]}
    return s[{"bookmarks": "Bookmarks", "quick": "Quick"}[scope]]


def import_scope(s, scope, data):
    from copy import deepcopy
    s, data = deepcopy(s), deepcopy(data)
    if scope == "all":
        return validate(data)
    if scope in ("workspace", "groups"):
        w = validate({"Version": 1, "Workspaces": [data], "Bookmarks": [], "Quick": []})["Workspaces"][0]
        if scope == "workspace":
            s["Workspaces"].append(w)
            s["ActiveWorkspace"] = len(s["Workspaces"])-1
        else:
            dst = s["Workspaces"][s["ActiveWorkspace"]]
            remap = {}
            for g in w["Groups"]:
                old = g["Id"]
                g["Id"] = uid()
                remap[old] = g["Id"]
                dst["Groups"].append(g)
            for t in w["Tabs"]:
                if t["GroupId"] in remap:
                    t["Id"] = uid()
                    t["GroupId"] = remap[t["GroupId"]]
                    dst["Tabs"].append(t)
    else:
        if not isinstance(data, list):
            raise ValueError("Expected list of locations")
        s[{"bookmarks": "Bookmarks", "quick": "Quick"}[scope]].extend(data)
    return validate(s)
