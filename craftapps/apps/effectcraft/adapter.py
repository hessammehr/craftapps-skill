"""EffectCraft: state, files, frames and the comp outline for craft.py. One project per window; comps are its documents."""
import time
from pathlib import Path


def inspect(c, **kw):
    return c.run("project.summary", kw)


def state(c):
    u = c.call("ui.inspect")
    p = c.run("project.summary")
    ui = u.get("ui") or {}
    comps = [i["name"] for i in p.get("items") or [] if i.get("type") == "Composition"]
    jobs = c.run("jobs.list").get("running") or []
    busy = "playing" if u.get("playing") else (f"{len(jobs)} job(s) running" if jobs else None)
    return {"document": p.get("path") or "Untitled project", "dirty": p.get("dirty"), "documents": [p.get("path") or "Untitled project"],
            "comp": u.get("activeComp"), "comps": comps, "tool": ui.get("tool"), "selection": u.get("selectedLayers"),
            "dialog": u.get("dialog"), "busy": busy, "revision": len(p.get("undo") or []), "time_s": u.get("time"),
            "workspace": ui.get("workspace"), "panel": ui.get("focused"), "status": ui.get("status") or None}


def history_len(c):
    return len(c.run("project.summary").get("undo") or [])


def open(c, path):  # noqa: A001
    return c.run("file.open", {"path": path})


def save(c, path, **kw):
    return c.run("file.saveAs", {"path": path, **kw})


def export(c, path, comp=None, **kw):
    """A comp as a movie or image sequence through the Render Queue (format from the extension), one still (.png/.psd/.exr),
    or Lottie (.json/.lottie). The active comp unless `comp` (id or name)."""
    ext = Path(path).suffix.lower()
    cp = {"comp": comp} if comp is not None else {}
    if ext == ".png" and not kw.get("sequence"):
        return c.run("comp.saveFrameAs", {"path": path, **cp, **kw})
    if ext in (".psd", ".exr"):
        return c.run("comp.saveFrameAsPsd" if ext == ".psd" else "comp.saveFrameAsExr", {"path": path, **cp, **kw})
    if ext in (".json", ".lottie"):
        return c.run("file.exportLottie", {"path": path, **cp, **kw})
    kw.pop("sequence", None)
    fmt = {".mp4": "h264", ".mov": "prores", ".webm": "webm", ".gif": "gif", ".wav": "wav", ".aif": "aiff", ".aiff": "aiff"}.get(ext)
    add = c.run("renderQueue.add", {"output": path, **({"format": fmt} if fmt else {}), **cp, **kw})
    return {"queued": add, "render": c.run("renderQueue.render", {"wait": True})}


def render(c, path, scale=None, slide=None, artboard=None, page=None, time_s=None, comp=None):
    """One frame of a comp, as rendered (no UI): at frame `page` (`--page N`), `time_s` seconds, or the current time."""
    p = {"path": path}
    if comp is not None:
        p["comp"] = comp
    if page is not None:
        fr = c.run("comp.info", {"comp": comp} if comp is not None else {})["frameRate"]
        p["time"] = page / fr
    elif time_s is not None:
        p["time"] = time_s
    if scale:
        info = c.run("comp.info", {"comp": comp} if comp is not None else {})
        p["max_side"] = int(round(max(info["width"], info["height"]) * scale))
    return c.call("render.frame", p)


def tree(c, max_depth=99):
    p = c.run("project.summary")
    print(f"project {p.get('path') or 'Untitled'} dirty={p.get('dirty')} active comp={p.get('activeComp')} {p.get('bitDepth')}")
    items = p.get("items") or []

    def walk(parent, d):
        for i in [x for x in items if x.get("parent") == parent]:
            size = "x".join(map(str, i["size"])) if i.get("size") else ""
            extra = f" {size} {i.get('frameRate', '')} fps {i.get('duration')} s, {i.get('layers')} layers" if i["type"] == "Composition" else f" {size}"
            print("  " * d + f"#{i['id']} {i['type']} {i['name']!r}{extra.rstrip()}{' MISSING' if i.get('missing') else ''}")
            if i["type"] == "Folder":
                walk(i["id"], d + 1)
    walk(None, 1)
    if max_depth < 2:
        return
    for i in items:
        if i.get("type") != "Composition":
            continue
        info = c.run("comp.info", {"comp": i["id"]})
        print(f"comp #{info['id']} {info['name']!r}: work area {info['workArea']}")
        for ly in info.get("layers") or []:
            sw = ly.get("switches") or {}
            flags = "".join(f" {k}" for k in ("three_d", "adjustment", "locked", "solo", "shy") if sw.get(k)) + ("" if sw.get("video", True) else " hidden")
            extra = (f" parent={ly['parent']}" if ly.get("parent") else "") + (f" matte={ly['trackMatte']}" if ly.get("trackMatte") else "") \
                + (f" {ly['blendMode']}" if ly.get("blendMode") not in (None, "Normal") else "")
            print(f"    {ly['index']}. #{ly['id']} {ly['type']} {ly['name']!r} {ly['in']:g}–{ly['out']:g} s{extra}{flags}")


DIALOG_IDS = ("dialog.", "form.")  # named dialogs: dialog.<kind>.<field>; a command's parameter form ("Form"): form.field.<name>, form.ok, form.cancel


def _dialog_ids(c):
    return [e["id"] for e in c.call("ui.elements") if e["id"].startswith(DIALOG_IDS)]


def dialog_info(c):
    """The open dialog's name, and the ids of its fields and buttons."""
    d = c.call("ui.inspect").get("dialog")
    if not d:
        return None
    return {"dialog": d, "elements": _dialog_ids(c)}


def dialog_set(c, fields):
    """{element id or its last part: text}: double-click the field, select all, type, Tab. Checkboxes: click them instead."""
    ids = _dialog_ids(c)
    done = {}
    for k, v in fields.items():
        el = k if k in ids else next((i for i in ids if i.endswith("." + k)), None)
        if not el:
            raise RuntimeError(f"no dialog field {k!r}; on screen: {ids}")
        c.call("ui.click", {"id": el, "count": 2})
        c.call("ui.key", {"key": "Cmd+A"})
        c.call("ui.type", {"text": str(v)})
        c.call("ui.key", {"key": "Tab"})
        done[el] = v
    return {"set": done}


def _button(c, which):
    ids = [i for i in _dialog_ids(c) if i.endswith(tuple("." + w for w in which))]
    if not ids:
        raise RuntimeError(f"no dialog button {'/'.join(which)} on screen")
    r = c.call("ui.click", {"id": ids[0]})
    time.sleep(0.3)
    return {"clicked": ids[0], **(r if isinstance(r, dict) else {})}


def dialog_ok(c):
    return _button(c, ("ok", "save", "create"))


def dialog_cancel(c):
    """Cancel, or Escape for dialogs with no cancel id (View Options and other panels-as-dialogs).
    The app's error names `ui.dialog.cancel`, but 0.24.1 has no such method."""
    try:
        return _button(c, ("cancel",))
    except RuntimeError:
        c.call("ui.key", {"key": "Escape"})
        time.sleep(0.3)
        return {"key": "Escape", "dialog": c.call("ui.inspect").get("dialog")}
