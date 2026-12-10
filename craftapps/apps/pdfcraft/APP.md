# PdfCraft

A PDF editor in the style of Acrobat: viewing and search, comments and markup, organizing pages (rotate, delete, insert, extract, split,
combine), forms (fill and author), Fill & Sign and digital signatures, redaction, passwords, OCR, compare, accessibility checker, and
export to Word, PowerPoint, HTML, RTF, text and images. Use Acrobat's vocabulary with the person. Read `SKILL.md` first; this file is what is
specific to PdfCraft.

- **Port and token file:** the app starts its channel only with `--control PORT --control-token-file FILE` (0.23 on; 0.22 took
  `--control FILE` and wrote the port there). It writes a random token to FILE (mode 600), and every connection sends it first.
  `craft.py pdfcraft launch` does this (port 12353, token in `~/.cache/craftapps/pdfcraft.token`; another port and a temporary file
  with `--isolated`) and reports the port: pass `--port P` after that. It also passes `--new-window`: without it, a launch hands its
  files to a PdfCraft already running and exits. A PdfCraft started from the Dock has no channel: ask the person to save and quit it
  before relaunching.
- **The channel is the interface, not the engine:** `ui.state`, `ui.inspect`, `ui.click` / `ui.focus` / `ui.move` / `ui.release` /
  `ui.wheel` / `ui.type` / `ui.key`, `ui.command {id}`, `ui.commands`, `ui.set {key, value}`, `ui.open {path}`, `ui.pick`, `ui.drop {paths}`,
  `ui.panel`, `ui.screenshot {region?}`, `ui.resize`, `ui.window {maximized}`, `ui.quit` (JSON-RPC 2.0; `craft.py` reads its replies like the
  other apps'; an unknown method's error lists them all, and a wrong field's error lists that method's fields). **Commands take no
  parameters:** `c.run(id)` runs one as its menu item would, on the current document, page selection or comment, and
  `c.run(id, {…})` is refused. Values go in through `ui.set`, a dialog, or the pointer and keyboard.
- **Isolated:** no profile variable; its settings live under `$HOME/Library/Application Support/PdfCraft`, so `--isolated` points `HOME` at a
  temporary folder. Fonts in `~/Library/Fonts` are missing there.
- **File access:** any path (no roots; `--roots` is ignored).
- **Grouping:** none. Each command is one undo step (`edit.undo`), and there's no undo depth to read, so `c.seq` stops at a failure
  **without undoing** the steps before it.
- **Surface:** `craft.py pdfcraft families`. Sweep of 0.23.2: 238 commands (224 in 0.22.0; the new ones are view zoom, page-turning,
  view rotation, rulers and Space Audit); 114 ran, 34 opened a dialog, 18 refused with "… is disabled right now" on a blank page; 72 skipped
  for outside effects or native file panels; none hung.

## How a PDF looks over the channel

