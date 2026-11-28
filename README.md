# StudioMuse

StudioMuse is a GIMP plugin suite for traditional artists. Its tools support work with physical media such as paint and pastels.

ColorBitMagic matches colors from reference photos to physical paint sets. It uses a local FastAPI backend and LLM providers to analyze palettes, suggest physical color matches, and give mixing suggestions.

## Architecture

```
GIMP Plugin (GTK 3)
      │
      │  HTTP (urllib)
      ▼
FastAPI Backend (localhost:8000)
      │
      ├──▶ Google Gemini
      └──▶ Perplexity Sonar
```

## Tech Stack

- **Plugin**: Python, GTK 3 (PyGObject), GIMP 3.x plugin API
- **Backend**: FastAPI, Uvicorn (localhost:8000)
- **LLM Providers**: Google Gemini, Perplexity Sonar

## Tools

**ColorBitMagic**  
Matches colors from a reference image to a physical art supply palette. First, generate a digital copy of your physical palette (e.g. "Mont Marte 52 Piece Oil Pastel Kit"). Then run palette demystification. The LLM gives a color match and mixing suggestions for each color in your GIMP palette.

![Add Palette: the LLM builds a color list from a physical paint set name](docs/images/add-palette.png)

![Palette Demystify: each GIMP palette color with its physical match and mixing suggestions](docs/images/palette-demystify.png)

## Setup

### Install the Plugin

```bash
bash scripts/install.sh
```

This works on Windows (Git Bash), macOS, and Linux. The script refuses to run while GIMP is open. It never kills or starts GIMP. It copies only plugin code. `--dry-run` shows what it would copy. `GIMP_PLUGIN_DIR` overrides the destination.

### Run the Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn api:app --reload
```

### Launch

Open GIMP → open any image → **Extensions > StudioMuse > StudioMuse Suite**

## User data

Settings, saved measurements, physical palettes, and logs live in `studiomuse/` inside the GIMP user folder (`%APPDATA%\GIMP\3.0\studiomuse` on Windows). This folder is outside `plug-ins/`, so reinstalling keeps your data. Data from older versions stored in `plug-ins/` is copied over on first use.

## Configuration

Set these environment variables before you start GIMP and the backend.

```bash
export GEMINI_API_KEY='your-gemini-key'
export PERPLEXITY_KEY='your-perplexity-key'
```

`STUDIOMUSE_API_URL` sets the backend URL for the plugin. It defaults to `http://127.0.0.1:8000`.

## How ColorBitMagic Works

**Prerequisite: a GIMP palette.** ColorBitMagic reads the colors from a palette you make in GIMP. To make one:

- **From an image:** open the Palettes dialog (**Windows > Dockable Dialogs > Palettes**), right-click the list and choose **Import Palette...**, then pick the image as the source.
- **From part of an image:** to analyze one area only (a face, a sky), select it first with the Free Select (Lasso) tool. Then use **Import Palette...** as above and check **Selected pixels only**. The palette holds only the colors inside your selection.
- **By hand:** in the Palettes dialog, right-click and choose **New Palette**. Pick colors from your reference with the Color Picker tool, then click **+** in the Palette Editor to add the foreground color.

1. **Create a physical palette**: describe your art supplies (brand, size, product name) and the LLM generates a color list you can save for reuse.
2. **Demystify your palette**: select a GIMP palette and a saved physical palette, then submit. The LLM maps each digital color to the closest physical color in your set, with mixing suggestions where needed.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Run this from the repo root. It covers plugin logic and the backend.

GIMP smoke check with GIMP's bundled Python:

```bash
"<GIMP install>/bin/python.exe" tests/gimp/smoke_import.py
```

It prints `SMOKE OK` on success. Inside GIMP: **Extensions > StudioMuse > StudioMuse Test** builds every tab and reports failures.

## License

[LICENSE](LICENSE)
