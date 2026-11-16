"""SoundCraft: state, file operations and the session outline for craft.py. One session (document) per window."""


def inspect(c, **kw):
    return c.run("session.inspect", kw)


def state(c):
    u = c.call("ui.inspect")
    s = c.run("session.inspect")
    sel = s.get("selection") or {}
    return {"document": s.get("path") or s.get("name"), "dirty": s.get("dirty"), "documents": [s.get("path") or s.get("name")],
            "tool": s.get("tool"), "selection": {"tracks": sel.get("tracks"), "clips": sel.get("clips"),
                                                 "range": [sel.get("start"), sel.get("end")]},
            "dialog": u.get("dialog"), "busy": "playing" if u.get("playing") else None, "revision": s.get("undo"),
            "window": (u.get("ui") or {}).get("window"), "position": u.get("position")}


def history_len(c):
    return len(c.run("engine.history").get("undo") or [])


def open(c, path):  # noqa: A001
    return c.run("session.open", {"path": path})


def save(c, path, **kw):
    return c.run("session.save_as", {"path": path, **kw})  # refuses an existing file unless replace: true


def export(c, path, **kw):
    return c.run("file.bounce_mix", {"path": path, **kw})  # format by extension (wav, aiff, flac); bit_depth 16|24|32f


def render(c, path, scale=None, slide=None, artboard=None, page=None):
    """The window as drawn, Edit or Mix, whichever is in front (`window.mix` / `window.edit` switch). Audio has no picture of
    its own: bounce it (`export`) and measure the file to check what it sounds like."""
    return c.call("ui.screenshot", {"path": path})


def _db(v):
    return f"{v:+.1f} dB" if isinstance(v, (int, float)) else str(v)


def tree(c, max_depth=99):
    s = c.run("session.inspect", {"detail": "full"})
    sr = s.get("sample_rate") or 48000
    print(f"{s.get('name')!r} {sr} Hz {s.get('bit_depth')} {s.get('main_format')}, length {s.get('length_samples', 0) / sr:.2f} s, "
          f"tempo {[t.get('bpm') for t in s.get('tempo') or []]}, dirty={s.get('dirty')}, path={s.get('path')}")
    for t in s.get("tracks") or []:
        mix = t.get("mix") or t
        flags = "".join(f" {k}" for k in ("mute", "solo", "hidden", "inactive") if mix.get(k) or t.get(k))
        print(f"  [{t.get('id')}] {t.get('kind')}/{t.get('format')} {t.get('name')!r} vol={_db(mix.get('volume_db', mix.get('volume')))} "
              f"pan={mix.get('pan')}{flags} out={t.get('output')}")
        if max_depth < 2:
            continue
        for ins in t.get("inserts") or []:
            if ins:
                print(f"      insert {ins.get('slot')}: {ins.get('plugin') or ins.get('name')}{' bypassed' if ins.get('bypass') else ''}")
        for se in t.get("sends") or []:
            if se:
                print(f"      send {se.get('slot')}: → {se.get('bus')} {_db(se.get('level_db'))}")
        for cl in t.get("clips") or []:
            st, en = cl.get("start", 0), cl.get("end", 0)
            extra = "".join(f" {k}={cl[k]}" for k in ("gain_db", "fade_in", "fade_out", "muted") if cl.get(k))
            print(f"      clip #{cl.get('id')} {cl.get('name')!r} {st / sr:.2f}–{en / sr:.2f} s{extra}")
        for a in t.get("automation") or []:
            pts = a.get("points") or []
            print(f"      automation {a.get('param')}: {len(pts)} point(s)")
    for m in s.get("markers") or []:
        print(f"  marker {m.get('number')}: {m.get('name')!r} at {(m.get('at') or m.get('start') or 0) / sr:.2f} s")
    sel = s.get("selection") or {}
    print("selection:", {k: sel.get(k) for k in ("tracks", "clips", "start", "end")})


def dialog_info(c):
    return c.call("ui.inspect").get("dialog")


def dialog_set(c, fields):
    raise RuntimeError("SoundCraft can't set an open dialog's fields: run its command with params instead (programmatic calls never open "
                       "dialogs), or click and type into it with ui.click / ui.text")


def dialog_ok(c):
    return c.call("ui.key", {"key": "Enter"})


def dialog_cancel(c):
    return c.call("ui.key", {"key": "Escape"})
