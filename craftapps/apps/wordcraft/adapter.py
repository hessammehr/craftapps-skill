"""WordCraft: state, file operations and the document outline for craft.py."""


def inspect(c, **kw):
    return c.call("document.inspect", kw)


def _tool(u):
    mode = ((u.get("view") or {}).get("draw") or {}).get("mode")  # "select", or {"pen": …} while a Draw tab tool is on
    return mode if isinstance(mode, str) or mode is None else next(iter(mode), None)


def state(c):
    u = c.call("ui.inspect")
    docs = u.get("documents") or []
    active = next((d for d in docs if d.get("active")), None)
    dlg = (_dialogs(u) or [None])[-1]
    out = {"document": active and (active.get("path") or active.get("title")), "dirty": u.get("dirty"),
           "documents": [d.get("path") or d.get("title") for d in docs], "tool": _tool(u),
           "selection": [], "dialog": (dlg.get("key") or dlg.get("dialog") or "open") if isinstance(dlg, dict) else dlg,
           "busy": None, "revision": None, "backstage": (u.get("ui") or {}).get("backstage")}
    if active:
        sel = (c.call("document.inspect").get("selection") or {})
        if sel.get("text"):
            out["selection"] = [sel["text"][:200]]
    return out


def history_len(c):
    return (c.run("edit.undoHistory") or {}).get("depth", 0)


def open(c, path):  # noqa: A001
    return c.run("file.open", {"path": path})


def save(c, path, **kw):
    return c.run("file.saveAs", {"path": path, **kw})


def export(c, path, **kw):
    low = path.lower()
    if low.endswith(".pdf"):
        return c.run("file.exportPdf", {"path": path, **kw})
    if low.endswith(".png"):
        return c.run("file.exportPng", {"path": path, **kw})
    return c.run("file.save", {"path": path, **kw})  # a copy in the format its extension names; the document keeps its own path


def render(c, path, scale=None, page=None):
    p = {"path": path}
    if scale:
        p["scale"] = scale
    if page is not None:
        p["page"] = page  # 1-based
    return c.call("ui.render", p)


def activate(c, index):
    """`index`: the document id `status`/`view.switchWindows` lists, not a tab position."""
    return c.run("view.switchWindows", {"id": index})


def _blocks(blocks, depth, indent="  "):
    for b in blocks:
        if b.get("type") == "table":
            print(f"{indent}[{b.get('index')}] table {b.get('rows')}x{b.get('cols')} style={b.get('style')!r}")
            for r, row in enumerate(b.get("cells") or [] if depth > 1 else []):
                print(f"{indent}    row {r}: {[str(x)[:30] for x in row]}")
        else:
            t = b.get("text", "")
            extra = "".join(f" {k}={b[k]}" for k in ("list", "level") if b.get(k) is not None)
            objs = [o.get("kind") or o.get("type") for o in b.get("objects") or []]
            extra += f" objects={objs}" if objs else ""
            print(f"{indent}[{b.get('index')}] {b.get('style')}{extra}: {t[:80]!r}")


def tree(c, max_depth=99):
    d = c.call("document.inspect")
    s = (d.get("sections") or [{}])[0].get("props", {})
    print(f"{d.get('pages')} page(s) {s.get('pageW', 0):.0f}x{s.get('pageH', 0):.0f} pt, {d.get('words')} words, "
          f"{len(d.get('sections') or [])} section(s), comments={d.get('comments')}, trackChanges={d.get('trackChanges')}")
    if max_depth > 0:
        _blocks(d.get("blocks") or [], max_depth)
    sel = d.get("selection") or {}
    if sel.get("text"):
        print("selection:", repr(sel["text"][:80]))


def _dialogs(u):
    """Open dialogs, the top one last. 0.21: `dialogs` [{id, key, parent, fields}]; 0.18 had one `dialog`."""
    return u.get("dialogs") or ([u["dialog"]] if u.get("dialog") else [])


def dialog_info(c):
    d = _dialogs(c.call("ui.inspect"))
    return d[-1] if d else None


def dialog_set(c, fields):
    """`fields`: {field: value} of the top dialog, all or none (names from `dialog`'s `fields`)."""
    return c.call("ui.dialog.set", {"dialog": "top", "fields": [{"field": k, "value": v} for k, v in fields.items()]})


def dialog_ok(c):
    return c.call("ui.dialog.confirm", {"dialog": "top"})


def dialog_cancel(c):
    return c.call("ui.dialog.cancel", {"dialog": "top"})
