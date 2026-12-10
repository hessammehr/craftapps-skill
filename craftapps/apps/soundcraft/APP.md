# SoundCraft

A digital audio workstation in the style of Pro Tools: Edit and Mix windows, tracks with clips and playlists, Shuffle/Slip/Spot/Grid
modes, fades, inserts and sends, busses, aux and VCA tracks, automation, AudioSuite, MIDI and instrument tracks, bounce to WAV, AIFF or
FLAC. Sessions are `.scraft` files with their audio in `Audio Files/` beside them. Imports WAV/BWF, AIFF, FLAC, MP3, Ogg, AAC, ALAC, CAF and
movie audio. Use Pro Tools' vocabulary with the person. Read `SKILL.md` first; this file is what is specific to SoundCraft.

- **Port:** only with `--control`, so `craft.py soundcraft launch`. No auth, no file roots in the app: it reads and writes any path (only
  `soundcraft-cli` takes `--automation-read-root/-write-root`), so `--roots` changes nothing. `launch` adds **`--no-audio`**: no output
  device, so nothing plays through the person's speakers, and `status` shows "no audio engine". Check results by bouncing and measuring.
- **One session per window.** `status` → `document` is the session's path (or name while unsaved). There are no tabs: opening or creating a
  session replaces the one on screen.
- **Grouping:** no batch on the channel. `c.batch` and `c.seq` run steps one by one and undo them if one fails (tested). Every command is its own
  undo step; `engine.history` lists them.
- **Surface:** `craft.py soundcraft families`. Sweep of 0.21.0: 558 commands, 417 run or refuse with a stated reason on a scratch session,
  141 skipped (files, windows, playback, recording, devices), none hung. Commands never open dialogs; `ui.menu.invoke {path}` does.
- **Isolation:** `SOUNDCRAFT_CONFIG_DIR` holds the settings, `Autosave/` and logs, so `launch --isolated` touches nothing of the person's.

## How a session works

`session.inspect {detail: "full"}` (or `craft.py soundcraft tree`) gives everything: `sample_rate`, `tracks` (each with `id`, `name`, `kind`
audio|aux|master|midi|instrument|vca|folder, `format`, `volume_db`, `pan`, `mute`/`solo`, `inserts`, `sends`, `automation`, `clips`), `sources`
(the audio files, `loaded`), `busses`, `markers`, `selection`, `tempo`, `meter` and the undo label. `track.inspect {track}` and
`clip.inspect {clip}` give one.

- **Tracks** are named or numbered: `"Kick"` or `12`. Most commands take `tracks?` and fall back to the selection, as the menus do.
- **Times** are samples (`96000`), `{"seconds": 2.5}`, or strings in any timebase: `"bars_beats:5|1|000"`, `"min_secs:0:12.500"`,
  `"timecode:00:00:10:00"`. Replies give samples: divide by `sample_rate`. Ranges are `start` + `end` (or `length`); left out, the edit selection.
- **Clips** are ids, returned by `file.import_audio` (`imported: [{track, clip, source}]`) and listed per track.
- **Routing:** `mix.new_bus {name}` makes a bus; `track.new {kind: "aux"}` + `track.input {input: bus}` makes its return; `mix.send {track,
  bus, level_db}` feeds it. **Always give `level_db`:** from 0.21 a send made without it is silent (−144 dB; it was 0 dB), and
  without `slot` each call adds another send instead of changing the first (tested on bounces). Plug-ins go in slots 0–9 (`a`–`j`) with `mix.insert {track, slot, plugin, params}`; `engine.plugins` lists the 30
  built-ins with their parameter ids (`eq_7band`, `compressor`, `plate_reverb`, `maximizer`…), and CLAP, VST3 and AU plug-ins load by `clap:`,
  `vst3:` or `au:` id.
- **Automation** values are in the parameter's own unit (dB for volume): `automation.set_point {track, param: "volume", at, value}`, or
  `automation.write_range` for a flat stretch. `track.view {view: "volume"}` shows the lane.
- **AudioSuite** (`audiosuite.process {process, params, clips?}`) renders a new file and swaps it into the clip (`voice` → `voice-norm`): it is
  undoable and leaves the original file alone. `signal_generator` makes a clip from nothing on the selected tracks over the selection.

## Whole-task recipe (tested)

