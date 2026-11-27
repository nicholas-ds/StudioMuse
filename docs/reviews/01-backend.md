# 01 Backend review (FastAPI + LLM layer)

Paths are relative to StudioMuse/backend unless noted. Read-only review.

## Bugs (most severe first)

### 1. HIGH CONFIRMED - the two endpoints expect different call_api return types
- api.py:99-101 does `llm_response["text"]` and `["raw_response"]` (dict contract, only GeminiLLM, gemini_llm.py:84-87).
- api.py:152 does `content = llm.call_api(prompt)` (str contract, BaseLLM/PerplexityLLM, base_llm.py:99).
- Trigger A: POST /palette/demystify with llm_provider "perplexity". call_api returns str, so `str["text"]` raises TypeError and the client gets a 500.
- Trigger B: POST /palette/create with llm_provider "gemini". The dict holding the SDK response object is returned as "response". FastAPI cannot serialize it, so 500. The plugin (colorBitMagic.py:421) expects a str anyway.
- Cause: no shared return type. BaseLLM.call_api is annotated `-> str`, Gemini overrides it with `-> Dict`.
- Defaults hide it today: the plugin hardcodes gemini for demystify (api_client.py:81) and perplexity for create (api_client.py:98). create_physical_palette takes llm_provider as a parameter, so any caller that changes it breaks.

### 2. HIGH CONFIRMED - Gemini response.text may be None, the endpoint crashes with a misleading error
- gemini_llm.py:85 returns `response.text` unchecked. The SDK gives None on safety block, empty candidates, or MAX_TOKENS with no text part.
- api.py:104 `repr(content[:300])` raises `TypeError: 'NoneType' object is not subscriptable`. The user sees that text and the real cause (blocked or truncated) is lost.
- Trigger: a thinking model (default gemini-3.1-pro-preview, gemini_llm.py:18) uses the 8192 token budget (gemini_llm.py:20) on reasoning. An empty string passes through as success:true, response:"".

