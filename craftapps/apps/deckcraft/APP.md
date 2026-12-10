# DeckCraft

A presentation editor in the style of PowerPoint: slide masters and layouts, themes, shapes, pictures, tables, charts, SmartArt, transitions,
animations, speaker notes, comments, slide shows with presenter view. Opens and saves `.pptx` and `.deckcraft`; exports PDF (slides, notes pages,
handouts), PNG/JPEG per slide, animated GIF, outline and RTF. Use PowerPoint's vocabulary with the person. Read `SKILL.md` first; this file is what
is specific to DeckCraft.

- **Port:** only with `--control`, so `craft.py deckcraft launch`. No token or key. If it's running without a port, it has to be saved, quit and
  relaunched: ask.
- **Isolated:** DeckCraft has no profile variable; its settings, logs and recovery live under `$HOME/Library/Application Support/DeckCraft`, so
  `--isolated` points `HOME` at a temporary folder. Fonts the person installed in `~/Library/Fonts` are missing there.
- **File access:** the app takes any path (no roots); only `deckcraft-cli mcp` can be confined.
- **Grouping:** no batch on the control channel. `c.batch` and `c.seq` run steps one by one and stop at a failure **without undoing** the steps
  before it: there's no undo depth to read (`document.inspect` → `undo` is only the next undo's label). Each command is one undo step.
- **Surface:** `craft.py deckcraft families`. Sweep of 0.20.0: 383 commands, 316 run, refuse with a stated reason or open their dialog on a
  scratch deck, 67 skipped for outside effects, none hung (but see the Reading View crash below).
- **Several presentations:** each `file.new` and `file.open` adds a document and makes it the one in front. `ui.inspect` → `documents` lists
  them in order with no active flag: `document.inspect` (`title`, `path`) tells which one commands act on, and `activate N` (`window.next {index}`)
  switches.

## How a deck works

`document.inspect` gives the deck: `slides` (index, id, layout, title, shape count, notes, transition, hidden), `layouts`, `sections`, `theme`,
`slideSize` (points; 16:9 is 960 × 540), `selection` (`slide` index and `shapes` ids) and `dirty`. `slide.inspect {index}` gives one slide's
shapes: `id`, `kind` (placeholder, shape, picture, chart, table, group…), `placeholder` role (`ctrTitle`, `subTitle`, `title`, `obj`…), `box`
`[x, y, w, h]` in points from the slide's top-left, `text`, `fill`; plus notes and animations. `craft.py deckcraft tree` prints both. Slide
indices are 0-based everywhere.

