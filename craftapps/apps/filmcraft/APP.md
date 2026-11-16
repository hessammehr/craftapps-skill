# FilmCraft

A video editor in the style of Premiere Pro: a Project panel of footage, bins and sequences; Source and Program monitors; a timeline of video
and audio tracks with linked clips, transitions, effects (Lumetri colour, motion, masks, keyframes), Essential Graphics titles, captions,
multicam, an audio mixer and Essential Sound; export to H.264, HEVC, ProRes, DNxHR, image sequences, GIF and audio, plus EDL, XML, FCPXML,
OTIO, AAF and OMF. Projects are `.fcproj` files that point at the media where it lies. Use Premiere's vocabulary with the person. Read
`SKILL.md` first; this file is what is specific to FilmCraft.

- **Port and token:** only with `--control PORT`, and only when `FILMCRAFT_CONTROL_TOKEN` (64 hex characters) is in the app's environment:
  every request carries it as a top-level `token`. `craft.py filmcraft launch` makes a fresh token, passes it in the environment only, and keeps
  it in `~/.cache/craftapps/filmcraft-<port>.token` (mode 600) for later calls. An app the person started from the Dock has no port; one they
  started with their own token can be reached by exporting that token as `FILMCRAFT_CONTROL_TOKEN` before calling `craft.py`.
- **Focus:** started with `--control` it opens behind the person's windows and never takes the keyboard; screenshots and UI requests bring the
  window forward without focusing it. No file roots: it reads and writes any path.
- **One project per window.** `status` → `document` is the project's path (or name while unsaved), `sequence` the active sequence's id.
  Creating or opening a project replaces the one on screen.
- **Grouping:** no batch on the channel. `c.batch` and `c.seq` run steps one by one and undo them if one fails. Every command is its own undo
  step; `history.list` lists them.
- **Surface:** `craft.py filmcraft families`. Sweep of 0.20.1: 718 commands, 551 run or refuse with a stated reason on the Demo
  Project, 167 skipped (files, playback, recording, downloads, native file panels), none hung. 19 open a dialog when called without params.
- **Isolation:** `FILMCRAFT_DATA_DIR` holds preferences, auto-save, crash recovery, presets, the media cache and logs, so `launch --isolated`
  touches nothing of the person's. A fresh data directory starts on the built-in Demo Project.

## How a project works

`project.inspect` gives the bin tree (`root.children`: bins with `children`, items with `item` id, `type` Movie | Audio | Still Image |
Image Sequence | Sequence | Graphic | Synthetic, `duration`), `activeSequence`, `dirty` and `path`. `sequence.inspect` gives the active sequence:
`settings` (size, `frame_rate {num, den}`, sample rate), `video` and `audio` tracks, each with `items` (clips: `clip` id, `item`, `start`, `end`,
`durationFrames`, `sourceIn/Out`, `speed`, `gainDb`, `link`, `effects` with their parameters) and `transitions`, then `markers`, `selection` and
`playhead`. `craft.py filmcraft tree` prints both.

- **Time** is in ticks: **254,016,000,000 per second**. Replies are ticks: divide. Timeline commands (`timeline.place`, `playhead.set`,
  `file.exportFrame`…) also take `{"seconds": 2.5}`, `{"frame": 60}` or `{"timecode": "00:00:02:12"}` where the doc says so, but
  **`graphics.newText` and `markers.add` silently ignore that object and use 0** (tested): give them ticks. Read the result back.
- **Tracks** are `"V1"`, `"A2"` or ids; `graphics.newText` takes a 0-based `track` index instead (1 = V2). Naming a track that doesn't exist is
  an error, never another track.
- **Targets:** commands that act on the selection also take `clips` / `clip` (timeline clips) or `items` / `item` (project items), and then
  ignore the selection. Without either they refuse with "not available right now" / "no clips selected".
- **Placing:** `timeline.place {item, track, time, duration?}` puts one item; `{items: [...]}` puts several back to back but takes no
  `duration`. Clips snap to the frame grid. Stills come in at 5 s and **at their own pixel size**: `clip.fillFrame` / `clip.fitToFrame
  {clips}` scale them to the sequence. An image sequence plays at 29.97 fps whatever the sequence rate.
- **Linked clips:** a movie places picture and sound as linked clips; with Linked Selection on (the default) moves, trims and deletes take the
  partner along. Pass `linked: false` to act on one.
- **Transitions:** `sequence.applyVideoTransition {clip, effect, frames, edge: "in"|"out"}` (and `applyAudioTransition`): on a clip's `in`
  edge between two clips it is a centred dissolve across the cut; on the first or last clip it is a fade from or to nothing. `effects.list
  {kind: "VideoTransition"}` lists ids (`cross_dissolve`, `dip_to_black`, `film_dissolve`…).