`craft.py pdfcraft status` and `tree` read `ui.state`:
- `documents`: one per tab, with `doc`, `name`, `path`, `pages`, `dirty`, `active` and `tab`.
- `active` (the document in front): `page`, `zoom_percent`, `fit`, `layout`, `selected_pages`, `selected_comment` (`{index, page}`), `organize`,
  `find_open`, and `pages_on_screen` (each page's rectangle in window points) inside `viewport`.
- `dialog` (the id of the command that opens it: `page.rotate_dialog`, `file.properties`, `export.text`…), `close_prompt` (the save
  prompt), `password_prompt`, `notice` (a toast), `mode`, `right_panel`, `quick_tool`. Confirmation boxes ("Delete page?") aren't in
  `ui.state`; `craft.py pdfcraft status` reads them from the widget tree and gives their title as `dialog`.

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
c = Craft("pdfcraft", port=P)                     # P from `craft.py pdfcraft launch`
c.open("/abs/report.pdf")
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
c.run("page.delete")                              # asks "Delete page?" (0.23 on)
c.call("ui.click", {"label": "Delete"})           # edit.undo brings the page back
out = "/abs/report - reviewed.pdf"
c.save(out)                                       # Save As: the original file stays as it was
c.run("file.close"); c.open(out)                  # read back what was saved
c.render("/abs/after.png", page=1)
```

Checked on 0.23.2: the reopened copy has 2 pages, and `after.png` shows the yellow highlight on the line and the note icon beside it. The saved
file holds the Highlight and Text annotations with the note's text and author "Reviewer". The original `report.pdf` is unchanged.

**Other tested steps:**
- **Rotate pages:** `page.rotate` turns the selected pages, or the current one. `page.rotate_dialog` opens Rotate Pages; `c.dialog_info()`
  lists its controls (direction combo, All / Selection / From–to, OK, Cancel), and `ui.click {label: "OK"}` applies it.
- **Undo:** `edit.undo` reverts one command.
- **Save As and export:** `c.save("/abs/new.pdf")` and `c.export("/abs/x.docx")` (also `.pptx`, `.html`, `.rtf`, `.txt`) answer the file
  panel through `ui.pick` (below). An existing file is replaced without a question.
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
- **Native file panels are answered in advance** (0.23 on, tested): `ui.pick` with exactly one of `{save: path}`, `{files: [paths]}`,
  `{folder: path}` or `{cancel: true}` queues an answer, and the next panel any command opens takes it. Send it first, then the command:
  `file.save_as`, `export.docx` / `.pptx` / `.html` / `.rtf` (save); `export.text`, `export.image`, `export.all_images`, `page.split`
  (an options dialog, Enter, then a folder: they write `<name>.txt`, `<name>_page_N.png`…); `file.open`, `page.insert`, `create.images`,
  `edit.attach`, `edit.image` (files). `page.extract` opens no panel: the pages become a new unsaved tab. See the pitfalls on stale answers.
- **Dragging:** `ui.drag` is gone in 0.23. Press with `ui.click {x, y, hold: true}`, `ui.move` along the way, `ui.release {x, y}`:
  `drag_on_page` does this. `ui.wheel {x, y, dy}` scrolls (−300 turns a fitted page forward; with `command: true` it zooms), `ui.click` takes
  `count` and `button: "right"`, and `ui.drop {paths}` opens files as a drop does.
- **Panels:** `craft.py pdfcraft call ui.panel '{"panel": "bookmarks", "open": true}'` (`tools`, `side`, or a side panel's name); it is
  a control method, so `run ui.panel` is refused, and its `width` is refused too. `ui.dock.reset` puts the panels back.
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
| `redact` (7), `protect` (5), `optimize` (3) | redaction, sanitize; passwords and permissions; reduce file size, optimize, Space Audit |
| `view` (40), `measure` (7) | layout, fit, zoom, page turning, view rotation, rulers, read mode, split, panels, theme; distance, perimeter, area, scale |
| `ocr` (5), `a11y` (8), `prepress` (4), `standards` (1) | text recognition; accessibility checker and tags; printer marks, colours, hairlines; PDF/A |
| `file` (11), `create` (6), `export` (7) | open, save, close; new and from files, images, clipboard; to Word, PowerPoint, HTML, RTF, text, images |

## Headless

`pdfcraft-cli` ships separately on macOS (`pdfcraft-cli-<ver>-macos-universal.zip` in the GitHub release), installed at
`~/.local/bin/pdfcraft-cli` by `update_craft_cli.py pdfcraft`. It is the way to batch and convert files without a window. It has no `commands`
catalogue: its surface is 217 automation **tools** (`doc_open`, `text_find`, `page_rotate`,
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

All tested on 0.23.2 (checked with `info` and renders). A single `pdfcraft-cli run TOOL key=value` starts with nothing open, so a tool that
takes `doc` fails ("no open document with id 1"): use `--script` with `doc_open` first, then `doc: 1`. Pages are 1-based. The MCP server has the
same tools; paths outside the roots are refused for reading and writing ("automation path rejected"). **`mcp` with no root flag reads and
writes anywhere**; `--root DIR` alone confines both, and one `--automation-*-root` alone grants none of the other access (tested).
`edit --delete` leaves the bookmarks list as it was.
- **Form JavaScript runs headless** (tested on a hand-built form): `js_page` (page open/close actions), `js_advance` (timers on a script
  clock: nothing fires until you advance it), `link_run_javascript` (a link click), page templates. `answers` for an `app.alert` are its button number (`"1"` for OK) or null, not
  its label: `"ok"` fails the script ("invalid alert response") and nothing it set is kept. `this.pageNum` is 0-based. A page's close
  action runs only once an earlier `js_page` has put the reader on it. A template spawned with `rename: false` shows the shared value, but
  `form_fields` lists that field once, at its hidden template (`page: null`).
- **`doc_print` colour management** (`color_management: "app"`) writes the converted pages as plain DeviceRGB images. Several display
  profiles share the name "Display": pass the path (tested).
- **Bookmarks for a file without any** (0.23, tested): `bookmark_suggest {doc}` proposes a tree from tagged headings or from text size and
  weight, changing nothing; edit it and apply with `bookmark_import {doc, bookmarks, replace: true}` (one undo step). It is refused on a
  file that forbids copying.
- **`doc_print` `marks`** (trim, bleed, registration, colour bars, page info on the printed copy) need room: with `layout: "actual"` or
  `custom` at 100 % on paper the page's own size they fall off the sheet and nothing says so. Use `fit` or `shrink`, or larger `paper`
  (`"10x12.5in"` for Letter) (tested with `path`; nothing was sent to a printer).
- **Built-in guidance:** there is no `skill` subcommand. The MCP server's `initialize` reply carries short `instructions` (the open, inspect,
  edit, save flow), `command_list` (or the resource `pdfcraft://commands`) maps the app's command ids to tools and their schemas, and
  `tool_search` finds tools by words. Nothing in them contradicts this file (checked on 0.23.2).

`pdfcraft-cli ui --control PORT --control-token-file FILE METHOD key=value` drives a running app started with those flags (tested on an
isolated instance): don't use it on the person's app without asking.

## Teaching fundamentals

As in Acrobat: the All tools / Edit / Convert / E-Sign tabs across the top, the Tools panel on the left, the quick bar beside the page
(Select, Hand, Crop, comment and drawing tools), and the rail on the right for Comments, Bookmarks, Page thumbnails, Form fields, Layers,
Attachments, Signatures and Tags. ⌘K searches every tool and command. Teach first:
- comment rather than edit: review with highlights and notes, and keep the original;
- organize pages in the thumbnails view;
- save under a new name before changing a file someone sent you;
- redact with Apply, not by drawing black boxes, then sanitize.

## Pitfalls

- **A file panel opened without a queued `ui.pick` answer is out of reach.** `ui.pick` sent afterwards waits for the next panel instead,
  the channel can't see or close the open one, and while it is open the app can't quit (`ui.quit` replies `quitting: true` and nothing
  happens). The person can cancel it, or on macOS
  `osascript -e 'tell application "System Events" to tell (first process whose unix id is PID) to click button "Cancel" of splitter group 1 of sheet 1 of window 1'`
  (tested on 0.23.2).
- **Queued `ui.pick` answers are taken in order by whatever panel opens next**, and no method lists or clears them. One left over
  (the command opened no panel, or a dialog came first and was cancelled) goes to the wrong command: `export.html` then wrote its HTML to
  the `report.txt` queued for another export (tested). Queue one answer, run its command, and check the file or `notice` before the next.
- **A drag that starts beside the text highlights nothing**, and so does one sent without a hover first. Start inside the first letter;
  `drag_on_page` hovers first.
- **Choosing a comment tool opens the Comments panel** and moves the page on the next frame: positions read at once are stale.
  `page_point` waits for the page to stay put.
- **Comments carry the macOS login name** as author. Set `ui.set {key: "author", value: …}` first, and say so to the person.
- **`page.delete` asks "Delete page?"** (0.23 on): answer with `ui.click {label: "Delete"}` or Enter, and check `status` → `selection`
  (the selected pages) first. Until it is answered, later commands still run with the box open.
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