Narration over a music bed: the music ducks under the voice, the voice gets a high-pass and a compressor, fades at both ends, a marker, a
24-bit bounce and a saved session.

```python
c = Craft("soundcraft")
print(c.state())                                        # session.new replaces the open session WITHOUT asking: save or check first
c.run("session.new", {"name": "Episode 12"})
imp = c.run("file.import_audio", {"paths": ["/abs/voice.wav", "/abs/music.wav"]})["imported"]   # one new track per file
vclip, mclip = imp[0]["clip"], imp[1]["clip"]
c.run("track.rename", {"track": imp[0]["track"], "name": "Narration"})
c.run("track.rename", {"track": imp[1]["track"], "name": "Music"})
c.run("edit.move_clips", {"clips": [vclip], "to": {"seconds": 1}})
c.run("mix.insert", {"track": "Narration", "plugin": "eq_7band", "params": {"hpf_on": 1, "hpf_freq": 120}})
c.run("mix.insert", {"track": "Narration", "slot": 1, "plugin": "compressor", "params": {"threshold": -20, "ratio": 3}})
c.run("mix.volume", {"tracks": ["Music"], "db": -6})
for t, db in ((0.8, -6), (1.0, -18), (7.0, -18), (7.3, -6)):      # duck the bed while the voice plays (1–7 s)
    c.run("automation.set_point", {"track": "Music", "param": "volume", "at": {"seconds": t}, "value": db})
c.run("edit.fades_create", {"clip": mclip, "side": "in", "length": 24000})    # samples: 0.5 s at 48 kHz
c.run("edit.fades_create", {"clip": mclip, "side": "out", "length": 48000})
c.run("markers.add", {"name": "Narration in", "at": {"seconds": 1}})
c.run("track.view", {"tracks": ["Music"], "view": "volume"})
x0, _, x1, _ = c.call("ui.inspect")["edit_layout"]["timeline"]      # view.zoom_fit fits ~31 s whatever the length: set the zoom
c.run("view.zoom_set", {"samples_per_px": c.inspect()["length_samples"] / (x1 - x0 - 40)})
c.save("/abs/out/Episode 12.scraft")                    # writes Audio Files/ beside it
print(c.export("/abs/out/Episode 12.wav", bit_depth=24))   # file.bounce_mix → {seconds, peak_db, true_peak_db, lufs}; the folder must exist
c.render("/abs/out/edit.png")
```

