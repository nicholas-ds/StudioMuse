# Review 05: startup, wiring, packaging, test strategy

Scope: studiomuse.py, window_manager.py, __init__ files, installers, .gitignore, requirements, main_window.xml, visionlab XML, plus a repo-wide test plan.
Read only. Nothing was run. Paths are relative to E:\repos\StudioMuse\StudioMuse unless stated.
Totals: 2 high, 4 medium, 7 low. 13 findings. 12 CONFIRMED, 1 SUSPECTED (B13), plus a SUSPECTED sub-claim in B4.

## 1. Bugs (ranked)

### HIGH

**B1 (CONFIRMED). A UI load failure leaves the plugin hung in Gtk.main().**
- core/window_manager.py:46-48: `except Exception as e: Gimp.message(...); print(...)`. It never re-raises.
- studiomuse.py:105-108: `window_manager.load_main_ui()` then `Gtk.main()`. The `try` around it only catches exceptions, and none arrive.
- Trigger: `ui/main_window.xml` is missing or malformed. `add_from_file` raises and is swallowed. No window shows. `Gtk.main()` runs with nothing to call `main_quit`. The plugin process never returns and GIMP shows the procedure as busy forever.
- Fix at the source: let `load_main_ui` raise. Call `Gtk.main()` only after it succeeds.

**B2 (CONFIRMED). Every install deletes the user's saved settings and measurements.**
- install.sh:46 `rm -rf "$GIMP_PLUGIN_DIR/studiomuse"`. Same in install_windows.sh and install_windows.py (`shutil.rmtree`).
- The app writes user data inside that folder:
  - core/setttings/settings_manager.py:66 `get_plugin_storage_path("settings.json", "studiomuse")`.
  - tools/structure/proportia.py:215 `get_plugin_storage_path("data/tools/structure/saved_dimensions.json", "studiomuse")`. The repo also ships a `data/` copy of this file, so an install overwrites the user's file with the repo copy.
  - core/utils/logging.py:25 writes `logs/` inside the plugin folder.
- Trigger: the user saves canvas settings or measurements, then re-runs any installer. All of it is gone.
- Palettes go to the sibling folder `plug-ins/colorBitMagic/` (palette_processor.py:34), so they survive. That folder sits inside `plug-ins/`, so GIMP scans it. See B13.
- Fix: write user data under a folder outside the plugin folder. Have the installer replace only code.

### MEDIUM

**B3 (CONFIRMED). Any import failure kills the plugin with no user message, and the test procedure dies with it.**
- studiomuse.py:44-51: `from core.window_manager import WindowManager`. On failure the code does `print(...); sys.exit(1)`.
- core/window_manager.py:7 `from tools.analysis.colorbitmagic.colorBitMagic import ColorBitMagic` is a top-level import. An error in one tool removes both procedures. GIMP only logs that the plugin failed to query.
- `studio-muse-test` (studiomuse.py:63-82) cannot report the error, because it is never registered.
- Fix: import tools lazily inside `run`. Report the traceback through `Gimp.message`.

**B4 (force kill CONFIRMED, detection SUSPECTED). install.sh kills GIMP and loses unsaved work.**
- install.sh:21-33: `pkill gimp` and `taskkill /IM gimp.exe /F`. The force kill discards unsaved images and gives no prompt.
- install.sh:20 `pgrep -x "gimp"` matches the exact name. GIMP 3 may run as `gimp-3.0` or `gimp-3`, so the check may never match. Then the install replaces files under a running GIMP.
- In Git Bash, `/IM` and `/F` may be rewritten as paths unless written `//IM //F`.
- The script starts GIMP again even when it was not running.
- Fix: warn and exit if GIMP runs. Never force kill.

**B5 (CONFIRMED). Documented install commands do not match the folder name.**
- CLAUDE.md and README.md:44,47,55 say `bash studiomuse/install.sh` and `cd studiomuse/backend`. The tracked folder is `StudioMuse/`.
- Trigger: a fresh clone on Linux (case-sensitive) fails with "No such file". It works on Windows and default macOS only by case folding.
- The installers target lowercase `studiomuse` as the destination. That is correct, because GIMP needs the folder name to equal `studiomuse.py`.
- .gitignore also has a stray `studioMuse/vendored/` line.

