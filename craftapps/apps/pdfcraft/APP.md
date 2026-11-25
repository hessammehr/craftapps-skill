# PdfCraft

A PDF editor in the style of Acrobat: viewing and search, comments and markup, organizing pages (rotate, delete, insert, extract, split,
combine), forms (fill and author), Fill & Sign and digital signatures, redaction, passwords, OCR, compare, accessibility checker, and
export to Word, PowerPoint, HTML, RTF, text and images. Use Acrobat's vocabulary with the person. Read `SKILL.md` first; this file is what is
specific to PdfCraft.

- **Control file, not a port:** the app starts its channel only with `--control FILE`. It picks a random loopback port and writes
  `{pid, port, token}` to FILE (mode 600; it refuses a file others can read). `craft.py pdfcraft launch` does this (the file is
  `~/.cache/craftapps/pdfcraft-control/control.json`, or a temporary one with `--isolated`) and reports the port: pass `--port P` after
  that. It also passes `--new-window`: without it, a launch hands its files to a PdfCraft already running and exits. A PdfCraft started
  from the Dock has no channel: ask the person to save and quit it before relaunching.
- **The channel is the interface, not the engine:** `ui.state`, `ui.inspect`, `ui.click` / `ui.focus` / `ui.move` / `ui.drag` /
  `ui.type` / `ui.key`, `ui.command {id}`, `ui.commands`, `ui.set {key, value}`, `ui.open {path}`, `ui.screenshot {region?}`, `ui.resize`,
  `ui.quit` (JSON-RPC 2.0; `craft.py` reads its replies like the other apps'). **Commands take no parameters:** `c.run(id)` runs one as its
  menu item would, on the current document, page selection or comment, and `c.run(id, {…})` is refused. Values go in through `ui.set`, a
  dialog, or the pointer and keyboard.
- **Isolated:** no profile variable; its settings live under `$HOME/Library/Application Support/PdfCraft`, so `--isolated` points `HOME` at a
  temporary folder. Fonts in `~/Library/Fonts` are missing there.
- **File access:** any path (no roots; `--roots` is ignored).
- **Grouping:** none. Each command is one undo step (`edit.undo`), and there's no undo depth to read, so `c.seq` stops at a failure
  **without undoing** the steps before it.
- **Surface:** `craft.py pdfcraft families`. Sweep of 0.22.0: 224 commands (unchanged from 0.21.1); 104 ran, 31 opened their dialog, 20 refused
  with "… is disabled right now" on a blank page; 69 skipped for outside effects or native file panels; none hung.

## How a PDF looks over the channel

`craft.py pdfcraft status` and `tree` read `ui.state`:
- `documents`: one per tab, with `doc`, `name`, `path`, `pages`, `dirty`, `active` and `tab`.
- `active` (the document in front): `page`, `zoom_percent`, `fit`, `layout`, `selected_pages`, `selected_comment` (`{index, page}`), `organize`,
  `find_open`, and `pages_on_screen` (each page's rectangle in window points) inside `viewport`.
- `dialog` (`RotatePages`, `Properties(Description)`…), `close_prompt` (the save prompt), `password_prompt`, `notice` (a toast), `mode`,
  `right_panel`, `quick_tool`.

Pages are numbered from 1. **Page text, comment text and form values aren't in the state.** Read them from a `render`, or from the widget
tree: `ui.inspect {query: "invoice"}` finds the Comments panel's entries, and `ui.inspect {role: "Button"}` lists clickable controls. Find
(`ui.set {key: "find", value: "total due"}`) shows the match count ("1 of 1") and marks the matches on the page, but gives no positions.

To act on a spot on a page, measure it on a render as fractions of the page from its top-left (x px ÷ render width, y px ÷ render height).
`c.page_point(page, fx, fy)` turns that into window points, waiting until the page has stopped moving. `c.drag_on_page(page, (fx, fy),
(fx, fy))` and `c.click_on_page(page, fx, fy)` hover there first, then drag or click.

## Whole-task recipe (tested)

Review a report: highlight a figure, add a sticky note, delete the last page, and save as a reviewed copy. Check it on a render read back from
the saved file.

```python
import shutil
c = Craft("pdfcraft", port=P)                     # P from `craft.py pdfcraft launch`
out = "/abs/report - reviewed.pdf"
shutil.copy("/abs/report.pdf", out)               # Save As needs a native panel: edit a copy, then save it in place
c.open(out)
c.call("ui.set", {"key": "author", "value": "Reviewer"})   # comments otherwise carry the macOS login name
c.render("/abs/before.png", page=1)               # read it: where the words are, as fractions of the page

c.run("comment.highlight")                        # pick the tool, then drag across the line
c.drag_on_page(1, (0.122, 0.161), (0.357, 0.161)) # "The total due is 4,200 GBP." on before.png: start inside the first letter
c.run("comment.note")
c.click_on_page(1, 0.49, 0.163)                   # opens the note's composer, focused
c.call("ui.type", {"text": "Check this figure against the invoice."})
c.call("ui.click", {"label": "Post"})
c.run("view.select_tool")
c.call("ui.set", {"key": "select", "value": "3"}) # pages by number or range ("1,3-5"), as Organize Pages takes them
c.run("page.delete")                              # no confirmation; edit.undo brings it back
c.save(c.state()["document"])                     # file.save, in place: the copy
c.run("file.close"); c.open(out)                  # read back what was saved
c.render("/abs/after.png", page=1)
```

Checked: the reopened copy has 2 pages, and `after.png` shows the yellow highlight on the line and the note icon beside it. The saved file
holds the Highlight, Text and Popup annotations with the note's text and author "Reviewer". The original `report.pdf` is unchanged.

**Other tested steps:**
- **Rotate pages:** `page.rotate` turns the selected pages, or the current one. `page.rotate_dialog` opens Rotate Pages; `c.dialog_info()`
  lists its controls (direction combo, All / Selection / From–to, OK, Cancel), and `ui.click {label: "OK"}` applies it.
- **Undo:** `edit.undo` reverts one command.
- **Document Properties:** `ui.set {key: "dialog", value: "properties"}` opens it. The same key takes `security`, `fonts`, `split`, `protect`,
  `watermark`, `preferences` and others; Escape closes it.

## Driving the GUI

```bash
craft.py pdfcraft call ui.inspect '{"query": "Organize"}'     # widgets: id, role, label, value, rect (window points), enabled, toggled
craft.py pdfcraft call ui.click '{"label": "Organize pages"}' # or {"id": …} from ui.inspect, or {"x": …, "y": …}
craft.py pdfcraft call ui.key '{"key": "K", "modifiers": ["command"]}'   # egui key names: Enter, Escape, ArrowDown, F5…
craft.py pdfcraft call ui.set '{"key": "zoom", "value": "150"}'          # also page, layout, continuous, mode, panel, tool, select, find
craft.py pdfcraft dialog show                                 # the open dialog's labels, fields and buttons, with ids
craft.py pdfcraft dialog cancel                               # Escape
```

- **Dialogs are in-app windows** (`state` → `dialog` names them) and take clicks, `ui.focus` + `ui.type`, and Enter / Escape (tested on
  Properties and Rotate Pages). A label that appears twice can't be clicked by label: use its `id`.
- **Prompts are drawn a frame later:** the save prompt after `ui.quit` exists only on the next frame, so a click sent at once misses it.
  `c.quit(discard=True)` waits for it and answers Don't save, once for each unsaved document. If it returns "still open after answering
  the prompts" and `dialog show` lists no controls, the window drew no frames: `craft.py pdfcraft front`, then a `ui.screenshot` (retried if it
  missed its deadline; it waits for a drawn frame), then quit again (tested on 0.22.0).
- **Tools:** `comment.*`, `measure.*`, `redact.mark` and `sign.fill.*` choose a tool (`status` → `tool`). The pointer then does the work, so
  use `drag_on_page` / `click_on_page`. `view.select_tool` puts the arrow back.
- `craft.py pdfcraft how WORDS` gives the menu and shortcut where there is one; many commands are only in the Tools panel or the ⌘K palette.

## Command families

| Family | What |
|---|---|
| `comment` (29) | sticky notes, text boxes, highlight / underline / strikeout, shapes, stamps, attachments, flatten, hide, summarize |
| `page` (20), `bookmark` (3) | organize, rotate, delete, insert, replace, extract, split, crop, boxes, numbering; bookmarks |
| `edit` (25) | undo, find and replace, add text, edit text and images, links, Bates, header and footer, watermark, background |
| `form` (23), `sign` (17) | form fields, detect, tab and calculation order, flatten; Fill & Sign, digital signatures, certify, validate |
| `redact` (7), `protect` (5), `optimize` (2) | redaction, sanitize; passwords and permissions; reduce file size, optimize |
| `view` (27), `measure` (7) | layout, fit, read mode, split, panels, theme; distance, perimeter, area, scale |
| `ocr` (5), `a11y` (8), `prepress` (4), `standards` (1) | text recognition; accessibility checker and tags; printer marks, colours, hairlines; PDF/A |
| `file` (11), `create` (6), `export` (7) | open, save, close; new and from files, images, clipboard; to Word, PowerPoint, HTML, RTF, text, images |

## Headless

`pdfcraft-cli` ships separately on macOS (`pdfcraft-cli-<ver>-macos-universal.zip` in the GitHub release), installed at
`~/.local/bin/pdfcraft-cli` by `update_craft_cli.py pdfcraft`. It is the way to batch, convert and export files, since the app's channel can't
reach its save panels. It has no `commands` catalogue: its surface is 216 automation **tools** (`doc_open`, `text_find`, `page_rotate`,
`comment_add`…), named differently from the app's commands.

```bash
pdfcraft-cli info form.pdf                                    # summary as JSON: pages, page sizes, title, bookmarks, fields…
pdfcraft-cli text paper.pdf --page 3                          # reading-order text
pdfcraft-cli render in.pdf --page 1 --dpi 96 --out p1.png     # .png, .jpg, .tif
pdfcraft-cli edit in.pdf --rotate 1,2:90 --delete 5 --title "Q3" --out out.pdf   # options run in order
pdfcraft-cli combine a.pdf b.pdf --out ab.pdf; pdfcraft-cli extract in.pdf --pages 1,3-5 --out ex.pdf
pdfcraft-cli split in.pdf --every 4 --out-dir parts/          # parts/in-p1-4.pdf, …
pdfcraft-cli check in.pdf; pdfcraft-cli audit in.pdf          # opens cleanly; faux redactions
pdfcraft-cli tools                                            # every tool and its JSON Schema
pdfcraft-cli run --script steps.json --report                 # [{"tool": "doc_open", "args": {"path": …}}, {"tool": "text_find", "args": {"doc": 1, "query": …}}, …]
pdfcraft-cli mcp --automation-read-root DIR --automation-write-root DIR   # MCP on stdio, always its own engine
pdfcraft-cli mcp --compact …                                  # a core set of 15 tools plus tool_search and tool_call
```

All tested on 0.22.0 (checked with `info` and renders). A single `pdfcraft-cli run TOOL key=value` starts with nothing open, so a tool that
takes `doc` fails ("no open document with id 1"): use `--script` with `doc_open` first, then `doc: 1`. Pages are 1-based. The MCP server has the
same tools; paths outside the roots are refused for reading and writing ("automation path rejected"). **`mcp` with no root flag reads and
writes anywhere**; `--root DIR` alone confines both (tested). `edit --delete` leaves the bookmarks list as it was.
- **Form JavaScript runs headless** (tested on a hand-built form): `js_page` (page open/close actions), `js_advance` (timers on a script
  clock: nothing fires until you advance it), `link_run_javascript` (a link click), page templates. `answers` for an `app.alert` are its button number (`"1"` for OK) or null, not
  its label: `"ok"` fails the script ("invalid alert response") and nothing it set is kept. `this.pageNum` is 0-based. A page's close
  action runs only once an earlier `js_page` has put the reader on it. A template spawned with `rename: false` shows the shared value, but
  `form_fields` lists that field once, at its hidden template (`page: null`).
- **`doc_print` colour management** (`color_management: "app"`) writes the converted pages as plain DeviceRGB images. Several display
  profiles share the name "Display": pass the path (tested).
`pdfcraft-cli ui --control FILE …` drives a running app through its control file: don't use it on the person's app without asking.

## Teaching fundamentals

As in Acrobat: the All tools / Edit / Convert / E-Sign tabs across the top, the Tools panel on the left, the quick bar beside the page
(Select, Hand, Crop, comment and drawing tools), and the rail on the right for Comments, Bookmarks, Page thumbnails, Form fields, Layers,
Attachments, Signatures and Tags. ⌘K searches every tool and command. Teach first:
- comment rather than edit: review with highlights and notes, and keep the original;
- organize pages in the thumbnails view;
- save under a new name before changing a file someone sent you;
- redact with Apply, not by drawing black boxes, then sanitize.

## Pitfalls

- **Native file panels are out of reach.** Save As, Open…, every export, Create PDF from file / images, Insert pages from file, attach and
  add image all open a macOS panel the channel can't see, fill or close. While one is open, **the app can't quit**: `ui.quit` replies
  `quitting: true` and nothing happens (tested). Work on a copy and use `file.save`, open with `ui.open {path}`, and leave exports to
  `pdfcraft-cli` or the person.
- **A drag that starts beside the text highlights nothing**, and so does one sent without a hover first. Start inside the first letter;
  `drag_on_page` hovers first.
- **Choosing a comment tool opens the Comments panel** and moves the page on the next frame: positions read at once are stale.
  `page_point` waits for the page to stay put.
- **Comments carry the macOS login name** as author. Set `ui.set {key: "author", value: …}` first, and say so to the person.
- **`page.delete` asks nothing.** Check `status` → `selection` (the selected pages) first.
- **A "Saved …" toast covers the bottom of the page for about 4 s**; `render` waits it out and moves the pointer off the page, whose
  tooltips and measuring readout otherwise show in the picture.
- **`render` is a crop of the app's own screenshot at the current zoom** (`scale` 2 = 200 %), comments and form fields as drawn. It is
  not the PDF's pixels: check the saved file by reopening it.
- **`create.clipboard` makes a PDF of whatever is on the system clipboard**: it's the person's clipboard.
- `ui.open` of a path already open brings its tab forward instead of opening it again.
- **Correct recognized text (`ocr.correct`) takes over the window, and `ui.state` doesn't show it:** the page rectangles stay those of the
  last page view (or become null for a document opened meanwhile), so `render` crops the wrong part of the screen or finds no page.
  Leave it with `ui.click {label: "Exit"}` (tested on 0.22.0).
- A command that can't run here replies "… is disabled right now"; `ui.commands` gives each one's `enabled`.
