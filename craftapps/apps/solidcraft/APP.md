# SolidCraft

Parametric 3D CAD in the style of Fusion: sketches, a feature timeline (History bar), components and joints, plus surfacing, sheet metal, plastic
features, weldments, motion studies and rendering. Read `SKILL.md` first; this file is what is specific to SolidCraft.

- **Port:** on by default, whatever launched it: 27878 or the next free port, published in `control/current.port`. `craft.py` finds it, and the token.
  So you can usually attach to the person's session with no relaunch. A launch with `--control` doesn't take the foreground.
- **Helper process:** an MCP client with SolidCraft configured (Claude, for one) keeps `SolidCraft --cli mcp` running. It has no window of its own, and
  `craft.py` skips it. Its tools connect to the open window if there is one, so treat them as acting on the person's design; with no window open they
  work in a headless session the person can't see. For live work, launch the app first. It can also make SolidCraft's updater say the app is running.
- **Auth:** a per-launch token, read from `control/<port>.token` next to `current.port`.
- **Grouping:** `engine.batch` (`c.batch`) rolls everything back on failure (at most 10,000 commands); each step stays its own undo entry.
  `edit.checkpoint` (no name: keep the id it returns) → `edit.restore_checkpoint` returns to a point, undo history included (`solidcraft-editing`
  says how checkpoints are used up).
- **Surface:** `craft.py solidcraft families` (0.70.0: 1,223 commands). Sweep (0.70.0): 981 run or refuse with a stated reason on a scratch part, 242 skipped for outside effects, none hung.

## Start with SolidCraft's own guides

SolidCraft ships guides for AI agents (from 0.56): `solidcraft-cli skill` lists them, `solidcraft-cli skill NAME [FILE]` prints one, and its MCP
server's `skill_reference {skill}` serves the same. For building, changing and checking designs they say more than this file does: **read the one
that fits before that kind of task.** This file covers the rest: getting in, the person's window, drawings, files and links, and what testing turned up.

| Guide | Read it for |
|---|---|
| `solidcraft-modeling` (+ `reference.md`, `code-mode.md`) | any new part: work the numbers out first, build in a few staged batches or one `run_script` program (0.67: TypeScript with loops and checked steps), check each stage with a measure against your own figures; plane orientations, predictable ids, tolerances, print preparation |
| `solidcraft-editing` | changing a design: feature inputs are parameters (`parameters.list {filter: "feature"}`), inserting a feature earlier, checkpoints, crash recovery |
| `solidcraft-checking` (+ `reference/check-loop.md`, `reference/porting.md`) | the build, check, fix loop and the command that answers each check (0.61); what SolidCraft doesn't check for you (parameter ranges, every value of a choice, `compare_step`), designs kept in git as `.json`, porting from build123d, CadQuery, OpenSCAD or STEP |
| `solidcraft-mechanisms` (+ `reference.md`) | assemblies: grounding, joints and their origins, motion links, closed loops, motion studies |
| `solidcraft-sheetmetal` (+ `reference.md`) | flanges, bends, flat patterns, DXF, bend tables (never invent a K-factor) |
| `solidcraft-conjure` (+ `reference.md`) | Conjure mode (0.70): building from a drawing, or editing a STEP part, with a picture and a measured change after every step (see Headless) |
| `solidcraft-reporting` | turning a crash or a wrong result into a bug report; the person approves before anything is filed (from 0.61 it files from the app with `diagnostics.report_issue`, which uploads the open design unless given `design: false`: read its section 7 first) |

The guides were written against different releases (their own notes: mechanisms after 0.11.1, checking 0.46.2 and 0.21.0),
so test before you rely on one fact. Tested on 0.70.0, these have moved on:

- In a design in inches a bare number is inches for a feature size (`distance: 1` extruded 25.4 mm) but millimetres for sketch coordinates and
  world points; the modeling reference says lengths are in mm.
- `solidcraft-checking` says building in the person's open app needs extra launch flags: an ordinary launch is enough for `mcp --connect` (below).

### Three ways in

The guides speak MCP (`call_command`, `batch`, `run_script`, `measure`, `inspect_design`, `screenshot`). Each way in reaches the same commands:

1. **The person's window, through MCP.** `solidcraft-cli mcp --connect 127.0.0.1:PORT --token TOKEN`, with the port and token `craft.py` uses
   (`control/current.port`, `control/<port>.token`), puts SolidCraft's MCP server on the open design; `solidcraft-cli mcp setup --live` adds it to
   an AI client as `solidcraft-live`. The guides' tools then act on what the person has open (0.70.0: `batch` changed a parameter in the window and `run_script` ran there),
   with `assistant_*` tools for SolidCraft's own chat. The way to model with the guides in someone's design; it can't click.
2. **The person's window, through the control port (`craft.py`):** everything the window does, clicks and dialogs included (Driving the GUI). The
   guides' tools map to it: `execute`/`call_command` → `c.run(id, params)`; `batch` → `c.batch([(id, params), …])`; `measure` →
   `c.run("inspect.measure")`; `inspect_design` → `c.call("document.inspect", {…})`; `screenshot` → `c.render(path)` (the model) or `c.shot(path)`
   (the window); `open`/`save`/`export` → `c.open`, `c.save`, `c.export`. `run_script` is MCP only: through the control port, use `c.batch`.
3. **No window:** `solidcraft-cli` (Headless).

## Whole-task recipe (tested)

A design is a timeline: sketch → feature → body, recomputed when a parameter or feature changes, so the valuable output is a model that can still
change. Building a part through `craft.py` in the modeling guide's stages, with `c.batch` (0.70.0):