**B6 (CONFIRMED). The installers copy too much, and one hardcodes a user.**
- install.sh:41, install_windows.sh:14 `cp -r "$SCRIPT_DIR"/*`; install_windows.py:20 `copytree(script_dir, ...)`. Copied items:
  - `docs/` (gitignored but present on disk), `vendored/` (untracked), `backend/` (server and requirements).
  - `__pycache__/`, `logs/`, `ui/structure/*.xml~` (tracked backups), `structure_notebook_populated.xml`.
  - The three installer scripts.
- install_windows.sh:3 `GIMP_PLUGIN_DIR="/c/Users/17174/AppData/Roaming/GIMP/3.0/plug-ins"`. This fails for any other user or drive.
- Duplication: install.sh already handles `MINGW*|MSYS*|CYGWIN*` (install.sh:12-14), so install_windows.sh is redundant. install_windows.py repeats the same remove, copy, chmod logic a third time.
- Executable bit: git mode is 100644 for studiomuse.py. install.sh runs `chmod +x` (line 44), so the script path works. A manual copy on Linux or macOS gives a plugin GIMP ignores. Fix once with `git update-index --chmod=+x`.

### LOW

**B7 (CONFIRMED). Debug `Gimp.message` calls pop up on every start.**
- core/window_manager.py:66,68,75,82,97: "Loading notebook: ...", "Successfully loaded builder ...", "Settings controller initialized".
- GIMP shows these in its message console. Users see 8 or more messages on every launch.
- Use `log_debug`, which does not call `Gimp.message`.

**B8 (CONFIRMED). Requirements files are wrong and unpinned.**
- requirements.txt: the comment says "GIMP plugin dependencies" and lists pydantic, requests, google-genai, fastapi.
  - The plugin imports none of them. Grep of core/ and tools/ finds only `gi`, stdlib, and `urllib` (api_client.py:6).
  - Plugin code cannot `pip install` into GIMP, per CLAUDE.md.
  - It omits `uvicorn`, which backend/api.py:2 imports.
  - It is a stale subset of backend/requirements.txt.
- backend/requirements.txt: `python-dotenv>=1.0.0` is never imported (grep for `dotenv` gives 0 hits).
- backend/llm/base_llm.py:4 `import requests` is listed. Only `>=` lower bounds are used and the root file has no versions. No lock file exists.
- Fix: delete the root file, drop dotenv, pin or constrain the rest.

**B9 (CONFIRMED). `.claude/settings.local.json` is tracked.**
- `git ls-files` lists it. .gitignore has no `.claude/` rule.
- Content: permission allow rules with machine paths such as `C:\\ProgramData\\miniforge3\\Scripts\\conda.exe`. I found no secrets.
- Also not ignored: `*~` backups (tracked: structure_notebook.xml~, structure_notebook_populated.xml~) and `logs/`.
- Fix: `git rm --cached`, then add `.claude/settings.local.json`, `*~` and `logs/` to .gitignore.

**B10 (CONFIRMED). sys.path edits are unnecessary and risky.**
- studiomuse.py:21-33 inserts the plugin dir, `vendored/`, and `core/` at position 0.
- All imports use `core.xxx`. Putting `core/` on the path exposes top-level names `utils`, `models`, `setttings` that can shadow other packages. It also allows double imports of one file under two names.
- `vendored/` holds requests, urllib3, certifi, idna, charset_normalizer. They load first and shadow GIMP's own copies. The plugin does not use them. The folder is gitignored, so a fresh clone behaves differently from the dev machine.

**B11 (CONFIRMED). `tools/` is a namespace package, and a second `tools` sits under core.**
- No `__init__.py` in `tools/`, `tools/analysis/`, `tools/analysis/colorbitmagic/`, `tools/structure/`, `core/utils/tools/`, `core/utils/tools/structure/`.
- It works on Python 3 now. But `core/utils/tools/structure/` repeats the name `tools`. Any other `tools` package earlier on the path breaks `from tools.structure...`. It also confuses pytest (see section 2.3).

**B12 (CONFIRMED). Logging side effects at import.**
- core/models/palette_processor.py:15 calls `logging.basicConfig(level=logging.INFO)` at import. It reconfigures the root logger inside GIMP's process.
- core/utils/logging.py:5 imports `Gimp` at top level and line 61 runs `root_logger = setup_studio_logger()` at import. It also pulls GIMP into every logging call, so no pure module can log under pytest.

