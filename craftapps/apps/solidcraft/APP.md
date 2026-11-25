# SolidCraft

Parametric 3D CAD in the style of Fusion: sketches, a feature timeline (History bar), components and joints, plus surfacing, sheet metal, plastic
features, weldments, motion studies and rendering. Read `SKILL.md` first; this file is what is specific to SolidCraft.

- **Port:** on by default, whatever launched it: 27878 or the next free port, published in `control/current.port`. `craft.py` finds it, and the token.
  So you can usually attach to the person's session with no relaunch. A launch with `--control` doesn't take the foreground.
- **Auth:** a per-launch token, read from `control/<port>.token` next to `current.port`.
- **Grouping:** `engine.batch` rolls everything back on failure (at most 10,000 commands); each step stays its own undo entry. `edit.checkpoint` →
  `edit.restore_checkpoint` returns to a point, undo history included.
- **Surface:** `craft.py solidcraft families`. Sweep (0.49.1): 903 commands, 724 run or refuse with a stated reason on a scratch part, 179 skipped for outside effects, none hung.

## How a design works

History-based, like Fusion: **sketch → feature → body**, with every step in a timeline that recomputes when anything changes. So the valuable output
isn't a shape, it's a model that can still change. Prefer:

- **Named parameters** for what might change (`parameters.add {name, expression, unit}`). Expressions work nearly everywhere, sketch points included: `"W / 2"`.
- **Editing features** over rebuilding: `timeline.edit {feature, set}`, `parameters.change {name, expression}` (the reply says how much recomputed and any errors).
- **Names.** `timeline.rename` features you'll refer to. Features, sketches and bodies are addressed by name or id.
- **Geometry picks by world point:** `{"edges": [[x,y,z]]}` is a point on the edge, in mm. Read positions from `document.inspect {measure: true}` (bounding boxes, volume, area, face types).

A STEP import has no history: it arrives as one Import feature, with edits on top of it (`solid.press_pull`, `solid.offset_face`, `face.delete`, `solid.move`).

## Whole-task recipe (tested)

```python
c = Craft("solidcraft")
for name, value in (("W", "80 mm"), ("L", "60 mm"), ("T", "8 mm"), ("vial_d", "16 mm"), ("pitch", "24 mm")):
    c.run("parameters.add", {"name": name, "expression": value, "unit": "mm"})
c.run("sketch.create", {"plane": "XY"})
c.run("sketch.rectangle.center", {"center": [0, 0], "corner": ["W / 2", "L / 2"]})
c.run("sketch.finish")
c.run("solid.extrude", {"distance": "T"})                                  # feature "Extrude1", body "Body1"
c.run("sketch.create", {"plane": "XY"})
c.run("sketch.circle.center", {"center": [-24, -12], "radius": "vial_d / 2"})
c.run("sketch.finish")
c.run("solid.extrude", {"distance": "T", "operation": "cut"})              # "Extrude2"
c.run("solid.pattern.rectangular", {"features": ["Extrude2"], "dir1": [1, 0, 0], "count1": 3, "spacing1": "pitch",
                                    "dir2": [0, 1, 0], "count2": 2, "spacing2": "pitch"})
c.run("solid.fillet", {"edges": [[40, 30, 4], [-40, 30, 4], [40, -30, 4], [-40, -30, 4]], "radius": "4 mm"})
c.run("material.assign", {"bodies": ["Body1"], "material": "Aluminum"})    # material.list; then assembly.mass_properties
c.run("parameters.change", {"name": "W", "expression": "100 mm"})          # the whole model rebuilds
c.call("ui.view", {"view": "iso"}); c.call("ui.view", {"view": "fit"})
c.render("part.png"); c.save("part.sc"); c.export("part.step")             # also .stl, .3mf, .obj, .urdf
```