### 3. MEDIUM CONFIRMED - demystify returns model text unparsed, with no fence stripping or validation
- api.py:107-111 returns raw `content` as "response". The prompt (prompts.py:19) asks for JSON only, but models often wrap output in ```json fences.
- Fence stripping exists only in the plugin for the create flow (colorBitMagic.py:423-425). The backend never cleans or validates and always returns success:true, even for non-JSON. Same for /palette/create (api.py:155-159).
- Result: every consumer re-implements cleaning, and malformed output is a 200.

### 4. MEDIUM CONFIRMED - missing API keys fail late and unevenly
- Gemini: api_key=None (gemini_llm.py:34), then `genai.Client(api_key=None)` raises at first get_llm (llm_service_provider.py:39), inside the endpoint try, giving a 500 with SDK text. Not at startup, and no clear "GEMINI_API_KEY not set" message.
- Perplexity: base_llm.py:83 builds `Authorization: Bearer None` and sends it. The user gets a 401 wrapped as "Error calling API: 401 Client Error..." (base_llm.py:106). PerplexityLLM does not accept api_key (perplexity_llm.py:11-29), so tests cannot inject one.
- Nothing loads a .env (no load_dotenv call under StudioMuse/), yet python-dotenv is in backend/requirements.txt. Env vars must exist in the shell that starts uvicorn.

### 5. MEDIUM CONFIRMED - timeouts disagree
- Plugin: demystify 120 s (api_client.py:86), create 30 s default (api_client.py:109).
- Backend: Perplexity call uses timeout=30 (base_llm.py:90). Gemini call has no timeout (gemini_llm.py:77).
- sonar-pro does live web search (prompts.py:35 asks it to search online) and can exceed 30 s. Client and server then time out at about the same moment.
- A Gemini hang is bounded only by the plugin's 120 s, and the server thread keeps running afterward.

### 6. MEDIUM CONFIRMED - config.py is dead code that disagrees with the backend and can break import
- Nothing imports it. /config (api.py:56-69) hardcodes host, port 8000, provider gemini, temperature 0.7. Config defaults use temperature 0.2 (config.py:37). uvicorn.run hardcodes port 8000 (api.py:171). The env overrides in CLAUDE.md (STUDIOMUSE_API_PORT etc.) do nothing.
- If imported: `int(port)` / `float(temp)` raise ValueError at import on bad env text (config.py:75, 83). `Config()` runs at module import (config.py:112) and mkdirs the config dir.
- config.py:61-62: with no APPDATA the path becomes `Path("")/"GIMP"/...`, a directory relative to the cwd.
- config.py:66: Linux uses the macOS `Library/Application Support` path.
- config.py:106: `open(...,"w")` truncates in place, so a crash mid-write leaves corrupt JSON. A corrupt file is swallowed by `except Exception` plus print (config.py:52) and silently reverts to defaults. No lock around _config.

### 7. MEDIUM CONFIRMED - "test-provider" registration is broken and public
- api.py:29 registers BaseLLM as "test-provider". /health advertises it (api.py:50). get_llm("test-provider", temperature=..) calls `BaseLLM(temperature=..)`, but model and api_url are required (base_llm.py:20-21), so TypeError and 500.
- Providers are registered twice: api.py:29-31 and llm_service_provider.py:53-54 (lazy).

### 8. LOW CONFIRMED - unknown provider and bad temperature become 500, not 4xx
- llm_service_provider.py:29 raises ValueError("Unknown LLM provider"). The blanket `except Exception` (api.py:115, 164) turns it into 500. It should be 400/422.
- temperature: float has no bounds (api.py:33, 37). A value like 5 or -1 goes to the vendor, and the vendor error becomes 500.
- Env temperature parsing (`float(temp)`) exists only in dead config.py. The provider ignores env.

### 9. LOW CONFIRMED - instance cache is unbounded and not thread-safe
- llm_service_provider.py:32-36 keys on every kwarg, including float temperature. Each distinct value builds a new client (new genai.Client) that is never evicted. Endpoints are sync `def`, so they run in a thread pool, and the check-then-set on _instances can double-create. Small impact for a local tool.

### 10. LOW - Gemini top_k=0 and unused max_output_tokens
- gemini_llm.py:73 passes top_k=0. SUSPECTED invalid for the Gemini API (expects a positive value or None).
- base_llm.py:17 max_output_tokens=500 is never put in the Perplexity payload (base_llm.py:48-52). CONFIRMED dead for non-Gemini.

### 11. LOW CONFIRMED - logging
- No API key is logged or echoed. Errors contain only the exception text and URL.
- api.py:92 logs the user's full entry_text and api.py:104 logs 300 chars of model output at INFO. base_llm.py:77 logs the first 50 chars of every prompt.
- logging.basicConfig is called in 4 modules (api.py:8, base_llm.py:8, perplexity_llm.py:7, llm_service_provider.py:5). Only the first call wins.

### 12. LOW CONFIRMED - plugin loses the server error detail (outside my files)
- api_client.py:42 returns e.reason ("Internal Server Error") for HTTPError and drops the JSON `detail` the backend builds (api.py:116). The user never sees the key or 4xx cause, which defeats the backend messages.

### 13. LOW SUSPECTED - requirements and launch
- Root requirements.txt lists pydantic, requests, google-genai, fastapi unpinned, without uvicorn, under the comment "GIMP plugin dependencies". backend/requirements.txt adds uvicorn and unused python-dotenv. Two files for one backend invite drift.
- `from llm...` imports and `uvicorn.run("api:app", reload=True)` (api.py:171) require cwd == backend/.

### Checked, no bug
- Prompt formatting: palette_dm_prompt.format (api.py:92-95) escapes its literal JSON braces (`{{`), and user text is only substituted as a value, so braces in input are safe. add_physical_palette_prompt is concatenated, not formatted (api.py:149).
- Request models match the client: gimp_palette_colors {"Color n":{R,G,B,A}} fits Dict[str,Dict[str,float]], physical_palette_data is a list of str, entry_text is str (api_client.py:71-83, 99-103).

## Tests to add (pytest, FastAPI TestClient, mock the LLM, never the network)

Seam: both endpoints call LLMServiceProvider.get_llm. Use `monkeypatch.setattr(LLMServiceProvider, "get_llm", lambda name, **kw: FakeLLM(...))`. For BaseLLM HTTP tests, patch `llm.base_llm.requests.post`. For Gemini, set `gemini._client = FakeClient()` (PrivateAttr allows it) or patch `google.genai.Client`.

1. test_demystify_with_str_returning_llm: FakeLLM.call_api returns "x". Expect 200 or a clean 4xx. Today 500 TypeError (bug 1).
2. test_create_with_dict_returning_llm: FakeLLM returns {"text":"{}","raw_response":object()}. Expect "response" is a str. Today a serialization 500 (bug 1).
3. test_gemini_text_none_gives_clear_error: fake response.text=None. Expect 502 whose detail says empty or blocked, not NoneType (bug 2).
4. test_demystify_strips_json_fences: FakeLLM returns "```json\n[{...}]\n```". Expect parseable JSON text. A non-JSON reply must give an error, not success (bug 3).
5. test_unknown_provider_is_4xx: llm_provider "nope" expects 400/422. Parametrize temperature 5 and -1 expecting 422 (bug 8).
6. test_missing_api_keys_raise_clear_error: delenv GEMINI_API_KEY and PERPLEXITY_KEY, construct each, expect a specific "not set" error. Assert requests.post was never called (bug 4).
7. test_base_llm_response_shapes: patch requests.post to return {"choices":[]}, {}, a body whose .json() raises, and status 500. Expect a typed LLM error each time, no KeyError. Also assert the timeout kwarg and Authorization header.
8. test_health_lists_only_constructible_providers: for each name in /health, get_llm(name, temperature=0.5) with keys set and fake client must not raise. Fails for "test-provider" (bug 7). Add a cache test (same kwargs returns same instance).

Also useful if config.py stays: tmp_path with a corrupt config.json (expect defaults plus a warning) and a bad STUDIOMUSE_API_PORT (expect a clear error).

## Structure

1. Two incompatible call_api contracts (base_llm.py:64 vs gemini_llm.py:54). The base class does not hold the shared behavior (parse, validate, error wrap) and the subclass changes the signature. Target:
   - `LLMResult` frozen dataclass (text: str, provider: str).
   - `BaseLLM` (ABC) with concrete `complete(prompt) -> LLMResult` that calls abstract `_send(prompt) -> str`, validates non-empty text, and raises `LLMError`.
   - `PerplexityLLM._send` does the HTTP, `GeminiLLM._send` calls the SDK. Nothing else differs.
2. BaseLLM is a Pydantic model that also does HTTP and holds the key (base_llm.py:11). Config data, payload building, and network I/O are mixed. Target: `LLMSettings` frozen dataclass (model, temperature, max_tokens, timeout, api_key) injected by constructor, plus an injected `ChatCompletionsClient` as the network edge (this is the test seam). Headers are built twice today (base_llm.py:54 and 81) and the inline copy wins.
3. Provider resolution is scattered (api.py:27-31, llm_service_provider.py:48-55, endpoint defaults api.py:33,37, plugin api_client.py:81,98). Target: one `LLMProviderRegistry` instance built at startup with `resolve(name, temperature) -> BaseLLM` raising `UnknownProviderError` (mapped to 400). No class-level mutable globals and no lazy _initialized flag. Labels and capabilities come from a `ProviderDescriptor` that /health returns.
4. Endpoints hold business logic and I/O (api.py:82-168). Both repeat the same ten steps (DRY). Target: `PaletteDemystifyService` and `PhysicalPaletteService`, each `run(request) -> typed result`. Routers only translate LLMError and UnknownProviderError to HTTP via one FastAPI exception handler. A pure `PromptRenderer` wraps prompts.py.
5. Missing `JsonReplyParser`. Fence stripping and JSON validation live in the plugin (colorBitMagic.py:423). Target: a pure backend class `parse(text) -> Any` used by both services, with typed Pydantic response models instead of {"success","response","provider"} dicts carrying a raw string.
6. Config is an unused singleton with hidden state. Delete it, or replace with a `BackendSettings` frozen dataclass built by a pure `from_env(environ: Mapping)` and passed to `create_app(settings, registry)`. Platform paths go to `ConfigPathResolver`, file I/O to `ConfigFileStore` with atomic write (temp file plus os.replace). /config then reports real values.
7. Module-level side effects: logging.basicConfig in four modules, Config() at import, provider registration at import in api.py. Target: configure logging once and build dependencies in `create_app`, so `TestClient(create_app(fake_settings, fake_registry))` is trivial.
8. Type hygiene: get_llm returns Any, register_provider takes bare Type, call_api annotated `-> str` but the subclass returns Dict, `raw_response` is fetched and never used (api.py:101). Unused imports in api.py (Optional, Any, datetime) and base_llm.py (os).