**B13 (SUSPECTED). Smaller GIMP and GTK registration issues.**
- ui/main_window.xml:5 uses `GtkApplicationWindow` but no `Gtk.Application` is ever created. GTK 3 may print warnings. `GtkWindow` is the safer type.
- studiomuse.py:44-52: the test procedure has no `set_documentation` or `set_attribution`. GIMP may warn at registration.
- studiomuse.py:99-110: `run_mode` is ignored, so a non-interactive call opens a GUI and blocks.
- The sibling folder `plug-ins/colorBitMagic/` (palette_processor.py:34) has no executable. GIMP scans it for nothing.

### Checked and clean
- `do_query_procedures`, `do_create_procedure` and `run(procedure, run_mode, image, drawables, config, run_data)` match GIMP 3.0. `new_return_values(status, GLib.Error())` is correct.
- `visionlabNotebook` exists (visionlab_notebook.xml:4) and has no `<signal>` handlers, so `connect_signals(self)` is safe. It is an empty placeholder tab with two empty boxes.
- Notebook ids `analysisNotebook`, `structureNotebook`, `settingsNotebook` exist in their XML files.
- Window destroy calls `Gtk.main_quit()` once (guarded by `is_closing`).
- The plugin never imports backend, and backend never imports core. No module-level import cycle (api_client.py:64 and file_io.py:26 import lazily).

## 2. Test strategy

### 2.1 Module classification

| Module | Class | Reason / seam |
|---|---|---|
| core/models/measurement_models.py | pure | dataclasses only |
| core/models/palette_models.py | pure | dataclasses only |
| core/setttings/settings_models.py | pure | dataclass and Enum |
| core/setttings/settings_manager.py | needs-mock (file) | singleton; lazy `file_io` import at :65 |
| core/utils/file_io.py | needs-mock (file) | `Gimp.directory()` at :26 is lazy; `save/load_json_data` and `normalize_measurement_data` work with tmp_path |
| core/utils/api_client.py | needs-mock (network) | urllib; lazy palette_processor at :64 |
| core/utils/validation.py | pure logic, **seam** | `from gi.repository import Gtk` at :8 |
| core/utils/tools/structure/structure_utilities.py | pure logic, **seam** | `scale_by_sqrt2`, `group_measurements`, `get_unique_groups`, `load_measurements_from_file` are pure; `gi` at :13-15 |
| core/models/palette_processor.py | pure logic, **seam** | `gi` at :6 and `Gegl.Color` in a signature at :96 (evaluated at def time) |
| core/utils/colorBitMagic_utils.py | mixed, **seam** | `clean_and_verify_json` (:187) is pure; `gi` at :1-3 |
| core/utils/logging.py | needs-GIMP | `Gimp.message`; `Gimp` at :5 |
| core/utils/ui.py | needs-GTK | Builder, dialogs, CSS |
| core/window_manager.py | needs-GIMP/GTK | composition root |
| tools/structure/proportia.py | mixed | `ProportiaCalculator` (:49) is pure; `ProportiaUI` is GTK |
| tools/structure/harmonicMeasure.py | needs-GTK | popup UI |
| tools/analysis/colorbitmagic/colorBitMagic.py | needs-GTK, needs-mock | UI plus API calls |
| studiomuse.py | needs-GIMP | `Gimp.main` at import |
| backend/config.py | needs-mock (file/env) | singleton |
| backend/llm/prompts.py | pure | prompt formatting |
| backend/llm/base_llm.py | needs-mock (network) | `requests.post` at :86 |
| backend/llm/gemini_llm.py, perplexity_llm.py | needs-mock (network/env) | lazy `google.genai` import at :40 |
| backend/llm/llm_service_provider.py | pure | registry |
| backend/api.py | needs-mock | TestClient with a fake provider |

### 2.2 Import seams and minimal fixes

