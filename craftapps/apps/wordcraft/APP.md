# WordCraft

A word processor in the style of Word: ribbon, styles, lists, tables, pictures, captions, footnotes, fields, tracked changes and comments,
mail merge. Opens and saves `.docx`; also `.odt`, `.rtf`, `.html`, `.md`, `.tex` and `.txt`; opens legacy `.doc`; exports PDF and page PNGs.
Use Word's vocabulary with the person. Read `SKILL.md` first; this file is what is specific to WordCraft.

- **Port and key:** only with `--control`, so `craft.py wordcraft launch`. Each window writes a random key to `<settings>/control-key.local-<port>`
  (`~/Library/Application Support/WordCraft` on macOS; the temporary profile for `--isolated`), and `craft.py` sends it. If it's running without
  a port, it has to be saved, quit and relaunched: ask.
- **Grouping:** no batch on the control channel. `c.batch` and `c.seq` run steps one by one and undo them if one fails (tested). Consecutive
  `text.insert` calls merge into one "Typing" undo step, as typing does; most other commands are a step each. `edit.undoHistory` lists them.
- **Surface:** `craft.py wordcraft families`. Sweep of 0.21.0: 690 commands, 621 run, refuse with a stated reason or open their
  dialog on a scratch document, 69 skipped for outside effects, none hung. Each command's `location` is its ribbon path, which `find` and `how` show.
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
`{replaced}`; any case matches unless `matchCase: true`, so "droplet" also replaces "Droplet"), `select.text` then `review.newComment {text}`, save, and `file.exportPdf {path, markup: true}` for a PDF with the changes marked
and comments in balloons. With changes tracked, `document.inspect` text holds deleted text too: read `runs[].props.ins` / `del`.

## Driving the GUI

```bash
craft.py wordcraft call ui.clickText '{"page": 0, "x": 130, "y": 140}'   # caret at a page point: page 0-based, points from its top-left; replies {"screen": [x, y]}
craft.py wordcraft call ui.click '{"x": 644, "y": 407, "count": 2}'      # window coordinates (a shot's, or clickText's `screen`); 2 = select the word
craft.py wordcraft call ui.key '{"key": "D", "command": true}'    # shortcuts work (Cmd+D: Font dialog); modifiers: command, ctrl, shift, alt
craft.py wordcraft run format.fontDialog                          # dialogs are commands too: para.dialog, styles.manage… (`find dialog`)
craft.py wordcraft dialog                                         # the top open dialog: key, fields and values (ui.inspect → dialogs, top one last)
craft.py wordcraft dialog set '{"italic": true, "size": 14}'      # ui.dialog.set: all fields or none; names as `dialog` lists them
craft.py wordcraft dialog ok | cancel                             # ui.dialog.confirm / ui.dialog.cancel
```

All tested on 0.21.0 (Font dialog: italic, size and colour set, OK, one undo step). A dialog's field names are its own (Paragraph has
`space_after`, not `para.set`'s `spaceAfter`): read them with `dialog` first. Or skip the dialog and run its command with params
(`format.set {props}`, `para.set {props}`). Pointer and key input replies before it is processed: read the state back before the next step.
`ui.inspect` has the page rectangles on screen (`pages`), the caret and comment balloons.

From 0.21 several commands no longer open their dialog when run without params (`layout.pageSetup` returns the section; also
`insert.link`, `insert.chart`, `edit.pasteSpecial`, `tools.search`, `insert.icon`, `format.phonetic`). Page Setup opens by name:
`run ui.dialog '{"name": "pageSetup"}'` (tested).

## Command families

| Family | What |
|---|---|
| `text` (24), `caret` (16), `select` (15), `edit` (32) | typing, caret moves, selection, clipboard, find and replace, undo |
| `format` (42), `font` (5), `para` (60), `list` (3), `styles` (17) | character and paragraph formatting, bullets and numbering, styles |
| `insert` (44), `picture` (14), `shape` (11), `arrange` (15), `draw` (16), `canvas`, `chart`, `smartArt`, `wordArt`, `equation` (21) | pictures, shapes, ink, charts, equations |
| `table` (48), `design` (12) | tables and table styles; document themes |
| `references` (25), `fields` (8), `hf` | captions, footnotes, contents, citations, bibliography, index; fields; headers and footers |
| `review` (38), `proof` (3), `readAloud` (7) | tracked changes, comments, compare, protection, spelling |
| `layout` (20), `outline` (26), `view` (48) | page setup, columns, breaks; outline view; views, zoom, panes, windows |
| `mailings` (23), `developer` (16), `tools` (11) | mail merge, envelopes, labels; content controls; macros, AutoCorrect |
| `file` (31), `document` (6) | new, open, save, export, properties, encryption, versions, recovery |

Control methods beyond commands (`ui.click`, `ui.render`, `ui.screenshot`…): grep `craft.py wordcraft docs` for `| \`ui.`.

## Headless

