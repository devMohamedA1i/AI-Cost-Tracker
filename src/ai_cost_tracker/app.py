"""FastAPI OpenAI-compatible proxy that records token usage and cost."""

from __future__ import annotations

import time
from contextlib import suppress

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from .pricing import DEFAULT_PRICES, estimate_cost
from .store import UsageStore


class Settings(BaseModel):
    upstream_base_url: str = "http://localhost:11434/v1"
    upstream_api_key: str = ""
    db_path: str = "./data/cost_tracker.db"
    log_errors: bool = True


def _usage(payload):
    u = payload.get("usage") or {}
    return int(u.get("prompt_tokens", 0)), int(u.get("completion_tokens", 0))


def create_app(settings=None, store=None, transport=None, prices=None):
    settings = settings or Settings()
    store = store or UsageStore(settings.db_path)
    app = FastAPI(title="ai-cost-tracker", version="0.1.0")
    app.state.store = store
    app.state.settings = settings

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/stats")
    async def stats(project: str | None = None):
        return {"totals": store.stats(project), "by_model": store.by_model()}

    @app.get("/usage")
    async def usage(limit: int = 50):
        return {"events": store.recent(max(1, min(limit, 500)))}

    @app.post("/v1/chat/completions")
    async def chat(request: Request):
        started = time.perf_counter()
        try:
            payload = await request.json()
        except Exception:
            return JSONResponse(status_code=400, content={"error": {"message": "invalid JSON"}})
        project = request.headers.get("x-project") or payload.get("user") or "default"
        model = str(payload.get("model", "unknown"))
        headers = {"content-type": "application/json"}
        if settings.upstream_api_key:
            headers["authorization"] = f"Bearer {settings.upstream_api_key}"
        url = settings.upstream_base_url.rstrip("/") + "/chat/completions"
        try:
            async with httpx.AsyncClient(transport=transport, timeout=120) as client:
                upstream = await client.post(url, json=payload, headers=headers)
        except httpx.HTTPError as e:
            latency = (time.perf_counter() - started) * 1000
            if settings.log_errors:
                store.record(project, model, 0, 0, 0, latency, 502)
            return JSONResponse(
                status_code=502, content={"error": {"message": str(e), "type": "upstream_error"}}
            )
        latency = (time.perf_counter() - started) * 1000
        prompt_tokens = completion_tokens = 0
        if upstream.status_code < 400:
            with suppress(Exception):
                prompt_tokens, completion_tokens = _usage(upstream.json())
        cost = estimate_cost(model, prompt_tokens, completion_tokens, prices or DEFAULT_PRICES)
        store.record(
            project, model, prompt_tokens, completion_tokens, cost, latency, upstream.status_code
        )
        return Response(
            content=upstream.content,
            status_code=upstream.status_code,
            media_type=upstream.headers.get("content-type", "application/json"),
            headers={"x-estimated-cost-usd": f"{cost:.8f}", "x-project": project},
        )

    return app


def serve(settings):
    uvicorn.run(
        create_app(settings),
        host=settings.host if hasattr(settings, "host") else "127.0.0.1",
        port=8080,
    )
