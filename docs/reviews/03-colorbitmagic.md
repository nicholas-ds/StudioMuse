# Review 03: ColorBitMagic tool and shared UI utilities

Scope: `StudioMuse/tools/analysis/colorbitmagic/colorBitMagic.py` (CBM), `StudioMuse/core/utils/colorBitMagic_utils.py` (UTILS),
`StudioMuse/core/utils/ui.py` (UI), `StudioMuse/ui/analysis/analysis_notebook.xml` (XML).
Traced also: `core/utils/api_client.py` (API), `core/models/palette_processor.py` (PROC), `core/window_manager.py` (WM), `backend/api.py`.
Nothing was run. GIMP and GTK were not available, so GIMP/GTK runtime behavior is marked SUSPECTED where it was not traced in code.
Paths are relative to `E:\repos\StudioMuse\StudioMuse\`.

Totals: 3 high, 7 medium, 8 low (18 findings).

## Bugs (most severe first)

### 1. HIGH, CONFIRMED. Blocking LLM calls on the GTK main thread
- CBM:302 `response = api_client.demystify_palette(...)` runs inside the `clicked` handler `on_submit_clicked` (CBM:269).
- API:93 gives that request `timeout=120`. CBM:409 `result = api_client.create_physical_palette(entry_text)` uses the 30 s default (API:15).
- `GLib` and `idle_add` appear nowhere in the three files. The whole GIMP UI freezes for the call duration.
- Trigger: click Submit or Generate with real LLM latency. If the backend is down, `urlopen` still blocks until connect fails or times out.
- The button is not disabled during the call, so clicks can queue (see 2).

### 2. HIGH, CONFIRMED. Every button handler is connected twice
- CBM:85 calls `connect_signals(self.builder, self, custom_handlers)`. UI:49 `builder.connect_signals(handler_object)` connects every `<signal>` in the XML:
  `on_submit_clicked` (XML:80), `on_save_clicked` (XML:374), `on_generate_clicked` (XML:391), `on_close_clicked` (XML:405), `on_add_physical_palette_clicked` (XML:240).
- UI:57 `widget.connect(signal_name, handler)` then connects the same four handlers again (CBM:79-83, for example `'submitButton': [('clicked', self.on_submit_clicked)]`).
- Result: one click runs the handler twice. Submit makes two sequential LLM calls (up to 240 s frozen, double cost). Save runs twice. Generate makes two calls.
- WM:79 `notebook_builder.connect_signals(color_bit_magic)` is a third call. I believe GtkBuilder drops its signal list after the first connect, so this is likely a no-op (SUSPECTED).
- Only `row-selected` (CBM:79) is not in the XML. Fix: keep one mechanism.

### 3. HIGH, CONFIRMED. Malformed or wrapped LLM output raises a cryptic KeyError and wipes the list
- CBM:110 returns `[{"error": result}]` and CBM:116 returns `[{"error": "Unexpected API response format"}]`. Neither entry has the keys `display_results` needs.
- CBM:200-201 clears the list box first. CBM:210 `item['rgb_color']` raises KeyError, swallowed by `except Exception` at CBM:222.
- CBM:229 `"name": item['gimp_color_name']` is outside any try. The KeyError climbs to CBM:319. The user sees `Error: 'gimp_color_name'`.
- Trigger: the model replies with prose, or `{"colors": [...]}` instead of an array (the prompt asks for a bare array, `backend/llm/prompts.py:19`).
- The previous right panel (CBM:167) stays on screen while the list is empty. Root cause: the parser returns an untyped error marker inside the data list.

### 4. MEDIUM, CONFIRMED. Dropdown placeholder is treated as a real selection
- UI:150-159 `populate_dropdown` appends `"-- Select a physical palette --"` and calls `set_active(0)`. CBM:274-279 tests only truthiness, and the placeholder string is truthy.
- UTILS:298-307: `load_physical_palette_data` finds no file and returns `default={"colors":[palette_name]}`. CBM:328 then sends `["-- Select a physical palette --"]` to the LLM as the user's only paint.
- Trigger: pick a GIMP palette, leave the physical dropdown on its default, click Submit. A 120 s call runs on junk input.
- The same fallback applies to any physical palette whose file was deleted. A default that invents a color list hides the failure.

### 5. MEDIUM, SUSPECTED. Gegl color values are linear light, used as sRGB
- PROC:101 `rgba = color.get_rgba()`. Gegl documents `get_rgba` as linear-light RGBA. PROC:112 turns it into hex. API:73-77 sends it as `"R","G","B"` to the LLM, which is told they are "RGB colors" (`prompts.py:13`).
- UTILS:152-166 and CBM:210-221 use the same values as sRGB for hex and cairo drawing.
- If confirmed: a mid grey (sRGB 0.5) is reported as about 0.214, hex `#363636`, and matches skew dark. One run in GIMP confirms it. Fix: read the sRGB pixel (`R'G'B'A`).

