#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Send every command of an app's catalogue to a scratch document in an ISOLATED instance and classify the replies.

  sweep.py APP OUT.json [--port P] [--token-file F] [--log F]

Run it against `craft.py APP launch --isolated` only: it really runs the commands. Commands with effects outside the
document (quit, files, browser, preferences, windows) are skipped. Use it after an app update or when adding an app, to
see what is reachable and whether refusals explain themselves. Classes: ok, asks_params (refused, naming what it needs),
needs_context (refused: needs a selection, a tool, an object), opened_dialog, other_error, timeout, skipped.
"""
import collections
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from craft import Craft, CraftError  # noqa: E402

SKIP = re.compile(r"quit|exit|close|crash|^help\.|discord|website|github|update|print|reveal|send_to|easyprint|slicer|install|plugin"
                  r"|^prefs|^settings|shortcut|workspace|recover|^script\.|^file\.|^doc\.|^app\.|import|export|load|save|open|place|relink"
                  r"|^ui\.|^window\.|^diagnostics|^engine\.|agent|language|purge|^links\.|^library\.|^book\.|render\.|^data\.|droplet|automate|^actions\.|^addon\.|folder"
                  r"|readAloud|researcher|fullScreen|newWindow|^show\.|addToDictionary")
# per app: commands that pick or write files through a native panel the channel can't close, or reshape the window
APP_SKIP = {
    "pdfcraft": re.compile(r"^create\.(file|multiple|multiple_separate|images|clipboard)$|attach$|^edit\.image$|^page\.(insert|extract|split|combine)$|merge_data"
                           r"|recognize_batch|^view\.(full_screen|full_screen_with_menu_bar|toggle_interface|read_mode|split)$|^ocr\.correct$|summarize|^a11y\.report$|^optimize\.|^sign\.(digital|certify)"),
    # never record, arm or monitor inputs (it opens the microphone), nor start playback or change audio and MIDI devices
    "soundcraft": re.compile(r"record|input_monitor|^transport\.(play|toggle|pause|half_speed|play_selection)$|^edit\.play_timeline$"
                             r"|^setup\.(hardware|playback_engine|peripherals|disk_allocation|midi_)|^session\.(new|revert)$"),
    # nor record (voice-over opens the microphone), play sound (TTS previews), download models or voices, or write proxies and caches;
    # without a path these open a native file panel, which blocks the app until it is closed by hand
    "filmcraft": re.compile(r"record|voiceover|^tts\.(preview|render|create|edit|downloadVoices)$|^transcript\.(generate|downloadModel)$"
                            r"|^sequence\.transcribe$|^trim\.playAround$|Proxies$|ingestSettings|^mediaCache\.clean$|presetThumbnails|systemReport"
                            r"|^graphics\.newFromFile$|^lumetri\.set(InputLut|Look)$|^media\.(autoRelink|search|reconnectFullRes)$|^edit\.pasteMedia$"),
    # nor play previews (sound), download or remove tracking models, start effect helpers, write renders or Content-Aware Fill footage,
    # run ScriptUI panels, or open the Home screen's templates and tutorials; nor build VR environments: in 0.24.1, after a sweep's worth
    # of edits, comp.vr.createEnvironment {} took the app from 1.5 GB to 51 GB in about 10 s (scopes.analyze is skipped too, to be safe)
    # nor move, pop out or restyle windows (SolidCraft 0.49.1 tab.window.*, tab.view.pop_out)
    "solidcraft": re.compile(r"^tab\.window\.|^tab\.view\.pop_out$"),
    "effectcraft": re.compile(r"^comp\.vr\.(createEnvironment|extractCubemap)$|^scopes\.analyze$|^playback\.|^(roto|face)\.model\.(select|remove)$|^effect\.helpers\.scan$|^renderQueue\.(add|render|setOutput|setOverflowFolders)$"
                              r"|^contentFill\.|^scriptui\.|^templates\.|^learn\.|^storage\.|^cache\.|^journal\.|^mediaBrowser\.|PresetsFolderPath$"),
}
PARAMS = re.compile(r"missing|must |invalid param|required|expected|needs? a|give |unknown param|is not a|not a valid", re.I)
CONTEXT = re.compile(r"not available|no selection|nothing selected|select |no document|no active|requires|while |no such|not found|no object|no layer|there is no|isn't|none |empty|only ", re.I)
SEEDS = {
    "deckcraft": [("file.new", {}), ("slide.new", {"layout": "titleAndContent", "title": "sweep", "body": "one\ntwo"}), ("shape.insert", {"preset": "rect", "rect": [100, 300, 200, 120], "text": "x"})],
    "vectorcraft": [("file.new", {"width": 400, "height": 300, "units": "Points"}), ("shape.rectangle", {"x": 40, "y": 40, "width": 100, "height": 80})],
    "photocraft": [("file.new", {"width": 400, "height": 300, "name": "sweep"}), ("select.rect", {"x": 50, "y": 50, "width": 100, "height": 80})],
    "designcraft": [("file.new", {"preset": "A4"}), ("frame.create", {"rect": [40, 40, 300, 300], "content": "text"})],
    "soundcraft": [("session.new", {"name": "sweep"}), ("track.new", {"format": "mono", "name": "Tone"}),
                   ("edit.select", {"tracks": ["Tone"], "start": 0, "end": {"seconds": 2}}), ("audiosuite.process", {"process": "signal_generator"}),
                   ("edit.select", {"tracks": ["Tone"], "start": {"seconds": 0.5}, "end": {"seconds": 1}})],
    "pdfcraft": [("create.blank", {})],  # runs commands by id only: a blank page to act on
    "effectcraft": [("comp.new", {"name": "sweep", "width": 640, "height": 360, "frameRate": 24, "duration": 3}), ("layer.newSolid", {"name": "BG", "color": "#336699"}),
                    ("layer.newText", {"text": "Sweep", "name": "T", "size": 60}), ("layer.select", {"layers": ["T"]})],
    "filmcraft": [("file.openDemoProject", {}), ("timeline.select", {"clips": [29]})],  # the built-in demo: synthetic footage, no files
    "wordcraft": [("file.new", {}), ("text.insert", {"text": "Sweep text\nSecond paragraph", "paragraphs": True}), ("select.text", {"text": "Sweep"})],
    "solidcraft": [("file.new", {}), ("sketch.create", {"plane": "XY"}), ("sketch.rectangle.two_point", {"p0": [0, 0], "p1": [40, 30]}), ("sketch.finish", {}), ("solid.extrude", {"distance": 20})],
}


def main():
    a = sys.argv[1:]
    app, out = a[0], a[1]
    port = int(a[a.index("--port") + 1]) if "--port" in a else None
    tf = a[a.index("--token-file") + 1] if "--token-file" in a else None
    log = open(a[a.index("--log") + 1], "a", buffering=1) if "--log" in a else None  # each id before it is sent: names the culprit if the app hangs or blows up
    c = Craft(app, port=port, timeout=45, token_file=tf)
    cmds = c.commands()

    def seed():
        for cmd, p in SEEDS[app]:
            c.run(cmd, p, check=False)

    seed()
    res, fails = {}, 0
    for i, x in enumerate(cmds):
        cid = x["id"]
        if SKIP.search(cid) or (app in APP_SKIP and APP_SKIP[app].search(cid)):
            res[cid] = {"class": "skipped"}
            continue
        if i % 40 == 0 and not c.state().get("document"):
            seed()
        if log:
            log.write(f"{time.strftime('%H:%M:%S')}.{int(time.time() * 1000) % 1000:03d} {cid}\n")
        t0 = time.time()
        try:
            r = c.run(cid, {}, check=False)
            fails = 0
        except CraftError as e:
            res[cid] = {"class": "timeout", "error": str(e)[:200]}
            fails += 1
            if fails >= 3:
                print("stopping: the app stopped answering", file=sys.stderr)
                break
            continue
        err = r.get("error") if isinstance(r, dict) and r.get("ok") is False else None
        kind = "ok" if err is None else "asks_params" if PARAMS.search(err) else "needs_context" if CONTEXT.search(err) else "other_error"
        res[cid] = {"class": kind, "ms": int((time.time() - t0) * 1000), **({"error": err[:240]} if err else {})}
        try:
            if c.state().get("dialog"):
                res[cid]["class"] = "opened_dialog"
                c.adapter.dialog_cancel(c)
        except (CraftError, RuntimeError):
            pass
    Path(out).write_text(json.dumps(res, indent=0))
    cnt = collections.Counter(v["class"] for v in res.values())
    print(app, dict(cnt), "of", len(cmds), "documented params:", sum(bool(x.get("params")) for x in cmds))


if __name__ == "__main__":
    main()