Assemblies: `component.create {name}` (it becomes active: new sketches and features go in it; `component.activate` to switch), `file.insert_step {path}` (STEP, IGES,
FCStd, 3dm: a new component), `file.insert_mesh` (STL, OBJ, 3MF), `component.insert_design` (a linked `.sc`: all its solid bodies, placed as in that design;
`occurrence.copy` places another, starting where its source is, and `occurrence.move {matrix, space}` moves by a rigid matrix), then `joint.create {type, a, b}` with origins such as `{"occurrence": "Lid:1", "circle": [x, y, z]}`. `joint.list` reports
conflicts and degrees of freedom; `joint.solve`, `joint.drive`, `motion.study` move and study them. Robot exports: `body.collision`, `component.physical_override`, `joint.dynamics` and `joint.origin_frame` land in the URDF
(tested). `motion.simulate` refuses any joint with limits and uses material densities, not `physical_override` (0.49.1).

## Driving the GUI

Fully supported, and the reason to prefer the live app. The controls are named:

```bash
craft.py solidcraft call ui.agent_cursor '{"show": true, "speed": 2}'     # a visible pointer that glides to each button and pick
craft.py solidcraft call ui.start '{"command": "solid.chamfer"}'          # opens the real dialog; the reply says what it's waiting for
craft.py solidcraft call ui.at '{"world": [0, -30, 8]}'                   # → screen point of a model point; also sketch, plane, axis, dimension, handle
craft.py solidcraft call ui.click '{"x": 786, "y": 708}'                  # a real click: it picks whatever is in front
craft.py solidcraft call ui.handles '{"prefix": "dialog"}'                # named controls with positions: dialog:Distance, dialog:ok, dialog:cancel, toolbar:<command>
craft.py solidcraft dialog set '{"Distance": "2 mm"}'; craft.py solidcraft dialog ok
craft.py solidcraft call ui.selection                                     # selection, the dialog's inputs, the hovered item
```

