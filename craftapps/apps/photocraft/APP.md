# PhotoCraft

Raster editor in the style of Photoshop: layers, masks, adjustment layers, filters, selections, type, shapes, brushes, Camera Raw, actions and batch. Reads and writes PSD. Use
Photoshop's vocabulary with the person. Read `SKILL.md` first; this file is what is specific to PhotoCraft.

- **Port:** only with `--control`, so `craft.py photocraft launch`. If it's already running without a port, it has to be saved, quit and relaunched: ask.
- **Auth:** a token file, created by `launch` and read by `craft.py`. A running instance's token path is taken from its command line.
- **File access:** channel paths must be under the folders given at launch (home by default, `--roots DIR` to narrow). Relative paths are relative to that root.
- **Grouping:** none in the GUI: each command is one history state. `c.seq` undoes its own steps on failure. `history.newSnapshot` marks a point; `history.selectState` jumps back.
- **Surface:** `craft.py photocraft families`. Sweep of 0.24.6: 1041 commands, 824 run or refuse with a stated reason on a scratch image, 217 skipped for outside effects, none hung.
- **Its own guide:** PhotoCraft's MCP server sends a short `instructions` text and an `agent_folders` tool (see Headless); it has no `skill` subcommand. Nothing in it contradicts this file (0.24.6).

## How a document works

Non-destructive by habit, as in Photoshop: **prefer adjustment layers, masks and smart filters to painting on pixels**, and keep the original layer untouched.
`craft.py photocraft tree` shows the stack, top first, with ids, kinds, bounds and masks. Most commands act on the active layer; pass `{"layer": id}` to be explicit.

**Check what you've changed:** `tree` for the stack and history, `render` for the composite. Sample a pixel with `document.pixel` or `document.sampleColor` when a number matters more than a look.

## Whole-task recipe (tested)

```python
c = Craft("photocraft")
c.open("/abs/micrograph.png")
c.run("layer.duplicate", {"name": "denoised"})
c.run("filter.blur.gaussianBlur", {"radius": 3})                       # on the copy
c.run("select.rect", {"x": 700, "y": 100, "width": 400, "height": 300, "feather": 20})
c.run("layer.layerMask.revealSelection")                               # the blur now shows only there
c.run("layer.newAdjustmentLayer.levels", {"name": "contrast"})
c.run("layer.setAdjustment", {"inBlack": 40, "inWhite": 200, "gamma": 1.1})
c.run("shape.create", {"kind": "rect", "rect": [980, 730, 180, 10], "fill": "#ffffff", "name": "scale bar"})
c.run("type.create", {"x": 1000, "y": 715, "text": "50 µm", "size": 34, "font": "Arial", "color": "#ffffff"})   # y is the baseline
c.save("/abs/micrograph.pcraft")                                       # layered; the document takes this path
c.export("/abs/micrograph_annot.png")                                  # a flattened copy; the document keeps its path
```

Bringing in another image: `file.placeEmbedded` is disabled over the channel. Open it as its own document, then `layer.copyToDocument` into the target, then close the source.
`layer.copyToDocument` leaves the **destination** document active: activate the source again before working on it.

## Driving the GUI

```bash
craft.py photocraft call ui.set '{"tool": "Brush", "brushSize": 12}'     # tools, brush, options bar, panels, zoom, theme: see ui.set in the docs
craft.py photocraft run tools.setColors '{"foreground": "#ffd21f"}'
craft.py photocraft call ui.pointer '{"events": [{"kind": "down", "x": 300, "y": 300, "pressure": 0.8}, {"kind": "move", "x": 420, "y": 340}, {"kind": "up", "x": 600, "y": 360}]}'
craft.py photocraft call ui.menu.invoke '{"id": "filter.blur.gaussianBlur"}'   # opens the real dialog with live preview (note: `id`, not `command`)
craft.py photocraft dialog                                                # kind, title, fields
craft.py photocraft dialog set '{"radius": 4}'; craft.py photocraft dialog ok
```

`ui.pointer` works in **document pixels** and takes pressure, tilt and rotation, like a pen. `engine.execute` doesn't open a command's dialog (one exception: `layer.delete` on a group, see Pitfalls); `ui.menu.invoke` behaves as choosing the menu item. `ui.inspect` is rich: `tool`, `toolOptions`, `document`
(layers, history, selection), `dialogs`, `jobs`, `textEdit`, `distort` (Liquify, Select and Mask and other full-screen modes), `histogram`, `views`. `ui.type {text}` types into the focused field or the text being edited.

Long commands (filters, content-aware fill) can run as jobs: `engine.execute {command, params, wait: false}`, then `jobs.list` / `jobs.cancel`. `status` shows them as busy.

## Command families

