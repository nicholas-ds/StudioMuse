"""FastAPI layer: wires HTTP to the palette services and maps errors to codes.

Contract: docs/api-contract.md. Run from backend/ with `uvicorn api:app`.
"""

import logging
import os
from collections.abc import Callable, Mapping
from dataclasses import asdict
from typing import Any

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from llm.gemini_llm import GeminiLLM
from llm.json_reply_parser import JsonReplyParser, ReplyFormatError
from llm.llm_types import LLMError, MissingApiKeyError
from llm.perplexity_llm import PerplexityLLM
from llm.provider_registry import ProviderDescriptor, ProviderRegistry, UnknownProviderError
from palette_services import (
    PaletteDemystifyService,
    PaletteReplyError,
    PhysicalPaletteService,
)
from schemas import (
    PaletteDemystifyRequest,
    PaletteDemystifyResponse,
    PhysicalPaletteRequest,
    PhysicalPaletteResponse,
)


def _error_response(status_code: int, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"detail": str(exc)})


def _respond_unknown_provider(request: Request, exc: Exception) -> JSONResponse:
    return _error_response(400, exc)


def _respond_missing_api_key(request: Request, exc: Exception) -> JSONResponse:
    return _error_response(503, exc)


def _respond_upstream_failure(request: Request, exc: Exception) -> JSONResponse:
    return _error_response(502, exc)


_EXCEPTION_HANDLERS: dict[type[Exception], Callable[[Request, Exception], JSONResponse]] = {
    UnknownProviderError: _respond_unknown_provider,
    MissingApiKeyError: _respond_missing_api_key,
    LLMError: _respond_upstream_failure,
    ReplyFormatError: _respond_upstream_failure,
    PaletteReplyError: _respond_upstream_failure,
}


def build_default_registry(environ: Mapping[str, str]) -> ProviderRegistry:
    """Register the real providers. No LLM is built until one is resolved,
    so importing this module never touches the network or checks keys."""
    return ProviderRegistry(
        {
            "gemini": (
                ProviderDescriptor("gemini", "Google Gemini"),
                lambda temperature: GeminiLLM.from_env(temperature, environ),
            ),
            "perplexity": (
                ProviderDescriptor("perplexity", "Perplexity Sonar"),
                lambda temperature: PerplexityLLM.from_env(temperature, environ),
            ),
        }
    )


def create_app(registry: ProviderRegistry) -> FastAPI:
    """Build the app around `registry`: pure wiring, no I/O."""
    app = FastAPI(title="StudioMuse Backend API", exception_handlers=_EXCEPTION_HANDLERS)
    parser = JsonReplyParser()
    demystifier = PaletteDemystifyService(registry, parser)
    palette_drafter = PhysicalPaletteService(registry, parser)

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "providers": [asdict(descriptor) for descriptor in registry.descriptors()],
        }

    @app.post("/palette/demystify", response_model=PaletteDemystifyResponse)
    def demystify(request: PaletteDemystifyRequest) -> PaletteDemystifyResponse:
        return demystifier.run(request)

    @app.post("/palette/create", response_model=PhysicalPaletteResponse)
    def create_palette(request: PhysicalPaletteRequest) -> PhysicalPaletteResponse:
        return palette_drafter.run(request)

    return app


app = create_app(build_default_registry(os.environ))


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    uvicorn.run(app, host="127.0.0.1", port=8000)