```python
c = Craft("solidcraft")
c.batch([("parameters.add", {"name": n, "expression": v, "unit": "mm"}) for n, v in
         (("W", "80 mm"), ("L", "60 mm"), ("T", "8 mm"), ("vial_d", "16 mm"), ("pitch", "24 mm"))])
c.batch([("sketch.create", {"plane": "XY", "name": "Plate sketch"}),
         ("sketch.rectangle.center", {"center": [0, 0], "corner": ["W / 2", "L / 2"]}), ("sketch.finish", {}),
         ("solid.extrude", {"distance": "T", "name": "Plate"}),                     # body "Body1"
         ("sketch.create", {"plane": "XY", "name": "Vial sketch"}),
         ("sketch.circle.center", {"center": [-24, -12], "radius": "vial_d / 2"}), ("sketch.finish", {}),
         ("solid.extrude", {"distance": "T", "operation": "cut", "name": "Vial"}),
         ("solid.pattern.rectangular", {"features": ["Vial"], "dir1": [1, 0, 0], "count1": 3, "spacing1": "pitch",
                                        "dir2": [0, 1, 0], "count2": 2, "spacing2": "pitch"})])
c.run("solid.fillet", {"edges": [[40, 30, 4], [-40, 30, 4], [40, -30, 4], [-40, -30, 4]], "radius": "4 mm"})   # a risky step on its own
c.run("inspect.measure")["bodies"][0]["volume_mm3"]                         # 28,639 mm³, as worked out beforehand
c.run("material.assign", {"bodies": ["Body1"], "material": "Aluminum"})    # material.list; then assembly.mass_properties
c.run("parameters.change", {"name": "W", "expression": "100 mm"})          # the whole model rebuilds: 38,239 mm³
c.call("ui.view", {"view": "iso"}); c.call("ui.view", {"view": "fit"})
c.render("part.png"); c.save("part.sc"); c.export("part.step")             # also .stl, .3mf, .obj, .urdf
```

A STEP import has no history: it arrives as one Import feature, with edits on top of it (`solid.press_pull`, `solid.offset_face`, `face.delete`, `solid.move`).

Assemblies: see `solidcraft-mechanisms`. Beyond it: `file.insert_step {path}` (STEP, IGES, FCStd, 3dm: a new component), `file.insert_mesh`
(STL, OBJ, 3MF), `occurrence.move {matrix, space}` (by a rigid matrix). Robot exports: `body.collision`, `component.physical_override`,
`joint.dynamics` and `joint.origin_frame` land in the URDF (tested); `file.export` also writes `mjcf` (MuJoCo, by `format`), `sdf`, `glb`, `usd` and
`3dm`. `motion.simulate` treats a joint's limits as rigid stops (0.49.1 refused them) and still uses material densities, not
`physical_override` (0.60.1).