### 6. MEDIUM, CONFIRMED. Saved palette filename is not sanitized
- CBM:371 `filename = f"{self.current_palette['name']}.json"`, then CBM:372 `os.path.join(physical_palettes_dir, filename)`. The name is LLM output (`set_name`).
- `Mont Marte 52/24` creates a subpath. `Winsor: Set` fails on Windows. `..\x` escapes the folder. A failure shows only `"Failed to save"` (CBM:389).
- `save_json_data` (`file_io.py:62`) opens the path with no containment check.

### 7. MEDIUM, CONFIRMED. Swatches show the color the LLM echoed, not the real palette color
- CBM:210 parses `item['rgb_color']` from the model reply. The plugin holds the true Gegl colors (CBM:283) and does not use them for display.
- If the model rounds or invents a value, the swatch misstates the user's palette. Matching rows to colors depends on the model repeating `Color N` names.
- Fix: pair response entries with the original colors by index or name.

### 8. MEDIUM, CONFIRMED. Stale generated palette can be saved after a failed Generate
- CBM:362 `if not hasattr(self, 'current_palette')`. The attribute is not set in `__init__` (CBM:33-40).
- `on_generate_clicked` returns early at CBM:412, 416, 423, 438 and logs at CBM:453 without clearing `current_palette` or the text view.
- Trigger: generate palette A, change the entry text, generate again, backend fails. Save writes palette A, and the text view still shows A.

### 9. MEDIUM, CONFIRMED. Errors are never shown as errors
- CBM:87-93: `level == "error"` is the only path to `show_message`. No call in CBM passes `level="error"` (every call at CBM:109-457 uses the default).
- Failures such as `Error: ...` at CBM:317 and CBM:321 go to `Gimp.message`, the same channel as progress text (`"Submit button clicked..."` CBM:271, `"Selected color: ..."` CBM:165).
- Failures and progress look the same. The `show_message` branch (UI:121) is dead for this tool.

### 10. MEDIUM, CONFIRMED. Malformed `rgb_color` gives silent black or wrong swatches
- CBM:210: `item['rgb_color'].replace("rgb(", "").replace(")", "").split(",")` then `float(...)`.
- `"rgba(0.1,0.2,0.3,1)"`, `"#aabbcc"`, `"N/A"` (the default at CBM:126) and `"rgb(12, 34)"` fall to CBM:222 and show black plus one `Gimp.message` per entry.
- `"rgb(128, 0, 255)"` (0-255 ints) parses. `cr.set_source_rgb` clamps to white and `hex_value` gets more than 6 hex digits (CBM:217-221). No clamp, no range check.
- `hex_value` (CBM:232) is stored and never displayed.

### 11. LOW, CONFIRMED. `draw` handler added on every selection
- CBM:176 `self.widgets['colorSwatch'].connect("draw", draw_callback)` runs on each `update_right_panel`. Old handlers stay connected, so N selections run N draw callbacks per redraw. The last one wins, so the color is right, but work and memory grow.

### 12. LOW, CONFIRMED. First row selection handled twice
- CBM:265 `list_box.select_row(first_row)` emits `row-selected` (connected at CBM:79), which calls `on_color_selected`. CBM:266 calls it again: two panel updates, two draw handlers, two `Gimp.message`.