1. `validation.py:8`, `structure_utilities.py:13-15`: move the Gtk import into the functions that use it (`show_message`, `load_css_for_proportia`, `apply_css_class`).
2. `palette_processor.py:6-9,96`: import Gimp and Gegl inside `convert_gegl_to_color_data`. Quote the annotation (`"Gegl.Color"`) or add `from __future__ import annotations`.
3. `colorBitMagic_utils.py:1-3`: move `clean_and_verify_json` into a gi-free module (for example `core/utils/json_cleaning.py`). It parses every LLM reply and is the highest-risk pure code. It currently calls `log_error` from palette_processor.
4. `proportia.py:49-75`: `ProportiaCalculator` shares a file with GTK code. Move it to a gi-free module.
5. `logging.py:5`: import `Gimp` inside `_log`, only when `user_visible`. Then `log_*` calls work under pytest with no stub.
6. Fallback if a seam stays: stub `gi` in conftest (below). Acceptable for a first pass. The fixes above cost less than carrying a stub.

### 2.3 Layout and tools

```
tests/
  conftest.py                # sys.path -> StudioMuse/, gi stub, tmp storage fixture
  fakes/gi_stub.py           # MagicMock tree for gi.repository (Gimp, Gtk, Gegl, GLib)
  unit/
    core/   test_measurement_models.py, test_settings_models.py, test_validation.py,
            test_structure_utilities.py, test_file_io.py, test_json_cleaning.py,
            test_palette_processor.py, test_settings_manager.py
    tools/  test_proportia_calculator.py
  backend/
    conftest.py              # FakeLLM, env fixture, TestClient(app)
    test_api.py, test_llm_service_provider.py, test_prompts.py, test_config.py,
    test_base_llm.py         # mock requests.post
  integration/
    test_api_client.py       # urllib mocked
  gimp/
    smoke_batch.py, run_smoke.ps1   # needs GIMP (section 2.4)
pytest.ini                   # pythonpath = StudioMuse, testpaths = tests
```

- Tools: pytest, pytest-cov, `fastapi.testclient.TestClient`, `unittest.mock` (`patch`, `MagicMock`), `monkeypatch`, `tmp_path`.
- `pythonpath = StudioMuse` is required. The code imports `core.*` and `tools.*`, not `StudioMuse.core`. `StudioMuse/__init__.py` exists, so pytest's default import mode would put the repo root on the path and the imports would fail (B11).
- gi stub in conftest, installed before any import:
  ```python
  import sys; from unittest.mock import MagicMock
  gi = MagicMock(); sys.modules.update({"gi": gi, "gi.repository": gi.repository})
  ```
  Use it only for tests that cannot avoid it. Mark them `@pytest.mark.stubbed_gi`.
- Isolate storage: a fixture patches `file_io.get_plugin_storage_path` to return `tmp_path`. It resets the `SettingsManager` and `Config` singletons (`_instance = None`) after each test.
- Backend tests put `StudioMuse/backend` on `sys.path` (api.py uses bare `from llm...`). Set `GEMINI_API_KEY=x` in the fixture. Register a `FakeLLM` whose `call_api` returns a canned string.

### 2.4 In-GIMP smoke test

- Make `studio-muse-test` real. Today it only prints a message and never touches the UI or a tool (studiomuse.py:63-82). It should build every notebook from `ui/` and return `EXECUTION_ERROR` on any exception.
- Batch run: GIMP 3 console mode with the Python interpreter, for example
  `gimp-console-3.0 -i --batch-interpreter=python-fu-eval -b "import runpy; runpy.run_path(r'tests/gimp/smoke_batch.py')" -b "Gimp.quit(True)"`
  The exact flags are SUSPECTED. Verify them on the installed GIMP build.
- `smoke_batch.py` should add `StudioMuse/` to `sys.path`, import `core.window_manager`, load each `ui/<category>/<category>_notebook.xml` with `Gtk.Builder`, assert each `<category>Notebook` id exists, and print `SMOKE OK`. The wrapper script fails on a missing `SMOKE OK` or a non-zero exit.
- Gtk widgets need a display. On Linux use `xvfb-run`. On Windows use an interactive session.

### 2.5 Ten highest-value tests (rank order)