New kinds of work, each tested once in 0.60.1 (`craft.py solidcraft find` gives the rest): subdivision Forms (`form.prototype.create` → sculpt →
`form.prototype.commit`; `form.edit` reopens one); standard parts as components (`gear.insert`, `pulley.insert`, `shaft_spline.insert`,
`parts.insert {auto_length}` in a hole); plate joinery (`solid.finger_joint`, `solid.tab_slot`, `solid.dogbone`); welds (`weld.*`) and cables
(`route.create` → `route.body`); model GD&T (`annotation.*`) and review notes (`markup.*`); manufacturing checks (`inspect.holes`,
`inspect.machinability`, `inspect.thickness`, `inspect.overhang.report`, `inspect.tolerance_stack`); `surface.midsurface` of a thin-walled body;
a feature's result straight into a component of its own (`operation: "new_component"`) and the cut-away material kept as a body
(`keep_removed: true`) on extrude, revolve, sweep, pipe, coil and the primitives; `solid.extrude {to_next: true}`; irregular or drawn cut-out
fields (`solid.cell_grid {shape: "voronoi"}`, or `"sketch"` with `cell_sketch`, `pitch_x`, `pitch_y`); a tilted scan laid flat
(`scan.align {cloud, plane: {points}, direction, origin}`); a KiCad board as a linked component (`file.insert_gerber {set: "x.kicad_pcb"}`: the
board goes in `set`, `path` and `outline` are refused); weldment end plates (`frame.end_plate {faces: [{face, body, index}]}`, the point and
index of the member's end face from `model.faces`: a point in a tube's hollow is refused as "the selected planar face no longer exists") and
`frame.trim {to: [{point | line | surface | body}]}`; a sheet-metal corner closed (`sheet.corner_join {covering, covered}`, each the edge
between a flange's inner bend face and its inner wall, named `F3:bend.inner:…|F3:top:…` in `model.edges`).

Tested in 0.61.0: what the kernel stores for one face (`inspect.face_kernel_info {body, face}`, the index from `model.faces`: surface label,
NURBS net, tolerance, the feature that built it) and every face coloured by surface type (`inspect.surface_types`, which `c.render` shows);
a Form made symmetric (`form.prototype.make_symmetric`, which reports the controls it moved); a cable leaning on a planar wall through a
motion (`route.check {route, joint, from, to, wall}`: `shape.wall` gives the contact at each pose, and a pose where the wall passes through an
anchor or the cable would lie along it is refused for that pose only); ribs and webs grown to both sides (`symmetric: true`); an extrude's second
side (`to2`) and a revolve's end (`to`) on a plane or construction point they follow when it moves.

Tested in 0.67.1: faces and edges found by kind, direction, feature or size (`model.select`; each match's `point` is a pick); a laser-cut living
hinge in a plate (`solid.living_hinge`, its area a closed profile of a sketch on the plate); a flat face's outline as DXF (`file.export_face_dxf`);
a part slid until it touches (`occurrence.move {translate, until_contact: {clearance}}`); overlaps saved as intended (`assembly.intended_contact.add`:
`inspect.interference` then marks them `intended`, also after reopening); every configuration row rebuilt in one call (`config.rebuild_all`); the
screw a hole takes (`parts.hole_size`, and `parts.insert` without `size` picks it); printed threads that fit (`solid.thread {modeled: true,
clearance}`), and cosmetic threads modelled only in the exported file (`file.export {model_threads: "all"}`); STL, 3MF or STEP written beside
every save (`file.save {also_export}`, or kept in the design with `document.metadata.set {key: "also_export"}`); STEP occurrences without `:1`
(`file.export_step {instance_suffix: false}`) or one product per body (`structure: "products"`); an edge flange's own K-factor or bend allowance
(`sheet.flange {type: "edge", bend_allowance}`, as `solidcraft-sheetmetal` says); end plates split off under a new mark (`frame.end_plate.split`);
parameter groups (`parameters.group.*`); material libraries in folders (`library.*`: see Pitfalls).

Tested in 0.68.0: moulding draft from a parting plane (`solid.parting_draft {plane, angle, method}`: enlarge and shrink matched the
volumes worked out by hand; `split: true, body_names` gives core and cavity bodies; a fillet made earlier is refused with "move Parting
Draft before Fillet1", so draft before rounding; `exclude` keeps a bore straight); gusset plates where weldment tubes meet
(`frame.joint_plate {joints: [{face: {face, body, index}, members: [{body}]}], reach, thickness}`, the face from `model.select`; `reach`
is required even with `fit_holes`; `frame.joint_plate.check {feature}` lists what it changed); Forms: `form.prototype.freeze` (frozen
points survived `form.prototype.smooth` and a drag was refused), `.detach_surface` after `form.surface` (finishes as a new open body),
`.topology {tool: "delete_edges", edges: [[i, j], …]}` (pairs of point indices; delete a whole edge ring, or a face is left with six
sides and it is refused); driven (reference) sketch dimensions (`sketch.dimension {driven: true, name}` makes a read-only parameter
that measures, e.g. `type: "overall_length"` of a slot's two arcs); a dimension the sketch already fixes is refused unless
`if_redundant: "driven"`, while a redundant constraint is kept with `redundant: true` (or refused with `if_redundant: "refuse"`);
exports of only what is shown (`visible_only: true` on `file.export`, `export_step`, `export_stl`, `export_3mf`, `export_obj`); planes and
axes turned round (`reverse: true` on `construct.*`); `timeline.inspect`'s `position_now` for a hole placed by expressions;
`occurrence.move {to_matrix}` takes 12 numbers row by row, while `component.list` gives transforms column-major (feeding one in
unchanged is refused with that explanation); `view.normal_to` on a sketch profile (`select.set {items: [{type: "profile", sketch:
<sketch id number>, index}]}` first).

Tested in 0.70.0: a body swept as a solid (`solid.solid_sweep`: any body along a slide, turn or screw, but along a path only a ball or a solid of
revolution; volumes matched by hand); a fillet turned into a chamfer in place and back (`solid.convert_blend`; variable and curvature fillets
are refused); a pocket or boss patterned from its faces, also on an imported STEP (`solid.pattern.* {faces}`); a helix on a cylinder or cone
(`sketch.helix`, then `solid.pipe {path_sketch, path: ["w1"]}`: its curve is in `created.wires`, and its turns are rounded to end at the end angle, so
`pitch: 7` over 30 mm made 4 turns and stopped at 28); surfaces from control points (`surface.from_net`, which takes `model.control_net`'s reply as it is;
`surface.edit_face`, or `form.edit_face` to sculpt the same net; `surface.tspline`, whose surface is smooth, so a point moved 12 mm raised it 5.3);
a cage from a sketch (`form.extrude`), a Form repeated round an axis or laid on a body (`form.prototype.make_circular`, `.pull`); drafted ribs (`draft`);
expressions with `if(gt(n, 3), 20, 10)` (no `<` or `>`); one part at many places (`parts.insert {placements}`); a ribbon cable (`route.create {section:
{kind: "ribbon", width, thickness}}`); a motion link whose `offset` follows a parameter; two mated faces centred (`assembly.constraint.create {center_faces}`);
a configuration column that leaves a part out (`config.configure {occurrences}`: the occurrence id, not the component's); a body left out of the mass (`body.mass`);
signed distances to a body (`inspect.distance_to_body`); a cable as an MJCF tendon (`file.export {format: "mjcf", tendons: true}`).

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
| `sketch` (169) | lines, rectangles, circles, arcs, splines, slots, polygons, `constraint.*`, `dimension`, project, offset, trim, groups; 3D sketches and freehand ink |
| `solid` (46) | `extrude revolve sweep loft pipe coil rib web emboss thread hole shell draft fillet chamfer combine mirror pattern.* press_pull offset_face move split_*`, primitives, `dome wedge cam dogbone finger_joint tab_slot vertex_chamfer transform_face` |
| `surface` (25), `form` (36) | `boundary patch stitch thicken extend trim loft offset ruled blend fair fillet chamfer match midsurface morph`; subdivision Forms (`form.prototype.*`) |
| `sheet` (22), `bend_note` (3), `frame` (15), `weld` (8), `plastic` (7) | sheet metal with flat patterns, press-in hardware and DXF; weldment members, copes, end plates; welds with symbols and a QA export; plastic bosses, lips, snap fits |
| `gear` (2), `pulley` (1), `shaft_spline` (1), `parts` (5), `generator` (6) | involute gears, belt pulleys, splines, fasteners and bearings, parts from ordering codes |
| `construct` (25) | planes, axes and points to build from |
| `parameters` (14), `config` (9) | named values, and configuration tables (variants of a design) |
| `timeline` (26), `browser` (16) | History: `edit redefine reorder suppress rollback roll_to group inspect dependents`; visibility, isolate, opacity |
| `component` (40), `occurrence` (9), `assemble` (3), `explode` (4) | assembly structure, linked designs and part files, positions, Assemble mode, exploded views |
| `joint` (21), `motion` (13), `contact` (7), `route` (7) | joints, drives, gears, motion studies, plots, collisions, cable routes |
| `inspect` (41), `assembly` (8), `model` (6), `expr` (1) | measure, section, interference, clearance, zebra, curvature, holes, thickness, overhang, machinability, tolerance stacks, BOM, mass properties |
| `annotation` (19), `markup` (9), `note` (4) | GD&T on the model (planes, frames, datums), review markups with replies and pictures, notes |
| `material` (8), `appearance` (10), `canvas` (8), `body` (8) | physical materials, looks, decals, canvases, print faces and how a body is drawn |
| `render` (65) | environment, lights, cameras, shots, the path-traced render workspace |
| `drawing` (158) | 2D drawings of the design: sheets, views, dimensions, notes, centre marks and lines, balloons, parts lists, revisions, GD&T, symbols (see "Drawings") |
| `file` (36), `doc` (5), `document` (10), `library` (3), `pointcloud` (6), `scan` (1), `mesh` (3) | save, package, export (STEP, meshes, GLB, OpenUSD, Rhino, URDF, MJCF, SDF), insert (Gerber too); recovery; open designs in tabs; point clouds; mesh conversion, reduction and sections |
| `view` (61), `select` (11), `named_selection` (6), `edit` (5), `settings` (7) | view tools, selection (loops, boundaries, saved sets), undo, checkpoints, setting profiles |
| `panel` (25), `layout` (6), `tab` (31), `plugin` (15) | the window's panels and layouts, tabs (views of a design side by side, in windows of their own), plugins |

Control methods beyond commands (`ui.*`): grep `craft.py solidcraft docs` for `| \`ui.`.

## Drawings (0.70.0, tested live and headless)

A drawing lives inside the design file and follows the model. Views, dimensions and notes are addressed by the ids the replies give.

```python
c.run("drawing.create", {"name": "Plate", "standard_views": True})    # ISO A3 sheet with title block; front, top, right and iso views at a fitted scale
sheet = c.run("drawing.inspect")["sheets"][0]                          # views: [{id, kind, label: "Front" | "Above Front" | "Right of Front" | "Iso front right"}]
top = next(v["id"] for v in sheet["views"] if v["label"] == "Above Front")
c.run("drawing.dimension.from_model", {"view": top})                   # → added, and skipped with a reason each
c.run("drawing.note.add", {"anchor": {"sheet": sheet["id"]}, "at": [60, 270], "content": "Deburr all edges"})   # paper mm from lower left; the text starts there (align: centre, right)
c.run("drawing.export", {"sheet": sheet["id"], "format": "png", "path": "/abs/plate.png", "dpi": 100})   # or svg (the default), pdf, dxf; read the image
c.run("drawing.check")                                                 # findings: lost references, empty title block fields, features no dimension covers
c.run("drawing.close")                                                 # back to the model; model commands wait while a drawing is open
```

- `drawing.dimension.from_model` brings in only what a view sees face on: on the recipe's plate it added the hole and fillet radii and skipped
  the rest (pattern spacings "not supported yet", the thickness not edge-on in the top view). Add the others with `drawing.dimension.add {view, kind}`.
- More views: `drawing.view.base`, `.projected {parent, side}`, `.section {parent, line}` (full, half and offset; `drawing.view.edit {view, set:
  {line}}` moves the cut), `.detail`.
  `drawing.list` and `drawing.open {drawing}` return to a saved one. `drawing.export` with `pdf` takes `sheets` for several pages; `dxf` leaves
  pictures out; `drawing.print {path}` writes the whole drawing as one PDF.
- In the window a drawing opens in a Sheet tab; `drawing.close` returns to the Model tab (0.70.0; 0.68.0 left the Sheet tab in front, and model
  dialogs refused with "Return to Design to use this command" until `tab.view.activate`).
- `c.render` still gives the 3D model while a drawing is open: use `drawing.export` to see the sheet.
- `from_model` skips every feature of a placed component (`in_component`). `.detail` and `.section` can land on top of another view: give
  `place {at}` and look at the export.
- `drawing.center_line.add {view, a, b}` takes corners the way `drawing.dimension.add` does (`{"centre": [x, y, z]}` for a hole's centre, with the
  point on the hole's rim: the centre itself is refused, "no edge at …"; or a vertex), not any point; `drawing.center_mark.add` takes a circle or arc
  `edge`. Both need `overshoot_mm`.
- A relative `path` in a command lands in the folder the app was started from, not beside the design: give absolute paths (`c.save`,
  `c.export` and `c.render` already do).
- GD&T: `drawing.gdt.datum.add` and `drawing.gdt.frame.add {view, controls: {edge: [x, y, z]}, at, characteristic, tolerance_mm, datums}`;
  `drawing.dimension.add {…, tolerance: {fit: "H7"}}`; `drawing.auto_center_mark.set {view, enabled}`; `drawing.hole_callout {feature}` gives
  the text of a Hole feature's callout; `drawing.symbol.define` then `.place` for your own symbols (tested, 0.60.1).
- Centre marks from holes: `drawing.center_marks.from_holes {view, holes: [a point on each rim], overshoot_mm}` (required) makes a mark for one hole, marks and a centre
  line for two, a pitch circle for three or more (`drawing.center_circle.*`). `drawing.centre_line` only answers "not supported yet": use
  `drawing.center_line.add`. A sheet's scale and arrowheads: `drawing.sheet.set {scale: "1:2", terminator}`; `drawing.note.add {wrap_mm}` wraps a
  note; `drawing.print` leaves out sheets set `excluded: {print: true}` (all tested, 0.67.1).
- Lines coloured by kind (hidden magenta, centre red, dimension lines green, their text blue): `drawing.export {lines: "kinds",
  line_colours?}` or `drawing.print {lines: "kinds"}`. A PNG ignores it unless given `colour: "rgb"` (the default `grey` prints the
  same black picture without a word, 0.68.0).
- Revisions: `drawing.revision {set: {description, designer, …}}` adds a row (numbered on from the last), `drawing.revision_table {sheet}`
  puts the table on the sheet; `inspect.tolerance_stack` takes a drawing dimension as a contributor (`drawing_dimension: {drawing,
  dimension}`, ids from `drawing.list` and `from_model`'s `added`) (0.68.0).
- Reference and basic dimensions (`role: "auxiliary"` or `"exact"`), a dimension moved onto another corner (`drawing.dimension.attach`), a view copied
  to another sheet with its dimensions (`drawing.view.copy_to_sheet`), item numbers (`drawing.parts_list.renumber`) and a revision table with its first row
  (`drawing.revision_table {first}`) all came out right in the export (0.70.0).
- `drawing.save_file {path: "x.scdwg"}` moves the drawing out of the design into a file of its own: `solidcraft-cli check design.sc` then
  finds no drawing, and refuses the `.scdwg` (0.60.1). `drawing.open_file` brings it back.
- `drawing.template.save {path}` writes a `.scdwgt` (a `.scdwg` or `.json` path gets one beside it: see `renamed_from`). It takes a drawing
  with views, dimensions and notes on them, leaves those out and keeps sheet notes; `drawing.create {template: path}` works from one that
  holds a sheet note (0.60.1; 0.49.1 refused both).
- Also tested (0.60.1): other positions of a mechanism over a view in phantom lines (`drawing.view.base` or `.edit {pose, overlays}`, each as
  `[{joint, values}]`); bodies left out of a view (`hide_bodies: [{path, body}]`, or `shows: "design"` for what the browser shows);
  `drawing.view.break`; dimetric and trimetric pictorial views (`drawing.view.projected {side: "below_right", axonometry}`); balloons and notes
  whose leader ends where it was picked (`at_edge: "picked"`). `drawing.view.base` at a `position_mm` near the sheet's edge is refused
  until it gets a `scale`. `drawing.symbol.delete` of a placed symbol needs `placements: "delete"`.

## Headless

```bash
solidcraft-cli run script.json --out part.step --save part.sc   # a script: {"commands": [{"command": …, "params": …}]}, or the bare list (both run, 0.58)
solidcraft-cli eval --in part.sc                                # measurements as JSON
solidcraft-cli snapshot --in part.sc --out part.png --view iso --width 800 --height 600
solidcraft-cli commands                                         # the catalogue, without a window
solidcraft-cli check part.sc                                    # Check Drawing on each drawing in the design; exit code 1 when it finds anything
```

All tested (0.70.0). `run --in design.sc` applies a script to an existing design, which suits batch variants; drawing commands work in a script too
(`drawing.create`, then `drawing.export` with `sheet: "Sheet 1"` and a `path`: without `sheet` it is refused, 0.61.0). Also tested: `exec [--in F]
[--save F] COMMAND 'JSON'` (one command), `commands FILTER` and `commands --id COMMAND` (its JSON Schemas), `--param NAME=EXPR` and `--params-file`
on `run`, `eval` and `snapshot` (later picks in the script stay where they were written, so a moved edge can fail them), `snapshot --section z=4
--transparent --body NAME:color=#rrggbb` (`--transparent` keeps the ground grid and axes: add `--no-grid --no-axes` for a clean cut-out), `render` (path-traced; `--samples` needs `--progressive`), `textconv` (a design as text for git diff),
`export-snapshot` (meshes with named faces for analysis tools). `script` turns a design's history back into a script (designs with components too, from 0.45.0).
On a mesh `--out`, `--flat-faces compact` meshes planar faces from their outline alone (a 20 mm cube: 12 triangles, not 636) and `--curved-faces
chord` drops the 25° shaping; `snapshot --labels bodies` writes body names on the picture and lists which bodies are labelled or hidden (0.67.1).
`run` and `eval --fail-on-import-warnings` exit 1 on any STEP import warning (a face turned over, for one), `--allow-errors` or not; a STEP
of an open shell imports without a warning, so still read `closed` (0.68.0). `snapshot --supersample 1|2` (default 2 on a hardware GPU).
`--param`, `--timings` and `--allow-errors` are in the modeling reference and `solidcraft-reporting`.

**Step by step, for batch work:** `run` stops the whole script at the first failure. To check each step and react (retry another way, fall back to
an import), drive `solidcraft-cli mcp --headless --allow-any-path` instead: an MCP server on stdio whose `execute` tool runs one command and replies,
with `batch`, `measure`, `inspect_design`, `undo`, `open`, `save`, `export` and `new_design` alongside. From 0.56 `tools/list` shows only the core
tools (`find_commands`, `call_command`, `batch`, `run_script` from 0.67, `measure`, `inspect_design`, `body_topology`, `screenshot`, `pending`,
`skill_reference`); the others still answer by name (`--all-tools` lists all 42; `check_parameters {set}` tries parameter values and puts the design back), and `call_command {id, params}` is `execute {command, params}` under its new name. There is no
`file.open` command: open a design with the `open` tool. `--http 127.0.0.1:PORT --http-info-file F` serves one warm session to several local clients (tested: F gets `{url, token, pid}`, each request needs `Authorization: Bearer <token>`, and a second client measured the first one's body;
with `--http-session-designs` each client session gets a blank design of its own instead, 0.67.1). `--step-log F` appends one JSON line per
`call_command` sent with `delta: true` (or refused); `batch` and `run_script` steps are not logged (0.67.1).
**Conjure mode** (0.70, tested headless): `conjure_mode {}` in a session (or `mcp --conjure`) returns a picture and a measured `delta` with every change, and adds
`capture_views`, `cross_section`, `compare_picture`, named checkpoints and `finalize_part {path}` (exports STEP, reopens it in a fresh session and compares; refuses
more than one body without `allow_multiple`). It drops `run_script` until `conjure_mode {enable: false}`. Its rollback catches only failed features and open
solids: a 100 mm fillet on a 60 × 40 mm plate went through and took two thirds of the part, so read `delta`. Outside the mode, `screenshot: true` adds a picture to
`call_command` and `batch`, but `undo` and `set_parameter` ignored it. `screenshot {hide | isolate | opacity}` looks inside an assembly without changing it.
`apps/solidcraft/headless.py` wraps the stdio server, with a time limit on every call:

```python
sys.path.insert(0, "<skill>/apps/solidcraft"); from headless import Session, Hang
with Session(timeout=60) as s:
    r = s.run("solid.fillet", edges=[[40, 30, 4]], radius="4 mm")   # the reply, or {"error": …}
    bodies = s.tool("inspect_design")["bodies"]                      # name, volume_mm3, closed, bbox, faces of each body
```

A call over the limit kills that session and raises `Hang`: start a new `Session` and carry on from the last saved design. Run sessions one at a time;
each holds a whole kernel. A session grows with every design it opens and keeps the memory after `new_design`: in a batch over hundreds of
designs, start a new `Session` every few dozen. One large assembly alone (111 linked parts) took more than 4 GB in 0.56, so watch the
process's memory rather than capping it low.

## Teaching fundamentals

Workspaces and tabs along the top (Model, Surface, Assemble, Insert, Inspect, Annotate, Manage, View, Sheet Metal, Weldments); Browser on the left; History bar at the bottom. Sketch on a plane,
constrain and dimension until it's fully defined, finish, then make a feature from its profile. Double-click a History item to edit it. Press S for command search. `craft.py solidcraft how WORDS` gives the ribbon location and shortcut of anything.

## Checking what you built or imported

For checking what you build, follow `solidcraft-modeling` (predict, then measure each stage) and `solidcraft-checking`. For what you import or
open, measure after anything you didn't draw yourself, and compare with the source: each body has `volume_mm3` and `closed` (also `bbox`, `faces` and
`face_types`, e.g. `{"plane": 10, "cylinder": 3}`). `inspect.measure` (a command,
so the same headless and live) gives every body in world placement, those in placed components included; `inspect_design` lists only the design's
own bodies, so it misses an assembly's parts. `joint.list` gives the joints and any conflicts. To check a saved design rather than its cached result,
run `timeline.compute_all` after opening it. In version 0.60.1 these needed checking:

- **Designs saved by earlier versions:** after `timeline.compute_all`, some fillets and chamfers fail with "the reference `…` no longer exists as it
  was picked; reselect it", and the body comes back without them (a filleted cap measured as the plain cylinder). The cached result looks right
  until recomputed. Read each timeline entry's `error` (`inspect_design` → `timeline`), then re-pick: `timeline.inspect {feature}` lists the
  world points it holds, and `timeline.edit {feature, set: {"edges": [those points]}}` resolved them again, restoring the volume.
- **STEP from Open CASCADE** (FreeCAD and others): the helical thread that came in open up to 0.49.1 imports closed in 0.60.1, as toroidal
  fillets do. Still check `closed`: the reply's `surface_bodies` names any body that came in as an open surface, and why.
  `file.insert_step {split_to_files: true, split_folder}` writes each part of a STEP assembly as its own `.sc` and links them (tested).
- **Body names** of a STEP import come from its header ("Open CASCADE STEP translator 7.8 1"): pass `name`, or rename after.
- **Linked designs:** `component.insert_design` refuses a design holding only meshes ("no solid bodies to link"; insert the mesh instead).
  Linked bodies now keep their volume (0.30.1 lost a third of one), but one can still come in open although its own design measures closed
  (0.49.1, 0.50.0: a solid imported from FreeCAD whose fillet faces' pcurves fail, read back from the design's saved B-rep). From 0.50.0 the reply's
  `warnings` say why ("left out: face #…"). Check `closed` with `inspect.measure` after linking; insert that body as STEP instead when it fails.
- **Mesh bodies** can be moved, measured and exported, not used in booleans or features. `mesh.convert {body}` rebuilds a closed mesh of constant
  section (prisms, cylinders) as a solid with planar and cylindrical faces, which can: an STL cylinder came back closed, within 0.02% of its volume.
  `method: "reconstruct"` fits planes, cylinders, cones, spheres and tori to any mesh: a cylinder with a blind hole came back exact (0.60.1).
  A design holding an 8M-triangle mesh saves (0.45.0 refused 6.9M).
- **Kernel refusals and hangs:** the booleans, fillets (curved and smooth edges included), holes, combines and extrude cuts that failed or hung
  in earlier versions now match FreeCAD, and in 0.58 shells of lofted bodies work too (0.49.1: "the offset is refused … no certified bound"). Modelling
  calls no longer hang (0.70.0 probes), but an STL export at a fine chord gave no answer in 400 s on one body (0.50.0, see Pitfalls).
  Headless nothing can be cancelled: give each call a time limit (above). Live, see "A call over 60 s" in Pitfalls.

These change from release to release: test before working around them, and drop a workaround once it is no longer needed.

## Linked designs and shared folders (tested on 1,079 designs in 0.56; links, locks and packaging again in 0.60.1)

An assembly keeps each linked design as a path relative to itself, plus a copy of its bodies, so a folder of designs can move as a whole.
Inserting and placing linked designs is in `solidcraft-mechanisms`; saving without their bodies (`linked_bodies: false`) in `solidcraft-checking`.

- `component.links` lists the links with `file` (resolved), `found`, and `state` and `reason` when one can't be reached (`missing`,
  `unreadable`, `not_allowed`).
- **Moving or renaming a linked design breaks the designs that link to it.** `file.move` (refused while a design that links the file is
  open: run it from another design) moves the file but leaves them broken (its
  `warnings` name those in nearby folders); `file.copy` copies a design and rebases its links to keep pointing at the originals. To
  rearrange a folder, copy the parts, then open each assembly, `component.relink {component, path}` each link to its new place (bodies,
  placements and joints are kept) and save; check `found` again after.
- A link whose file is gone (an imported STEP from a temporary folder) still shows its bodies, but as a missing link in every session:
  `component.break_link {component}` makes them the design's own. On a `.sc` it brings the design's history and parameters in (`w`
  arrives as `w_2` when the assembly has a `w`), but read the reply: a design with a sketch point placed by a parameter expression
  (`p1: ["len", 5]`) came in as bodies only, `history: false` with "unknown parameter `len`" in `warnings` (0.60.1).
- `component.relink {component, path, parameters: {"len": "80 mm"}}` sets the link's parameters as it relinks (tested; the joint stayed).
- `component.insert_design {path, parameters: {"len": "50 mm"}}` builds a linked part at other values of its own parameters, and
  `component.set_link_parameters` changes them later (a 30 mm bar came in at 50, then 80). `component.save_part {component}` turns a local
  component into a `.scprt` file and a link to it; `component.split_all {folder}` does every one (the folder must exist).
  `file.package {path}` saves the design with everything it links as one file to send; `inspect.where_used {path, root}` lists the designs
  that link a file (all tested, 0.60.1).
- An open design leaves `.~<name>.sc.lock` beside it. In a shared folder (OneDrive, a network drive), `file.locks {folder}` says whose it is
  and whether it is live; don't save over a design someone has open.

## Pitfalls

- **A covered window draws no frames:** `ui.screenshot` fails and clicks wait. `ui.render` still works: it shows the model in the window's theme, and `ui.set {"dark": false}` gives a light background for print.
- **Status messages** can report old errors; read `ui.inspect` → `dialog.error` and the reply of your own call, not only the status line.
- **Long sessions:** once about 32 designs have been opened in one run of the app (closed ones count), `panel.*` and `layout.get/reset` refuse with
  `collection_limit: retained document owner cap`. Modelling commands still work. Restarting the app clears it (0.45.0 to 0.70.0).
- **Quitting:** `craft.py solidcraft call app.quit` (a control method: `run app.quit` is refused as an unknown command, 0.60.1).
- **`app.quit {force: true}` with unsaved changes leaves a recovery entry,** which prompts at the next start. Save first, or clear your own with `doc.recovery_list` and `doc.recovery_discard {id}`.
- **`--isolated`** still writes token, session and recovery files to the real SolidCraft folder, and reads them: an isolated instance can start with
  the person's own "Recover unsaved design?" prompt. Answer `ui.recover {action: "later"}`, which keeps their entries; never `recover` or `discard` (0.68.0).
  The prompt is a real one, and a click on Discard in that window deletes their entry: copy the `recovery` folder first.
- **`save` over an existing file** leaves the previous version beside it as `.sc.bak`. Delete your own in batch work; they add up.
- **`file.export_stl {quality}`** sets the chord relative to each body's size (`standard` 2e-4, `fine` 5e-5, `finest` 1e-5: `standard` is 0.17 mm
  on an 848 mm body, `fine` makes millions of triangles of small detailed parts). For measuring or comparing with another CAD's STL, pass `chord`
  in mm instead (0.50.0), the same for every body: Onshape exports at 0.01 mm, and `chord: 0.01` gave half the triangles of `fine` and a match.
  `chord` has no angle limit (Onshape's has 0.05 rad), so small round parts come out light: a 13 mm inductor lost 0.24% at 0.01 mm. For a
  close match export per body (`bodies`) at the smaller of 0.01 mm and 2e-4 of its diagonal, and join the STLs. For viewing a large assembly,
  `chord: 0.1` made 2M triangles where `standard` made 19M. Triangle count and time don't follow the chord: a body of 164 planar faces with
  intricate outlines made 150k triangles in 6 s at 0.1 mm, 2.2M in 99 s at 0.05, and no answer in 400 s at 0.01, though planar faces come
  out exact at any chord (check `inspect.measure`'s `face_types` and use 0.1 for those). A 146 mm bottle took 17 s and 334k triangles at
  0.1 mm, 4 s and 179k at 0.03, 6 s and 340k at 0.01, so don't take a slow coarse export as a sign that finer will hang.
- **`solid.combine` intersect or cut that leaves disconnected pieces** makes each a body of its own (`touching` only applies
  to join): the target keeps one piece in `changed_bodies` and the rest arrive in `created_bodies`. Half a helical thread,
  cut by a plane through its axis, came back as 10 bodies; reading only the target lost 88% of it.
- **3D sketch commands** (`sketch.line3d`, 3D dimensions) need `sketch.options {sketch_3d: true}` on the sketch first, or start with
  `sketch.create3d`; their replies list the new curves under `created.wires`, not `created.curves`.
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
- **Units:** a bare number is in the design's units for feature sizes (mm by default; in an inch design `distance: 1` is 25.4 mm), and in
  millimetres for sketch coordinates and world points (0.61.0). Say `"2 in"` when you mean it.
- **A call over 60 s** (a 150-tooth helical `gear.insert` took 65 s) comes back as an error, `timeout: … is still running in the app and will
  still apply`. It has not failed: don't send it again. Other calls on that connection are refused as `busy` until it ends;
  `control.pending` gives its result, and `control.running` (which answers at once, from any connection) shows what the app is doing.
  `control.cancel` exists, but a modelling command runs on the window thread by default and answers "cannot be cancelled" (0.60.1).
- **`weld.create` without usable `picks` still makes a weld,** which `weld.status` then reports as `failed`. The picks aren't documented: a fillet
  takes `picks: {"line": [{"face": [x, y, z], "body": "Wall", "index": i}, {"face": […], "body": "Base", "index": j}]}`, the two faces of
  the corner, with `index` as `select.set` + `ui.selection` give it. A built weld is no body in 0.70.0: `inspect.measure`, STEP and the totals leave it
  out until `weld.to_bodies`, whose copies no longer follow the parts.
- **`solid.finger_joint`** replies as a success with a `warning` and no change unless the two plates overlap at the corner; **`solid.tab_slot`**
  refuses a tab plate whose ends are flush with the slot plate's edges ("a section that does not close"): stop it short of them (0.60.1).
- **`markup.*`** keeps its notes in `<design>.sc.markups.json` and a `.markups` folder beside the design, not in it: these files appear in
  the person's folder (0.60.1).
- **Model GD&T (`annotation.*`)** isn't drawn by `c.render` (0.60.1): read it back with `annotation.list`.
- **While a Form is being edited** (`form.prototype.create` or `form.edit`, until `commit` or `close`), `edit.undo` steps through the Form's own
  history and answers "no Forms history in that direction" at its start. `c.render` doesn't show the Form being edited, nor
  `form.prototype.isolate` hiding the rest: look with `c.shot` (0.68.0).
- **`file.verify_export`** matched a STEP stamped from a part (`file.export_step {stamp: true}`), but said `changed` for one stamped from a
  just-saved assembly of linked designs (0.60.1).
- **A misspelt or unknown key is ignored without a word** (`solid.box {bogus: 1}` builds; `sketch.text {spacing}` for `letter_spacing` is
  dropped), live and headless. To have it refused: `c.call("engine.execute", {"command": …, "params": …, "param_check": "strict"})`
  (`engine.batch` too), `solidcraft-cli run` or `mcp --param-check strict`; `"warn"` runs it and lists `param_warnings` (0.60.1). In 0.67.1
  `sheet.flange {edge: {edges, height}}`, laid out as its doc reads, built a second base flange: the kind goes in `type: "edge"`.
- **Opening a design is a background job:** `ui.file` answers `{"busy": true}` at once and the next command still lands in the design that
  was active. `c.open` waits and returns the `document` and `path` now active: compare the path, since a file that can't be opened
  leaves the earlier design there without an error.
- **Picks:** a face given with `body` needs `index` too ("an exact face pick requires both body and index"): give the point alone, or all
  three from `model.faces`. `form.surface {face}`, `form.pipe {edges}` and `form.prototype.match {face}` take those indices, not points;
  `solid.split_body {sketch}` and `form.extrude {sketch}` take the sketch's id number, not its name; `parts.seats {picks}` takes selection items (`select.set`, then
  `ui.selection`).
- **`file.import_cache_clear` empties the real `SolidCraft/imports` cache** (526 entries here), from an isolated instance too.
- **`sketch.equation_curve`:** a plain number inside `sin()`, `cos()` and `tan()` is degrees from 0.60.1 (`10 * cos(t)` over 0…90 is a quarter
  circle); write `t rad` for radians, as 0.49.1 read it. Curves saved earlier keep radians.
- **`surface.morph`** at its default 0.01 mm tolerance refused a 3 mm plate bent over an 8 mm arc ("fit exceeded sample budget"); `tolerance:
  "0.1 mm"` built it, and 0.5 mm was refused another way. **`surface.loft.handles`** gives connector points as `{curve, fraction}`:
  `surface.loft {connectors}` wants `{curve, at}` (0.60.1).
- **Forms:** `form.prototype.create {primitive: "cylinder"}` with 8 or more segments fails with "mesh budget exceeded" at the default `levels: 3`: pass
  `levels: 2`. `make_circular`'s `sector_point` is a point's index (0.70.0). After `form.prototype.refine` or `.insert_edge`, `commit` at the default tolerance can fail with "Try a CAD fit tolerance of at
  least 0.0214 mm": pass `tolerance`. `.unweld` needs a closed all-quad cage and a ring of edges; the piece it splits off is a part with
  its own numbering (`.weld {other: {kind: "draft", part}, first_edge, second_edge: [0, 1]}` joined it back). `.transform {matrix}` is four
  columns of four (0.60.1).
- **`pointcloud.list` → `bounds`** after `scan.align` is the old box turned, not the points' own extent (a plane laid flat still showed
  ±19 mm in z): check with `view.pick {rays, clouds: true}`.
- **`inspect.thickness {method: "ball"}`** reads 0 mm at every sharp edge (a 2 mm shell: 499 of 1,200 points under `min`): pass `edge_margin`
  (1 mm left none). The default `ray` method doesn't do this (0.67.1).
- **`surface.rebuild`** refuses `past_tolerance` on a certified bound far above the real error (a lofted spline face: 4.3 mm at 8×2 spans, while
  32×8 spans built at 0.5 mm with edges moved 0.08 mm): add spans before loosening the tolerance (0.67.1).
- **Material libraries (`library.*`):** assign a library's material by its entry, `material.assign {bodies, entry: "user.lib/material-name"}`; by name it was
  refused in 0.67.1, and works once the material has been copied into the design that way. After `library.entry.edit {entry, revision, definition}`, designs keep the old values until
  `library.entry.update` (tested live, 0.70.0). Headless, `library.places.add` replies but the place is never listed, so `library.create` refuses it. A
  place added again lists its libraries only after `library.places.refresh` and a few seconds. `library.apply` refused a folder library's `.sclibrary.json` ("unknown field `provenance`", 0.67.1).
- **`solidcraft-cli run`:** a relative `path` inside a script's commands lands in the caller's folder; `--script-relative` puts it beside the
  script. `--allow-errors` writes despite a failed timeline feature, never past a failed script step (0.60.1).
