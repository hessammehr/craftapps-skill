# VectorCraft

Vector editor with Illustrator's layout, tools, menus, panels and shortcuts; reads and writes SVG, PDF, `.ai`, EPS,
DXF and `.vectorcraft`. Use Illustrator's vocabulary with the person. Read `SKILL.md` first; this file is what is specific to VectorCraft.

- **Port:** `--control 12345` by default. From 0.25 every connection first sends a token (`auth {token}`): `craft.py vectorcraft launch`
  starts the app with `--control-token-file` and finds that file again, so use it rather than starting the binary yourself. Started
  without the flag, it has no port (needs a relaunch).
- **Grouping:** `command.batch` is atomic and one undo step; `edit.undoGroup.begin/end` groups anything, with Python logic between.
- **More here:** `recipes.md` (tested snippets), `manual-howto.md` (task → tool/menu for teaching), `protocol.md` (methods),
  `tools.py` (TikZ arrows, SVG units). Worked reasoning: the workflows below.
- **Surface:** `craft.py vectorcraft families`. Sweep of 0.27.0: 1,739 commands, 1,031 run or refuse with a stated reason on a scratch document, 708 skipped for outside effects, none hung. `vectorcraft-cli commands` lists the same commands (plus `file.export`), but it has no window: the 555 marked `"ui": true` (dialogs, panels, tool options) are refused headless.
- **Its own guides:** see “VectorCraft's own guides” below before writing a long script.

## Whole-task recipe (tested)

A labelled two-box scheme for one journal column: shapes with their own paint, an arrowhead, Arial labels, a named group, then a look and the exports.

```python
c = Craft("vectorcraft")
d = c.run("file.new", {"title": "Fig 1", "width": 241, "height": 100, "units": "Points"})   # one journal column
c.run("document.activate", {"index": d["index"]})
c.seq([
    ("shape.rectangle", {"x": 12, "y": 40, "width": 80, "height": 50, "radius": 4}),
    ("paint.setFill", {"color": "#dbe8f6"}), ("paint.setStroke", {"color": "#1f4e79"}), ("stroke.set", {"weight": 1}),
    ("shape.rectangle", {"x": 149, "y": 40, "width": 80, "height": 50, "radius": 4}),
    ("paint.setFill", {"color": "#fde9d9"}), ("paint.setStroke", {"color": "#9c3d10"}), ("stroke.set", {"weight": 1}),
    ("shape.line", {"x1": 96, "y1": 65, "x2": 145, "y2": 65}),
    ("paint.setStroke", {"color": "#000000"}), ("stroke.set", {"weight": 1, "endArrow": "Triangle", "arrowAlign": "tip"}),
    ("text.create", {"x": 52, "y": 68.2, "text": "Reactant", "size": 9, "font": "Arial", "justify": "center", "color": "#000000"}),
    ("text.create", {"x": 189, "y": 68.2, "text": "Product", "size": 9, "font": "Arial", "justify": "center", "color": "#000000"}),
    ("text.create", {"x": 120.5, "y": 59, "text": "heat", "size": 8, "font": "Arial", "style": "Italic", "justify": "center", "color": "#000000"}),
    ("select.all", {}), ("object.group", {}), ("object.setProps", {"name": "scheme"}),
    ("text.create", {"x": 4, "y": 14, "text": "a", "size": 12, "font": "Arial", "style": "Bold", "color": "#000000"}),
], label="Fig 1")
c.render("/abs/fig1.png", scale=3)                 # look at it before exporting
c.save("/abs/fig1.vectorcraft"); c.export("/abs/fig1.pdf"); c.export("/abs/fig1.svg")
# then: uv run <skill>/apps/vectorcraft/tools.py svgunits /abs/fig1.svg mm   (85.0 × 35.3 mm)
```

Labels sit 3.2 pt below the box centre (fact 5: baseline, Arial cap height). The arrow stops 4 pt short of each box.

## The model in five facts

1. **Coordinates** are points (1/72 in), **y down**, origin at the first artboard's top-left. Inkscape mm
   files open at their true size (1 mm = 2.83465 pt), so `tree` bounds are pt.
