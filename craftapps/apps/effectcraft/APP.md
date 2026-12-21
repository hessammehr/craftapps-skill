# EffectCraft

Motion graphics and compositing in the style of After Effects: a Project panel of footage, solids and compositions; a Composition viewer;
a Timeline of layers (footage, solids, text, shapes, nulls, cameras, lights, adjustment and 3D model layers) with keyframes, expressions,
masks, track mattes, parenting and precomps; some 300 effects, layer styles, trackers, Roto Brush, puppet pins and Content-Aware Fill; a
Render Queue writing H.264, HEVC, AV1, ProRes, WebM, GIF, image sequences, EXR and audio; Lottie, After Effects (`.aep`) and timeline
(XML, FCPXML, OTIO, EDL, AAF) interchange; and After Effects scripting (ExtendScript, ScriptUI). Projects are `.ecproj` files that point at
the footage where it lies. Use After Effects' vocabulary with the person. Read `SKILL.md` first; this file is what is specific to EffectCraft.

- **Port:** only with `--control PORT` (or `EFFECTCRAFT_CONTROL_PORT`). An app the person started from the Dock has no port. **From 0.27.0
  each connection signs in first** (`auth {token}`, else "authentication required" and the connection closes) with the token the launch
  writes to `<settings>/control/<port>.token` (`~/Library/Application Support/EffectCraft/control/`, or the isolated profile);
  `craft.py` does this itself (tested 0.27.0). Quit the instance when done all the same.
- **Focus:** started with `--control` it opens behind the person's windows without taking the keyboard, skips crash recovery, the Home
  screen and the update check. No file roots: it reads and writes any path.
- **One project per window.** `status` → `document` is the project's path ("Untitled project" before a save), `comp` the active comp's id
  and `comps` the comp names. **Opening or creating a project replaces the one on screen without asking** (Pitfalls).
- **Grouping:** `engine.batch {steps: [{command, params}], label}` (what `c.batch` sends) is atomic, rolls everything back on a failure, and
  is one undo step under its label. Inside it **`$1` is the first step's result** (1-based; `c.seq` counts from `$0`). Each other command is
  its own undo step; `project.summary` → `undo` lists them, `edit.history.list` gives the tree.
- **Surface:** `craft.py effectcraft families`. Sweep of 0.27.0: 770 commands, 547 run or refuse with a stated reason on a scratch comp, 223 skipped for outside effects (VR environments for memory, below), none hung.
- **Isolation:** `EFFECTCRAFT_CONFIG_DIR` holds preferences, workspaces, shortcuts, logs, the control token and MCP auto-saves, so
  `launch --isolated` leaves the person's settings alone. **Not the disk cache**: every instance shares
  `~/Library/Caches/EffectCraft/Disk Cache` (`cache.diskStats` → `folder`), and `edit.purge {what: "disk"|"all"}` empties the person's
  (tested 0.27.0: 17,267 entries gone). It's only a render cache, but don't purge it in a test.

## How a project works

`project.summary` gives the project: `items` (each `id`, `name`, `type` Composition | Folder | Solid | Image (a still) | Video | Audio …, `parent`
folder, `size`, and for a comp `frameRate`, `duration`, `layers`), `activeComp`, `dirty`, `path`, `bitDepth` and `undo`. `comp.info {comp?}`
gives one comp: size, `frameRate`, `duration`, `workArea` and `layers` top to bottom (`id`, `index` 1-based, `name`, `type`, `in`/`out`/`start`
in comp seconds, `parent`, `trackMatte`, `blendMode`, `switches`). `craft.py effectcraft tree` prints both.

- **Layers** are named or numbered: commands take `layer` / `layers` as an id or a name (`"Title"`), and a name that matches nothing is an
  error. Name layers when you make them (`layer.newText`, `newShape`, `newSolid`, `newNull`, `newCamera`, `newLight` take `name`). New
  layers go on top of the selected one.
