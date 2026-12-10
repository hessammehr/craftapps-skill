"""PdfCraft: state, files, pictures and the page outline for craft.py, over its UI control channel (ui.*)."""
import base64
import builtins
import os
import time


def _ui(c):
    return c.call("ui.state")


def inspect(c, **kw):
    """The widget tree: ui.inspect {query?, role?, focused?, limit?}."""
    return c.call("ui.inspect", kw)


def state(c):
    u = _ui(c)
    docs = u.get("documents") or []
    active = next((d for d in docs if d.get("active")), None)
    a = u.get("active") or {}
    if not (u.get("dialog") or u.get("close_prompt") or u.get("password_prompt")):  # confirmations ("Delete page?") aren't in ui.state
        box = (c.call("ui.inspect", {"role": "Dialog"}, check=False) or {}).get("widgets") or []
        if box:
            u["dialog"] = box[0].get("label") or "dialog"
    return {"document": active and (active.get("path") or active.get("name")), "dirty": bool(active and active.get("dirty")),
            "documents": [d.get("path") or d.get("name") for d in docs], "tool": u.get("quick_tool"),
            "selection": a.get("selected_pages") or ([a["selected_comment"]] if a.get("selected_comment") else []),
            "dialog": u.get("dialog") or ("save prompt" if u.get("close_prompt") else "password" if u.get("password_prompt") else None),
            "busy": u.get("progress") or (u.get("pending_opens") or None), "revision": None,
            "page": a.get("page"), "pages": active and active.get("pages"), "mode": u.get("mode"), "notice": u.get("notice")}


def history_len(c):
    return 0  # no undo depth over the channel: c.seq can't roll back


def open(c, path):  # noqa: A001
    r = c.call("ui.open", {"path": path})
    for _ in range(60):  # native opens finish on a later frame
        u = _ui(c)
        if not u.get("pending_opens"):
            break
        time.sleep(0.25)
    return r


def _pick(c, answer, command, done, what):
    """Answer the native file panel `command` opens: ui.pick must be sent first (it answers the NEXT panel; sent after, the
    panel is already open and out of reach). An options dialog that comes first (Export to text…) is confirmed as it stands."""
    c.call("ui.pick", answer)
    c.run(command)
    for i in range(240):
        if done():
            return
        if i == 2 and (_ui(c).get("dialog") or "").startswith(command):
            c.call("ui.key", {"key": "Enter"})
        time.sleep(0.25)
    raise RuntimeError(f"{command}: {what} didn't appear within a minute. If the command opened no file panel, the answer is still queued "
                       "and the next panel will take it: check `status` (notice, dialog) before another command that opens one")


def save(c, path=None, **kw):
    """In place (an incremental update), or with a new `path` through Save As (a full rewrite; an existing file is replaced unasked)."""
    u = _ui(c)
    cur = next((d for d in u.get("documents") or [] if d.get("active")), None)
    if not path or (cur and cur.get("path") and os.path.realpath(path) == os.path.realpath(cur["path"])):
        return c.run("file.save")
    path = os.path.abspath(os.path.expanduser(path))

    def done():
        d = next((d for d in _ui(c).get("documents") or [] if d.get("active")), None)
        return bool(d and d.get("path") and os.path.realpath(d["path"]) == os.path.realpath(path) and not d.get("dirty"))
    _pick(c, {"save": path}, "file.save_as", done, path)
    return {"saved": path}


_EXPORTS = {".docx": "export.docx", ".pptx": "export.pptx", ".html": "export.html", ".htm": "export.html", ".rtf": "export.rtf", ".txt": "export.text"}