- **Effects:** `effects.apply {clips, effect}`, then `effects.setParam {clip, effect, param, value, time?}`; every clip already has `motion`,
  `opacity`, `time_remap` (video) or `volume`, `channel_volume`, `panner` (audio). Titles are Graphic clips: `graphics.newText`, `graphics.set
  {clip, layer, props}`, `graphics.setText`.

## Whole-task recipe (tested)

A 10.6 s promo at 720p24 from three stills and a short image sequence: cuts with dissolves, a fade in and out, a title, a music bed at −6 dB
with a fade-out, a marker, a saved project, an H.264 movie and stills to check.

```python
c = Craft("filmcraft")
TICKS = 254_016_000_000                # per second
print(c.state())                     # file.newProject replaces the open project WITHOUT asking: save first if `dirty`
c.run("file.newProject", {"name": "Promo"})
c.run("file.newSequence", {"name": "Promo 720p", "width": 1280, "height": 720, "fps": 24})        # becomes the active sequence
red, green, blue, bed = c.run("file.import", {"paths": ["/abs/media/shot_red.png", "/abs/media/shot_green.png",
                                                         "/abs/media/shot_blue.png", "/abs/media/bed.wav"]})["items"]
sweep = c.run("file.importImageSequence", {"path": "/abs/media/seq/sweep_0000.png"})["items"][0]  # the first frame names the sequence

def end():                            # the end of what is on V1, in ticks: place the next clip flush against it
    items = c.run("sequence.inspect")["video"][0]["items"]
    return items[-1]["end"] if items else 0
clips = []
for item, dur in ((red, 3), (sweep, None), (green, 3), (blue, 3)):
    p = {"item": item, "track": "V1", "time": end()}
    if dur:
        p["duration"] = {"seconds": dur}
    clips += c.run("timeline.place", p)["clips"]
c.run("clip.fillFrame", {"clips": clips})                         # 640×360 stills → 200 % to fill 1280×720
for cl in clips[1:]:
    c.run("sequence.applyVideoTransition", {"clip": cl, "effect": "cross_dissolve", "frames": 12, "edge": "in"})
c.run("sequence.applyVideoTransition", {"clip": clips[0], "effect": "dip_to_black", "frames": 12, "edge": "in"})
c.run("sequence.applyVideoTransition", {"clip": clips[-1], "effect": "dip_to_black", "frames": 12, "edge": "out"})
title = c.run("graphics.newText", {"text": "Field Notes", "size": 96, "track": 1, "time": int(0.5 * TICKS), "seconds": 2.5,
                                   "position": [640, 380]})["clip"]                 # track 1 = V2
c.run("graphics.set", {"clip": title, "layer": 0, "props": {"font_style": "Bold", "align": "center", "fill_color": "#ffcc00", "shadow": True}})
for edge in ("in", "out"):
    c.run("sequence.applyVideoTransition", {"clip": title, "effect": "cross_dissolve", "frames": 8, "edge": edge})
music = c.run("timeline.place", {"item": bed, "track": "A1", "time": 0, "duration": c.run("sequence.inspect")["duration"]})["clips"][0]
c.run("clip.audioGain", {"clips": [music], "mode": "set", "db": -6})
c.run("sequence.applyAudioTransition", {"clip": music, "effect": "constant_power", "frames": 36, "edge": "out"})
c.run("markers.add", {"target": "program", "time": int(4.583 * TICKS), "name": "Sweep ends", "color": "Rose"})
os.makedirs("/abs/out", exist_ok=True)                            # saves don't make folders (exports do)
c.save("/abs/out/promo.fcproj")                                   # file.saveAs
print(c.export("/abs/out/promo.mp4", format="h264"))              # file.exportMedia, waits; makes the folder; {result: {frames, bytes}}
c.export("/abs/out/promo.wav", format="wav")                      # the mix alone, to measure
for s in (1.5, 3.8, 4.583, 6, 9.5):
    c.render(f"/abs/out/frame_{s}.png", time_s=s)                 # file.exportFrame of the Program at that time, 1280×720
```

Checked on the frames: the bold yellow title with its shadow over the red still filling the frame at 1.5 s, the yellow bar sweeping at
3.8 s, green and the sweep half-dissolved at the cut (4.58 s), green at 6 s, blue at 9.5 s; on the movie, re-imported (`file.import`, 10.58 s, 254 frames)
with a frame taken from it (`file.exportFrame {target: "source", item}`); and on the WAV, measured in 0.5 s windows with Python's `wave`:
the bed 6 dB under its source level throughout, falling over the last 1.5 s. Export of 254 frames took 1.5 s.

**Amending** (tested): `c.open("/abs/out/promo.fcproj")` (refused while the open project has unsaved changes: see Pitfalls), change it,
`c.save` to a new name. Re-opening keeps effects, transitions, gain and markers. `clip.speedDuration {clips, speed: 50}` slows a clip; without
`ripple: true` it keeps its length where the next clip blocks it.