Like PowerPoint, **text belongs in placeholders**: `slide.new {layout, title, body}` fills a layout's title and body (`\n` between bullets);
other placeholders are filled with `text.set {id, text}` (keeps the first run's formatting). Most commands act on the **current slide and
selected shapes**, or take `index` / `ids` / `id`: pass them rather than relying on the selection. `slide.new` inserts after the current slide
and makes the new one current.

Look and feel come from the **theme** (`file.new {theme}`, `design.theme {name}`, `design.variant`), not one-off formatting: its fonts and
accent colours drive placeholders, charts and table styles. `design.themes` lists them.

## Whole-task recipe (tested)

A four-slide results talk: title slide, bullets with speaker notes, a chart beside a picture, a styled table, fade transitions; saved as `.pptx`
and PDF.

```python
c = Craft("deckcraft")
D = "/abs/folder"                                           # holds fig.png; results go here

c.run("file.new", {"theme": "Harbor"})                      # slide 0: Title Slide layout, empty placeholders
s0 = c.run("slide.inspect", {"index": 0})["shapes"]
title, sub = (next(s["id"] for s in s0 if s.get("placeholder") == k) for k in ("ctrTitle", "subTitle"))
c.run("text.set", {"id": title, "text": "Droplet evaporation in ultrasonic traps"})
c.run("text.set", {"id": sub, "text": "Group meeting · 16 November 2026"})

c.run("slide.new", {"layout": "titleAndContent", "title": "What we found",
                    "body": "Lifetime scales with d²\nAcoustic streaming adds 12%\nModel within 5% of data"})
c.run("slide.notes", {"text": "Start with the d² law, then the streaming correction."})

c.run("slide.new", {"layout": "titleOnly", "title": "Lifetime against diameter"})
c.run("insert.chart", {"type": "line", "rect": [60, 140, 520, 360], "categories": ["20", "40", "60", "80"],
                       "series": [{"name": "measured (s)", "values": [1.1, 4.3, 9.8, 17.2]},
                                  {"name": "model (s)", "values": [1.0, 4.1, 9.3, 16.5]}]})
c.run("chart.options", {"title": "Lifetime (s) vs diameter (µm)", "legend": "b"})
c.run("insert.picture", {"path": f"{D}/fig.png", "rect": [610, 160, 290, 218]})

c.run("slide.new", {"layout": "titleOnly", "title": "Conditions"})
tab = c.run("insert.table", {"rows": 3, "cols": 3, "rect": [120, 150, 720, 150]})["id"]
for r, row in enumerate([["Run", "T (°C)", "RH (%)"], ["A", "21", "40"], ["B", "25", "55"]]):
    for k, v in enumerate(row):
        c.run("text.set", {"id": tab, "cell": [r, k], "text": v})
c.run("table.style", {"style": "medium2-accent1", "id": tab})

for i in range(1, 4):
    c.run("transition.set", {"kind": "fade", "index": i})
c.save(f"{D}/talk.pptx")                                     # file.saveAs: format from the extension
c.export(f"{D}/talk.pdf")                                    # file.export; {layout: "notes"} or {layout: "handouts", perPage: 3}
for i in range(4):
    c.render(f"{D}/talk-{i}.png", slide=i)                   # ui.render: the slide alone, 960 × 540 px
```

Checked on the renders and the PDF: themed title slide, three bullets with a superscript ², the line chart with title and legend beside the
picture, the table with a header row; four 960 × 540 pt PDF pages. Reopening `talk.pptx` gives back the notes and the three fade transitions.

**Amending** a deck (tested): open it, `file.saveAs` a new name first, find what to change with `text.find {text}` (slide, shape, paragraph,
character offsets) and `text.replace {text, with}` (returns `{replaced}`), or `slide.inspect` and `text.set {id}`; `slide.move {from, to}`,
`slide.hide {index}`, `slide.layout` rearrange; `file.save {}` then writes the new name. `review.compare {path}` lists the slide-by-slide
differences against another file.

## Driving the GUI

```bash
craft.py deckcraft call ui.tool.select '{"tool": "shape", "preset": "rect"}'
craft.py deckcraft call ui.pointer '{"events": [{"kind": "down", "x": 600, "y": 300}, {"kind": "drag", "x": 700, "y": 380}, {"kind": "up", "x": 700, "y": 380}]}'
craft.py deckcraft call ui.text '{"text": "typed"}'         # into the selected shape, replacing its text
craft.py deckcraft run format.fontDialog                     # dialogs are commands too; `find Dialog` lists them
craft.py deckcraft call ui.click '{"x": 615, "y": 279}'      # window points, from a shot
craft.py deckcraft dialog cancel                             # ui.dialog.close {id}
```

- **`ui.pointer` works in slide points** and through the tool's own mouse path (tested: a rectangle drawn with the shape tool, then typed into);
  it needs no visible window.
- **`ui.click` / `ui.key` need the window to draw:** they reply `{"queued": n}` and act on the next frame. A background window draws few
  frames, so take a `shot` after each click to make it draw, and read the state back. Tested: Font dialog, Bold ticked by a click, OK clicked,
  one undo step ("Font…").
- **Keys don't reach dialogs: they act on the deck behind them** (0.20.0, Font dialog open: Escape dropped the selection, so OK then changed
  nothing; Enter added a slide). Confirm by clicking OK, cancel with `dialog cancel`, or skip the dialog and run the command with params.
  There is no method to set a dialog's fields.
- `ui.dialog.open {id, fields}` pre-fills only the fields you give and leaves the rest **blank**: the Font dialog then refuses OK with
  "Choose a font" in the status bar. Open dialogs through their command, which fills them from the selection.

## Command families

| Family | What |
|---|---|
| `slide` (22), `section` (5), `master` (6), `view` (25) | add, move, hide, re-layout slides; sections; slide master and layouts; views, zoom, panes |
| `shape` (37), `arrange` (15), `insert` (18), `picture` (12) | presets, freeforms and points, merge, connectors; order, align, group; pictures, icons, text boxes |
| `text` (17), `format` (47), `font` (4) | text editing and find/replace; character and paragraph formatting; fonts used and replaced |
| `table` (21), `chart` (3), `smartArt` (13) | tables and styles; chart type, data and options; SmartArt nodes and layouts (the ribbon calls it **Diagram** from 0.20: Insert > Diagram, Diagram Design tab) |
| `design` (14), `transition` (6), `animation` (12) | themes, variants, background, slide size, header/footer, Designer ideas; transitions; animations |
| `show` (8), `media` (9), `comment` (7), `review` (13) | slide show and presenter view; audio and video; comments; spelling, accessibility, compare |
| `file` (19), `edit` (12), `app` (25) | new, open, save, export, recovery; clipboard, undo, selection; dialogs and the File tab |

Control methods beyond commands (`ui.pointer`, `ui.render`, `show.start`, `app.export`…): `craft.py deckcraft docs` → `control-protocol.md`.
The docs come from the project's main branch and, on 2026-12-10, describe a release after 0.20.0: token authentication, `ui.dialog.set` /
`confirm` / `cancel`, `engine.key`, `ui.find`, `ui.accessTree`, plain `deckcraft-cli mcp` working in the open window, `agent_folders`. 0.20.0
answers `unknown method` to all of these (tested), so try a method before planning around it.

## Headless

