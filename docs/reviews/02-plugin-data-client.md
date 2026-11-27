# Review 02: plugin data, HTTP client, persistence

Scope: StudioMuse/core/{utils,models}. Paths below are relative to StudioMuse/core. Read-only review.
Findings: 2 high, 6 medium, 5 low. No tests exist. No third-party imports found in plugin files (stdlib + gi only).

## Bugs (most severe first)

### H1 CONFIRMED: every saved physical palette fails to load
models/palette_models.py:102 `palette = super().from_dict(data)` runs `PaletteData.from_dict` with `cls=PhysicalPalette`.
That calls `cls(name=..., colors=..., description=..., created_date=..., version=...)` and omits `source`.
`PhysicalPalette.__init__(self, name, colors, source, ...)` requires `source`.
Reproduced outside GIMP: `PhysicalPalette.from_dict(p.to_dict())` -> `TypeError: __init__() missing 1 required positional argument: 'source'`.
Trigger: `PaletteProcessor.load_palette` on any JSON with `"palette_type": "physical"` (palette_processor.py:81). The broad `except` at :87 hides it and returns None.
Result: all physical palettes silently "not found".

### H2 CONFIRMED: user data is stored inside the GIMP plug-ins directory
utils/file_io.py:28 `base_path = os.path.join(Gimp.directory(), "plug-ins")`.
Callers: palettes `get_plugin_storage_path("physical_palettes","colorBitMagic")`, settings `("settings.json","studiomuse")` (setttings/settings_manager.py:66), proportia `("data/tools/structure/saved_dimensions.json","studiomuse")`.
The last two live inside `plug-ins/studiomuse/`, the dir that install_windows.sh:14 copies over. Reinstall, uninstall, or `rm -rf` of the plugin dir loses user settings and saved dimensions.
`plug-ins/colorBitMagic/` is also a data-only folder that GIMP scans for plugin executables.
CLAUDE.md says config lives in `%APPDATA%/GIMP/3.0/studiomuse/`. Code does not follow it.
Fix: one `UserDataDirectory` class that returns `Gimp.directory()/studiomuse/...` (no `plug-ins`).

### M1 CONFIRMED: HTTP error bodies are discarded
utils/api_client.py:40-42 `except error.HTTPError as e: ... f"API error: {e.reason}"`.
The backend sends `HTTPException(500, detail=...)` and Pydantic 422 bodies as `{"detail": ...}`. The client shows only "Internal Server Error" or "Unprocessable Entity".
Trigger: Gemini key missing, so the backend raises `Error processing request: ...`. The user never sees the cause. Read `e.read()` and parse `detail`.

### M2 CONFIRMED: base URL ignores configuration
utils/api_client.py:17 `base_url: str = "http://127.0.0.1:8000"`. Both call sites use `BackendAPIClient()` (tools/analysis/colorbitmagic/colorBitMagic.py:300, :407).
`STUDIOMUSE_API_HOST/PORT` (CLAUDE.md) have no effect, so a non-default port gives "Connection error" with no hint.

### M3 CONFIRMED: modal GIMP message boxes per color
models/palette_processor.py:109 and :113 `Gimp.message(f"Converted Gegl.Color ...")` / `Gimp.message(f"RGB values: {rgb}")`.
`demystify_palette` (api_client.py:68) calls `convert_gegl_to_color_data` once per color. A 12-color palette shows 24 messages.

### M4 CONFIRMED: non-atomic JSON write can corrupt data
utils/file_io.py:61 `with open(file_path, 'w') as f: json.dump(data, f, ...)`. `open('w')` truncates first and `json.dump` streams.
Trigger: data containing a non-serializable value (set, Gegl.Color) raises TypeError mid-write. The old file is already gone and the partial file stays.
Fix: write to `file_path + ".tmp"` in the same dir, then `os.replace`.
Also :61 and :92 omit `encoding='utf-8'`, so Windows uses cp1252. Safe today only because `json.dump` defaults to `ensure_ascii=True`.

### M5 CONFIRMED: hex conversion truncates and double-rounds
models/palette_processor.py:103-108.
```
r = round(rgba[0], 3)
hex_value = f"#{int(r * 255):02x}..."
```
`int()` truncates, so 0.5 -> 127 (`#7f`) instead of 128 (`#80`). Rounding to 3 decimals first makes it worse: 0.998 -> 254.49 -> 254.
Every mid-gray is off by 1. The same pattern is repeated in tools/analysis/colorbitmagic/colorBitMagic.py:217 and utils/colorBitMagic_utils.py:162 (DRY).
Fix: `round(clamp(v,0,1)*255)` once. Also clamp: out-of-gamut Gegl values (>1.0 or <0) give a 3-digit hex segment or a bad format.
The values sent to the LLM are 3-decimal 0-1 floats. Backend `Dict[str, Dict[str,float]]` accepts them, so no drift there.