## Driving the GUI

```bash
craft.py filmcraft call ui.elements '{"prefix": "tools."}'          # every on-screen control: stable id, label, rect (window points)
craft.py filmcraft call ui.click '{"id": "tools.Razor"}'            # click by id (or {x, y}); ui.drag {from, to}, ui.key {key: "Cmd+K"}, ui.type
craft.py filmcraft call ui.timeline.locate '{"clip": 15}'           # where a clip (or its edge) is on screen, to click or drag it
craft.py filmcraft call ui.menu.invoke '{"command": "clip.speedDuration"}'   # as the menu: opens the dialog (with a clip selected)
craft.py filmcraft dialog                                           # ui.inspect → ui.clip_dialog: its command, params and info
craft.py filmcraft dialog set '{"speed": 50}'                       # ui.set {clipDialog} (Edit/Clip dialogs) or {menuDialog}
craft.py filmcraft dialog ok | cancel                               # clicks <dialog>.ok / .cancel
craft.py filmcraft shot win.png                                     # ui.screenshot {path, panel?}: the window or one panel
```

Tested: the Razor picked with `ui.click {id: "tools.Razor"}`, the green clip found with `ui.timeline.locate` (the point to click) and
`ui.timeline.hit` (what is under a point: clip, edge, time, track), then clicked: one cut at the frame under the pointer, one undo step
("Razor"). Speed/Duration opened from the menu with a clip selected, `speed` set through `dialog set`, OK clicked: one undo step. A
gesture's reply comes once the UI has applied it.

`ui.inspect` → `ui` holds each panel's and dialog's state (`tool`, `workspace`, `focused`, `timeline`, `program`, `export`, every
`*_dialog`); `ui.set` changes it (`tool`, `workspace`, `timeline: {pps, scroll, fit}`, `program: {zoom, guides…}`, `export`). Panels dock and
float with `window.dockPanel` / `window.floatPanel`. Never `ui.playback {action: "play"}` in an automated run: it plays sound.

## Command families

| Family | What |
|---|---|
| `file` (57), `project` (40) | new, open, save (as, copy, template), recover; import media, image sequences, AAF; export media, frames, EDL/XML/FCPXML/OTIO/AAF/OMF; bins, search bins, project panel views |
| `sequence` (51), `timeline` (57) | sequences and their settings, tracks, add edit, transitions, render previews, nest; place, move, select, razor, lift/extract, delete, link, snap |
| `clip` (57), `trim` (24), `edit` (39) | speed/duration, frame hold, fit/fill frame, audio gain, scene detection, multicam, replace; ripple/roll/slip/slide trims; undo, copy/paste (attributes), ripple delete |
| `effects` (16), `lumetri` (8), `lut` (4), `masks` (12), `presets` (8) | apply, set and keyframe parameters, transitions; colour grading, LUTs, Apply Match; masks; effect presets |
| `graphics` (83), `captions` (23), `transcript` (14), `tts` (7) | Essential Graphics titles, shapes, templates, rolls; captions and subtitles; speech to text; text to speech |
| `mixer` (20), `clipMixer` (4), `essentialSound` (9), `audio` (5) | track mixer with automation, inserts, sends; clip mixer; dialogue/music repair and ducking; voice-over |
| `markers` (33), `playhead` (14), `source` (7) | markers, In/Out; moving the playhead; the Source monitor |
| `export` (19), `media` (17), `multicam` (35) | export presets and queue, quick export; offline media, relink, proxies; multicam angles and cuts |

`history.list`, `state.inspect`, `events.list`, `jobs.list`, `perf.stats`, `scopes.read` and `metadata.get` help while scripting. Control
methods beyond commands: grep `craft.py filmcraft docs` for `| \`ui.`.

## Headless

`filmcraft-cli` ships separately on macOS (`filmcraft-cli-<version>-macos-universal.zip` in the GitHub release; the `.app` holds only the
desktop app), installed at `~/.local/bin/filmcraft-cli` by `update_craft_cli.py filmcraft`. Its catalogue is the app's, all 718 commands.

```bash
filmcraft-cli --demo --save-as p.fcproj exec file.newBin name=Selects     # a project to work on, from the built-in demo
filmcraft-cli --project p.fcproj --save exec timeline.razor seconds=3.5    # key=value params, JSON when they parse; cuts every track
filmcraft-cli --project p.fcproj --save run script.jsonl                   # lines of {"id": "…", "params": {…}}; stops at the first failure
filmcraft-cli --project p.fcproj inspect sequence --compact                # tracks, items, markers as JSON (ticks: 254016000000 per second)
filmcraft-cli --project p.fcproj render --seconds 2 --out f.png --scale 0.5   # one Program frame
filmcraft-cli --project p.fcproj export out.mp4 --start 1 --end 5 --scale 0.5 # format from the extension; waits for the job
filmcraft-cli probe out.mp4 --compact                                      # codec, size, duration (ticks)
filmcraft-cli commands razor; filmcraft-cli describe timeline.razor        # the catalogue
filmcraft-cli mcp --project p.fcproj                                       # MCP on stdio, in-process: no window
```

