# WordCraft

A word processor in the style of Word: ribbon, styles, lists, tables, pictures, captions, footnotes, fields, tracked changes and comments,
mail merge. Opens and saves `.docx`; also `.odt`, `.rtf`, `.html`, `.md`, `.tex` and `.txt`; opens legacy `.doc`; exports PDF and page PNGs.
Use Word's vocabulary with the person. Read `SKILL.md` first; this file is what is specific to WordCraft.

- **Port and key:** only with `--control`, so `craft.py wordcraft launch`. Each window writes a random key to `<settings>/control-key.local-<port>`
  (`~/Library/Application Support/WordCraft` on macOS; the temporary profile for `--isolated`), and `craft.py` sends it. If it's running without
  a port, it has to be saved, quit and relaunched: ask.
- **Grouping:** no batch on the control channel. `c.batch` and `c.seq` run steps one by one and undo them if one fails (tested). Consecutive
  `text.insert` calls merge into one "Typing" undo step, as typing does; most other commands are a step each. `edit.undoHistory` lists them.
- **Surface:** `craft.py wordcraft families`. Sweep of 0.18.1: 675 commands, 608 run, refuse with a stated reason or open their
  dialog on a scratch document, 67 skipped for outside effects, none hung. Each command's `location` is its ribbon path, which `find` and `how` show.
- **Several documents:** every `file.new` and `file.open` opens a window of its own and makes it active. `status` lists them; commands, `document.inspect`
  and `ui.render` act on the active one, or on another given `doc: <id>` (ids from `ui.inspect` → `documents`). `activate ID` switches.

## How a document works

The body is a list of **blocks**: paragraphs (with `style`, `text`, `runs` and inline `objects`: pictures, fields, note references) and tables
(`rows`, `cols`, `cells` as text). `craft.py wordcraft tree` lists them; `document.inspect` gives everything, with sections (page size and margins in
points), page and word counts, and the selection.

Like Word, everything happens **at the caret**: `para.style`, `para.bullets`, `insert.*` and `references.*` act on the caret's paragraph or
selection. Place it with `select.text {text, occurrence?}`, `select.range {anchor, focus}`, `caret.docEnd`, or by clicking. A position is
`{"story": "body" | {"part": n}, "path": [block, (row, cell, block)…], "off": byte offset}`: byte offsets, so `µ` and `°` count 2, and a footnote
reference 3.

Style with **styles**, not one-off formatting: `para.style {style: "Heading 1"}` (names or ids such as `Heading1`), `styles.modify {style, chr, para}`.
The character and paragraph property objects are in `craft.py wordcraft docs` → `mcp.md`; unknown fields are ignored, not refused.

**AutoSave is on for documents saved in WordCraft:** after `file.saveAs`, every later edit is written back to that file within seconds. A
document only opened stays unsaved until you save. So save to the new name first (`fig - v2.docx`), then edit; `file.autosave {value: false}`
turns it off for the active document.

## Whole-task recipe (tested)

A short report: title, headings, a bulleted list, a footnote, a figure with caption, a captioned table, page numbers.

```python
c = Craft("wordcraft")
c.run("file.new", {})                                   # a new document in its own window, now the active one

def para(style, text):                                  # style the caret's paragraph, type, start the next one
    c.run("para.style", {"style": style}); c.run("text.insert", {"text": text}); c.run("text.newParagraph")

def body_end():                                         # back to the end of the body (after a footnote, the caret is in it)
    d = c.inspect(); i = len(d["blocks"]) - 1
    pos = {"story": "body", "path": [i], "off": d["blocks"][i]["len"]}
    c.run("select.range", {"anchor": pos, "focus": pos})

para("Title", "Droplet levitation trial")
para("Heading 1", "Method")
para("Normal", "A 5 µL water droplet was held in a 40 kHz standing wave and imaged for 60 s.")
c.run("para.bullets", {})
c.run("text.insert", {"text": "Transducer: 40 kHz, 12 W\nReflector gap: 21 mm\nCamera: 500 fps", "paragraphs": True})
c.run("text.newParagraph"); c.run("para.bullets", {"off": True})
para("Heading 1", "Results")
c.run("para.style", {"style": "Normal"})
c.run("text.insert", {"text": "The droplet oscillated about its node with a period of 8 ms."})
c.run("references.footnote", {"text": "Measured from the high-speed video."})
body_end()
c.run("text.newParagraph")
c.run("insert.picture", {"path": "/abs/fig.png", "width": 300, "alt": "Droplet height against time"})
c.run("references.caption", {"label": "Figure", "text": "Droplet height against time."})   # its own paragraph: "Figure 1: …"
c.run("references.caption", {"label": "Table", "text": "Run conditions."})
c.run("text.newParagraph")
c.run("insert.spreadsheet", {"values": [["Run", "Power (W)", "Period (ms)"], ["1", "10", "8.4"], ["2", "12", "8.0"]], "header": True})
c.run("insert.pageNumber", {"position": "bottom", "align": "center"})
c.save("/abs/report.docx"); c.export("/abs/report.pdf"); c.render("/abs/p1.png", page=1)
```

Checked on the render and on the PDF: one page, numbered figure and table captions, the footnote at the foot of the page, a page number.

**Amending** (tested): open the file, save it under a new name, `review.trackChanges {value: true}`, `edit.replaceAll {text, with}` (returns
`{replaced}`), `select.text` then `review.newComment {text}`, save, and `file.exportPdf {path, markup: true}` for a PDF with the changes marked
and comments in balloons. With changes tracked, `document.inspect` text holds deleted text too: read `runs[].props.ins` / `del`.

## Driving the GUI

