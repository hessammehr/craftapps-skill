# Control protocol (summary; `craft.py vectorcraft docs` fetches the full text)

Transport: TCP `127.0.0.1:<port>` (`--control <port>` at launch; here 12345). One JSON object per line:
`{"id": 1, "method": "...", "params": {...}}` → `{"id": 1, "ok": true, "result": ...}` or `{"ok": false, "error": "..."}`.
Not HTTP. A malformed line (no string `method`, not JSON) gets an error and the connection is **closed**:
reconnect (`Craft` does). At most 16 connections. An idle connection closes after 30 s (0.25). A request unanswered
after 60 s errors with `timeout: … will not run` (safe to retry) or `… still running` (check before retrying).

**Authentication (from 0.25):** the first line on every connection, within 10 s, is
`{"id": "auth", "method": "auth", "params": {"token": "<64 hex digits>"}}` → `{"ok": true, "result": {"authenticated": true}}`;
anything else answers `authentication required`. The token is in the file given as `--control-token-file FILE` (the app
creates it; `craft.py vectorcraft launch` passes one and reads it back), or `VECTORCRAFT_CONTROL_TOKEN`; without either the
app makes one up and prints it on its standard output only.

## Methods

| Method | Params | Notes |
|---|---|---|
| `engine.execute` | `{command, params}` | run any of 1,685 commands (`engine.commands`). Unknown param keys are refused before running, with a "did you mean". (`command` is an accepted alias method.) |
| `engine.commands` | – | catalogue: id, label, menu, shortcut, `params` doc, enabled |
| `document.inspect` | `{depth?, childLimit?, ids?, kind?, limit?, offset?}` | artboards, layer tree (id, kind, name, bounds, fill, stroke, strokeWidth, opacity, text…), selection, key object, history |
| `ui.inspect` | – | tool, toolOptions, documents `[{title, dirty}]`, activeDocument, `dialogs` (open dialogs `[{id, key, parent, fields}]`, top one last; before 0.25 one in `ui.dialog`), `fileDialog`, `background` jobs, `ui.status`, canvas rect |
| `ui.menu.list` / `ui.menu.invoke` | `{command, params}` | menu tree (path, label, shortcut, command, params) / invoke an item |
| `ui.contextMenu.list` | – | right-click menu for the current selection |
| `ui.tool.list` / `ui.tool.select` | `{tool}` | toolbar groups / pick a tool |
| `ui.pointer` | `{events: [{kind: down\|drag\|up\|move\|doubleclick, x, y, space?: "doc"\|"screen", mods?}]}` | drive the active tool like the mouse (document coordinates by default) |
| `ui.key` / `ui.text` | `{key, shift?, alt?, cmd?}` / `{text}` | synthetic keyboard |
| `ui.click` / `ui.drag` / `ui.move` / `ui.wheel` | screen points | raw UI input (panels, buttons); budgets: ≤256 drag steps, ≤1,024 queued events |
| `ui.set` | `{rulers?, outline?, grid?, smartGuides?, boundingBox?, panel?, …}` | view toggles |
| `ui.dialog.set` / `.confirm` / `.cancel` | `{field, value}` or `{fields: [{field, value}], action?: "confirm"\|"cancel"}` | fill/submit/close the top dialog (fields from `ui.inspect`); one unknown field refuses the whole call |
| `ui.screenshot` | `{path?, data?}` | window PNG (needs a visible frame: fails with the screen locked) |
| `ui.render` | `{path?, scale?, artboard?, data?}` | headless artboard PNG, white background, no UI |
| `app.open` | `{path}` | open any readable format → `{index, title, format, warnings, …}` |
| `app.save` / `app.export` / `app.quit` | `{path?…}` | host-level save/export (same options as `document.export`); quit asks about unsaved docs |

## Commands worth knowing by family (`craft.py vectorcraft find <family>`)

`file.*` (new, place, close, export dialogs) · `document.*` (open, save, export, exportPdf, find, node, json,
activate, setup) · `shape.*` · `path.*` (create, setAnchors, moveAnchors, join, …) · `text.*` / `type.*` ·
`paint.*` · `stroke.*` · `object.*` (move, scale, rotate, align, group, arrange, pathfinder, clippingMask,
compoundPath, blend, setProps) · `select.*` · `layer.*` · `artboard.*` · `effect.*` / `appearance.*` ·
`swatch.*` · `symbol.*` · `edit.*` (undo, redo, undoGroup.begin/end, copy, paste*, clear) · `view.*` ·
`window.panel` · `tool.options` · `ui.paramDialog` · `command.batch`.

## Dialogs (for "show me" and for options a command opens)

- Open: `tool.options {tool}` (selection → Move; rotate/scale/reflect/shear; artboard → Artboard Options),
  `ui.paramDialog {command, label?, params}` (any command), `effect.dialog {effect, index?}`, the `ui.*Dialog`
  and `ui.*Options` commands (`craft.py vectorcraft find dialog`).
- Read: `ui.inspect` → `dialogs = [{id, key, parent, fields}]`, the top one last (`craft.py vectorcraft dialog`). Set:
  `ui.dialog.set`. Apply: `ui.dialog.confirm`. Abandon: `ui.dialog.cancel`.
- Saves/closes of modified documents open a `saveChanges` dialog (`{"pending": "saveChanges"}`, listed with key null):
  `ui.dialog.confirm` saves; `ui.dialog.set {fields: [{field: "choice", value: "dontSave"}], action: "confirm"}` discards;
  cancel aborts. While several documents wait, `{field: "applyToAll", value: true}` answers for all (the field is refused otherwise).
- Anything needing a file without `path` opens a native picker for the human and returns `"cancelled"`.

## Closing a document you created (scratch work)

```python
vc.run("document.activate", {"index": i}); vc.run("document.setSaved", {"saved": True})   # 0.25: nothing left to ask about
r = vc.run("file.close", check=False)
if isinstance(r, dict) and r.get("pending") == "saveChanges":   # without setSaved
    vc.call("ui.dialog.set", {"fields": [{"field": "choice", "value": "dontSave"}], "action": "confirm"})
```
Only for documents you made or opened yourself, and only when nothing in them needs keeping.

## Headless alternative

`vectorcraft-cli` (separate download on macOS) offers `mcp` (an MCP server that goes to the open window when the person
allows agents there, else runs headless: pass `--headless`), `run --in x --export y`, `convert in.svg out.pdf`, `info x`. See "Headless" in APP.md for tested
uses; the raw port covers everything a live app can do.