| Family | What |
|---|---|
| `layer` (235) | `new.*`, `duplicate`, `setProps`, `arrange.*`, `layerMask.*`, `vectorMask`, `newAdjustmentLayer.*`, `setAdjustment`, smart objects, groups, styles, align, distribute |
| `filter` (124) | blur, sharpen, noise, distort, stylize, render, `filterGallery`, Camera Raw |
| `edit` (82), `history` (14) | undo, fill, stroke, `transform.*`, paste variants, colour profile; states and snapshots |
| `type` (100) | `create edit setStyle`, OpenType, anti-aliasing, warp, on a path |
| `image` (67) | `adjustments.*` (destructive versions), `crop`, resize, canvas, rotation, mode, trim |
| `select` (36), `channel` (22) | `rect lasso magicWand colorRange quick subject object brush modify.*`; alpha and spot channels |
| `file` (63), `document` (12) | new, automate, scripts, export; `inspect pixel sampleColor` |
| `paint` (32), `brush` (21), `tools` (13), `gradient` (12), `pattern` (10), `swatches` (13), `curves` (4) | strokes, healing, clone, dodge and burn, `adjustmentBrush`, painting symmetry; brushes, colours, curve presets |
| `shape` (10), `path` (29) | vector shapes and paths |
| `view` (32), `count` (7), `slice` (7), `layerComp` (14), `timeline` (7), `actions` (31) | guides, proofing, count tool, slices, layer comps, animation, recorded actions |