- **Properties** have paths: `transform/position`, `transform/scale`, `transform/opacity`, `text/sourceText`, `effects/#1/blurriness`
  (`#N` is the Nth effect, 1-based), `contents/<group>/…` on shape layers. `layer.tree {layer, depth}` lists every property with its `path`,
  `uid`, value and, for menus, `options`. `prop.set {layer, path, value}` sets the value; `prop.addKey {layer, path, time, value}` keys it;
  `prop.get {layer, path, time?}` reads `value`, `keys` (with interpolation) and, with an expression, `evaluated`. Colours take `"#rrggbb"`.
- **Time:** keyframe commands take **layer seconds** unless `timeBase: "comp"`; `prop.get`, `render.frame` and markers take comp seconds.
  They differ only once a layer is moved in time (`layer.timing {layers, start}`).
- **Effects** by display name or id: `effect.apply {effect: "Gaussian Blur", layers}`; `effect.list {filter}` gives each effect's parameter
  ids (`ec.blur.gaussian`: `blurriness`, `dimensions`, `repeatEdge`). The Effect menu runs `effect.apply {effect: id}`, so
  `craft.py effectcraft how "drop shadow"` shows where a person finds one.
- **Footage:** `file.import {paths}` → `{items}`; `layer.addItem {item, position?, time?}` puts it in the active comp at its own pixel size.
  `file.import {paths, sequence: true}` takes a numbered run as one image sequence. After an open the app checks footage in the background
  (`jobs.list`). A PhotoCraft `.pcraft` imports as it is (tested 0.26.0): flattened by default, and with `importAs: "composition"` as a
  comp with one canvas-sized footage layer per PhotoCraft layer (saved pixels: masks and effects aren't rebuilt, a warning says so).
- **Colour:** an Interpret Footage `colorProfile` (`file.interpretFootage`) changes the picture only once `file.projectSettings` sets a
  `workingSpace`, as in After Effects; HLG footage is the exception (its Tone Map HDR acts in any project) (tested 0.27.0).
- **Rendering:** `render.frame {comp?, time?, path, max_side?}` writes one PNG of the comp as rendered, whatever the viewer shows (what
  `c.render` uses). Movies go through the Render Queue: `renderQueue.add {comp?, output, format?}` then `renderQueue.render {wait: true}`
  (what `c.export` does for .mp4/.mov/.webm/.gif/.wav; .png/.psd/.exr export one frame, .json/.lottie Lottie).

## Whole-task recipe (tested)

A 5 s 720p24 title card for a talk: a gradient background, a picture fading in with a drop shadow, a bar sliding in with Easy Ease, a
title that sharpens out of a blur and a subtitle fading in, a comp marker, a saved project, an H.264 movie and stills to check.

```python
c = Craft("effectcraft")
print(c.state())                     # file.newProject discards unsaved changes WITHOUT asking: save first if `dirty`
c.run("file.newProject")
c.run("comp.new", {"name": "Title Card", "width": 1280, "height": 720, "frameRate": 24, "duration": 5})   # opens it, becomes active
bg = c.run("layer.newSolid", {"name": "BG", "color": "#000000"})["layer"]
c.run("effect.apply", {"effect": "Gradient Ramp", "layers": [bg]})
c.batch([("prop.set", {"layer": bg, "path": "effects/#1/startColor", "value": "#0b2540"}),
         ("prop.set", {"layer": bg, "path": "effects/#1/endColor", "value": "#1f6f78"})], label="Background colours")   # one undo step
item = c.run("file.import", {"paths": ["/abs/media/sample.png"]})["items"][0]
pic = c.run("layer.addItem", {"item": item, "position": [900, 330]})["layer"]         # at its own pixel size (800×600)
c.run("prop.set", {"layer": pic, "path": "transform/scale", "value": [55, 55]})
c.run("effect.apply", {"effect": "Drop Shadow", "layers": [pic]})
c.run("prop.set", {"layer": pic, "path": "effects/#1/distance", "value": 14})
c.run("prop.set", {"layer": pic, "path": "effects/#1/softness", "value": 25})
for t, v in ((0, 0), (0.75, 100)):
    c.run("prop.addKey", {"layer": pic, "path": "transform/opacity", "time": t, "value": v})
bar = c.run("layer.newShape", {"kind": "rect", "name": "Bar", "size": [680, 150], "fill": "#f2b134", "position": [-340, 540]})["layer"]
for t, x in ((0.25, -340), (1.25, 340)):
    c.run("prop.addKey", {"layer": bar, "path": "transform/position", "time": t, "value": [x, 540]})
c.run("keys.select", {"keys": [{"layer": bar, "path": "transform/position", "time": 0.25}, {"layer": bar, "path": "transform/position", "time": 1.25}]})
c.run("keys.easyEase")                                                                  # F9, on the selected keys
title = c.run("layer.newText", {"text": "Acoustic Levitation", "name": "Title", "size": 64, "fill": "#ffffff", "position": [60, 530],
                                "justify": "left", "font": "Inter", "style": "Bold"})["layer"]   # without justify, position is the line's centre
sub = c.run("layer.newText", {"text": "Group meeting · 16 Nov", "name": "Subtitle", "size": 34, "fill": "#0b2540", "position": [60, 585],
                              "justify": "left"})["layer"]
c.run("effect.apply", {"effect": "Gaussian Blur", "layers": [title]})
for t, b, o in ((1.0, 30, 0), (1.75, 0, 100)):
    c.run("prop.addKey", {"layer": title, "path": "effects/#1/blurriness", "time": t, "value": b})
    c.run("prop.addKey", {"layer": title, "path": "transform/opacity", "time": t, "value": o})
for t, o in ((1.5, 0), (2.0, 100)):
    c.run("prop.addKey", {"layer": sub, "path": "transform/opacity", "time": t, "value": o})
c.run("markers.set", {"new": True, "time": 2.0, "comment": "Title settled"})           # a comp marker (layer: … for a layer marker)
os.makedirs("/abs/out", exist_ok=True)
c.save("/abs/out/title-card.ecproj")                              # file.saveAs
for s in (0.5, 1.0, 1.4, 2.5, 4.5):
    c.render(f"/abs/out/frame_{s}.png", time_s=s)                 # render.frame: the active comp at that time, full size
print(c.export("/abs/out/title-card.mp4"))                        # renderQueue.add {output, format: h264} + renderQueue.render {wait: true}
```

Checked on the frames: at 0.5 s the picture at two thirds opacity and the bar entering from the left; at 1.4 s the bar in place and the
title half faded and blurred; at 2.5 s and 4.5 s the sharp white bold title and the dark subtitle on the bar, the shadowed picture right of
it, over the blue-green ramp. The movie (120 frames, rendered in 1.4 s) re-imported with `file.import` as a 5.0 s 1280×720 Video item, and a
frame of it rendered through a new comp matched the 2.5 s still. `prop.get` showed both bar keys as Bezier after Easy Ease, and
`markers.list` the marker at 2.0 s.

**Amending** (tested): `c.open("/abs/out/title-card.ecproj")` (replaces the open project without asking), then
`c.run("prop.set", {"layer": "Title", "path": "text/sourceText", "value": "Acoustic Trapping"})` keeps the text's style;
`c.save` to a new name. Re-opening keeps effects, keyframes, easing and markers.

## Driving the GUI

```bash
craft.py effectcraft call ui.elements '{"prefix": "timeline.layer."}'    # every on-screen control: stable id, label, rect (window points)
craft.py effectcraft call ui.click '{"id": "timeline.layer.117.row"}'    # select a layer by its Timeline row (ids are layer ids)
craft.py effectcraft call ui.viewer.locate '{"x": 200, "y": 505}'        # comp pixel → window point, to click or drag in the viewer
craft.py effectcraft call ui.drag '{"from": {"x": 708, "y": 406}, "to": {"x": 708, "y": 371}}'
craft.py effectcraft call ui.menu.invoke '{"id": "layer.newSolid"}'      # as the menu: opens Solid Settings
craft.py effectcraft dialog                                              # its name (ui.inspect → dialog) and field ids (dialog.solid.name…)
craft.py effectcraft dialog set '{"name": "Backdrop", "width": 1920}'    # double-click a field, select all, type, Tab
craft.py effectcraft dialog ok | cancel                                  # dialog.<kind>.* or form.*; cancel falls back to Escape
craft.py effectcraft shot win.png                                        # ui.screenshot {path, panel?, id?}: the window, a panel or a control
```

Tested on 0.26.0: a layer selected by clicking its Timeline row or the layer in the viewer (a click on empty comp deselects). `ui.drag`
works again in 0.27.0 (it did nothing in 0.26.0): a 40-point viewer drag at 200 % moved the layer 20 px and a layer bar dragged to
`ui.timeline.locate {layer, time: 1.5}` moved it 0.5 s, each one undo step. New Composition opened from the menu, its name and width typed
(Lock Aspect changed the height too), OK clicked: one undo step. Solid Settings opened, a name typed, Cancel clicked: nothing created.
**A dialog lists no element ids while the window is covered** (0.27.0: Solid Settings gave `elements: []`, so `dialog set` failed):
`craft.py effectcraft front` first, then `dialog`.

`ui.inspect` gives `activeComp`, `selectedLayers`, `selectedKeys`, `time`, `playing`, `dialog` and `ui` (each panel's state: `tool`,
`workspace`, `focused`, `viewer`, `timeline`…); `ui.set` changes the tool, workspace, viewer zoom and resolution, and the Timeline's zoom and
open layers. `ui.viewer.hit` and `ui.timeline.locate {layer, time?}` map the other way and onto a layer bar. `timeline.key.<uid>.<frame>`,
`viewer.handle.<layer>.<i>`, `viewer.mask.<uid>.vertex.<i>` and `effectControls.prop.<uid>.value` are clickable too. Never
`ui.playback {action: "play"}` in an automated run: it plays sound.

## Command families

| Family | What |
|---|---|
| `layer` (124) | new solids, text, shapes, nulls, cameras, lights, adjustment and 3D model layers; precompose, switches, timing, parenting, styles, transform |
| `comp` (33), `project` (13), `footage` (12), `file` (66) | comps and their settings, frames out (PNG, PSD, EXR); project items, folders, usage; footage interpretation, missing footage; new, open, save, import (footage, Lottie, `.aep`, timelines), export (Lottie, `.aep`, timelines) |
| `prop` (18), `keys` (37), `anim` (9), `expr` (2) | property values and keyframes, easing, velocity, roving, Graph Editor transforms; animation presets; expressions |
| `effect` (25), `mask` (18), `shape` (8), `path` (7), `paths` (3), `text` (14) | apply and copy effects, pick colours and Cryptomatte IDs; masks and their vertices; shape contents; text editing, animators and selectors |
| `track` (22), `roto` (14), `puppet` (10), `warp` (3), `camera` (20), `light` (3), `face` (5), `objectMatte` (5), `contentFill` (2) | point, planar and mask tracking, 3D Camera Tracker, Roto Brush, puppet pins, Warp Stabilizer, cameras and lights, face tracking, Object Matte, Content-Aware Fill |
| `renderQueue` (20), `render` (4) | queue items, render settings, output modules and templates, render; one frame through `render.frame` (a control method) |
| `markers` (5), `time` (17), `edit` (27) | comp and layer markers; the current time and work area; undo, history, copy and paste |
| `view` (78), `window` (9), `playback` (6) | viewer zoom, resolution, guides, channels, snapshots, colour management; panels and workspaces; previews |
| `essential` (22), `templates` (5), `scriptui` (9), `script` (4) | Essential Graphics and Motion Graphics templates; After Effects scripts and ScriptUI panels |

**Scripts that ask for files** (tested 0.26.0): when a script calls `File.openDialog` / `saveDialog` / `Folder.selectDialog`, `script.run`
(or the `scriptui.click` that triggered it) returns `waiting: true`; `scriptui.fileDialogs` lists the waiting dialogs and
`scriptui.fileDialog {id, paths}` answers one (`null` = Cancel), its reply carrying the script's result. Scripts read only inside the saved
project's folder and write nothing unless `prefs.set {key: "scripting.allowScriptsWriteFiles", value: true}`: ask before turning that on.

Several controllers at once (0.27.0, tested): `edit.undo` / `edit.redo` / `edit.history.goto` (MCP `undo`, `redo`, `history`) take
`expect: <state id from edit.history.list>` and refuse, changing nothing, when another edit came first. `keys.delete`, `keys.interpolation`
and `keys.velocity` take `keys: [{layer, path, time | index}]` instead of the selection; the `renderQueue.*` setters take `items: [ids]`
and `renderQueue.add` `comps: [...]`; `renderQueue.progress` reads a background render.

`editor.state`, `app.capabilities`, `jobs.list`, `command.describe {command}` (params and JSON Schema) and `journal.export` (the session as a
replay script) help while scripting. Control methods beyond commands: grep `craft.py effectcraft docs` for `| \`ui.`.

## Headless

`effectcraft-cli` ships separately on macOS (`effectcraft-cli-<ver>-macos-universal.zip` in the GitHub release), installed at
`~/.local/bin/effectcraft-cli` by `update_craft_cli.py effectcraft`. Its catalogue is the app's (770 commands in 0.27.0).

```bash
effectcraft-cli exec comp.new --params '{"name":"Main","width":1280,"height":720}' --empty --save-as main.ecproj
effectcraft-cli run --commands steps.json --empty --save-as main.ecproj   # [{"command", "params"}…] or JSON Lines; stops at a failure
effectcraft-cli set Main '#1' transform/position '[100,360]' --time 0 main.ecproj --save    # '#1' = the top layer (an empty comp has none)
effectcraft-cli render-frame main.ecproj --time 1 --max-side 640 --out f.png --json
effectcraft-cli render main.ecproj --comp Main --out main.mp4             # the Render Queue, headless
effectcraft-cli mcp --headless --automation-read-root DIR --automation-write-root DIR   # MCP on stdio, in-process: no window
effectcraft-cli script build.jsx --save-as main.ecproj                    # After Effects scripts; starts empty, prints writeLn output; refused under mcp roots
effectcraft-cli replay repro.jsonl --json                                 # replays a `journal.export {path}` script; exit 1 at a failed step
effectcraft-cli render-frame --template lt.ectemplate --values v.json --out f.png   # one instance of an `essential.exportTemplate` file; also `render`
```

All tested on 0.27.0: frames and a 48-frame H.264 render checked, `set` moved the layer as expected, `script` built a keyed comp, a
session's `journal.export` replayed, a template rendered with `{"title": "John Smith", "Fade": 50}` (control names, case ignored; an
unknown name fails before rendering and lists the controls), and `render` flags for HEVC, AV1, WebM, ProRes, EXR and image sequences
checked with ffprobe and file headers. **`render --keyint N` is ignored** (0.26.0 and 0.27.0: HEVC and AV1 came out with one keyframe): use `run … renderQueue.add '{"comp", "output", "format", "keyframeInterval": N}' renderQueue.render '{"wait": true}'`,
which keyed every N frames. Each run opens the **demo project** unless given a project or `--empty` (`mcp` starts empty). **From 0.27.0 `render` refuses
missing or unreadable footage** (exit 1, naming the file) unless `--allow-missing`, and effects that aren't installed unless
`--allow-missing-effects`; `renderQueue.render` takes `allowMissing` (default true in the app, false in the CLI and MCP).
`render-frame` checks neither: it renders the gap with only a log warning.
Headless renders use little memory, but keep the VR caveat under Pitfalls in mind there too. `--bridge PORT` (deprecated in 0.27.0) drives a
running app instead, reading `<settings>/control/PORT.token` (for an isolated instance set `EFFECTCRAFT_CONFIG_DIR` to its profile;
tested): don't use it on the person's app without asking.