2. **Objects have integer ids** (`craft.py vectorcraft tree`). Ids are stable within a session and change on reopen. Find
   things by content, not remembered ids: `document.find {text|name|kind|within|intersects|minArea…}`.
   Kinds: imported art is mostly `Path`/`Group`/`Type`. Live shapes you draw stay `Rectangle`, `Ellipse`,
   `Line`, `Star`… (filter `kind` accordingly; a rectangle drawn with `radius` is a `Rounded Rectangle`, which
   `kind: "Rectangle"` does not match).
3. **Commands act on `ids`/`id` when given, else on the selection**, and new objects become the selection.
   So inside a batch a `paint.setFill` without ids styles the object just created.
4. **New art inherits the current paint** (the last fill/stroke you set), type included. Give every new
   object its paint explicitly: `text.create {…, color}`, or `paint.setFill`/`paint.setStroke` right after it.
   (Tested: "?" labels came out in the box colour and vanished.) To restyle one object without changing what the
   next one inherits, add `objectOnly: true` (needs `ids`) to `paint.setFill`, `paint.setStroke` or `stroke.set`;
   `appearance.setNewArt {fill, stroke, weight}` sets the inherited paint itself (both tested on 0.25.3).
5. **`text.create` y is the baseline** of the first line. For Arial the top of the type bounds is
   `y − 0.905·size`. Multi-line text uses `\n`. `justify: "center"` centres each line on x. Leading defaults
   to auto (120 %): set it with `text.setStyle {leading}` to match a design.

## Doing work: batch vs seq vs single calls

- `craft.py vectorcraft run <command> '<json>'` runs one command (one undo step each).
- `craft.py vectorcraft batch steps.json --label "…"` uses **`command.batch`**: atomic, one undo step, everything rolled
  back if any step fails. Steps can't reference ids created earlier in the same batch, so chain through the
  selection, or use `seq`.
- `craft.py vectorcraft seq steps.json --label "…"` runs steps one by one inside an undo group, so **`"$N.id"` references to
  earlier results work** (`{"id": "$0.id"}`, `{"ids": ["$2.id"]}`). On error it undoes what it did (and only
  that).