All tested on 0.20.1 (checked with `inspect`, `probe`, a rendered frame and a measured WAV). Add `--data-dir DIR` to keep a run away from the
person's export presets.
- **`--save` / `--save-as` write only after `exec` or `run`**: after `inspect` nothing is saved.
- `markers.add` with a top-level `seconds: 2.0` lands at 2 s; it's a `{"seconds"}` object as `time` that falls back to 0 (pitfalls below).
- **MCP exports are jobs.** `command_run {id: "file.exportMedia", params: {path, …}}` returns `{job}` at once; poll `jobs.list` until that job's
  `finished` is true before ending the session, or the export dies with it (an empty or missing file). There is no `jobs.wait`.
- MCP tools: `command_run`, `command_batch`, `sequence_inspect`, `project_inspect`, `media_import`, `render_frame {seconds, max_side}` (returns
  the image inline; it takes no path), plus `ui_*` tools that need the app.
- **No folder confinement:** `mcp` has no `--automation-*-root` options, so it can read and write anywhere. Give it absolute paths in a folder
  made for the job.

`filmcraft-cli --bridge 127.0.0.1:P …` and `mcp --bridge` drive a running app (they need its token): don't use them on the person's app
without asking.

## Teaching fundamentals

As in Premiere: footage goes into the **Project** panel (File > Import, Cmd+I), you look at it in the **Source** monitor and mark In and Out
(I, O), then put it in a **sequence** on the **Timeline** (Insert `,` / Overwrite `.`, or drag); the **Program** monitor shows the sequence.
Cut with the Razor (C) or Add Edit (Cmd+K), trim edges with the Selection tool, Ripple (B) and Roll (N). Effects and transitions come from the
**Effects** panel and are adjusted in **Effect Controls**; titles from the Type tool (T) and Essential Graphics. File > Export > Media (Cmd+M)
renders the sequence. `craft.py filmcraft how WORDS` gives the menu path and shortcut.

## Pitfalls

- **`file.newProject` replaces the open project without asking**, unsaved changes and all (tested; nothing was left in
  `file.recoveryList`). Treat `file.openDemoProject` the same way. Check `status` → `dirty` and save first, and never run them on the person's project without asking.
- **`file.open` with unsaved changes** returns `{"dialog": "openProject"}` and shows a Save Project prompt (`openProject.save`, `.dontSave`,
  `.cancel` in `ui.elements`) that `ui.inspect` → `dialog` doesn't report; `c.open` refuses in that case. Answer it with `ui.click`, or save first.
- **Dialogs live in `ui.inspect` → `ui`** (`clip_dialog`, `color_dialog`, `sequence_settings`…), not in `dialog`. `craft.py filmcraft dialog`
  looks there and at on-screen `<name>.ok/.cancel` buttons.
- **Commands with a dialog open it when called without params** (`clip.audioGain`, `clip.speedDuration`, `sequence.settings`, the render
  commands…; 19 in the sweep). Always pass the params.
- **Native file panels block the whole app.** `graphics.newFromFile` without a `path` (and other import-like calls without one) opens the macOS
  Open panel; until it is closed nothing on the channel answers, `ui.inspect` included. Always pass paths.
- **`graphics.newText` and `markers.add` ignore a `{"seconds"}` time object** and put the title or marker at 0: give ticks.
- **Saves don't create folders** ("No such file or directory"); `file.exportMedia` and `file.exportFrame` do.
- **Stills keep their pixel size** in a larger sequence: `clip.fillFrame` / `clip.fitToFrame`. **Image sequences run at 29.97 fps** whatever
  the sequence's rate, with no setting to change it over the channel; 48 frames last 38 frames of a 24 fps sequence.
- **`timeline.place {items: [...]}` takes no `duration`**; to set lengths, place one at a time at the previous clip's `end`.
- **Never start playback** (`ui.playback`, the transport buttons, `tts.preview`) or voice-over recording (`audio.voiceover.start` opens the
  microphone) in an automated run. `transcript.generate` and `tts.*` may download models.
- **Quitting:** the control method `app.quit` (`craft.py filmcraft call app.quit`) quits at once and keeps unsaved changes in the recovery
  journal (`file.recoveryList`, per the protocol doc); the command `app.quit` asks first (protocol doc; untested). Clear test entries with `file.discardRecovery {id}`.