def export(c, path, **kw):
    """By extension: .docx, .pptx, .html, .rtf, .txt (all pages). Page images: `render`, or export.image with ui.pick {folder}."""
    path = os.path.abspath(os.path.expanduser(path))
    cmd = _EXPORTS.get(os.path.splitext(path)[1].lower())
    if not cmd:
        raise RuntimeError(f"PdfCraft exports {', '.join(_EXPORTS)} this way. For page pictures use `render`, or ui.pick {{folder}} then export.image "
                           "(it writes <name>_page_N.png there); other conversions: pdfcraft-cli")
    made, answer = path, {"save": path}
    if cmd == "export.text":  # asks for a folder and writes <document name>.txt into it
        cur = next((d for d in _ui(c).get("documents") or [] if d.get("active")), None) or {}
        made = os.path.join(os.path.dirname(path), os.path.splitext(cur.get("name") or "")[0] + ".txt")
        answer = {"folder": os.path.dirname(path)}
    before = os.path.getmtime(made) if os.path.exists(made) else None
    _pick(c, answer, cmd, lambda: os.path.exists(made) and os.path.getmtime(made) != before and not _ui(c).get("progress"), made)
    if made != path:
        os.replace(made, path)
    return {"exported": path}


def _png(r, path):
    key = next(k for k, v in r.items() if isinstance(v, str) and len(v) > 100)
    with builtins.open(path, "wb") as f:
        f.write(base64.b64decode(r[key]))
    return {k: v for k, v in r.items() if k != key} | {"path": path}


def shot(c, path):
    return _png(c.call("ui.screenshot"), path)


def render(c, path, scale=None, page=None):
    """The page as drawn on screen (zoom sets the resolution: `scale` 2 = 200 %), cropped from a screenshot.
    Shows comments and form fields as the app draws them."""
    if page is not None:
        c.call("ui.set", {"key": "page", "value": str(page)})
    if scale:
        c.call("ui.set", {"key": "zoom", "value": str(int(scale * 100))})
    else:
        c.run("view.fit_one_page")  # the whole page in the window
    for _ in range(25):  # a toast ("Saved …") is drawn over the page for about 4 s
        if not _ui(c).get("notice"):
            break
        time.sleep(0.25)
    v = (_ui(c).get("active") or {}).get("viewport")
    if v and None not in v:  # park the pointer off the page: a hover shows tooltips (a comment's author) in the picture
        c.call("ui.move", {"x": max(v[0] - 4, 1), "y": v[3] - 4})  # beside the viewport: inside it a measuring readout shows
    time.sleep(0.4)
    u = _ui(c)
    a = u.get("active") or {}
    want = page or a.get("page")
    vis = a.get("pages_on_screen") or []
    hit = next((p for p in vis if p["page"] == want), vis[0] if vis else None)
    if not hit:  # a full-window view (Correct recognized text) replaces the page view: viewport [null…]
        raise RuntimeError("no page on screen: open a document first, or leave the full-window view it is in (Exit)")
    vx0, vy0, vx1, vy1 = a.get("viewport") or (0, 0, u["window"]["width"], u["window"]["height"])
    x0, y0, x1, y1 = hit["rect"]
    region = [max(x0, vx0), max(y0, vy0), min(x1, vx1), min(y1, vy1)]
    out = _png(c.call("ui.screenshot", {"region": region}), path)
    out.update(page=hit["page"], clipped=region != [x0, y0, x1, y1])
    return out


def activate(c, index):
    """`index`: the tab position `status` lists (0 = first)."""
    u = _ui(c)
    docs = u.get("documents") or []
    d = next((d for d in docs if d.get("tab") == index), None)
    if not d:
        raise RuntimeError(f"no tab {index}; tabs: {[x.get('tab') for x in docs]}")
    return c.call("ui.open", {"path": d["path"]})  # an open file's tab is focused, not reopened


def tree(c, max_depth=99):
    u = _ui(c)
    for d in u.get("documents") or []:
        print(f"[tab {d.get('tab')}] {d.get('name')}: {d.get('pages')} page(s){' *unsaved*' if d.get('dirty') else ''}{'  (active)' if d.get('active') else ''}")
    a = u.get("active") or {}
    if a:
        print(f"page {a.get('page')}, zoom {a.get('zoom_percent')} %, fit {a.get('fit')}, layout {a.get('layout')}, organize={a.get('organize')}, "
              f"selected pages {a.get('selected_pages')}, selected comment {a.get('selected_comment')}")
    print(f"mode {u.get('mode')}, tool {u.get('quick_tool')}, right panel {u.get('right_panel')}, dialog {u.get('dialog')}")