### 13. LOW, CONFIRMED. Dead and broken code in `colorBitMagic_utils.py`
- No external user of: `log_palette_colormap` (UTILS:56), `gimp_palette_to_palette_data` (133), `clean_and_verify_json` (187), `save_palette_to_file` (209), `save_json_to_file` (237), `populate_dropdown` (12), `populate_palette_dropdown` (276), `populate_physical_palette_dropdown` (281). CBM uses only `get_palette_colors`, `load_physical_palette_data`, `log_error` (re-exported from PROC), `get_all_physical_palettes`.
- Broken even if called: UTILS:153 `ColorData(..., alpha=rgba[3], ...)` but `ColorData.__init__` (`palette_models.py:8`) has no `alpha` parameter. TypeError at runtime (caught, returns None at UTILS:176).
- UTILS:54 `dropdown.append_text(...)` in the except block: `dropdown` is `None` when the lookup failed (UTILS:27 raises first), so AttributeError.
- UTILS:217-221 `llm_palette.colors_listed` and `physical_palette_name` match no current model.

### 14. LOW, CONFIRMED. Lists refresh only partly
- CBM:74-75 fill both dropdowns once. A palette added in GIMP afterwards does not appear.
- After Save, CBM:383 refreshes the physical list, but UI:159 resets the selection to the placeholder, not the new palette. This feeds finding 4.

### 15. LOW, CONFIRMED. "Add Physical Palette" button is a stub
- XML:236-241 button calls `on_add_physical_palette_clicked` (CBM:351). It only logs `"Adding new palette: ..."` from `paletteNameEntry` (on the other tab, XML:330). It does not switch tabs.

### 16. LOW, CONFIRMED. Inconsistent hex rounding in three places
- CBM:217 and UTILS:162 use `round(x*255)`. PROC:112 uses `int(r*255)` after rounding to 3 decimals (PROC:105-107). Value 0.5 gives 128 in one place and 127 in the other.

### 17. LOW, SUSPECTED. GIMP 3 API names are unverified
- CBM:342 and UTILS:73,278 use `Gimp.palettes_get_list("")`. In GIMP 3 this may return name strings, not `Gimp.Palette` objects. `populate_dropdown` (UI:154) tolerates both. UTILS:79 `p.get_name()` does not (dead code).
- UTILS:122 `Gimp.Palette.get_by_name(...)` and UTILS:129 `palette.get_colors()`: one run in GIMP confirms the names.
- Zero-color palette is handled (CBM:284). Palette size has no cap: a 256-color palette goes into one prompt (API:70-80).

### 18. LOW, CONFIRMED. Widget IDs
- All 15 IDs in CBM:51-69 exist in the XML. `analysisNotebook` (CBM:385, 492) exists (XML:5). No missing-ID bug.
- Trap: `resultTextView` (XML:102) is a `GtkScrolledWindow`, `resultsTextView` (XML:433) is the `GtkTextView`. The parameter `result_widget_id` (CBM:185) is unused.
- `colorSwatch`, `rightPanel`, `controls` and the dropdowns have no `visible` property (XML:35-60, 125-132). They rely on a parent `show_all` (SUSPECTED, not verified).
- `collect_widgets` (UI:70-73) stores `None` silently for a missing ID.

### Cross-area notes (outside my files)
- `backend/api.py:140` returns `content = llm.call_api(prompt)` for `/palette/create`. `perplexity_llm.py` returns `str`. `gemini_llm.py:85` returns a dict holding a raw SDK object, which cannot be JSON-serialized. CBM defaults to perplexity (API:105), so this is latent.
- `api_client.py:73-86` converts Gegl colors (GIMP types inside the HTTP client) and hard-codes `"llm_provider": "gemini"` (API:84).

## Tests to add (top 8 by value)

None needs GTK or GIMP once the logic is moved out of the handlers (see Structure). Names are proposed.

1. `DemystifyResponseParser.parse(text)`. Input: a fenced JSON array with one object (`gimp_color_name "Color 1"`, `rgb_color "rgb(0.1,0.2,0.3)"`, `physical_color_name "Ultramarine"`, `mixing_suggestions "x"`).
   Expect: a tuple of one `MappingEntry` with `rgb == (0.1,0.2,0.3)`.
2. Same parser, bad input: prose only, `{"colors":[...]}`, `[]`, `[1,2]`, `[{}]`.
   Expect: `ResponseFormatError` with a message (or defaults for `[{}]`). Never a KeyError (finding 3).
