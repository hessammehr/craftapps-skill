# DesignCraft

Page layout in the style of InDesign: spreads, parent pages, threaded text frames, paragraph and character styles, tables, books, data merge. Reads IDML and INDD,
writes `.designcraft`, IDML, PDF (including PDF/X) and EPUB. Use InDesign's vocabulary with the person. Read `SKILL.md` first; this file is what is specific to DesignCraft.

- **Port:** only with `--control`, so `craft.py designcraft launch`; no token. If it's running without a port, it has to be saved, quit and relaunched: ask.
- **Grouping:** steps one by one, one undo entry each. `script.run {text}` takes a JSON array of `{command, params}` (or `command.id {json}` lines) with `$N.path` references, and refuses the whole script before running if a command or parameter is wrong.
- **Surface:** `craft.py designcraft families`. Sweep of 0.23.0: 831 commands, 543 run or refuse with a stated reason on a scratch page, 288 skipped for outside effects, none hung.
- **Upstream agent guide:** `craft.py designcraft docs` fetches `agents.md`, worth reading for data merge, books and alternates.

## How a document works

**Items** live on spreads, positioned by spread coordinates in points, y down: `rect: [x0, y0, x1, y1]`. Frames hold **stories**; threading makes one story flow through several frames.
`craft.py designcraft tree` lists spreads, items and stories. Style text through **paragraph and character styles**, not one-off formatting, so the person can change the whole document at once.