Control methods: grep `craft.py photocraft docs` for `` - `ui. ``. `ui.set` alone has dozens of options.

Added in 0.24 (tested on 0.24.4):

- **Adjustment painted in:** `paint.adjustmentBrush {kind, points, size}` makes the adjustment layer with a black mask and paints the stroke white; `subtract: true` paints it back out; `layer.replaceAdjustment {kind}` swaps an adjustment layer's kind in place.
- **Selection Brush:** `select.brush {points, size, mode}`; a stroke that ends near its start also selects its inside.
- **Painting symmetry:** `paint.setSymmetry {mode: "radial"|"mandala", center, axes}`, then `paint.*` strokes come out mirrored; `paint.symmetryDisable` turns it off.
- **Actions library:** `actions.clearAll`, `actions.reset` and `actions.replace` need `"confirm": true`; `actions.undoLibrary` takes the last of them back (it is not in History).
- **Free Transform on the canvas:** `edit.freeTransform` (live app only, not in the CLI's list) starts the session and returns its box; a `ui.pointer` drag inside the box moves it, then `ui.key {"key": "Enter"}` commits one History state and `"Escape"` drops it. For a known result use `edit.transform`.

Added in 0.24.6 (tested):

- **Shape attributes:** `layer.copyShapeAttributes {layer}`, then `layer.pasteShapeAttributes` puts that fill and stroke on the given or selected layers in one step.
  If any selected layer is not a shape layer, the paste is refused for all of them.
- **Raw files to JPEG/PNG/TIFF in a batch:** `file.rawSaveImages` is disabled over the channel and in `serve`; run it with
  `photocraft-cli run --new '{"width":8,"height":8}' --cmd file.rawSaveImages --params '{"files":[{"path":"/abs/a.dng"}],"options":{"destination":"newLocation","folder":"/abs/out","format":"png"}}'`.
  The default writes a JPEG beside each raw. It never overwrites: a taken name is listed under `errors` and nothing else stops.
  Name `parts` take tagged forms: `[{"Text":"dev-"},{"Name":"AsIs|Lower|Upper"},{"Serial":{"digits":3}}]` with `begin` as the first number.
  Unknown keys in a file's `settings` are ignored without an error.
- **Artboard presets:** `layer.new.artboardFromLayers {preset}` takes names such as "iPhone 14", "iPhone 14 Pro Max", "iPhone 8/7/6", "Android 1080p", "iPad Pro 12.9",
  "Web 1920", "Instagram Post", "Letter" and "A4". No command lists them, and an unknown name is refused without listing them either. The board is centred on the layers.
  A board that would start above or left of the canvas grows the canvas there and moves every layer by the same amount.

## Headless

```bash
photocraft-cli run in.png --cmd filter.blur.gaussianBlur --params '{"radius": 4}' --out out.png   # tested
photocraft-cli info in.png                                                                        # document JSON
photocraft-cli batch …; photocraft-cli convert a.psd b.png; photocraft-cli droplet …; photocraft-cli commands
photocraft-cli serve --port P                                                                     # a headless session on the same protocol, with `batch {steps}`, `doc.place`, `doc.render`
photocraft-cli mcp --headless --automation-read-root DIR --automation-write-root DIR              # MCP on stdio, headless; tested on 0.24.6
```

**Always pass `--headless` to `mcp`.** From 0.24, without it the server works in the person's open PhotoCraft window once they have allowed agents
(ArtCraft Launcher › Settings › AI agents), and its help says it then starts the app if it is closed (`--when-closed launch|headless|error`; not run here).

MCP tools include `doc_open`, `doc_place`, `command_list {filter, compact}`, `command_run {id, params}`, `command_batch`, `doc_export`, `doc_inspect`,
`render_preview`, `agent_folders` (the read and write folders). Its `instructions` text is PhotoCraft's own short guide for agents. Paths outside the roots
are refused ("automation path rejected"). **`--bridge PORT --control-token-file FILE`, or `PHOTOCRAFT_CONTROL_PORT` in the environment, drives a running
app instead** (root flags are refused there; it adds `ui_*` and `control_call`): don't use it on the person's app without asking.

In `/Applications/PhotoCraft.app/Contents/MacOS/` on macOS. `serve` has the `doc.*` file methods the GUI channel lacks. Its method list differs: send `methods`.

- **`run` is not held to roots,** so it runs the commands the control channel disables (see Pitfalls): artboard, layer-comp and
  data-set exports, `image.mode.*`, preset and profile files. Tested: `run doc.pcraft --cmd file.export.artboardsToFiles --params '{"dir": "/abs/out", "format": "png24"}'`.
- **The CLI writes to the settings folder:** `edit.importProfile` copies the profile into its `Profiles`. Set `PHOTOCRAFT_CONFIG_DIR` to a scratch folder
  before commands that change a library (`edit.importProfile`, `edit.colorSettings`, `actions.*`, presets), unless changing the person's is the request.
- An output that is the input is refused without `--in-place` (`run`, `convert`, and `batch` with `--out` equal to `--in`).
- `file.export.dataSetsAsFiles` now writes layered PSDs by default; pass `"format": "png"` for flat files.

## Teaching fundamentals

Tools on the left, options bar along the top, panels on the right (Color, Properties, Layers, Channels, Paths); as in Photoshop. Non-destructive habits to teach first: duplicate before destructive edits, Layer › New Adjustment Layer rather than Image › Adjustments, masks rather than erasing. `craft.py photocraft how WORDS` gives any menu path.

## Pitfalls

- **Absolute paths rejected** unless under a root: launch with `--roots`, or relaunch.
- **`file.saveACopy`, `file.placeEmbedded` and similar** are disabled over the channel ("ambient filesystem paths"), whatever the roots. Use `app.save`, `app.open`, `layer.copyToDocument`.
  The same goes for the `file.export.*` commands (artboards, share, export presets), preset and profile files (`curves.presets.load`, `actions.replace`, `edit.importProfile`) and, in the live app, all of
  `image.mode.*`: for those, save, run the command with `photocraft-cli run` (see Headless) and open the result. `curves.presets.save` without a `path` works and returns the bytes.
- **`app.quit` does not ask about unsaved changes:** it quits at once, with no prompt to answer (0.24.4). Never send it to the person's app with a dirty document.
- **`layer.delete` on a group opens a prompt** in the live app and deletes nothing: it returns `{confirmationPending, dialog}`. Pass `"groupOnly": false` (group and contents) or `true`
  (keep the contents) and it deletes without asking. Headless it deletes the group and its contents.
- **`ui.pointer` replies before anything is painted,** and a stroke can be lost without an error (seen twice on 0.24.4 just after launch, cause not found): look for the new
  History state in `tree`, and if it is missing run `craft.py photocraft front` and send it again. The Brush's Smoothing also ends a short stroke before its last point: for an exact stroke use `paint.*`.
- **`ui.dialog.*` takes the dialog's `id`** (`craft.py photocraft dialog …` handles that). The unsaved-changes prompt has id `"discard"`.
- **While a modal is open, commands are refused** ("unavailable while a modal dialog is open").
- **`document.activate` takes `{document: index}`,** unlike VectorCraft's `{index}`.
- **Commands fail on the wrong layer kind** ("layer 29 is a Pixel layer, not a shape layer"; "filters need a pixel layer (active layer is a Type layer)"), and a pixel tool
  driven with `ui.pointer` on a type or shape layer opens a Rasterize prompt instead of painting: select the right layer first.
- **Exports show a toast** in the window ("7 layer(s) flattened"); that's expected, and it doesn't change the document.
- **`select.transformSelection` `x`/`y` move by that amount,** the same as `dx`/`dy`, not to that position.
- **Video layers:** `layer.videoLayers.newVideoLayerFromFile {path}` is disabled over the channel. It works in `photocraft-cli run`, but it decoded only an animated GIF;
  MP4 and MOV (H.264, MJPEG, ProRes) failed with "unrecognized image format" (0.24.6). `layer.videoLayers.interpretFootage {fps}` stores the rate on the layer
  (`info` shows `video.fps`), but the clip's length and the frame shown at a given time stay the same.
- **`select.deselect` errors with no selection**, so check `status` first in scripts.
- **Type:** `fontStyle` selects Bold (`"style"` is ignored); `y` is the baseline of the first line.