### M6 CONFIRMED: `basicConfig` at import time inside GIMP
utils/api_client.py:10 and models/palette_processor.py:11 call `logging.basicConfig(level=logging.INFO)` on import.
This configures the root logger for the whole GIMP Python process. The first caller wins and later config is ignored.
api_client.py:107 logs the full payload (colors, user text) at INFO. api_client.py:110 logs the whole response.

### L1 CONFIRMED: `from_json` hides corrupt data
models/measurement_models.py:101-103 returns `cls(name="Error Loading")` on bad JSON. A corrupt file looks like an empty collection and the next save overwrites it.
`Measurement.from_dict` (:27) `float(data.get("value", 0.0))` raises ValueError for `"x"` (reproduced) and None raises TypeError. `from_json` catches only JSONDecodeError.

### L2 CONFIRMED: validators accept bad input
utils/validation.py:
- :45 `float("nan")` and `float("inf")` pass. `validate_numeric("nan", "w", 0, 100)` returns `(True, None, nan)` because both range checks are False for nan.
- :45 `"10,5"` is rejected (decimal comma). `"1e3"` is accepted.
- :21 `validate_required_field(False, "x")` returns valid, because `False != 0` is False.
- :45 `"5 abc"` is accepted as 5 (unit not checked).
- :8 module imports `Gtk` at top, so it cannot be imported in tests.

### L3 CONFIRMED: palette file names collide or go empty
models/palette_processor.py:39-40 sanitizes names by dropping chars and replacing " " with "_".
"A B" and "A_B" write the same file. Name "***" gives `.json`. `load_palette` (:73) joins unchecked `palette_name`, so "../x" escapes the dir (local user only).
`save_palette` returns None on failure, so the caller cannot tell why.

### L4 CONFIRMED: log file written into the plugin install dir
utils/logging.py:25 `os.path.join(os.path.dirname(__file__), '../../logs/studiomuse.log')` lands in `plug-ins/studiomuse/logs`. Same reinstall issue as H2.
:27 `FileHandler` has no `encoding`, so non-ASCII messages fail inside logging on Windows (logging prints the error, no crash).
The handler guard at :18 (`if logger.handlers`) works, so no duplicate lines for "studiomuse". `file_io` and `palette_processor` use their own loggers and rely on `basicConfig` (M6).
`_log` (:41-46) calls `Gimp.message` for every `log_info`, because `user_visible=True` is the default.

### L5 SUSPECTED: contract risks
- Demystify: `physical_palette_data: List[str]` (backend/api.py:34). Consumer colorBitMagic.py:~325 passes `physical_palette_data['colors']` unchanged. If `colors` holds dicts (the `ColorData.to_dict` shape) the backend returns 422 and M1 hides it. Not traced to a real file.
- `/palette/create` returns `content = llm.call_api(prompt)` (api.py:~137). Gemini's `call_api` returns a dict with `raw_response` (gemini_llm.py:54). Perplexity/Base return str. The client treats `response` as text (colorBitMagic.py:~420). Default provider is perplexity, so fine until a switch.
- Timeouts: create uses the default 30 s (api_client.py:21) while demystify uses 120 s (:86). A slow LLM times out on create. A read timeout surfaces as raw `TimeoutError` through the generic `except Exception` (:46) with the text "timed out".
- Backend-not-running is handled via URLError (:43) with the text "Connection error: [WinError 10061]...". Works, not user-friendly.
- Two envelopes: `_make_request` returns `{"success","response"}` and `demystify_palette` returns the backend body, which has its own `success`/`response`. Works today, confusing.
- `utils/logging.py` would shadow stdlib `logging` if `core/utils` were ever on `sys.path`. Fine with the package imports used now.

## Tests to add
Blocker: `gi` is imported at top of models/palette_processor.py:6-9, utils/logging.py:5, utils/validation.py:8, and lazily in utils/file_io.py:26. These make modules unimportable under plain pytest.
Importable now: palette_models.py, measurement_models.py, api_client.py (its `PaletteProcessor` import is lazy at :63).
Minimal seam:
1. Move the `Gegl.Color` read into a `GeglColorReader` (edge, returns an rgba tuple). Put a pure `ColorData.from_rgba(name, r, g, b)` in palette_models.
2. Give `UserDataDirectory` a `base: Path` constructor argument. Only the production wiring calls `Gimp.directory()`.
3. Move the `Gtk` import in validation.py into the dialog-showing function. `validate_*` become pure.
4. Inject a `urlopen` callable into `BackendAPIClient`.