1. `clean_and_verify_json`: fenced ```json, bare fence, trailing fence, invalid JSON returns `{"error": ...}` (colorBitMagic_utils.py:187).
2. Backend `POST /palette/demystify` and `/palette/create` with a fake LLM: 200 path, and a provider error gives a clear 4xx or 5xx body (api.py).
3. `LLMServiceProvider.get_llm`: unknown provider, missing API key, default from env (llm_service_provider.py).
4. `ProportiaCalculator.calculate_scaled_measurement` and `scale_by_sqrt2`: negative, non-numeric, zero, rounding (proportia.py:52, structure_utilities.py:25).
5. `file_io.save_json_data`, `load_json_data`, `normalize_measurement_data` with `tmp_path`: missing file, corrupt JSON, nested dirs (file_io.py:38-165).
6. `load_measurements_from_file` and `group_measurements`: old and new formats, empty file (structure_utilities.py:87-170).
7. `BackendAPIClient._make_request`: HTTP error, timeout, connection refused, bad JSON (api_client.py). Mock `urllib.request.urlopen`.
8. Palette round trip: `PaletteData` to dict to JSON and back; `PaletteProcessor.save_palette` and `load_palette` with `base_dir=tmp_path` (palette_processor.py:29-95).
9. `SettingsManager` persistence and observer notification, with singleton reset (settings_manager.py:37-109).
10. GIMP smoke test: plugin registers, all notebooks load, `studio-muse-test` returns SUCCESS. It would have caught B1 and B3.

Cheap extras: `validate_numeric` bounds, `Config` env-over-file priority, and a static test that every `ui/*_notebook.xml` is well-formed and has its `<category>Notebook` id.

## 3. Structure

### Dependency direction
- Intended: `studiomuse.py` (edge) to window manager to tools to core. Actual: `core/window_manager.py` lives in core and imports `tools.*`, while tools import `core.*`. That is a package-level cycle. The composition root must not live in `core/`.
- `core/utils/ui.py`, `validation.py` and `structure_utilities.py` import Gtk but live in `core/`, so core is not GTK-free. Logic and UI are mixed in `colorBitMagic_utils.py`, `proportia.py` and `palette_processor.py`.
- Plugin/backend boundary is clean at import level. It leaks only through the HTTP payload shape (api_client.py:100-105 vs the models in api.py). No shared schema or contract test exists.

### Layout problems
- `core/setttings/` is misspelled (three t's). It is imported at window_manager.py:93-94 and proportia.py:47.
- `core/utils/tools/structure/structure_utilities.py` nests a fake `tools/` inside `utils/`. It duplicates `file_io`: `save_data_to_json` and `load_json_data` (structure_utilities.py:41,64) vs `save_json_data` and `load_json_data` (file_io.py:38,71). `populate_dropdown` is defined twice (ui.py:139, colorBitMagic_utils.py:12). `log_error` is defined in palette_processor.py:18 and logging.py.
- Shipped dead weight: `structure_notebook_populated.xml` and both `*.xml~` (no Python file references them), `docs/`, `vendored/`, and an empty `StudioMuse/__init__.py` (no code imports `StudioMuse.*`).
- Files over 250 lines: `proportia.py` (569), `colorBitMagic.py` (500), `ui.py` (344), `colorBitMagic_utils.py` (316), `structure_utilities.py` (270).
- `visionlab` is an empty placeholder tab that ships to users.

### Target layout

```
StudioMuse/                  # installs to .../plug-ins/studiomuse/
  studiomuse.py              # edge: registration only
  app/
    window_manager.py        # composition root (moved out of core)
    ui_loader.py
  core/                      # no gi; pure and testable
    models/    (measurement, palette, settings dataclasses)
    services/  (palette_processor, proportia_calculator, json_cleaning, settings_manager)
    storage/   (json_store.py, storage_paths.py)
  tools/
    __init__.py
    analysis/colorbitmagic/  # controller only
    structure/               # proportia, harmonic_measure controllers
  gtk/                       # css_loader, dialogs, widget helpers (all Gtk imports here)
  ui/                        # XML and CSS only
  data/                      # seed data only; user data goes outside the plugin folder
backend/                     # repo root, not shipped to GIMP
  api.py  config.py  llm/  requirements.txt
tests/                       # section 2.3
scripts/install.py           # one installer for all OSes, copies an allow-list
```

- The installer copies an allow-list (`studiomuse.py`, `app/`, `core/`, `tools/`, `gtk/`, `ui/`, `data/`). It stops when GIMP runs.
- Moving `backend/` out of the plugin folder stops it shipping into GIMP and makes the split visible in the tree.
