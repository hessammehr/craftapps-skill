"""FilmCraft: state, files, frames and the timeline outline for craft.py. One project per window."""
import time

TICKS = 254_016_000_000  # per second; commands also take {"seconds"}, {"frame"} or {"timecode"}


def inspect(c, **kw):
    return c.run("project.inspect", kw)


def _dialog(c, u=None):
    """The open dialog: a *_dialog entry of ui.inspect.ui, else a prompt whose buttons are on screen (Save Project…)."""
    u = u or c.call("ui.inspect")
    if u.get("dialog"):
        return u["dialog"]
    for k, v in (u.get("ui") or {}).items():
        if k.endswith("dialog") and v:
            return {"kind": k, **(v if isinstance(v, dict) else {"value": v})}
    names = {x["id"].rsplit(".", 1)[0] for x in c.call("ui.elements") if x["id"].endswith((".cancel", ".ok", ".dontSave"))}
    return {"kind": "prompt", "names": sorted(names)} if names else None


def state(c):
    u = c.call("ui.inspect")
    p = c.run("project.inspect")
    ui = u.get("ui") or {}
    return {"document": p.get("path") or p.get("name"), "dirty": p.get("dirty"), "documents": [p.get("path") or p.get("name")],
            "tool": ui.get("tool"), "selection": u.get("selection"), "dialog": _dialog(c, u),
            "busy": "playing" if (u.get("playback") or {}).get("playing") else None, "revision": p.get("revision"),
            "sequence": u.get("activeSequence"), "playhead_s": round((u.get("playhead") or 0) / TICKS, 3),
            "workspace": ui.get("workspace"), "panel": ui.get("focused"), "status": ui.get("status") or None}


def history_len(c):
    return len(c.run("history.list").get("undo") or [])


def open(c, path):  # noqa: A001
    r = c.run("file.open", {"path": path})
    if isinstance(r, dict) and r.get("dialog") == "openProject":
        raise RuntimeError("the open project has unsaved changes and FilmCraft is asking whether to save them "
                           "(buttons openProject.save / .dontSave / .cancel): save it first, or answer with ui.click")
    return r


def save(c, path, **kw):
    return c.run("file.saveAs", {"path": path, **kw})


def export(c, path, **kw):
    """The active sequence as a movie, stills or audio: format from the extension unless `format` is given."""
    return c.run("file.exportMedia", {"path": path, "wait": True, **kw})


def render(c, path, scale=None, slide=None, artboard=None, page=None, time_s=None):
    """One frame of the active sequence, as exported (no UI): at frame `page` (`--page N`), `time_s`, or the playhead."""
    p = {"path": path, "format": "png", "target": "program"}
    if page is not None:
        p["time"] = {"frame": int(page)}
    elif time_s is not None:
        p["time"] = int(round(time_s * TICKS))
    try:
        return c.run("file.exportFrame", p)
    except Exception:
        if "time" in p and isinstance(p["time"], dict):  # older builds take ticks only
            fps = c.run("sequence.inspect")["settings"]["frame_rate"]
            p["time"] = int(round(page * TICKS * fps["den"] / fps["num"]))
            return c.run("file.exportFrame", p)
        raise


def _s(t):
    return f"{(t or 0) / TICKS:.2f}"


def tree(c, max_depth=99):
    p = c.run("project.inspect")
    print(f"{p.get('name')!r} path={p.get('path')} dirty={p.get('dirty')} active sequence={p.get('activeSequence')}")

    def walk(n, d):
        for ch in n.get("children") or []:
            if "children" in ch:
                print("  " * d + f"[bin {ch.get('id')}] {ch.get('name')}")
                if d < max_depth:
                    walk(ch, d + 1)
            else:
                print("  " * d + f"#{ch.get('item')} {ch.get('type')} {ch.get('name')!r} {_s(ch.get('duration'))} s")
    walk(p.get("root") or {}, 1)
    if not p.get("activeSequence") or max_depth < 2:
        return
    s = c.run("sequence.inspect")
    st = s.get("settings") or {}
    fr = st.get("frame_rate") or {}
    print(f"sequence #{s.get('id')} {s.get('name')!r} {st.get('width')}x{st.get('height')} {fr.get('num')}/{fr.get('den')} fps, "
          f"{s.get('durationFrames')} frames ({_s(s.get('duration'))} s), playhead {_s(s.get('playhead'))} s")
    for kind in ("video", "audio"):
        for t in s.get(kind) or []:
            flags = "".join(f" {k}" for k in ("locked", "muted", "solo") if t.get(k))
            print(f"  {t.get('name')} (id {t.get('id')}){flags}")
            for i in t.get("items") or []:
                fx = [e["effect"] for e in i.get("effects") or [] if e["effect"] not in ("motion", "opacity", "time_remap", "volume", "channel_volume", "panner")]
                extra = (f" speed={i['speed']}" if i.get("speed") not in (None, 1.0) else "") + (f" gain={i['gainDb']} dB" if i.get("gainDb") else "")
                print(f"      clip #{i.get('clip')} {i.get('name')!r} {_s(i.get('start'))}–{_s(i.get('end'))} s "
                      f"({i.get('durationFrames')} fr){extra}{' fx=' + ','.join(fx) if fx else ''}")
            for tr in t.get("transitions") or []:
                print(f"      transition #{tr.get('id')} {tr.get('effect')} {tr.get('from')}→{tr.get('to')} at {_s(tr.get('start'))} s, {_s(tr.get('duration'))} s")
    for m in s.get("markers") or []:
        print(f"  marker #{m.get('id')} {m.get('name')!r} at {_s(m.get('start'))} s {m.get('color')}")


def dialog_info(c):
    return _dialog(c)


def dialog_set(c, fields):
    """Fields of the open Edit/Clip dialog (clipDialog) or of a menu dialog (menuDialog): read their names in dialog_info."""
    d = _dialog(c) or {}
    key = "clipDialog" if d.get("kind") == "clip_dialog" else "menuDialog"
    return c.call("ui.set", {key: fields})


def _button(c, which):
    ids = [x["id"] for x in c.call("ui.elements") if x["id"].endswith(tuple("." + w for w in which))]
    if not ids:
        raise RuntimeError(f"no dialog button {'/'.join(which)} on screen")
    r = c.call("ui.click", {"id": ids[0]})
    time.sleep(0.3)
    return {"clicked": ids[0], **(r or {})}


def dialog_ok(c):
    return _button(c, ("ok", "save"))


def dialog_cancel(c):
    return _button(c, ("cancel",))