Keep watching `overset` on stories (text that doesn't fit): `document.inspect` → `stories[].overset`. Check it after every text change.

Default A4 documents have **facing pages**, so a spread can hold two pages. Item coordinates are relative to the spread.

## Whole-task recipe (tested)

```python
c = Craft("designcraft")
c.run("file.new", {"preset": "A4"})
title = c.run("frame.create", {"rect": [40, 60, 555, 110], "content": "text"})     # → {id, story}
c.run("story.setText", {"story": title["story"], "text": "A title"})
c.run("style.paragraph.create", {"name": "Title", "chars": {"fontFamily": "Arial", "fontStyle": "Bold", "size": 22}, "para": {"spaceAfter": 6}})
c.run("text.placeCaret", {"frame": title["id"]}); c.run("style.paragraph.apply", {"name": "Title"})   # styles act on the text selection or caret
c.run("file.place", {"path": "/abs/fig.png", "spread": 0, "x": 40, "y": 130, "width": 250})           # PNG, PDF and SVG tested; vector stays vector
a = c.run("frame.create", {"rect": [40, 340, 290, 780], "content": "text"})
b = c.run("frame.create", {"rect": [305, 340, 555, 780], "content": "text"})
t = c.run("text.thread", {"from": a["id"], "to": b["id"]})                         # the stories merge: use t["story"] from here
c.run("story.setText", {"story": t["story"], "text": "Long body text…"})
c.run("style.paragraph.create", {"name": "Body", "chars": {"fontFamily": "Arial", "size": 10, "leading": {"kind": "points", "value": 13}}, "para": {"align": "fullyJustified"}})
c.run("text.placeCaret", {"frame": a["id"]}); c.run("style.paragraph.apply", {"name": "Body"})
c.run("layout.pages.insert", {})
frame = c.run("frame.create", {"spread": 1, "rect": [40, 60, 555, 300], "content": "text"})
c.run("text.placeCaret", {"frame": frame["id"]})
c.run("table.insert", {"rows": 3, "columns": 3, "headerRows": 1, "width": 515})    # at the text caret
c.save("/abs/layout.designcraft"); c.export("/abs/layout.pdf"); c.render("/abs/p1.png", page=0, scale=1.3)
```

**Math:** `uv run <skill>/scripts/latex_math.py '\frac{a}{b}' --app designcraft --font sans --size 14 --x 40 --y 220` places LaTeX as a vector graphic on a baseline.
**New in 0.23.0 (tested):** `file.exportPng` / `file.exportJpeg` write page or spread images at a ppi; `layout.adjust` is Adjust Layout (resizes pages and scales items, and font sizes with `adjustFontSize`); `layout.pages.moveToDocument` / `copyFromDocument` move pages between open documents; `object.textWrapPath` reads or sets a custom wrap outline (then `path.moveAnchors`/`addAnchor` with `wrap: true` edit it); `object.pdfPage` picks the page a placed PDF shows; `edit.history.go`/`newDocument` are the History panel; saved TOC styles (`toc.style.save`, `toc.generate {style}`) and Entire Book tables of contents.
**Several images at once:** `place.load {files: [{path}, …]}` queues them in the place cursor, then `place.grid` lays them out inside a rect or `place.contactSheet` puts them all on new pages (both tested, also headless). A graphic placed from a path stays linked (`embed: true` keeps its bytes in the document).
**From VectorCraft:** export PDF or SVG and `file.place` them (tested), or `ui.paste {text: svg}` for editable paths (needs a visible window).

## Driving the GUI

```bash
craft.py designcraft call ui.tool.select '{"tool": "rectangleFrame"}'             # tools: craft.py designcraft tools
craft.py designcraft call ui.pointer '{"events": [{"kind": "down", "x": 100, "y": 100}, {"kind": "drag", "x": 300, "y": 240}, {"kind": "up", "x": 300, "y": 240}]}'
craft.py designcraft call ui.menu.invoke '{"command": "object.textFrameOptions"}' # no params: opens the dialog if the item has one
craft.py designcraft call ui.dialog.open '{"id": "paragraphStyleOptions", "fields": {"name": "Body", "section": "Basic Character Formats"}}'
craft.py designcraft dialog set '{"columns": 3, "gutter": "5 mm"}'; craft.py designcraft dialog ok   # dialog lengths are strings with units
craft.py designcraft call ui.set '{"zoom": 1, "page": 1, "fit": "page"}'          # page is 1-based here; also rulers, guides, frameEdges, baselineGrid
```

Pointer and key input is queued across frames. After a drag, wait for the document state, and for `canUndo` before testing undo. `ui.key` doesn't reach native-menu shortcuts like Cmd+Z on macOS; use `ui.menu.invoke` or `edit.undo`. `ui.text` types into a text frame; `ui.ime` sends input-method events.

## Command families

| Family | What |
|---|---|
| `app` (74) | what menus and dialogs run: open, save, export, place, links, swatch and style loading |
| `object` (60), `transform` (10) | arrange, group, lock, fill, stroke, opacity, effects, `textFrameOptions`; move, scale, rotate, step and repeat |
| `frame`, `path` (15), `select` (8) | frames, Bézier paths, selection in stacks and groups |
| `type` (43), `text` (17), `story` (9), `style` (28) | character and paragraph attributes, caret and selection, threading, whole-story text, styles, CJK features |
| `table` (41) | insert, convert, rows, columns, merge, cell text and graphics, sort |
| `layout` (28), `guide` (10), `layer` (10) | pages, parents, margins and columns, alternates, liquid layout; guides; layers |
| `swatch` (13), `color` (11), `ink` | swatches, colour settings, separations |
| `book` (10), `data` (10), `xml` (10), `note` (9), `library` (8), `links` (7) | books, data merge, tagged content, notes, libraries, placed links |
| `file` (37) | new, open, save, place, export (`exportPdf`, `exportIdml`, `exportEpub`), recovery |
| `view` (47), `window` (47), `edit` (19) | view and panels; undo, paste into, step and repeat |

Control methods: grep `craft.py designcraft docs` for `| \`ui.`.

## Headless

```bash
designcraft-cli run --cmd 'file.new={"preset":"A4"}' --cmd 'frame.create={"rect":[40,40,300,200],"content":"text"}' --export out.pdf   # tested
designcraft-cli script job.json --in in.designcraft --save out.designcraft --export out.pdf   # tested; job.json as for script.run, "$0.story" references work
designcraft-cli commands FILTER; designcraft-cli describe COMMAND; designcraft-cli validate-pdf out.pdf --standard x4
designcraft-cli app --port P COMMAND JSON      # send one command to a running app (`--method ui.inspect` for a control method); tested. Always pass --port: the default is 7979
designcraft-cli mcp --headless --automation-read-root DIR --automation-write-root DIR   # MCP on stdio, own engine; tested on 0.23.0
```

`designcraft-cli script --help` is the built-in guide to script text (line syntax, `$N.path`, `$last`, `${N.path}`, `$$`): read it rather than this file.
Unlike `script.run`, the CLI's `script` doesn't check the steps first: it stops at the failing step with the earlier ones applied (`--save` and `--export` are then
skipped; `--keep-going` records the error and carries on). `script FILE --connect PORT` runs the steps in a running app (tested on a `--control` instance). `run` and `script` take `--sample` for a
document to try things on (`--in`/`--sample` repeat to open several), and `--export` also writes `.idml`, `.epub`, `.pptx`, `.png`, `.jpg`, `.html`, and `.rtf`/`.txt` (the story with the caret or of the selected frame, so `--cmd text.placeCaret` first); in `run`, `--page N --scale S --pdf-options JSON` apply to the
exports after them and `--all-pages DIR` writes a PNG per page (all tested).

**Always pass `--headless` (0.23.0):** plain `mcp` with the roots now works in the person's open DesignCraft window whenever its *Preferences › AI Agents ›
Let AI agents use this window* is on (or the ArtCraft Launcher's AI agents switch) and its agent folders lie inside the roots; only otherwise is it headless.
The MCP server describes itself (`instructions`, which name the backend; 27 tools, resources `designcraft://document` and `designcraft://commands`). Headless it offers the document
tools (`new_document`, `open_document`, `execute {command, params}`, `batch {commands | script}`, `inspect_document`, `get_story`, `set_story_text`, `place_image`,
`render_page`, `export_png`, `save_document`, `agent_folders`) and tool input (`select_tool`, `pointer`, `key`, `type_text`, `ime`); the window tools (`screenshot`, `click`,
`drag`, `menu_list`, `ui_inspect`, `ui_set`, `dialog_*`) answer only in a window. `click` and `drag` take window points: a document point is at
`(x - view.origin.x) * zoom + canvasRect[0]`, likewise y (from `ui_inspect`; tested). No MCP tool opens a dialog. Paths outside the roots are refused. **`mcp --connect PORT` (0.23.0) reaches only a window that serves agents on its
*Preferences › AI Agents › Control Port*,** inside that window's agent folders; it refuses a window started with `--control` (so any `craft.py launch`
instance): drive those with `app --port` or `script --connect`. Don't point it at the person's window without asking.

In `/Applications/DesignCraft.app/Contents/MacOS/` on macOS. Its catalogue (612 commands in 0.23.0) leaves out the GUI-only ones: dialogs and panels (`app.*Dialog`, `app.*Panel`), `view.*`, `window.*`, `help.*`, `fit.*` and `color.apply*`.

## Teaching fundamentals

Pages panel for pages and parents, Layers and Properties on the right; as in InDesign. Teach first: place on parent pages what repeats; thread frames rather than splitting stories; style with paragraph styles; red overset markers mean the text doesn't fit. `craft.py designcraft how WORDS` gives any menu path.

## Pitfalls

- **Threading merges stories:** the second frame's story id stops existing. Use the id `text.thread` returns.
- **`style.paragraph.apply` takes only a name** and acts on the current text selection or caret: place the caret first. `text.selectStory` needs a frame and a point.
- **`style.paragraph.create` takes `chars` and `para` objects,** and `align` values are InDesign's: `fullyJustified`, `leftJustified`, not `justify`.
- **`leading` is `{"kind": "points", "value": 13}`** or `{"kind": "auto"}`, not a number.
- **`table.insert` works at the text caret,** so it needs a text frame with the caret placed.
- **`ui.render` pages are 0-based; `file.exportPdf` page ranges are 1-based.**
- **`app.quit` over the channel doesn't ask about unsaved changes,** unlike the menu's. Use it only for instances you started, after saving.
- **Swatch names are bracketed:** `[Black]`, `[Paper]`, `[None]`; plain `Black` is refused (table strokes and diagonals, object styles).
- **Alpha-channel wrap needs the mode:** `object.textWrap {mode: "contour", contour: "alphaChannel"}`. With `contour` alone the wrap stays off, whatever the doc says.
- **`file.saveACopy {embedLinks: true}` doesn't refuse a missing or changed link** as documented: it embeds the document's cached copy, old bytes included, with no warning. Check `links.list` for `missing`/`modified` first.
- **`columnsKind: "flexibleWidth"` is only stored** (for IDML): the frame keeps its column count however wide it gets.
- **Headless `file.recovery.save {background: true}` writes nothing:** the CLI exits first. Leave `background` out there.
- **`edit.pasteImage` of bytes the document already holds** reuses that image and its Links name; `name` is ignored.
- **`ui.pointer` in a document without facing pages lands half a page width to the right** (0.22.0 to 0.23.0, also the MCP `pointer` tool, headless too): a drag from
  x 100 on single-page A4 draws at 397.6. Subtract half the page width from x there; facing-page documents are right. Drawn edges can also land a few points off the pointer (snapping): read the bounds back.
- **Saving to a `.idml` path turns the document into an IDML file** (0.22.0 to 0.23.0): plain `file.save` then writes IDML again, and refuses while `file.idmlLosses` counts
  editorial notes or endnotes unless `allowLoss: true`. To keep working in `.designcraft`, use `file.exportIdml` or `file.saveACopy`.
- **Missing links without the files on disk:** `links.relinkFiles {files: [{name, base64, path?}]}` matches them by name and embeds the bytes (tested); with files on disk use `links.relink`.
- **Right-to-left books:** `file.new {binding: "rightToLeft"}` or `layout.documentSetup {binding}` (page 1 becomes a left page; kept through IDML; tested). `document.inspect` shows it only as the pages' `side`.
- **Placed files stay linked:** keep them where they are, or `links.embed`. `latex_math.py` keeps its PDFs in the temporary folder, so embed them for a document you're keeping.
- **Every PDF export embeds the ~2 MB working CMYK profile** (0.23.0), even for one text frame. For screen or e-mail PDFs pass
  `output: {conversion: "destination", destination: "sRGB IEC61966-2.1"}` (also as `--pdf-options`): that page went from 2.0 MB to 6 KB (tested; PDF/X drops it with a warning). `file.exportJpeg {colorSpace: "cmyk"}` likewise carries a 3 MB profile per file.
- **Book-wide commands need every chapter closed,** the TOC document included (`file.close` each): `book.paginate`, `book.refreshToc` and Entire Book
  TOC commands refuse otherwise, and `book.move` blocks `book.exportPdf` until `book.paginate`. Order that works (tested): close all, `book.paginate`,
  `book.openDocument` the TOC chapter, place the caret, `toc.generate {style}` (a saved TOC style with `scope: "entireBook"`), `file.save`, close it, `book.refreshToc`, `book.exportPdf`.
- **Built-in guide outdated** (`agents.md`, 0.23.0): it says most commands ignore parameters they don't know. They refuse them, naming what they take, at the top level and inside `chars`/`attrs` (tested).