**MCP** (28 tools, all run on 0.26.0, `agent_folders` and `expect` on 0.27.0; its `initialize` instructions and each tool's description are the built-in guide, and
`effectcraft://document` / `effectcraft://commands` are its two resources): `execute_command {command, params}` (= `command_run {id, params}`),
`batch` (atomic, `$1.layer`), `command_batch` (per-step results, no rollback), `add_effect {layer, effect, values}`, `set_property`,
`add_keyframe {keys, interpolation, timeBase}`, `get_comp`, `get_layer`, `save_project`, `history {goto}`, and
`render_frame {time, path, max_side}`, which with `times: [0, 1, 2]` returns one labelled contact sheet: the quickest check of an animation.
- **Always pass `--headless` (0.27.0).** Plain `mcp` works in the person's open EffectCraft window when the ArtCraft Launcher's
  Settings > AI agents switch lets agents in, and with EffectCraft closed does what that setting (or `--when-closed launch|headless|error`)
  says, which can start the app. With the switch off, `--when-closed error` and `headless` both gave a windowless session (tested).
- **Give both roots.** With roots, reads and writes outside them are refused, and so are `run_script` and `script_ui`. From 0.27.0 a
  headless session **without** roots refuses every read and write too (`save_project`, `render_frame` path, `open_project`: "outside the
  automation roots (… roots: none)") and scripts; `agent_folders` shows what's allowed.
- `mcp --autosave` checkpoints the project after every edit into `<settings folder>/EffectCraft Auto-Save/MCP/<session>/` (the person's
  `~/Library/Application Support/EffectCraft` unless `EFFECTCRAFT_CONFIG_DIR` is set: set it in tests); `initialize` and
  `get_project.autosave` name the file.

## Teaching fundamentals

As in After Effects: footage comes into the **Project** panel (File > Import, Cmd+I) and goes into a **composition** (Composition > New
Composition, Cmd+N), whose layers stack in the **Timeline**, top layer in front. Each layer has Transform properties: reveal them with
the property shortcuts (P position, S scale, R rotation, T opacity, A anchor point), click the **stopwatch** to animate, move the current-time
indicator and change the value to add keyframes; F9 is Easy Ease. Effects come from the **Effects & Presets** panel and are adjusted in
**Effect Controls**. Precompose (Cmd+Shift+C) nests layers in a comp of their own. Composition > Add to Render Queue (Cmd+M) renders.
`craft.py effectcraft how WORDS` gives the menu path and shortcut.

## Pitfalls

- **`file.newProject` and `file.open` replace the open project without asking**, unsaved changes and all (tested over `engine.execute`).
  Check `status` → `dirty` and save first; never run them on the person's project without asking.
- **`engine.batch` references are 1-based** (`"$1.layer"` is the first step's result); `"$0…"` is refused and rolls the batch back.
- **Text `position` is the centre of the line** unless `justify: "left"` (or `"right"`) is given: a long title at x = 60 runs off the left
  edge. `box: [x, y, w, h]` makes paragraph text instead.
- **Footage comes in at its own pixel size**: scale it (`transform/scale`) or `layer.transform {op: "fit"}`.
- **`layer.transform` is Reset/Center/Fit/Flip only**; values go through `prop.set` with a path.
- **Read back after any GUI drag**: `ui.drag` returns no error when it misses (in 0.26.0 it never moved anything).
- **Never play** (`playback.*`, `ui.playback`, `playback.scrubAudio`) in an automated run, and don't run `roto.model.select`,
  `face.model.select` or `contentFill.*` casually: they may download models or write generated footage next to the project.
- **Quitting:** the control method `app.quit` shows Save / Don't Save / Cancel (`dialog.unsaved.*`) for a modified project unless
  `{"force": true}`; `ui.click {id: "dialog.unsaved.dontSave"}` then quits (tested 0.27.0 and 0.26.0, in a fresh instance whose window had never been
  used too). In 0.25.1 that fresh-window dialog had no element ids: if `dialog` lists none, `dialog cancel`, then `app.quit {"force": true}`.
- **Memory: `comp.vr.createEnvironment` can run away.** Called with no params after a long session of edits (a command sweep over a
  project with footage, a stuck dialog open), it took the app from 1.5 GB to 51 GB in about 10 s, and to ~65 GB the first time, which
  ran a 16 GB Mac out of memory (0.24.1). Alone on a fresh comp it used 0.2–1.5 GB, so the trigger isn't pinned down; in 0.25.1, alone
  in a fresh instance, it built the eight comps (six faces, cube map, 2048×1024 output) in 5 ms and the app stayed at 261 MB for 15 s;
  in 0.26.0, the same in 3 ms, 293 MB rising to 640 MB and settling near 560 MB over 30 s; in 0.27.0, 5 ms, 296 MB rising to 1.6 GB
within 4 s and flat there for 80 s (the 2048×1024 output comp became active in the viewer). It hasn't been retried mid-sweep. Don't build VR environments
  casually: pass `comp` and a small `size`, close dialogs first, and watch the app's memory (`top -l1 -stats pid,mem -pid PID`; `ps` RSS
  misses most of it). The app's own crash report sampled only 3.6 GB of the 65.
- **`camera.orbit` / `pan` / `dolly` `cursor` isn't a surface pick** (tested 0.26.0): the pivot is the point under that comp pixel on the
  plane through the point of interest, even with a 3D layer under it. For a pivot on an object pass `point: [x, y, z]` **with** a cursor
  `mode` (`aroundCursor`, `underCursor`, `towardsCursor`): `point` without `mode` is ignored (`pivot: null`). `aroundScene` pivots on the
  3D layers' centre; `dolly` `toCursor` stops at the pivot where `towardsCursor` flies through. In a custom 3D view they move the view.
- **`prop.set` `factor` / `addend` on a vector need `dims`**: without them the other selected layers get the typed value outright. With both,
  `factor` wins.
- **`path.convertToBezier` by layer refuses a layer that already holds a converted path** ("nothing to convert", and a multi-layer call fails
  whole) though Rectangle/Ellipse paths remain: pass `items: [uid]`. `path.toggleClosed` acts on the selected mask or path only.
- **`project.newFolder` `parent` takes an id**: a name is ignored and the folder lands at the root.
- **Animation presets:** selecting one property of a text animator saves the whole animator; selecting an effect's property saves just that
  property, which `anim.applyPreset` skips on layers without the effect. Select the effect itself with `prop.select {layer, prop: <effect uid>}`
  (`path: "effects/#1"` is refused as a group).
- **Dialogs come in three kinds.** Named dialogs have `dialog.<kind>.ok/.cancel`; a command opened without its params shows a form
  ("Form": `form.field.<name>`, `form.ok`, `form.cancel`); some (View Options) have no button ids: `ui.key {key: "Escape"}` closes them.
  `craft.py effectcraft dialog cancel` tries all three. The refusal message names `ui.dialog.cancel`, which 0.24.1 doesn't have.
- **Keyframe times are layer seconds** (`prop.addKey`, `keys.select`; `prop.get` reads comp seconds): on a layer that starts late a comp time
  keys the wrong moment, and `keys.select` silently takes the *nearest* key, even one 10 s off. Pass `timeBase: "comp"`.
- **No `thisLayer.timeRemap` or `motionTracker()` in expressions.** `valueAtTime(thisLayer.timeRemap)` silently evaluates at 0 with
  `expr.errors` empty (compare a render): use `thisLayer("Time Remap")`. For a track point,
  `layer("Motion Trackers")("Tracker 1")("Track Point 1")("Attach Point")` follows the track.
- **Renaming a layer breaks `thisComp.layer("name")` in expressions** (After Effects rewrites them). A Layer Control effect survives renames:
  `prop.set` it to the layer's **id**; a name stores null without an error, and the expression quietly reads 0.
- **`edit.pasteSvg` converts `pt` at 4/3 px** (CSS), where After Effects takes 1 pt = 1 px: a `width="300pt"` SVG comes in 400 px wide.
  Drop the units or scale it to 75 %.
- **Shape group paths are positional** (`contents/group`, `contents/group#2` in `layer.tree`), and `shape.newPath` / `newShape` add groups on
  top (to the selected shape layer when `layer` is left out), so a stored path then names another group. Use names: `contents/Rectangle 1/…`.
- **Renders longer than the client's 120 s timeout** (`c.export`, `renderQueue.render {wait: true}`) fail with "the render queue is rendering":
  craft.py's retry meets its own render, which carries on. Use `{wait: false}` and poll `renderQueue.list` until `rendering` is false and the
  item's `status` is "Done".
