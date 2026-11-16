"""DeckCraft: state, file operations and the slide outline for craft.py."""


def inspect(c, **kw):
    return c.call("document.inspect", kw)


def state(c):
    u = c.call("ui.inspect")
    docs = u.get("documents") or []
    out = {"document": None, "dirty": None, "documents": [d.get("path") or d.get("title") for d in docs],
           "tool": (u.get("tool") or {}).get("kind"), "selection": [], "dialog": u.get("dialog"),
           "busy": None, "revision": None, "backstage": u.get("backstage"), "showing": u.get("showing")}
    if docs:  # ui.inspect marks no document as active: document.inspect reads the one in front
        d = c.call("document.inspect")
        sel = d.get("selection") or {}
        out.update(document=d.get("path") or d.get("title"), dirty=d.get("dirty"), slide=sel.get("slide"),
                   selection=sel.get("shapes") or [], undo=d.get("undo"))
    return out


def history_len(c):
    return 0  # no undo depth over the channel (document.inspect gives only the next undo's label): a failed seq is not rolled back


def open(c, path):  # noqa: A001
    return c.run("file.open", {"path": path})


def save(c, path, **kw):
    return c.run("file.saveAs", {"path": path, **kw})  # .pptx or .deckcraft by extension; `format` overrides


def export(c, path, **kw):
    return c.run("file.export", {"path": path, **kw})  # format by extension: pdf, png/jpeg (`slide` or `all`), gif, outline, rtf


def render(c, path, scale=None, slide=None, artboard=None, page=None):
    p = {"path": path}
    if scale:
        p["scale"] = scale
    s = next((x for x in (slide, artboard, page) if x is not None), None)
    if s is not None:
        p["slide"] = s  # 0-based; default the current slide
    return c.call("ui.render", p)


def activate(c, index):
    """`index`: 0-based position in `status`'s documents (tab order)."""
    return c.run("window.next", {"index": index})


def tree(c, max_depth=99):
    d = c.call("document.inspect")
    w, h = d.get("slideSize") or (0, 0)
    print(f"{d.get('title')!r} {len(d.get('slides') or [])} slide(s) {w:.0f}x{h:.0f} pt, theme={d.get('theme')}, "
          f"sections={[s.get('name') for s in d.get('sections') or []]}, dirty={d.get('dirty')}")
    for s in d.get("slides") or []:
        flags = "".join(f" {k}" for k in ("hidden",) if s.get(k)) + (f" transition={s['transition']}" if s.get("transition") else "")
        print(f"  [{s['index']}] {s.get('layout')}: {s.get('title')!r} shapes={s.get('shapes')} anims={s.get('animations')}{flags}")
        if max_depth > 1:
            for sh in c.run("slide.inspect", {"index": s["index"]}).get("shapes") or []:
                b = ",".join(f"{v:.0f}" for v in sh.get("box") or [])
                txt = (sh.get("text") or "").replace("\n", " / ")[:50]
                print(f"      #{sh['id']} {sh.get('kind')}/{sh.get('placeholder') or sh.get('preset')} [{b}] {sh.get('name')!r}"
                      + (f": {txt!r}" if txt else ""))
            if s.get("notes"):
                print(f"      notes: {s['notes'][:60]!r}")
    sel = d.get("selection") or {}
    print("selection:", {"slide": sel.get("slide"), "shapes": sel.get("shapes")})


def dialog_info(c):
    return c.call("ui.inspect").get("dialog")


def dialog_set(c, fields):
    raise RuntimeError("DeckCraft can't set fields of an open dialog: run its command with params instead (Font → format.fontDialog "
                       "{bold, size…} or format.*, Paragraph → format.paragraph), or click and type into it with ui.click/ui.text")


def dialog_ok(c):
    raise RuntimeError("DeckCraft has no OK method and keys don't reach dialogs: click OK with ui.click (screen points from a `shot`), "
                       "or close it (`dialog cancel`) and run its command with params")


def dialog_cancel(c):
    d = c.call("ui.inspect").get("dialog")
    return c.call("ui.dialog.close", {"id": d}) if d else None
