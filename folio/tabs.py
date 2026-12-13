"""Persistent tab strip layout and group drag/drop semantics."""
from __future__ import annotations

GROUP_PREFIX = "group:"


def group_key(gid):
    return GROUP_PREFIX + gid


def is_group(key):
    return isinstance(key, str) and key.startswith(GROUP_PREFIX)


def group_id(key):
    return key[len(GROUP_PREFIX):]


def units(w):
    """Normalize layout; group members are kept contiguous in the strip."""
    keys = []
    groups = {g["Id"] for g in w["Groups"]}
    for t in w["Tabs"]:
        key = group_key(t["GroupId"]) if t.get("GroupId") in groups else t["Id"]
        if key not in keys:
            keys.append(key)
    for g in w["Groups"]:
        key = group_key(g["Id"])
        if key not in keys:
            keys.append(key)
    valid = set(keys)
    saved = w.get("TabOrder", [])
    result = []
    for k in (saved if isinstance(saved, list) else []) + keys:
        if isinstance(k, str) and k in valid and k not in result:
            result.append(k)
    w["TabOrder"] = result
    return result


def group_for(w, tid):
    return next((t.get("GroupId") for t in w["Tabs"] if t["Id"] == tid), None)


def move(w, source, target, after=False):
    """Drop group headers as blocks; dropping tabs on groups joins the group."""
    if source == target:
        return False
    order = units(w)
    if is_group(source):
        if source not in order:
            return False
        dest = target if is_group(target) else (group_key(group_for(w, target)) if group_for(w, target) else target)
        if dest == source:
            return False
        order.remove(source)
        i = order.index(dest) + int(after) if dest in order else len(order)
        order.insert(i, source)
        return True
    t = next((t for t in w["Tabs"] if t["Id"] == source), None)
    if t is None:
        return False
    if is_group(target):
        gid = group_id(target)
        if not any(g["Id"] == gid for g in w["Groups"]):
            return False
        t["GroupId"] = gid
        w["Tabs"].remove(t)
        members = [i for i, x in enumerate(w["Tabs"]) if x.get("GroupId") == gid]
        w["Tabs"].insert(members[-1] + 1 if members else len(w["Tabs"]), t)
    else:
        dest = next((x for x in w["Tabs"] if x["Id"] == target), None)
        if dest is None:
            # Dropping at the end detaches the tab from its group.
            t["GroupId"] = None
            w["Tabs"].remove(t)
            w["Tabs"].append(t)
            order = units(w)
            order.remove(source)
            order.append(source)
            return True
        t["GroupId"] = dest.get("GroupId")
        w["Tabs"].remove(t)
        w["Tabs"].insert(w["Tabs"].index(dest) + int(after), t)
    order = units(w)
    if not t["GroupId"] and target in order:
        order.remove(source)
        order.insert(order.index(target) + int(after), source)
    return True