- Python: `from craft import Craft; vc = Craft("vectorcraft"); vc.run(...); vc.batch([...]); vc.seq([...])`, plus helpers
  `vc.rect/ellipse/path/text/style` (VectorCraft's adapter). For logic between steps (find → decide → edit), wrap the calls in
  `edit.undoGroup.begin {label}` / `edit.undoGroup.end` (in `try/finally`) to keep one undo step.

## Workflows

### A. Create a figure from scratch
1. Settle size and units first (journal column ≈ 85 mm = 241 pt, double ≈ 178 mm = 505 pt):
   `file.new {title, width, height, units: "Millimeters"|"Points", artboards?, artboardLayout?}`, then activate
   the returned index.
2. Structure: name the default layer (`layer.setProps {name}`) and add layers back-to-front
   (`layer.new {name, top: true}`). Group each panel (`object.group`) and name groups (`object.setProps`).
   To draw on a layer that isn't the current one, pass its id: `onLayer` on `shape.*` and `path.create`, `parent` on
   `text.create` (tested: the current layer stays as it was).
3. Build with `batch`/`seq` using the recipes. Prefer **one compound path** for repeated marks (ticks,
   grids) via `path.create {d: "M…V… M…V…"}`. For arrows, use Stroke-panel arrowheads
   (`stroke.set {endArrow}`, live and editable) or TikZ-style ones (“Typeset math and TikZ-style arrows”) when the figure should look like LaTeX.
   For equations, use `latex_math.py` (“Typeset math and TikZ-style arrows”), not hand-built sub/superscripts.
4. Render, look, fix, re-render. Then export (“Saving and exporting”).

### B. Amend an existing figure
1. `craft.py vectorcraft open <copy or original>`. Opening doesn't modify the file, but never Save it afterwards.
2. `craft.py vectorcraft tree` (add `--depth 2` for big files) to map the request to objects: text by content, shapes by
   colour/bounds. `craft.py vectorcraft node <id>` gives full detail (font, size, leading, anchors, transform).
3. Apply the change as one batch/seq. Typical tools: `text.setText`, `text.setStyle`, `object.move`, `edit.clear`,
   `select.anchors` + `path.moveAnchors` (moving one edge of a frame), `paint.*`, `stroke.set`,
   `layer.move {ids, target, place: "below"}` (stacking relative to an object), `artboard.setProps`.
4. Render and compare with the "before" render (`compare.py before.png after.png --out diff.png`). Only the
   intended regions should change.
5. Save under a new name (“Saving and exporting”).

### C. Go from one revision to the next (vN → vN+1)
When a target revision exists (or the user describes one):
1. Open both. Render both at the same scale (`--scale 2`). `craft.py vectorcraft tree` both and diff the outlines: objects
   added, removed, moved (bounds), restyled (fill/stroke/size), text changed, artboard resized.
2. Write the change list in plain words first (it's also what you'd tell a person doing it by hand).
3. Apply it to vN in one undo group, **drawing** new content from the recipes, not copying it from vN+1,
   unless the user wants the quick route (copy/paste between documents: `edit.copy`, `document.activate`,
   `edit.pasteInPlace`).
4. Verify: `compare.py yours.png target.png --pt-scale 2 --blur 1.5 --out diff.png`. `--blur` ignores sub-point
   anti-aliasing, and regions come back in pt to match against `tree`. Report what still differs and why
   (deliberate approximations, fonts).

### D. Multi-artboard documents
- Create: `file.new {…, artboards: n, artboardLayout: {layout: "row"|"gridByRow"|…, columns, spacing}}`. Add:
  `artboard.new {x, y, width, height, name}`. Edit many at once:
  `artboard.setProps {artboards: [{index, name, width, …}]}`. Fit: `artboard.fitToArt {indices}` /
  `artboard.fitToSelection {index}`. Tidy: `artboard.rearrange {layout, spacing}`. Art moves with
  rearranged artboards.
- Place an SVG/PDF/`.vectorcraft` onto one: `file.place {path, link: false, at: [cx, cy]}`. For SVGs add
  `crop: "crop"` to frame by the file's viewBox; without it the frame is the art's bounds, stray off-page art
  included (tested: 270.9 pt wide vs the true 222.7).
- Select per artboard: `select.allOnArtboard {artboard}`. Align to an artboard:
  `object.align {to: "artboard", artboard}`.
- Export per artboard: PNG `document.export {path: "x.png", useArtboards: true, ppi}` writes `x-<artboard
  name>.png` each. PDF gives one page per artboard by default. SVG `range: "1-2"` writes one SVG per
  artboard. `ui.render {artboard: i}` previews one.

## Saving and exporting (what the user gets)

- **SVG**: `document.export {path: "…svg"}` (keeps live `<text>`, layers as `<g>`). VectorCraft writes the root
  size **unitless with 1 unit = 1 pt** (as Illustrator does). Browsers/Inkscape read that as px, so the figure
  shows at 75 % size. **Always run `apps/vectorcraft/tools.py svgunits out.svg mm`** (or `pt`) after exporting an SVG meant for
  papers or Inkscape. It reopens in VectorCraft at the same size (tested).
  A plain unitless SVG reopens at 1 unit = 1 pt only while File Handling's SVG sizing is legacy (the default): `document.open
  {svgSizing: "standard"}`, or that preference, reads it at 75 % (tested on 0.26.0); after `svgunits` it opens at its true size either way.
  `svg: {preserveEditing: true}` embeds the native document so VectorCraft reopens it losslessly (bigger file).
  `svg: {outlineText: true}` for no-font-dependency output.
- **PDF** `document.export {path: "…pdf"}` or `document.exportPdf {path, range, standard, …}`. **PNG**
  `{path, ppi: 300, background: "white"}`.
- **Native** `document.save {path: "…vectorcraft"}` keeps everything (effects, symbols). It gives the
  document that path, so later saves go there.
- Saving in the original's format over the original only when the user asks. A VectorCraft-written SVG loses
  Inkscape-only metadata (`inkscape:` layers become plain groups, export hints go).

## Headless

`vectorcraft-cli` is a separate download on macOS: `vectorcraft-cli-<version>-macos-universal.zip` from the GitHub releases of
storytold/vectorcraft. Use the release that matches the app. Each command below starts its own engine and never touches a running app:

```bash
vectorcraft-cli convert fig1.pdf fig1.png --ppi 216                  # any readable format → the extension's format
vectorcraft-cli convert fig1.vectorcraft fig1.svg --outline-text     # no fonts needed to view it
vectorcraft-cli run --in fig1.vectorcraft --cmd document.find --params '{"text": "heat"}' \
    --cmd text.setText --params '{"id": "$0.matches.0.id", "text": "light"}' --export fig1-light.pdf   # "$N" = step N's result
vectorcraft-cli commands                                             # the catalogue as JSON; entries with "ui": true need the app
vectorcraft-cli mcp --headless --automation-read-root DIR --automation-write-root DIR   # MCP on stdio: tool command_run {id, params}
```

All tested on 0.27.0. `run` prints one JSON result per step and takes `--commands steps.json` for longer scripts; `vectorcraft-cli info FILE` gives a
file's artboards, object kinds and fonts (missing ones marked) without opening it anywhere, and `thumbnail IN OUT.png` a quick look (from the stored preview in
0.1 s; native saves embed one by default from 0.27, `preview: false` leaves it out). `convert … x.vectorcraft --compress` writes it gzipped.
**Plain `mcp` goes to the person's open VectorCraft window** whenever they have turned on *Preferences › AI Integrations › Let AI agents use this
window* (off by default; it may also start the app when it is closed). Pass `--headless`, or the roots, which imply it, to keep off the person's app.
With roots, any read or write outside them is refused ("automation path rejected"). That switch is the person's: `prefs.agents` reads it but refuses
to change it from a control or agent connection. The old `mcp --connect 127.0.0.1:PORT` is deprecated and now needs the app's token
(`VECTORCRAFT_CONTROL_TOKEN_FILE`): use `craft.py` for a window started with `--control`.

## VectorCraft's own guides

VectorCraft ships guidance for agents in its MCP server (`vectorcraft-cli mcp --headless`; there is no `skill` subcommand). Read them there
rather than here:

- `initialize` → `instructions`: the coordinate system and which tool to reach for first.
- `prompts/list` / `prompts/get`: eight workflows (`poster`, `icon-set`, `recolor`, `trace-and-style`, `export-set`, `check-spelling`,
  `variables-bind`, `path-tools`), each a short method naming the commands to use. They name MCP tools; with `craft.py` use the commands
  they wrap (`draw_shape` → `shape.*`, `set_paint` → `paint.setFill`/`paint.setStroke`, `screenshot` → `render`).
- Resources: `vectorcraft://commands/reference` (types, ranges, units and defaults of the commands that have a parameter schema; few so far),
  `vectorcraft://command/{id}`, `vectorcraft://effect/{id}`, `vectorcraft://object/{id}`.
- In the app, `learn.list` / `learn.show {tutorial}` return the Learn panel's tutorials as numbered steps: ready-made wording for teaching.

Outdated in the guides (still so on 0.27.0): `variables-bind` says to switch data sets with `dataset.apply`, which does not exist: use
`dataset.select`, `dataset.next` or `dataset.prev`.

## New in 0.27 (each tested; `craft.py vectorcraft params <command>` has the details)

- **Dry run:** `command.batch {commands, discard: true}` runs the steps, returns their results, then undoes them and leaves no history step:
  a way to check a script before committing to it.
- **Draw without losing the selection:** every `shape.*` takes `select: false`; `shape.drawTrail {commands}` draws several basic shapes as one undo step.
- **SVG ids and classes for the web:** `document.svgSource` returns `{uid, revision, identity, source}`; send the edited source back with those
  to `document.editSvgSource`. Only `id`, `class` and the path data of existing objects may change (anything else is refused), and the next edit
  needs a fresh `svgSource`. The ids and classes come out in `document.export` SVG; `document.find {name}` does not see them.
- **Centre lines:** `addon.pathtools.centerline {ids, variableWidth?}` turns closed filled paths into round-capped strokes (an outline font to a
  single-line one). Outlined text is a group, which is refused ("select closed filled paths"): pass its member paths' ids.
- **Repeater layouts:** `object.repeater.make {geometry: "sunflower"|"spiral"|"concentric"|"alongPath"|…}`; `object.repeater.editSources
  {action: "add", symbol}` adds a symbol as another source. `object.repeater.options` takes `ids`, while `sources`, `editSources` and
  `geometry.save|apply|copy|paste` take `id`.
- **Balanced ragged text:** `text.setFormat {composer: "balanced"}` evens the line lengths of area type.
- **Fonts, continued:** `document.addGlyphArtboards {characters}` adds one artboard per glyph, named `U+0041`…; the document's first artboard
  stays unmapped until `document.assignFontGlyphs {indices: [0], characters: "A"}`. `document.auditFontOutlines` lists problems before export.
  The face's style goes in `setFontSettings {family, features: {style: "regular"|"italic"|"bold"|"boldItalic"}}` (lower case). Then
  `document.exportFont {format: "csv"|"web"}` (web: a ZIP with WOFF2, WOFF, CSS and an HTML page), `document.exportFontSpecimen {path: "x.pdf"}`,
  and `document.exportFontCollection {format: "ttc"|"otc"}` across the open drawings of one family. `importFontOutlines` now reads WOFF2.
- **CMYK halftones:** `object.vectorHalftone {mode: "cmyk", cyanAngle…, magentaVisible: false…}` acts on the selection (it takes no `ids`).
- **Clip groups survive Ungroup:** `object.ungroup {includeClipGroups: false}` leaves clip groups whole and says so in `warning`.

## New in 0.26 (each tested; `craft.py vectorcraft params <command>` has the details)

- **Connectors that follow their boxes:** `connector.create {start: {object, port}, end: {object, port} | [x, y], route: "straight"|"curved"|"elbow",
  arrow: true}` (ports top, right, bottom, left, center). It stays attached through moves, group moves and a save and reopen
  (`connector.get {id}`). Shapes and paths have ports; type and groups do not ("no connector ports"). It takes the current paint (fact 4)
  and draws its head with `arrowAlign: "extend"`, so the tip runs into the box: follow it with `paint.setStroke` and
  `stroke.set {arrowAlign: "tip"}` (with ids and `objectOnly`). An elbow between two same-side ports (bottom to bottom) runs straight along the edges.
- **Repeat art across a shape:** `object.repeater.make {ids: [boundary, motif], boundary, spaceX, spaceY, shiftX, angle, clipped}` fills the
  boundary path with a grid of the motif; `object.repeater.options` changes it live. The boundary becomes the clip and loses its own fill and stroke.
- **A box behind a label in one object:** `text.createInPath {path, mode: "area", …}`, then `select.typePath {ids: [text]}`: the
  following `paint.setFill` / `paint.setStroke` / `stroke.set` paint the frame and leave the characters' colour alone.
- **Text in a placed image back to live type:** select the embedded image, `type.retype {fonts: ["Arial"], tolerance: 0.03}` (a rendered
  "Retype me 42" came back as one Arial type object at the right size, above the image).
- **Contour gradients** (`paint.setFill {gradient: {kind: "contour", stops}, contour: {direction, distance}}`) are refused until
  `prefs.set {key: "showContourGradient", value: true}`, and SVG export writes them as an embedded PNG. The gradient's key is `kind`: an unknown
  key such as `type` is ignored and gives a linear gradient without an error.
- **PostScript:** `file.print {path: "x.ps", level?: 2|3}` writes a PostScript file instead of printing; `print.setup {settings: {ppd: {path,
  pageSize}}}` takes paper sizes from a PPD (`print.ppd {path}` lists them).
- **Fonts from drawings:** `document.importFontOutlines {path, characters}` (one artboard per glyph), `document.setFontSettings {family}`,
  `document.exportFont {format: "ttf"|"otf"|"woff2"|…|"png", path}`. `document.suggestKerning` and `document.groupKerning` only return pairs:
  pass them as `pairs` to `setFontSettings` or `exportFont`, or the font has no kerning.

## New in 0.25 (each tested; `craft.py vectorcraft params <command>` has the details)

- **Custom arrowheads:** `stroke.arrowheads.edit` opens a document whose symbols are the heads (tip at the registration point, pointing
  right); save it, then `stroke.set {endArrow: {custom: "<symbol name>"}}`. A live alternative to the TikZ `to` tip.
- **Tags on objects:** `object.tag.add {id, name, value}` / `object.tags {id}`, ordered name–value pairs that travel with the object.
  `document.find` cannot search them: for a findable mark use `attributes.set {note}` with `select.byNote`.
- **Checks before handing over:** `document.preflight {output: "pdf"|"print"|"screen"}` (fonts, text, links, image resolution) and
  `color.contrast {color, against}` (WCAG ratio with a passing colour suggested).
- **Outlined text back to live type:** `type.retype {fonts: ["Arial"]}` on selected glyph outlines (tested: “Retype me” came back as one type object).
- **Layout helpers:** `object.stepAndRepeat {rows, columns}`, `addon.arrange.offset|match|groupRows`, `artboard.align` / `artboard.distribute*`,
  `addon.type.numbers` (number the selected type objects in reading order).
- **Constructions:** `shape.threePointArc`, `shape.circleThroughPoints`, `addon.pathtools.tangentCircle|commonTangents|boundingCircle|inscribedCircle`,
  `addon.pathtools.trim {at}` (removes the stretch between two crossings). They draw in the current paint (fact 4).
- **Cutters and plotters:** `cut.preview` / `cut.dryRun` / `cut.export {path}` write HP-GL or GP-GL for the selected paths; `addon.cutting.*`
  adds weeding lines, bridges and nesting; `addon.packaging.*` marks cut and crease lines and folds the blank.
- **Images:** `addon.image.removeBackground`, `addon.image.colorMask`, and `conceptVector.generate {provider: "offline.traceStyles", styles}` then
  `conceptVector.insert` for traced variations beside the image.
- **Data merge:** `variable.import {path: "x.csv"}` defines a variable per column and a data set per row; `variable.setBinding {id, slot: "content", variable}`.

## Typeset math and TikZ-style arrows

VectorCraft has neither an equation editor nor TikZ arrowheads, so the skill supplies both. Each comes out
as ordinary vector art, grouped and named, with its source stored on the group so it can be regenerated.

**Math (LaTeX → outlines)**: `scripts/latex_math.py`, which needs a TeX install (TeX Live / MacTeX; packages
such as mhchem, siunitx or chemfig work when installed).
```bash
M="uv run <skill>/scripts/latex_math.py"
$M 'k_\mathrm{obs} = \frac{1}{\tau}\ln\frac{[A]_0}{[A]_t}' --x 110 --y 40 --size 12          # Latin Modern
$M 'E = h\nu' --x 20 --y 90 --size 12 --font sans --color '#1f77b4'                    # Helvetica + sansmath (pairs with Arial)
$M '\ce{2 H2 + O2 -> 2 H2O}' --text --preamble '\usepackage[version=4]{mhchem}' --x 120 --y 90 --font sans
$M '\sum_{i=1}^N \int_0^\infty e^{-\lambda_i t}\,dt' --display --x 20 --y 160 --size 14
$M --list                                   # math objects in the active document, with their sources
$M --replace 37 'E = h\nu = \frac{hc}{\lambda}' --size 14     # re-typeset in place (same spot, stacking, options)
```
(x, y) is the left end of the **baseline**, like `text.create`, so math lines up with neighbouring labels
(`--align center|right` makes x the centre or right end, e.g. a rate constant centred over an arrow).
The output prints the box (width, height above the baseline, depth below it). Under the hood:
pdflatex `standalone` → `file.place {textAs: "outlines", crop: "crop"}`, giving one Clip Group named
`math: <source>` with `data-latex`. Tradeoffs to tell the user: the result is glyph **outlines, not live
text**, so edit it with `--replace` (or retype it), not the Type tool. It needs TeX on the machine. Sans
math (sansmath) suits Arial figures but isn't Arial. `--font arial` (lualatex, picked automatically) sets
text-mode content in real Arial (e.g. `'Rate $k_\mathrm{obs}$ (s$^{-1}$)' --text --font arial`), but its math
symbols stay Latin Modern. Units: siunitx follows the text font under `sans`/`arial`.

**TikZ arrows**: `tools.py arrow` / `tikz_arrow()` in `tools.py`, with tip geometry copied from PGF's own definitions
(`to` = TikZ `->`, `latex`, `stealth`), sized from the line width as PGF does. Straight arrows match
pdflatex output pixel for pixel; 30° bends match to within 0.3 pt.
```bash
tools.py arrow 20 20 180 20 --tip to --width 1            # ->
tools.py arrow 20 60 180 80 --tip to --width 1 --bend 30  # to[bend left=30]  (negative = bend right)
tools.py arrow 20 100 180 100 --tip latex --both          # <->-style with latex tips
```
Result: a group (shaft + tip paths) named `arrow (-to)`, with `data-tikz` holding the spec. Tradeoff: unlike
Stroke-panel arrowheads, the tip is separate geometry, so moving an endpoint means redrawing the arrow
(delete the group and call it again with the new points; read the old spec with
`json.loads(get_data(vc, id)["tikz"])`, `from tools import get_data`).
Recolouring and restyling the group works as usual. Manual near-equivalents for the Stroke panel:
`stealth` ≈ **Arrow**, `latex` ≈ **Concave**; `to` has no built-in equivalent (copy an existing one, or keep one as a
custom arrowhead: “New in 0.25”).

## Pitfalls (each one bit during testing)

- Paint inheritance (fact 4) and baseline text (fact 5).
- **Draw mode is sticky.** `view.drawMode` with no params cycles normal → behind → inside, and new art then goes behind
  (or inside) the selection: shapes vanish under earlier ones. If new objects land in the wrong place, `view.drawMode {mode: "normal"}`.
- `ui.menu.invoke` of a dialog item without params may just run the command with defaults. To show a
  dialog use `tool.options {tool}` (Move/Rotate/Scale…), `ui.paramDialog {command, params}`, or `ui.*Dialog`
  commands. Then `ui.dialog.set` / `.confirm` / `.cancel`.
- **Dialogs are reported differently from 0.25.** `ui.inspect` lists them in `dialogs: [{id, key, parent, fields}]`, the top one
  last (before: one in `ui.dialog {kind, fields}`); `craft.py vectorcraft status` and `dialog` read either. `key` is the command
  (`object.move`, though `tool.options` still answers `{dialog: "move"}`) and is null for a question such as Save Changes.
  `ui.dialog.set` refuses the whole call when one field is unknown, and takes `action: "confirm"|"cancel"` to answer in the same request.
- **Unsaved-changes prompt:** `choice` is `save` (default), `dontSave` or `cancel`; the old `discard: true` is refused. `applyToAll` exists
  only while more modified documents wait, so read the dialog's fields before sending it (tested: sending it for the last document
  left the quit hanging on the prompt). `document.setSaved {saved: true}` on a scratch document avoids the prompt altogether. An answered
  close or quit completes when the window next draws: if the window is covered, `craft.py vectorcraft front` lets it finish (tested).