Checked on the render (the narration clip at 1 s, the ducking curve on the music's volume lane, both fades, the marker) and on the bounce,
measured in 0.5 s windows: the bed fading in at −29 and −27 dB RMS, the ducked gaps between phrases at −37 dB with the voice's 60 Hz rumble gone, the voice
phrases at −22 dB, then the fade-out. Measure a bounce with Python's `wave` module, or read the reply's `peak_db` and `lufs`.

**Amending** (tested): `session.open {path}` (reply `missing` lists media it couldn't find), change it, then `c.save` to a new name
(`Episode 12 v2.scraft`).

**AAF from a video editor** (0.21, tested with an AAF from FilmCraft, on a render and a bounce): `p = c.run("file.preview_aaf", {"path":
aaf, "media_dir": folder})`, then `c.run("file.import_aaf", {"plan": p["plan"], "media_dir": folder, "selected": [0, 1]})` makes one new
track per selected source track, clips in place with their handles, as one undo step. `media_dir` is the folder that holds the AAF's WAV
files (matched by name), not a destination: the files are copied into `Audio Files/` at the next save. `selected` is required (indices
from `p["tracks"]`). Only AAFs that link to **mono** WAVs work: a stereo source fails with "Physical channel selection / split stereo
unsupported" (FilmCraft's `breakoutToMono` does not help: export mono sources) and embedded audio with "Embedded essence unsupported".
Clip gain, fades, automation and plug-ins don't come across. `composition` could not be used (every value: "Choose exactly one composition by MobID: []"):
leave it out. Headless, `run --cmd` can't pass the plan on: use the MCP server or the live app. In the GUI it is File > Import > Session
Data…; `window.import_aaf {path, media_dir}` opens that window with both fields filled (its doc says `{}`), then click Analyze AAF and Import. Also tested: a reverb on a bus (`mix.new_bus`, an aux return with `plate_reverb` at `mix: 100`, `mix.send`),
`audiosuite.process {process: "normalize", clips, params: {level: -1}}`, and `file.bounce_stems {dir}`, which writes `<session> - <track>.wav`
for each audio track (no stem for aux returns).

## Driving the GUI

```bash
craft.py soundcraft call ui.menu.invoke '{"path": "Track > New..."}'   # as clicking the menu: opens its dialog
craft.py soundcraft dialog                                             # the open dialog's name (ui.inspect → dialog), e.g. "new_tracks"
craft.py soundcraft call ui.click '{"x": 1070, "y": 414, "count": 2}'  # window points, from a shot (1:1 with ui.inspect → window_size)
craft.py soundcraft call ui.key '{"key": "A", "cmd": true}'; craft.py soundcraft call ui.text '{"text": "Narration"}'
craft.py soundcraft dialog ok | cancel                                 # Enter / Escape
craft.py soundcraft call ui.set '{"window": "Mix"}'                    # or window.mix / window.edit
```

Tested: New Tracks opened from the menu, the name field double-clicked, selected and typed over, Create clicked: one track, one undo step. A
gesture's reply comes once the UI has applied it, so the next call sees the result. `ui.inspect` → `edit_layout` has the timeline rectangle and
every track row's rectangle, for clicking on tracks and clips. Panels dock and float with `ui.dock` (see the protocol doc).

- **`ui.drag` does not drag in 0.21.0** (tested with the Selector and Grabber on the timeline and on a Mix fader and pan knob, window in
  front): it replies `{}` and acts as one click at the start point. There is no press/release method. Use commands instead
  (`edit.select`, `edit.move_clips`, `mix.volume`, `automation.set_point`).
- **Utility windows are not dialogs:** Preferences, Import Session Data (AAF) and the other `window.*` / `setup.*` windows cover the Edit
  window in a shot while `dialog` stays null. `ui.inspect` → `ui.show_*` lists most of them; close with `ui.set {"show_preferences": false}`
  or by clicking their Cancel or ×. Escape does not close the AAF window, and calling `window.import_aaf` again reopens it.
- **Language:** `ui.language {language: "en"|"pt-BR"}` and `ui.sends_default {level: "-inf"|"0"}` take these parameters though their docs
  say `{}`. In Portuguese the menu paths for `ui.menu.invoke`, command labels and dialog names stay English, but buttons move: take a new
  shot before clicking. `ui.sends_default` sets the GUI preference only: `mix.send` without `level_db` stays silent either way (tested).

## Command families

| Family | What |
|---|---|
| `session` (11), `file` (19), `video` (3) | new, open, save (as, copy, template), revert; import audio/MIDI/video/AAF/session data, bounce mix and stems, export MIDI, MusicXML, clips; `video.list` (movies, `file_found`) |
| `track` (66) | new (audio, aux, master, MIDI, instrument, VCA, folder), rename, route, group, playlists, freeze, commit, bounce, presets |
| `clip` (33), `edit` (94) | clip gain, loop, lock, rename, effects; selections, cut/copy/paste, separate, heal, trim, fades, strip silence, nudge, modes, tools |
| `mix` (29), `automation` (10) | volume, pan, mute, solo, inserts, sends, busses, instruments, sampler; breakpoints, ranges, thin, coalesce |
| `event` (35), `midi` (6) | tempo and meter maps, ramps, Beat Detective, time ops; MIDI notes, quantize, transpose, step input |
| `audiosuite` (1), `markers` (6), `transport` (13) | offline processing; memory locations; play, stop, locate, record |
| `view` (99), `window` (59), `options` (35), `setup` (20) | zoom, rulers, columns; windows and panels; preferences-like toggles; session, I/O, devices |

`engine.history`, `engine.plugins`, `engine.commands {filter}` and `session.format_time {at, format}` help while scripting. Control methods
beyond commands (`ui.click`, `ui.scroll`, `ui.zoom`, `ui.screenshot`, `ui.dock`): grep `craft.py soundcraft docs`. Those online docs
describe a later build than 0.21.0 (an agents channel, `mcp --headless`, `--when-closed`: none of them exist in 0.21.0), so check
`soundcraft-cli <sub> --help` and the running app before relying on them.

## Headless

`soundcraft-cli` ships separately on macOS (`soundcraft-cli-<ver>-macos-universal.zip` in the GitHub release), installed at
`~/.local/bin/soundcraft-cli` by `update_craft_cli.py soundcraft`. No window and no audio device. Its catalogue is the app's minus the 73
window-only commands (`window.*`, `ui.*`, two `view.*` panels, `app.quit`). **Built-in guides:** none beyond `--help` on each subcommand and
the MCP server's `instructions` (no `skill` subcommand, no prompts; resources `soundcraft://session` and `soundcraft://commands`).

```bash
soundcraft-cli run --demo --cmd 'mix.volume={"tracks":["Kick"],"db":-6}' --bounce out.wav --start 10 --end 16   # load, edit, bounce
soundcraft-cli script job.txt --demo --bounce s.wav --start 10 --end 16 --save s.scraft   # one `ID JSON` per line; # comments
soundcraft-cli info s.scraft; soundcraft-cli info out.wav                  # session summary (text); audio format (JSON)
soundcraft-cli convert in.wav out.wav --bit-depth 16 --rate 44100 --normalize   # normalize: peak to -0.1 dBFS
soundcraft-cli commands --json; soundcraft-cli describe mix.volume         # the catalogue; one command
soundcraft-cli mcp --automation-read-root DIR --automation-write-root DIR  # MCP on stdio, confined to those folders
```

All tested on 0.21.0 (bounces measured). Each `run`/`script` prints one JSON line per command, then the bounce's peak, true peak and LUFS.
A failing command stops the run before the bounce and save (`script --keep-going` carries on and still exits 1). `--save` replaces an
existing file, but saving over the `--in` session (or `convert` onto its input) needs `--in-place`. `run --in S.scraft --inspect --compact`
prints the session as JSON.
- **Give the bounce both `--start` and `--end`.** Without `--start` it starts at the session's cursor (9.23 s in the demo), so `--end 6`
  alone gave a 3.2 s file of the wrong part. Without either, the whole session.
- **MCP `bounce_mix {path, start, end}`: a bare number is samples**, so `start: 10` means sample 10. Pass time strings (`"0:10"`).
- MCP tools: `new_session {template: "demo"}`, `open_session`, `list_commands {filter}`, `execute {command, params}`, `batch {calls,
  keep_going}` (stops at the first error and keeps what ran), `import_audio {path, track, at}`, `bounce_mix`, `save_session {path, replace}`
  (refuses to overwrite without `replace: true`), `inspect_session`, `parity`. Reads and writes outside the roots are refused ("automation
  path rejected"). `screenshot`, `ui_inspect`, `ui_set`, `menu_invoke`, `click`, `drag`, `key` answer only over `--connect`.

`soundcraft-cli app --port P …` and `mcp --connect P` drive a running app (tested on an isolated instance; no token): don't use them on
the person's app without asking. In 0.21.0 `mcp` without `--connect` is always headless.

## Teaching fundamentals

Two main windows, as in Pro Tools: **Edit** (tracks as lanes of clips on a timeline, Cmd+= toggles) and **Mix** (channel strips with inserts,
sends, fader and pan). The edit modes (Shuffle, Slip, Spot, Grid) at the top left decide how clips move; the Smart tool trims, selects or grabs
by where you point in a clip. Teach first: import (File > Import > Audio), select a range with the Selector and use Edit commands on it, fades
(Cmd+F), inserts and sends in the Mix window, automation by drawing on the volume lane, then File > Bounce Mix. `craft.py soundcraft how WORDS`
gives the menu path and shortcut.

## Pitfalls

- **`session.new`, `session.open`, `session.close` and `app.quit` discard unsaved changes without asking** (tested). Before any of them, check
  `status` → `dirty` and save to a new name, and never run them on the person's session without asking.
- **Bounces and saves don't create folders:** `file.bounce_mix` to a missing folder fails with "No such file or directory". Make it first.
- **The session file name isn't checked:** `session.save_as` writes JSON under whatever extension it's given. Use `.scraft`, which the Open
  dialog looks for.
- **`status` text sticks:** `ui.inspect` → `status` (and the status bar) keeps the last message, even an old error, after later commands
  succeed. Read each command's reply instead.
- **AudioSuite replaces the clip's audio** with a newly rendered file (`voice` → `voice-norm`); the original file stays on disk and one undo
  restores the clip.
- **`event.tempo {}` and `event.tempo_constant {}` report "invalid tempo NaN"** rather than naming the missing `bpm`.
- **Never arm tracks, enable input monitoring or record** in an automated run: it opens the microphone. `--no-audio` turns off output only.