3. `RgbColor.parse("rgb(0.123, 0.456, 0.789)")` gives `(0.123, 0.456, 0.789)`.
   `"rgba(0.1,0.2,0.3,1)"`, `"N/A"`, `"#abc"`, `"rgb(1,2)"` and `"rgb(128,0,255)"` each give a defined result (value or error), chosen once (finding 10).
4. `RgbColor.to_hex()`. `(0.5,0.5,0.5)` gives `#808080`. `(1.2,-0.1,0.0)` gives `#ff0000` (clamped). `(0,0,0)` gives `#000000`. `(1,1,1)` gives `#ffffff`. One rule replaces the three in finding 16.
5. `RgbColor.from_linear(0.214, 0.214, 0.214).to_hex()` gives about `#808080` (finding 5). Also the endpoints 0 and 1.
6. `DemystifyPayloadBuilder.build(request)`. Input: two `PaletteColor`. Expect keys `"Color 1"` and `"Color 2"` with `{"R","G","B","A":1.0}`. Empty colors or empty physical names raise `PayloadError`.
7. `PhysicalPaletteResponseParser.parse(obj)`. Input: fenced JSON with `set_name`, `colors`, `piece_count` (string `"52"`), `additional_notes`. Expect a `PhysicalPaletteDraft`.
   Missing `colors` gives an error naming the field (CBM:435-439). A JSON array instead of an object gives an error, not a TypeError from `field not in json_response`.
8. `PhysicalPaletteStore.save(draft)` and `load_names(name)` with a temp base directory.
   Names: `"Mont Marte 52/24: Soft"`, `"..\\evil"`, `""`. Expect the file stays inside the base directory, round-trip returns the same names, and a missing name raises `PaletteNotFound` (findings 4, 6).
   Today `get_plugin_storage_path` (`file_io.py:27`) imports `Gimp` inside the function, so the store must take `base_dir` in its constructor.

GTK-only logic and how to avoid GTK:
- Row building and swatch drawing: split into a pure `SwatchRow` (name, hex, readable text color) and a thin view. Test the data, not the widget.
- `on_submit_clicked` end to end: test the controller with a fake `GimpPaletteReader`, fake `PaletteBackendGateway`, fake `BackgroundTaskRunner` (runs inline) and a fake view that records calls. The controller only calls view methods, so no GTK is needed.
- Contrast: no text sits on swatches today (the name label is on the default background, CBM:248), so there is no contrast bug. If text is added, test `RgbColor.readable_text_color()` (luminance above 0.5 gives black, else white).

## Structure

Sizes: CBM 500 lines, UTILS 316, UI 344, all over the 250 limit. Findings 2, 3, 4, 7 and 13 share one cause: no class owns the "response to display" step. The controller mixes HTTP, parsing, file I/O, formatting and drawing.

Dependencies point from the controller to edge classes and pure types. All are injected through constructors.

Pure types (frozen dataclasses, no GIMP, GTK or I/O), file `core/models/color_models.py`:
- `RgbColor(r, g, b)`: one sRGB color, 0.0-1.0. Methods: `parse(text) -> RgbColor`, `from_linear(r, g, b) -> RgbColor`, `to_hex() -> str`, `readable_text_color() -> str`.
- `PaletteColor(name: str, color: RgbColor)`: one entry read from a GIMP palette.
- `MappingEntry(gimp_color_name, rgb: RgbColor | None, physical_color_name, mixing_suggestions)`: one row of the demystify result.
- `PhysicalPaletteDraft(name, colors: tuple[str, ...], piece_count: int | None, notes: str)`: one generated physical palette.
- `DemystifyRequest(colors: tuple[PaletteColor, ...], physical_names: tuple[str, ...])`: what goes to the backend.

Pure logic (no I/O), folder `core/palette/`:
- `LlmJsonExtractor`: strip code fences. Takes `str`, returns parsed JSON (`object`). Replaces CBM:106, CBM:428, UTILS:195.
- `DemystifyResponseParser`: takes `object`, returns `tuple[MappingEntry, ...]`, raises `ResponseFormatError`.
- `PhysicalPaletteResponseParser`: takes `object`, returns `PhysicalPaletteDraft`, raises `ResponseFormatError`.
- `DemystifyPayloadBuilder`: takes `DemystifyRequest`, returns the wire `dict`. Moves the conversion out of `api_client.py:73-86`.