Also: `ui.pick {pixels|rays}` (what's under a point), `select.set {items}` (select without clicking), `ui.view`, `ui.camera`, `ui.menu`, `ui.messages` (status history),
`view.save` / `view.apply` (named views), `document.revision` (cheap change check), `control.subscribe` (pushed events).
A click picks what's visible at that point, occluders included: hide what's in the way (`browser.visibility`) or use `select.set`.
Several designs can be open in tabs: commands act on the one `document.activate {document_id}` chose, so check `document.list` before
working in the person's app. `view.pick {pixels}` takes physical pixels, twice the points `ui.at` and `ui.click` use on a Retina display.
Views side by side: `tab.view.pop_out` needs a second view in the main window first (`tab.view.open {kind: "model"}`), and the
`tab.window.*` commands need `window` (from `tab.window.list`) until a pop-out has been focused (tested 0.49.1).

## Command families

| Family | What |
|---|---|
| `sketch` (146) | lines, rectangles, circles, arcs, splines, slots, polygons, `constraint.*`, `dimension`, project, offset, trim; 3D sketches |
| `solid` (37) | `extrude revolve sweep loft pipe coil rib web emboss thread hole shell draft fillet chamfer combine mirror pattern.* press_pull offset_face move split_*`, primitives |
| `surface` (19) | `boundary patch stitch thicken extend trim loft offset ruled blend fair fillet match` |
| `sheet` (18), `frame` (11), `plastic` (7) | sheet metal with flat patterns and DXF, weldment members, plastic bosses, lips, snap fits |
| `construct` (25) | planes, axes and points to build from |
| `parameters` (13), `config` (9) | named values, and configuration tables (variants of a design) |
| `timeline` (26), `browser` (12) | History: `edit redefine reorder suppress rollback roll_to group inspect dependents` |
| `component` (33), `occurrence` (8), `explode` (4), `parts` (5) | assembly structure, linked designs, positions, exploded views, fasteners |
| `joint` (21), `motion` (12), `contact` (7) | joints, drives, gears, motion studies, plots, collisions |
| `inspect` (23), `assembly` (6), `model` (5), `expr` (1) | measure, section, interference, clearance, zebra, curvature, BOM, mass properties |
| `material` (8), `appearance` (10), `canvas` (8) | physical materials, looks, decals, canvases |
| `render` (65) | environment, lights, cameras, shots, the path-traced render workspace |
| `drawing` (132) | 2D drawings of the design: sheets, views, dimensions, notes, centre marks and lines, balloons, parts lists, revisions (see "Drawings") |
| `file` (28), `doc` (5), `document` (8), `library` (3), `pointcloud` (6), `mesh` (2) | save, export (`file.export_sdf`: a Gazebo model folder; OpenUSD, Rhino), insert (Gerber too); recovery; open designs in tabs; point clouds; mesh conversion and reduction |
| `view` (54), `select` (8), `edit` (5), `settings` (7) | view tools, selection, undo, checkpoints, setting profiles |
| `panel` (25), `layout` (6), `tab` (30), `note` (4) | the window's panels and layouts, tabs (views of a design side by side, in windows of their own), notes |

Control methods beyond commands (`ui.*`): grep `craft.py solidcraft docs` for `| \`ui.`.

## Drawings (0.49.1, tested live and headless)

A drawing lives inside the design file and follows the model. Views, dimensions and notes are addressed by the ids the replies give.

```python
c.run("drawing.create", {"name": "Plate", "standard_views": True})    # ISO A3 sheet with title block; front, top, right and iso views at a fitted scale
sheet = c.run("drawing.inspect")["sheets"][0]                          # views: [{id, kind, label: "Front" | "Above Front" | "Right of Front" | "Iso front right"}]
top = next(v["id"] for v in sheet["views"] if v["label"] == "Above Front")
c.run("drawing.dimension.from_model", {"view": top})                   # → added, and skipped with a reason each
c.run("drawing.note.add", {"anchor": {"sheet": sheet["id"]}, "at": [60, 270], "content": "Deburr all edges"})   # paper mm from lower left; the text starts there (align: centre, right)
c.run("drawing.export", {"sheet": sheet["id"], "format": "png", "path": "plate.png", "dpi": 100})   # or svg (the default), pdf, dxf; read the image
c.run("drawing.check")                                                 # findings: lost references, empty title block fields, features no dimension covers
c.run("drawing.close")                                                 # back to the model; model commands wait while a drawing is open
```

- `drawing.dimension.from_model` brings in only what a view sees face on: on the recipe's plate it added the hole and fillet radii and skipped
  the rest (pattern spacings "not supported yet", the thickness not edge-on in the top view). Add the others with `drawing.dimension.add {view, kind}`.
- More views: `drawing.view.base`, `.projected {parent, side}`, `.section {parent, line}` (only full sections draw so far), `.detail`.
  `drawing.list` and `drawing.open {drawing}` return to a saved one. `drawing.export` with `pdf` takes `sheets` for several pages; `dxf` leaves
  pictures out; `drawing.print {path}` writes the whole drawing as one PDF.
- In the window a drawing opens in a Sheet tab, and `drawing.close` leaves that tab in front: model dialogs (`ui.start`) then refuse with
  "Return to Design to use this command". `tab.view.list` gives the Model tab's id; `tab.view.activate {id}` shows it.
- `c.render` still gives the 3D model while a drawing is open: use `drawing.export` to see the sheet.
- `from_model` skips every feature of a placed component (`in_component`). `.detail` and `.section` can land on top of another view: give
  `place {at}` and look at the export. A section's parent shows no cutting line yet.
- `drawing.center_line.add {view, a, b}` takes corners the way `drawing.dimension.add` does (`{"centre": [x, y, z]}` for a hole's centre, or a
  vertex), not any point ("no corner at …"); `drawing.center_mark.add` takes a circle or arc `edge`.
- `drawing.template.save` refuses a drawing with any note or sketch on a view, and a template holding a sheet note makes `drawing.create`
  from it refuse: save templates from a drawing with only its sheets and title block. Text typed over title-block fields isn't kept (0.49.1).

## Headless

```bash
solidcraft-cli run script.json --out part.step --save part.sc   # a script: [{"command": …, "params": …}, …]
solidcraft-cli eval --in part.sc                                # measurements as JSON
solidcraft-cli snapshot --in part.sc --out part.png --view iso --width 800 --height 600
solidcraft-cli commands                                         # the catalogue, without a window
solidcraft-cli check part.sc                                    # Check Drawing on each drawing in the design; exit code 1 when it finds anything
```

All tested. `run --in design.sc` applies a script to an existing design, which suits batch variants; drawing commands work in a script too
(`drawing.create`, then `drawing.export` with a `path`). `script` turns a design's history back into a script (designs with components too, from 0.45.0).

**Step by step, for batch work:** `run` stops the whole script at the first failure. To check each step and react (retry another way, fall back to
an import), drive `solidcraft-cli mcp --headless --allow-any-path` instead: an MCP server on stdio whose `execute` tool runs one command and replies,
with `batch`, `measure`, `inspect_design`, `undo`, `open`, `save`, `export` and `new_design` alongside. `apps/solidcraft/headless.py` wraps it, with a
time limit on every call:

```python
sys.path.insert(0, "<skill>/apps/solidcraft"); from headless import Session, Hang
with Session(timeout=60) as s:
    r = s.run("solid.fillet", edges=[[40, 30, 4]], radius="4 mm")   # the reply, or {"error": …}
    bodies = s.tool("inspect_design")["bodies"]                      # name, volume_mm3, closed, bbox, faces of each body
```

A call over the limit kills that session and raises `Hang`: start a new `Session` and carry on from the last saved design. Run sessions one at a time;
each holds a whole kernel.

## Teaching fundamentals

Workspaces and tabs along the top (Model, Surface, Assemble, Insert, Inspect, Manage, View, Sheet Metal, Weldments); Browser on the left; History bar at the bottom. Sketch on a plane,
constrain and dimension until it's fully defined, finish, then make a feature from its profile. Double-click a History item to edit it. Press S for command search. `craft.py solidcraft how WORDS` gives the ribbon location and shortcut of anything.

## Checking what you built or imported

Measure after anything you didn't draw yourself, and compare with the source: each body has `volume_mm3` and `closed`. `inspect.measure` (a command,
so the same headless and live) gives every body in world placement, those in placed components included; `inspect_design` lists only the design's
own bodies, so it misses an assembly's parts. `joint.list` gives the joints and any conflicts. To check a saved design rather than its cached result,
run `timeline.compute_all` after opening it. In version 0.49.1 these needed checking:

- **Designs saved by earlier versions:** after `timeline.compute_all`, some fillets and chamfers fail with "the reference `…` no longer exists as it
  was picked; reselect it", and the body comes back without them (a filleted cap measured as the plain cylinder). The cached result looks right
  until recomputed. Read each timeline entry's `error` (`inspect_design` → `timeline`), then re-pick: `timeline.inspect {feature}` lists the
  world points it holds, and `timeline.edit {feature, set: {"edges": [those points]}}` resolved them again, restoring the volume.
- **STEP from Open CASCADE** (FreeCAD and others): helical B-spline solids (threads, springs) can arrive as an open body (`closed: false`).
  The reply of `file.insert_step` has no warning. Exporting the shape as NURBS first (FreeCAD: `shape.toNurbs().exportStep(…)`) imported
  cleanly; or import threads as a mesh. Toroidal fillet faces, wrong in 0.43.0, now import with the right volume.
- **Body names** of a STEP import come from its header ("Open CASCADE STEP translator 7.8 1"): pass `name`, or rename after.
- **Linked designs:** `component.insert_design` refuses a design holding only meshes ("no solid bodies to link"; insert the mesh instead).
  Linked bodies now keep their volume (0.30.1 lost a third of one); compare with the source anyway.
- **Mesh bodies** can be moved, measured and exported, not used in booleans or features. `mesh.convert {body}` rebuilds a closed mesh of constant
  section (prisms, cylinders) as a solid with planar and cylindrical faces, which can: an STL cylinder came back closed, within 0.02% of its volume.
  A design holding an 8M-triangle mesh saves (0.45.0 refused 6.9M).
- **Kernel refusals and hangs:** the booleans, fillets (curved and smooth edges included), holes, combines and extrude cuts that failed or hung
  in earlier versions now match FreeCAD. Still refused: shells of freeform bodies ("the offset is refused … no certified bound"). No known call
  hangs in 0.49.1, but there is still no cancel: headless, give each call a time limit (above); live, `ui.inspect` shows `busy`.