Top 10 tests:
1. `PhysicalPalette.from_dict(PhysicalPalette("a",[c],"src").to_dict())` -> equal palette (fails now, H1).
2. `ColorData.from_rgba("x",0.5,0.5,0.5).hex_value == "#808080"` (fails now, M5). `(1.2,-0.1,0)` -> `#ff0000`.
3. `validate_numeric("nan","w",0,100)` -> `(False, ..., None)`. `"5 cm"` -> 5.0. `"10,5"` -> defined behavior (L2).
4. `save_json_data` with an unserializable value over an existing file -> old content intact (fails now, M4).
5. `load_json_data` on corrupt JSON, missing file, and missing `required_fields` -> returns `default`.
6. `normalize_measurement_data({"a":"x"})` -> `[{"name":"a","value":0.0,"group":"Default"}]`. A list with a non-dict item must not raise.
7. `MeasurementCollection.from_json('{"measurements":[{"name":"a","value":"x"}]}')` -> defined result, not ValueError (L1).
8. Client error mapping with a fake urlopen: HTTPError 500 with body `{"detail":"boom"}` -> error contains "boom" (fails now, M1). URLError -> "Connection error". `socket.timeout` -> timeout message. Invalid JSON body -> error dict, no raise.
9. Palette save/load roundtrip in `tmp_path`. Names "A B" and "A_B" must not collide (L3).
10. Contract test: capture the payloads from `demystify_palette` and `create_physical_palette` with a fake transport. Validate with `PaletteDemystifyRequest(**payload)` and `PhysicalPaletteRequest(**payload)` from backend/api.py, in the backend venv (pydantic present). Move the request models to `backend/schemas.py` so the test does not import FastAPI or the LLM providers. Add the reverse check: the response keys `success`, `response`, `provider` that the client reads.

## Structure
Files over 250 lines in scope: none (api_client 120, palette_processor 141, file_io 165). Adjacent: utils/colorBitMagic_utils.py is 316 lines and utils/ui.py is 344.
- `BackendAPIClient` (api_client.py:14) does transport, payload building, color conversion, and logging ("and" in its job). Target: `HttpJsonTransport.post(path, body) -> ApiResponse` (edge, injected `urlopen`, URL from a frozen `ApiEndpoint`); `PaletteRequestBuilder.build_demystify(colors, names) -> DemystifyRequest`; `BackendAPIClient` only composes them. `ApiResponse(ok, body, error)` replaces loose `{"success":...}` dicts.
- `PaletteProcessor` (palette_processor.py:24) mixes file I/O, name sanitizing, Gegl conversion, and logging as static methods with hidden path defaults. Target: `PaletteRepository(directory: Path)` with `save/load/list_names`, a pure `PaletteFileName.from_title(title)`, and `GeglColorReader` (edge). Return `Optional[PaletteData]` or raise typed errors, not None.
- `palette_models.py`: `ColorData`, `PaletteData`, `PhysicalPalette` are mutable plain classes with a mutable `rgb` dict. Inheritance breaks `from_dict` (H1). Target: `@dataclass(frozen=True) ColorData(name, hex_value, rgb: Rgb)`, frozen `Rgb(r,g,b)`, `colors: tuple[ColorData, ...]`. `measurement_models` uses dataclasses but they are mutable and `add_measurement` mutates.
- `file_io.py` is a bag of module functions mixing path lookup (needs `gi`), JSON read/write, and measurement normalization. Target: `UserDataDirectory` (path only), `JsonFileStore` (atomic write, typed `JsonLoadError`), `MeasurementNormalizer` (pure, in models). Returning `bool`/`default` hides root causes.
- `validation.py` returns loose tuples `Tuple[bool, str, float]` and mixes pure checks with a Gtk dialog. Target: frozen `ValidationResult(value, error)`, a pure `NumberParser`, and the dialog call at the UI edge only.
- `logging.py` has module-level side effects (`root_logger = setup_studio_logger()` at :61, log file creation on import) and couples `Gimp.message` to every log call. Target: `LogSetup.configure(log_dir)` called once from the entry point, and a separate `UserNotifier` for dialogs. Drop both `basicConfig` calls (M6). The file name `logging.py` and `*_utils` names break the naming rules.