Edge classes (I/O):
- `GimpPaletteReader`: `list_names() -> tuple[str, ...]`, `read(name) -> tuple[PaletteColor, ...]`. The only class in this tool that imports `Gimp` and `Gegl`. Does the linear to sRGB conversion once.
- `PhysicalPaletteStore(base_dir: Path)`: `save(draft) -> Path`, `list_names() -> tuple[str, ...]`, `load_names(name) -> tuple[str, ...]`. Sanitizes filenames in one place. Replaces `load_physical_palette_data`, `get_all_physical_palettes`, `save_json_to_file`, `save_palette_to_file` and CBM:366-380.
- `PaletteBackendGateway(client)`: `demystify(DemystifyRequest) -> object`, `create(entry_text: str) -> object`. Wraps `BackendAPIClient` and raises `BackendError` instead of returning `{"success": False}`.
- `BackgroundTaskRunner`: `run(work: Callable[[], T], on_done: Callable[[T], None], on_error: Callable[[Exception], None]) -> None`. Runs `work` in a thread and calls back through `GLib.idle_add`. Fixes finding 1.

GTK layer (no business logic):
- `DemystifyTabView`: `show_results(tuple[SwatchRow, ...])`, `show_error(str)`, `set_busy(bool)`, `clear()`. Connects `draw` once (finding 11).
- `AddPaletteTabView`: `read_entry_text() -> str`, `show_draft(PhysicalPaletteDraft)`, `clear()`, `go_to_demystify_tab()`.
- `ColorBitMagicController`: one short method per signal. Takes both views, `GimpPaletteReader`, `PhysicalPaletteStore`, `PaletteBackendGateway`, `BackgroundTaskRunner` and the parsers. Example pipeline:
  `colors = self.palette_reader.read(name)`, `request = DemystifyRequest(colors, physical_names)`, `self.runner.run(lambda: self.gateway.demystify(request), self.on_demystify_done, self.view.show_error)`.
  `on_demystify_done(reply)` calls the parser, then `view.show_results`. `WM:76` changes one import.

Split of `core/utils/ui.py` into named classes under `core/ui/` (no Utils, Helper or Manager names):
- `UILoader` (UI:7-37): keep, own file.
- `SignalConnector`: `connect(builder, handler_object)`. Drop the custom `widget.connect` path (UI:51-57); the controller connects `row-selected` itself (finding 2).
- `WidgetRegistry`: `collect(builder, ids) -> dict[str, Gtk.Widget]`, raises a clear error on a missing ID (today `None`, UI:70-73).
- `DropdownFiller`: `fill(dropdown, names, placeholder) -> None` and `selected_name(dropdown) -> str | None`. The placeholder reads as "no selection" (fixes finding 4 at the source).
- `CssLoader`: merges `load_css` (UI:75-99) and `load_css_for_plugin` (UI:183-224), which duplicate each other.
- `MessageDialogPresenter`: merges `show_message` (UI:121-137) and `DialogBuilder.create_message_dialog` (UI:302-330).
- `DialogFactory` (rename of `DialogBuilder`, UI:226-345). Drop `collect_dialog_widgets` (UI:332), a wrapper of `collect_widgets`.
- Remove `cleanup_resources` (UI:161-181): reflection over `dir(instance)` clearing every list and dict is a hidden state change. Remove `get_widget_value` (UI:101-119): typed views read their own widgets.
- Check `harmonicMeasure.py:7` and `proportia.py:31-38` before removing: they import `show_message`, `connect_signals`, `collect_widgets`, `get_widget_value`, `cleanup_resources`, `DialogBuilder`, `load_css_for_plugin` from `ui.py`.

Delete `core/utils/colorBitMagic_utils.py` after the move. Live content moves to `GimpPaletteReader` and `PhysicalPaletteStore`. The rest is dead (finding 13). Keep one `log_error`, or use `logging`.

Size target: each file under 150 lines, controller under 120.

Order of work (lowest risk first):
1. Remove the duplicate connect and handle the placeholder (findings 2, 4).
2. Extract `RgbColor`, parsers and payload builder with tests 1-7.
3. Add `BackgroundTaskRunner`.
4. Split `ui.py`.
5. Delete dead code.