`deckcraft-cli` ships separately on macOS (`deckcraft-cli-<ver>-macos-universal.zip` in the GitHub release), installed at
`~/.local/bin/deckcraft-cli` by `update_craft_cli.py deckcraft`. It has the app's commands minus the 52 that need a window (`app.*` dialogs,
`view.*`, `animation.preview`…).

```bash
deckcraft-cli commands format.                              # "id — Label: params → result", one per line (no JSON); `{}` params are left out
deckcraft-cli describe slide.new                             # one command's parameters, menu path and shortcut
deckcraft-cli run --sample --cmd 'slide.new={"layout":"titleOnly","title":"Hello"}' --save hello.deckcraft   # the new slide goes after the current one (index 1)
deckcraft-cli info hello.deckcraft                           # slides (index, title, layout, shapes, transition), layouts, theme: JSON
deckcraft-cli render --sample --all --scale 1 out/           # every slide as out/slide-01.png…; FILE --slide N OUT.png for one (0-based)
deckcraft-cli convert hello.deckcraft hello.pdf              # format from OUT's extension (pptx, pdf…)
deckcraft-cli mcp --automation-read-root DIR --automation-write-root DIR   # MCP on stdio, own engine, confined to the folders
```

All tested on 0.20.0 (checked with `info` and renders). MCP tools include `new_presentation`, `add_slide {layout, title, body}`, `insert_chart`,
`insert_table`, `add_text_box`, `run_command {command, params}`, `batch`, `save_presentation {path}`, `export {path}` and `render_slide`.
Paths outside the roots are refused ("automation path rejected").
`deckcraft-cli mcp --connect PORT` and `deckcraft-cli app --port PORT` (its default is 7979, not `craft.py`'s port) drive a running app
(tested on an isolated instance): don't use them on the person's app without asking.

- **The CLI's own guides:** `deckcraft-cli help run` ("What the ids don't say": units, indices, what selects what) and the MCP server's
  `instructions`. Read them rather than this file for command-writing basics. One gap: `help convert` leaves out `.rtf`, `.potx` and `.ppsx`,
  which `convert` also writes.
- **A CLI call that hangs with no output** (0.20.0; `info`, `render`, `run --sample`, anything that lays out text): the font scan opens
  Microsoft Office's font cache, `~/Library/Group Containers/UBF8T346G9.Office/FontCache/4/CloudFonts`, and where macOS holds that folder back
  from the calling app the open never returns (0% CPU; `ls` of the folder from the same shell hangs too). Run it as
  `HOME=$(mktemp -d) deckcraft-cli …` (tested: 0.2 s instead of a hang; fonts in `~/Library/Fonts` are then missing), and put a timeout on
  CLI calls. `commands`, `describe` and a new deck without text are not affected.
- New since 0.18.1's notes (tested): `render-transition FILE --slide N --t 0.25,0.5 OUT.png` draws frames of the transition into a slide;
  `run --cmd-file FILE` takes one command per line (errors name the line; nothing is saved after a failure); `render --transparent` leaves the
  background out.

## Teaching fundamentals

Ribbon tabs as in PowerPoint (Home, Insert, Draw, Design, Transitions, Animations, Slide Show, Record, Review, View), the Quick Access Toolbar
in the title bar, slide thumbnails on the left, notes below the slide. Teach first: pick layouts rather than drawing text boxes (titles then
feed the outline, accessibility and slide zoom), change the look with the theme and the slide master rather than slide by slide, keep detail in
the speaker notes, and rehearse with presenter view. `craft.py deckcraft how WORDS` gives the ribbon path and shortcut.

## Pitfalls

- **`app.quit` and `file.close` discard unsaved changes without asking** (tested: no prompt, no refusal). Never call them on the person's app
  or on a deck you didn't make without saving first; check `status` → `dirty`.
- **Reading View then `file.new` at once crashes the app** (0.18.1 and 0.20.0 on a freshly started instance: a wgpu panic, "Dimension X is
  zero"; no crash in three tries once the view had been drawn). `view.reading` leaves a show running (`ui.inspect` → `showing`), also
  across `file.new`; end it with `show.end` and **read `showing` back**: sent while the window was covered, `show.end`
  answered `null` and the show stayed until the window was brought forward and it was sent again. A normal show (`show.fromStart`) didn't crash.
- **`file.open` of a path already open opens a second copy** of it. Check `status` → `documents` first.
- **`file.export` to PNG with `all`** writes `name1.png`, `name2.png`… and fails if the folder doesn't exist yet.
- **`format.font` always needs `family`** (the Latin face), also when only `eastAsia` or `complexScript` is being set (0.20.0), and takes
  any name without checking it; `font.used` and `slide.inspect` don't show the two script faces (they are in the saved `.pptx` and the render).
- **Shape names follow the geometry family:** a `roundRect` is named "Rectangle 2". Find shapes by `id` or placeholder role, not by name.
- **Many commands are disabled without the right selection** ("select text or a shape"): `format.*` need a selected shape or text, `text.*`
  editing commands need `text.edit {id}` first. `engine.commands` gives `enabled` for the current state.
