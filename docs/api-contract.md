# StudioMuse HTTP contract (backend <-> plugin), decided by the orchestrator

Base URL: env `STUDIOMUSE_API_URL`, default `http://127.0.0.1:8000`.
Errors: every non-2xx body is JSON `{"detail": "<human readable message>"}` (FastAPI default for HTTPException; 422 validation bodies have a list in detail).

## GET /health
200: `{"status": "ok", "providers": [{"name": "gemini", "label": "Google Gemini"}, {"name": "perplexity", "label": "Perplexity Sonar"}]}`

## POST /palette/demystify
Request: `{"gimp_palette_colors": {"Color 1": {"R": 0.5, "G": 0.2, "B": 0.1, "A": 1.0}, ...}, "physical_palette_data": ["Ultramarine", ...], "llm_provider": "gemini", "temperature": 0.7}`
- gimp_palette_colors: at least 1 entry; R, G, B, A floats in 0..1 (sRGB).
- physical_palette_data: at least 1 non-empty string.
- temperature: 0.0..2.0. llm_provider: a registered name.
200: `{"provider": "gemini", "mappings": [{"gimp_color_name": "Color 1", "rgb_color": "rgb(0.5, 0.2, 0.1)", "physical_color_name": "Burnt Sienna", "mixing_suggestions": "..."}]}`
- The backend parses the model reply with JsonReplyParser. The reply must be a JSON array of objects. Missing string fields become "". Anything else is a 502.
400: unknown provider. 422: invalid request. 502: LLMError or unusable model reply (detail says why).

## POST /palette/create
Request: `{"entry_text": "Mont Marte 52 Piece Oil Pastel Kit", "llm_provider": "perplexity", "temperature": 0.7}` (entry_text non-empty after strip).
200: `{"provider": "perplexity", "palette": {"set_name": "...", "colors": ["...", ...], "piece_count": 52, "additional_notes": ""}}`
- The model reply must be a JSON object with set_name (str), colors (non-empty list of str), piece_count (int, or a string of digits converted to int, or null). additional_notes defaults to "".
400 / 422 / 502 as above.