`wordcraft-cli` ships separately on macOS (`wordcraft-cli-<ver>-macos-universal.zip` in the GitHub release), installed at
`~/.local/bin/wordcraft-cli` by `update_craft_cli.py wordcraft`. Its catalogue is the app's minus the five `ui.print*` commands.
`wordcraft-cli --help` is the reference for its options; the MCP server's `instructions` and its `wordcraft://commands` and
`wordcraft://document` resources are the only built-in agent guide (no skill pages as in SolidCraft).

```bash
wordcraft-cli convert report.docx report.pdf [--strict] [--markup]   # docx, pdf, odt, rtf, html, md, tex, txt, json, xml, png; --strict: exit 3 if a glyph or picture is missing; --markup: tracked changes and comment balloons
wordcraft-cli render report.docx page1.png --page 1        # one page as PNG
wordcraft-cli text report.docx; wordcraft-cli inspect report.docx   # plain text; structure as JSON (blocks, runs with their props)
wordcraft-cli info report.docx; wordcraft-cli validate report.docx  # pages, words, properties; package integrity (exit 0 pass, 1 fail)
wordcraft-cli run --template sample --cmd 'select.text={"text":"Membership"}' --cmd format.bold --save out.docx   # --save repeats; --print shows each result; --author NAME for tracked changes
wordcraft-cli run --script job.json                        # {"file"?, "template"?, "commands": [{"command", "params"?} | id, ...], "save": ["out.docx", "out.pdf"]}
wordcraft-cli mcp --headless --automation-read-root DIR --automation-write-root DIR   # MCP on stdio, no window
```

All tested on 0.21.0 (checked with `inspect` and a render). MCP tools include `new_document`, `open_document`, `type_text`, `select_text`,
`execute {command, params}`, `batch`, `save_document {path}` (the extension picks docx or pdf) and `render_page`, which returns the image inline
rather than writing a file; most take `doc` (an id from `list_documents`). Paths outside the roots are refused ("automation path rejected").

**Always pass `--headless` to `mcp`.** Without it, 0.21 sends every tool call to the person's open WordCraft window whenever they have let
agents in (File › Options › Agents, or ArtCraft Launcher › Settings › AI agents), and while WordCraft is closed it may start the app
(`--when-closed launch|headless|error`). That route is for an agent the person set up themselves: it works only in their agent folder
(`agent_folders` names it; default `Documents/ArtCraft/Agents/WordCraft`), and only their own click turns it on. `--connect HOST:PORT` is
ignored from 0.21 (a note on stderr), so the CLI can no longer be bridged to a `--control` port: drive a launched app with `craft.py`.
A password-protected file needs `--password-file PATH` or `WORDCRAFT_PASSWORD` (tested); new documents take the system region's paper
unless `WORDCRAFT_REGION=en-US` or similar is set.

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
- **`ui.dialog {name}` with an unknown name opens nothing and replies `{"dialog": null}`,** not an error: check the reply.
- **`format.setDefault`, `para.setDefault`, `layout.setDefault`, `styles.setDefault` and `design.setDefault` change every new document**
  unless given `"scope": "document"`: their default scope writes `Normal.dotx` in the person's settings folder, outside undo.
  `defaults.reset` deletes that template for good. Use `scope: "document"` unless the person asked for new defaults (headless refuses the rest).
- **`edit.replaceAll` curls quotes in `with`** (`"yes"` goes in as “yes”) while AutoFormat's smart quotes are on, and replaces in headers,
  footers, notes and text boxes as well as the body (tested). For straight quotes write `^034` / `^039`, or pass `special: false`.
  `text.insert` keeps quotes as given.
- **`ui.clickText` with `count: 2` only places the caret in 0.21;** double-click with `ui.click {x, y, count: 2}` at the `screen` point it
  returns. Its first click after the window comes forward was sometimes dropped (2 of 4 tries): read the caret back and repeat.
- **`document.inspect` shows no nested tables:** a table pasted into a cell (`edit.pasteNestedTable`) leaves only an empty line in that cell's text.
- **Draw tools stay on:** after `draw.pen` (or a sweep), clicks on the page draw ink in every document. `draw.select` turns it off; `status` →
  `tool` shows it.
- **`file.new` returns the selection, not the document id:** read it from `status` or `ui.inspect` → `document`.
- **`app.quit`, `file.close` and `file.closeDocument` refuse while a document has unsaved changes;** add `{"force": true}` to discard, only for
  documents you made (`file.close {"save": true}` saves, then closes).

New in 0.19–0.21, tested: `file.save {path, copy: true}` writes a copy in the extension's format and leaves the document on its own file
(AutoSave doesn't move to the copy), and `ifUnchanged: true` refuses when another program changed the file; `layout.fitOnePage` is Word's
Shrink One Page (pulls a short last page back, errors when there is too much); a `.md` file has a source view (`view.markdownSource`,
then `view.markdownSourceText {text}` reads or replaces the Markdown); `edit.paste {text | html | rtf, privateClipboard: true}` pastes
what you give without touching the person's clipboard; `.odt` takes a password like `.docx`.
