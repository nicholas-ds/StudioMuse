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

## Setup

### Environment Variables

```bash
export GEMINI_API_KEY='your-gemini-key'
export PERPLEXITY_KEY='your-perplexity-key'
```

### Install the Plugin

```bash
# macOS/Linux
bash studiomuse/install.sh

# Windows (Git Bash)
bash studiomuse/install_windows.sh
```

Manual (Windows): copy the `studiomuse` folder to `%APPDATA%\GIMP\3.0\plug-ins\`.

### Run the Backend

```bash
cd studiomuse/backend
pip install -r requirements.txt
uvicorn api:app --reload
```

### Launch

Open GIMP → open any image → **Extensions > StudioMuse > StudioMuse Suite**

## How ColorBitMagic Works

1. **Create a physical palette**: describe your art supplies (brand, size, product name) and the LLM generates a color list you can save for reuse.
2. **Demystify your palette**: select a GIMP palette and a saved physical palette, then submit. The LLM maps each digital color to the closest physical color in your set, with mixing suggestions where needed.

## License

[LICENSE](LICENSE)
