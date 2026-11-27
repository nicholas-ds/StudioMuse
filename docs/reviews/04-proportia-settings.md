# Review 04: Proportia measurement tools and settings

Paths are relative to `E:\repos\StudioMuse\StudioMuse\`. Read-only review. CONFIRMED = traced in code. SUSPECTED = needs a GIMP run.

Scope facts:
- There is **no unit conversion** (px/in/cm) and **no aspect-ratio lock** anywhere. Proportia only multiplies by sqrt(2).
- `harmonicMeasure.py` has **no proportion math** (no golden ratio, no thirds). It is a "save a measurement" dialog. So the conversion and formula checks have nothing to test.
- No GIMP drawing, selection, guide, image-size or undo calls exist in this area. Only `Gimp.message` and `Gimp.directory()` are used. The GIMP API check does not apply.
- Loaded notebook is `ui/structure/structure_notebook.xml` (`core/utils/ui.py:26-36` builds `f"{category_id}_notebook.xml"`). `structure_notebook_populated.xml` and all `*.xml~` files are never loaded. Two `~` files are tracked in git.

## Bugs (most severe first)

### 1. HIGH, CONFIRMED: reinstall deletes all saved dimensions and settings
- `install_windows.sh:10`: `rm -rf "$GIMP_PLUGIN_DIR/studiomuse"`.
- `core/utils/file_io.py:28-34` builds the save path as `Gimp.directory()/plug-ins/studiomuse/...`.
- Data files: `data/tools/structure/saved_dimensions.json` (`proportia.py:215`) and `settings.json` (`settings_manager.py:161`). Both sit inside the folder that `rm -rf` removes.
- Trigger: save measurements, run the install script. Everything is replaced by the repo seed copy (`cp -r`, line 14).
- Root cause: user data lives in the code folder. `CLAUDE.md` says config goes to `GIMP/3.0/studiomuse/config.json`. Code does not follow that.

### 2. HIGH, CONFIRMED: Settings unit dropdown is never selected, so settings never save from the UI
- `settings_controller.py:32-33` appends every `UnitType` to `canvasPhysicalUnit`. The XML already holds `cm`, `inches` (`settings_notebook.xml:~131-134`). The dropdown ends as `cm, inches, cm, inches, px`.
- `settings_controller.py:43` calls `set_active_id(settings.unit.value)`. XML items and `append_text` items have no ids, so nothing is selected.
- `_get_current_values` (line 58) then returns `unit=None`. `_on_setting_changed` line 67 (`if not all(values.values()): return`) exits silently on every width or height keystroke.
- Trigger: open Settings, type a width. Nothing is saved until the user picks a unit by hand.

### 3. HIGH, CONFIRMED: Proportia CSS restyles all of GIMP
- `core/utils/ui.py:183-218` adds the provider with `add_provider_for_screen` at APPLICATION priority.
- `ui/structure/proportia.css` has unscoped selectors: `* { font-family }` (18), `label, button` (23), `entry` (141), `scrollbar` (224), `box` (241), `menu` and `menuitem` (280-286), `tooltip` (256), `notebook tab` (211).
- Trigger: open the Structure tab once. Fonts and widgets in GIMP's own dialogs change until restart. The provider is never removed.

### 4. HIGH, CONFIRMED: saving after a corrupt or unreadable file wipes all data
- `core/utils/file_io.py:104-106`: a `JSONDecodeError` returns `default=[]`.
- `proportia.py:245-247` builds an empty collection. The next save (`:309`) writes it over the file.
- Write is not atomic: `file_io.py:61` opens with `'w'` (truncates first). A crash or full disk during `json.dump` leaves a half file, which triggers the path above.
- Trigger: truncate `saved_dimensions.json` to `[{`, start GIMP, save one measurement. All old data is lost.

### 5. MEDIUM, CONFIRMED: one bad value crashes the whole load
- `core/models/measurement_models.py:182`: `float(data.get("value", 0.0))` is unguarded.
- Input `[{"name":"a","value":"abc"}]` raises `ValueError` inside `MeasurementCollection.from_dict` (`:234`).
- `proportia.py:141-142` runs this in `GLib.idle_add`. The callback raises, the list stays empty, and `self.collection` is never set. `populate_group_dropdown` (`:231`) then raises `AttributeError`. `HarmonicMeasureUI.init_ui` (`harmonicMeasure.py:59`) does too.
- `normalize_measurement_data` is imported (`proportia.py:27`) but never called. It would handle this.

### 6. MEDIUM, CONFIRMED: main window stays hidden if the popup fails to build
- `harmonicMeasure.py:24` calls `self.parent_window.hide()` before `collect_widgets`, `init_ui` and `connect_signals`.
- Any later exception (for example `proportia_ui.collection` missing, `:59`) is caught at `proportia.py:551-553`. It returns `(None, None)`. The dialog is never shown, so the `destroy` handler (`:25`) never runs.
- `get_toplevel()` is the whole suite window. The plugin window disappears and cannot be restored.

### 7. MEDIUM, CONFIRMED: "Start Measuring" popup saves a fake 0.00 value
- `proportia.py:559`: `show_measurement_popup(parent_widget=button)` uses default `measurement_value=0.0, unit="px"`. The label shows "0.00 px".
- `harmonicMeasure.py:83,91-92` parses that label. Save stores `value=0.0`. No measuring happens.
- Trigger: click Start Measuring, type a name, click Save. A zero measurement is stored.

### 8. MEDIUM, CONFIRMED: nan and inf pass validation and are saved
- `proportia.py:66-68`: `float("nan") < 0` and `float("inf") < 0` are both False. Result `"nan cm"` or `"inf cm"`.
- Save (`:280-284`, `validate_numeric` min_value=0, `validation.py:47`) also passes: `nan < 0` is False.
- `json.dump` writes `NaN` or `Infinity` (not valid JSON for other tools). Settings has the same hole: `settings_controller.py:79` rejects neither `nan` (`nan <= 0` is False) nor `inf`.
- Trigger: type `nan` in the value entry, Calculate, Save.

### 9. MEDIUM, CONFIRMED: saved value is the rounded display text, unit read at save time
- `proportia.py:73` formats `f"{result:.2f} {unit}"`. Save (`:270,281`) parses that string. Precision is cut to 2 decimals: input 12.5 saves as 17.68 (true 17.67767).
- Save uses `get_selected_unit()` (`:292`) at click time. Calculate in cm, switch the dropdown to px, Save: the cm number is stored as px.
- No conversion exists, so unit labels are only labels.

### 10. MEDIUM, CONFIRMED: every Calculate shows GIMP message popups, canvas settings unused
- `proportia.py:196` and `:209` call `log_info(...)` with default `user_visible=True`. `core/utils/logging.py:41-43` sends `Gimp.message`.
- `canvas_settings` is read on each click (`:181-182`) and only logged. The canvas size is **never used** in any calculation. Settings are saved but never applied.
- `SettingsManager.canvas_settings` (`settings_manager.py:123-130`) writes a file inside a getter when the value is None.

### 11. MEDIUM, CONFIRMED: settings write on every keystroke, docstring claims debouncing
- `settings_controller.py:50` connects `changed`. Docstring at `:62` says "with debouncing". There is none. Each valid intermediate value ("1", "12", "120") writes the file (`settings_manager.py:179`).

### 12. LOW, CONFIRMED: unit names disagree
- Settings: `inches` (`settings_models.py:12`, XML), and `px` in the enum but not in the settings XML. Proportia dropdown: `cm, in, px` (`structure_notebook.xml:148-150`). Popup: `px, cm, in` (`harmonicMeasure.py:47`).
- Three lists, two spellings for inches. Any future conversion between them breaks.

### 13. LOW, SUSPECTED: group selection resets after each save
- `proportia.py:228-229` removes the model rows past index 1, including the active row, then `set_active(0)` (`:236-237`). The group choice drops to "-- Select Group --". The next save goes to "Default" (`:335-338`).

### 14. LOW, CONFIRMED: delete removes every row with same name and value
- `proportia.py:511-512` matches by `name` and `value`. `Measurement` has no id. Duplicates are all deleted. Rename (`:479-483`) allows duplicate names.

### 15. LOW, CONFIRMED: `get_scale_factor` can divide by zero, and uses max
- `settings_models.py:259-261`: `pixel_width / self.physical_width` raises `ZeroDivisionError` for 0. `validate()` (`:240-251`) does not check the optional fields.
- `max(...)` with the comment "ensure everything fits" would overflow the canvas. `min` fits. Intent is SUSPECTED. Fields are unused today.

### 16. LOW, CONFIRMED: signals connected twice, dead and duplicate code
- `connect_signals` (`ui.py:39-56`) calls `builder.connect_signals(self)`. `window_manager.py:~85` calls `notebook_builder.connect_signals(proportia_ui)` again. The structure XML has no `<signal>` tags, so nothing fires twice today.
- `proportia.py:18-19,27,35`: unused imports. `structure_utilities.py`: `save_data_to_json` (41), `load_json_data` (64, duplicates `file_io.py:71`), `load_measurements_from_file` (87, duplicates `file_io.py:112`), `group_measurements`, `get_unique_groups`, `load_css_for_proportia` (177), `GOLDEN_RATIO`, `SQRT_3`: all unreferenced (grep).
- `toggleOverlayCheck` and `activeGroupDropdown` exist in XML with no code.

### 17. LOW, CONFIRMED: `setttings` misspelling
- Used consistently in 3 places (`window_manager.py:93-94`, `proportia.py:47`). It works. A rename must touch all of them.

## Tests to add (pure, no GIMP)

Blockers for running outside GIMP:
- `structure_utilities.py:13-15` imports `gi` and Gtk at top. `scale_by_sqrt2` is unreachable without GTK.
- `proportia.py:7-9,11` import `gi`, `Gimp` and `core.utils.logging` (which imports `Gimp`).
- `measurement_models.py` and `settings_models.py` are pure. They import without GIMP.
- `settings_manager.py:160` imports `file_io` lazily, and `file_io.py:26` imports `Gimp` inside the function only.
- Minimal seam: move `ProportiaCalculator` and the sqrt2 constant to `core/measure/scaling.py` (no `gi`). Inject a storage path into `SettingsManager`.

| # | Function | Input | Expected |
|---|---|---|---|
| 1 | `scale_by_sqrt2` | 10 | 14.142135623730951 |
| 2 | `calculate_scaled_measurement` | "12.5", "cm" | (17.67766952966369, "17.68 cm") |
| 3 | `calculate_scaled_measurement` | "0" | (0.0, "0.00 cm") |
| 4 | `calculate_scaled_measurement` | "abc", "12,5", "" | (None, error text) each. Proposed: "12,5" parses as 12.5 |
| 5 | `calculate_scaled_measurement` | "nan", "inf", "-1" | (None, error). Today nan and inf return a value: the test fails and shows bug 8 |
| 6 | `Measurement.from_dict` | `{"name":"a","value":"abc"}` | no exception (skip row or 0.0). Today ValueError: bug 5 |
| 7 | `MeasurementCollection.from_dict` | legacy list `[{"name":"a","value":1}]` | name "Imported Measurements", 1 measurement, group "Default", unit "cm" |
| 8 | `MeasurementCollection` round trip | `from_dict(c.to_dict())` with 3 measurements, 2 groups | equal measurements. `get_groups()` returns sorted `["Body","Face"]` |
| 9 | `CanvasSettings.validate` | width 0 with height 600. Width -1. Unit "cm" as str | False in all three. 800x600 with `UnitType.CM`: True |
| 10 | `CanvasSettings.get_scale_factor` | pixel 1000x2000, physical 10x40 | 100.0 today (max). 50.0 if intent is fit. Physical 0: expect None, not ZeroDivisionError |

Add after the seam: `SettingsManager` with a temp path. A corrupt file gives defaults. Save then load gives the same values. An atomic write keeps the old file if `json.dump` raises.

## Structure

Both files exceed 250 lines. `proportia.py` (569) mixes calculation, storage, widget lookup, list rendering, inline editing and popup launching. `structure_utilities.py` (270) mixes math, JSON I/O, grouping, CSS and a GTK helper.

Target classes (dependencies point from UI to core, injected through constructors):

| Class | One job | Takes | Returns |
|---|---|---|---|
| `NumberParser` | parse user decimal text (accepts "12,5", rejects nan and inf) | `str` | `float` or `ParseError` |
| `ScalingCalculator` | scale a value by sqrt(2) | `ScaleRequest(raw_text, unit)` | `ScaleResult(value, unit)` or `ScaleError(message)` |
| `Measurement` (frozen dataclass) | one saved dimension | n/a | guarded `from_dict`, `to_dict` |
| `MeasurementCollection` (frozen, tuple) | immutable set of measurements | n/a | `with_added`, `without`, `renamed`, `groups` return new instances |
| `MeasurementStore` | read and write the collection JSON, atomic write, corrupt file moved aside | `Path` | `MeasurementCollection`, `bool` |
| `UserDataLocator` | give the per-user data folder outside the plug-in folder | app name | `Path` |
| `UnitCatalog` | one list of units (label, enum) used by every dropdown | n/a | `tuple[Unit]` |
| `CanvasSettings` (frozen) | canvas size and unit | n/a | validated value |
| `SettingsStore` | persist `CanvasSettings` atomically | `Path` | `CanvasSettings` |
| `SettingsService` (replaces `SettingsManager`) | hold current settings, notify observers | `SettingsStore` | `CanvasSettings` |
| `SettingsPanel` (replaces `SettingsController`) | bind the 3 widgets, apply on change or on a Save button | `Gtk.Builder`, `SettingsService` | n/a |
| `ProportiaPanel` | wire the sidebar widgets to calculator and store | builder, `ScalingCalculator`, `MeasurementStore` | n/a |
| `MeasurementListView` | render groups and rows, inline edit, delete confirm | `MeasurementCollection` | widgets, emits callbacks |
| `HarmonicMeasureDialog` | collect name, group, unit for one measurement | builder, `MeasurementCollection` | `Measurement` or None |
| `ProportiaStylesheet` | load CSS scoped to the plug-in window (selectors under `#structureNotebook`) | `Path` | n/a |

Housekeeping:
- Delete `structure_notebook_populated.xml`, all `*.xml~`, and the dead functions in item 16 (git history keeps them).
- Rename `core/setttings` to `core/settings` in one commit.
- `file_io.save_json_data` should become the atomic writer used by `MeasurementStore` (it lives outside this area).