```bash
craft.py wordcraft call ui.clickText '{"page": 0, "x": 130, "y": 140, "count": 2}'   # page 0-based, points from its top-left; 2 = select the word
craft.py wordcraft call ui.key '{"key": "D", "cmd": true}'        # shortcuts work (Cmd+D: Font dialog)
craft.py wordcraft call ui.click '{"x": 644, "y": 407}'           # window coordinates, from a shot
craft.py wordcraft dialog                                         # the open dialog's fields and values (ui.inspect → dialog)
craft.py wordcraft dialog ok | cancel                             # Enter / Escape
craft.py wordcraft run format.fontDialog                          # dialogs are commands too: para.dialog, layout.pageSetup, styles.manage…
```

There is no method to set a dialog's fields: click and type in it (tested: Italic ticked in the Font dialog, then OK, one undo step), or skip the
dialog and run its command with params (`format.set {props}`, `para.set {props}`). Input replies `{"queued": true}`: read the state back
before the next step. `ui.inspect` has the page rectangles on screen (`pages`), the caret and comment balloons.

## Command families

| Family | What |
|---|---|
| `text` (24), `caret` (16), `select` (15), `edit` (31) | typing, caret moves, selection, clipboard, find and replace, undo |
| `format` (41), `font` (5), `para` (59), `list` (3), `styles` (16) | character and paragraph formatting, bullets and numbering, styles |
| `insert` (44), `picture` (14), `shape` (9), `arrange` (15), `draw` (16), `canvas`, `chart`, `smartArt`, `wordArt`, `equation` (21) | pictures, shapes, ink, charts, equations |
| `table` (48), `design` (12) | tables and table styles; document themes |
| `references` (25), `fields` (8), `hf` | captions, footnotes, contents, citations, bibliography, index; fields; headers and footers |
| `review` (36), `proof` (3), `readAloud` (7) | tracked changes, comments, compare, protection, spelling |
| `layout` (18), `outline` (26), `view` (45) | page setup, columns, breaks; outline view; views, zoom, panes, windows |
| `mailings` (23), `developer` (16), `tools` (11) | mail merge, envelopes, labels; content controls; macros, AutoCorrect |
| `file` (31), `document` (6) | new, open, save, export, properties, encryption, versions, recovery |

Control methods beyond commands (`ui.click`, `ui.render`, `ui.screenshot`…): grep `craft.py wordcraft docs` for `| \`ui.`.

## Headless

`wordcraft-cli` ships separately on macOS (`wordcraft-cli-<ver>-macos-universal.zip` in the GitHub release), installed at
`~/.local/bin/wordcraft-cli` by `update_craft_cli.py wordcraft`. Its catalogue is the app's minus the four `ui.print*` commands.

```bash
wordcraft-cli convert report.docx report.pdf [--strict]   # docx, pdf, odt, rtf, html, md, tex, txt, png; --strict: exit 3 if a glyph or picture is missing
wordcraft-cli render report.docx page1.png --page 1        # one page as PNG
wordcraft-cli text report.docx; wordcraft-cli inspect report.docx   # plain text; structure as JSON (blocks, runs with their props)
wordcraft-cli run --template sample --cmd 'select.text={"text":"Membership"}' --cmd format.bold --save out.docx
wordcraft-cli run --script job.json                        # {"file"?, "template"?, "commands": [{"command", "params"?} | id, ...], "save": ["out.docx", "out.pdf"]}
wordcraft-cli mcp --automation-read-root DIR --automation-write-root DIR   # MCP on stdio, no window
```

All tested on 0.18.1 (checked with `inspect` and a render). MCP tools include `new_document`, `open_document`, `type_text`, `select_text`,
`execute {command, params}`, `batch`, `save_document {path}` (the extension picks docx or pdf) and `render_page`, which returns the image inline
rather than writing a file. Paths outside the roots are refused ("automation path rejected").
`wordcraft-cli mcp --connect` drives a running app: don't use it on the person's app without asking.

## Teaching fundamentals

Ribbon tabs as in Word (Home, Insert, Draw, Design, Layout, References, Mailings, Review, View), Quick Access Toolbar in the title bar, the
command search box at the top. Teach first: styles for headings and body (then the Navigation pane and a table of contents come free), captions and
cross-references from References, Track Changes before editing someone else's text. `craft.py wordcraft how WORDS` gives the ribbon path and shortcut.

## Pitfalls

- **After `references.footnote` the caret is in the footnote,** as in Word, and `caret.docEnd` stays there: what you insert next lands in the note.
  Go back with `select.range` to a `"story": "body"` position (`body_end()` above).
- **`references.caption` adds its own paragraph** after the caret's and supplies the label, number and `: `: pass `text` without a colon. In a
  footnote the number field stays empty.
- **`insert.table` / `insert.spreadsheet` replace a selection** and split its paragraph: collapse the selection first (`select.collapse`).
- **`file.open` of a path that's already open returns that document** (`alreadyOpen: true`), even an older, unsaved copy. Close stale ones first.
- **`ui.screenshot` captures only the first window.** With several documents open, `shot` of another one fails and names the root window to
  switch to; `render` works on any document.
- **`ui.dialog {name}` with an unknown name does nothing and reports no error;** prefer the dialog's own command (`find dialog`).
- **Draw tools stay on:** after `draw.pen` (or a sweep), clicks on the page draw ink in every document. `draw.select` turns it off; `status` →
  `tool` shows it.
- **`file.new` returns the selection, not the document id:** read it from `status` or `ui.inspect` → `document`.
- **`app.quit`, `file.close` and `file.closeDocument` refuse while a document has unsaved changes;** add `{"force": true}` to discard, only for
  documents you made.