- Native file dialogs: any save/open/export without `path` pops a dialog for the human and returns
  `"cancelled"`. Always pass `path` (absolute).
- Background saves: `document.save`/`export` may return `{background: true}`. Check `ui.inspect` →
  `background` before reading the file immediately.
- The server closes the connection after an error reply. `Craft` reconnects automatically. Idle connections
  close after 30 seconds (0.25; 5 minutes before), so a hand-written client must reconnect and authenticate again.
- Imported Inkscape layers inside groups come in as **groups** (nested `Layer 1` groups); only top-level
  `inkscape:groupmode="layer"` become layers.
- Fonts: missing families appear in `warnings` and render in a fallback. Ask before substituting. Type made
  without `font` uses the app default (Source Sans 3), not the figure's font, so always pass `font`.
- **A group as clipping path clips to where all its members overlap**, and a compound path of overlapping shapes leaves the overlap
  out: for the union, `object.pathfinder.unite` the shapes before `object.clippingMask.make` (tested on 0.26.0).
- `object.setProps {name}` names the object. A text object's tree name is its text.
- `text.setText` flattens styled runs (coloured letters). To insert or replace part of a styled text use
  `text.editRange {id, start, end, insert}` with **byte** offsets into the UTF-8 text (× is 2 bytes).
- Object data (`object.setProps {data}`) reads back from `document.node` as `attrs.data = [[key, value]…]`.
  Use `get_data(vc, id)` (`from tools import get_data`), which returns a dict.