def dialog_info(c):
    """The open dialog and its controls (label or value, role, id for ui.click), read from the widget tree."""
    u = _ui(c)
    out = {"dialog": u.get("dialog"), "close_prompt": u.get("close_prompt"), "password_prompt": u.get("password_prompt"), "controls": []}
    w = (c.call("ui.inspect", {"limit": 5000}) or {}).get("widgets", [])
    i = next((i for i, x in enumerate(w) if x.get("role") in ("Dialog", "AlertDialog")), None)
    if i is not None:
        for x in w[i + 1:]:
            if x["depth"] <= w[i]["depth"]:
                break
            if x.get("role") not in ("GenericContainer", "TextRun", "Image") and (x.get("label") or x.get("value")):
                out["controls"].append({"label": x.get("label"), "value": x.get("value"), "role": x["role"], "id": x["id"]})
    return out


def dialog_set(c, fields):
    raise RuntimeError("PdfCraft has no method to set dialog fields: click them (ui.click {label} or {x, y}) and type (ui.type {text})")


def dialog_ok(c):
    return c.call("ui.key", {"key": "Enter"})


def dialog_cancel(c):
    return c.call("ui.key", {"key": "Escape"})


# -- pointer input on a page: fractions of the page from its top-left corner, as measured on a `render` -------------
def page_point(c, page, fx, fy):
    """Window point of (fx, fy) on `page`: fx = x px / render width, fy = y px / render height (0..1, from the top-left).
    The page must be on screen: `render` (or ui.set page) shows it."""
    hit, prev = None, "?"
    for _ in range(20):  # a tool or panel opening moves the page a frame later: wait until it stays put
        a = _ui(c).get("active") or {}
        hit = next((p for p in a.get("pages_on_screen") or [] if p["page"] == page), None)
        if hit and hit["rect"] == prev:
            break
        prev = hit and hit["rect"]
        time.sleep(0.15)
    if not hit:
        raise RuntimeError(f"page {page} isn't on screen: c.render(..., page={page}) or ui.set {{key: page}} first")
    x0, y0, x1, y1 = hit["rect"]
    return [x0 + fx * (x1 - x0), y0 + fy * (y1 - y0)]


def drag_on_page(c, page, start, end, steps=20):
    """Press, move and release between two page fractions (a highlight or markup tool over text, a shape tool).
    The pointer is moved to the start first: a drag that starts with no hover over the page draws nothing."""
    a, b = page_point(c, page, *start), page_point(c, page, *end)
    c.call("ui.move", {"x": a[0], "y": a[1]})
    time.sleep(0.2)
    c.call("ui.click", {"x": a[0], "y": a[1], "hold": True})  # 0.23 dropped ui.drag: press and hold, move, release
    try:
        for i in range(1, steps + 1):
            c.call("ui.move", {"x": a[0] + (b[0] - a[0]) * i / steps, "y": a[1] + (b[1] - a[1]) * i / steps})
    finally:
        r = c.call("ui.release", {"x": b[0], "y": b[1]})
    time.sleep(0.4)
    return r


def click_on_page(c, page, fx, fy):
    p = page_point(c, page, fx, fy)
    c.call("ui.move", {"x": p[0], "y": p[1]})
    time.sleep(0.2)
    r = c.call("ui.click", {"x": p[0], "y": p[1]})
    time.sleep(0.4)
    return r


def quit(c, discard=False):  # noqa: A001
    """app quit: with unsaved documents the save prompt opens (one per document); discard=True answers Don't save to each."""
    r = c.call("ui.quit")
    for _ in range(80):
        try:
            u = _ui(c)
        except Exception:  # the app has gone
            return {"quitting": True}
        if not u.get("close_prompt"):
            if not r.get("needs_confirmation"):
                return r
            time.sleep(0.25)  # the prompt is drawn a frame later
            continue
        if not discard:
            return {"quitting": False, "needs_confirmation": True, "prompt": dialog_info(c)["controls"]}
        btn = next((x for x in dialog_info(c)["controls"] if x["role"] == "Button" and (x["label"] or "").startswith("Don")), None)
        if btn:
            c.call("ui.click", {"id": btn["id"]})
        time.sleep(0.4)
    return {"quitting": False, "error": "still open after answering the prompts"}