These change from release to release: test before working around them, and drop a workaround once it is no longer needed.

## Pitfalls

- **A covered window draws no frames:** `ui.screenshot` fails and clicks wait. `ui.render` still works: it shows the model in the window's theme, and `ui.set {"dark": false}` gives a light background for print.
- **Status messages** can report old errors; read `ui.inspect` → `dialog.error` and the reply of your own call, not only the status line.
- **`file.save` and `file.save_as` write design files only**: STEP, STL and so on go through `file.export`.
- **Long sessions:** once about 32 designs have been opened in one run of the app (closed ones count), `panel.*` and `layout.get/reset` refuse with
  `collection_limit: retained document owner cap`. Modelling commands still work. Restarting the app clears it (0.45.0, 0.49.1).
- **Killing the app** leaves an unclean-exit report and a notice at next start. Quit with `app.quit`, and only apps you started.
- **`app.quit {force: true}` with unsaved changes leaves a recovery entry,** which prompts at the next start. Save first, or clear your own with `doc.recovery_list` and `doc.recovery_discard {id}`.
- **`--isolated`** still writes token, session and recovery files to the real SolidCraft folder.
- **`save` over an existing file** leaves the previous version beside it as `.sc.bak`. Delete your own in batch work; they add up.
- **`file.export_stl {quality}`** sets the chord relative to each body's size (`standard` is coarse on large parts: 0.17 mm on an 848 mm body);
  use `fine` or `finest` for measuring, and `bodies` to export only some.
- **`edit.checkpoint`** takes no name; keep the id it returns. Only the last 16 are kept.
- **3D sketch commands** (`sketch.line3d`, 3D dimensions) need `sketch.options {sketch_3d: true}` on the sketch first.
- **Projecting from one copy of a repeated part:** `sketch.project {refs: [{edge: [x, y, z], path: [occurrence ids], body: "Body1"}]}`;
  `path` without `body` is refused ("no body `` at that placement"). After moving parts, `sketch.update_references {capture: true}`.
- **Linked bodies (0.49.1):** a design saved with `linked_bodies: false` keeps saving that way, and the live app's `doc.open` without
  `linked_bodies` reads only links in the design's own folder (documented default: all), so a linked STEP elsewhere comes in empty, with a
  warning. Pass `linked_bodies: "all"`.
- **`bodies` in exports:** unknown names are dropped without a warning, and a full export leaves hidden bodies out.
- **`sheet.unfold {fixed}`** takes only a point on the base panel; one on a flange wall or a fold is refused "lies on no flat panel" (0.49.1).
- **`component.paste_from_design`** never sees a copy made in the window ("nothing was copied in another design"): use
  `component.insert_design` (a saved `.sc`, or `document` as a JSON *string*).
- **`frame.trim`** works only on a frame with corner `none`; `fit_ends` does nothing unless `corner` is set.
- **`solid.cell_grid {mode: raised}`** cells over no body join an existing body as extra shells (even `targets: []`): make them in a new
  empty component to get a body of their own.
- **`sheet.export_dxf {profile}`** isn't documented: `{"format": "solidcraft-dxf-profile", "roles": {"outline": {"layer": "CUT", "color": 1,
  "linetype": "CONTINUOUS"}, "bend_up": {"on": false}}}`; roles outline, cut, cut_text, etch, bend_up, bend_down, bend_notes, pockets,
  perforation, roll, form_up, form_down (tested).
- **`plugin.install` unpacks into the real SolidCraft plugins folder even in an isolated instance:** ask first, or use `dry_run`.
- **`canvas.insert` / `canvas.decal`** take only `path` (`data` is refused); `solidcraft-cli snapshot` draws neither.
- **`mesh.reduce`** stops well short of small targets on prismatic meshes and says so in `warning`.
- **Units:** a bare number is in the design's units (mm by default), and in millimetres for world points. Say `"2 in"` when you mean it.
