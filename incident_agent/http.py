"""HTTP adapter implementing docs/contracts.md POST /check."""

from __future__ import annotations

import json
from typing import Any

from fastapi import FastAPI, Request

from .models import (
    GithubConfig,
    ModelConfig,
    Repository,
    SdkEvent,
    ingest_events,
)
from .workflow import run_workflow

app = FastAPI()

MAX_BODY_BYTES = 4 * 1024 * 1024


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/check")
async def check(request: Request) -> dict:
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        return {"error": "INPUT_LIMIT"}
    try:
        payload: dict[str, Any] = json.loads(body)
        if not isinstance(payload, dict):
            raise ValueError("body must be an object")
    except ValueError:
        return {"error": "UNKNOWN_OPERATION"}
    operation = payload.get("operation")
    try:
        if operation == "ingest":
            filters = {k: payload[k] for k in ("runId", "release") if payload.get(k) is not None}
            incidents, rejected = ingest_events(payload.get("events", ""), filters)
            return {"incidents": incidents, "rejected": rejected}
        if operation == "run":
            input_data = payload.get("input") or {}
            return run_workflow(
                repository=Repository.model_validate(input_data["repository"]),
                event=SdkEvent.model_validate(input_data["event"]),
                model=ModelConfig.model_validate(input_data.get("model") or {}),
                config=input_data.get("config") or {},
                github=GithubConfig.model_validate(input_data["github"])
                if input_data.get("github")
                else None,
                phase=input_data.get("phase") or "repair",
                statePath=input_data.get("statePath"),
                dryRun=bool(input_data.get("dryRun")),
            )
    except Exception as exc:  # noqa: BLE001 — contract: errors are strings in response
        return {"error": str(exc) or "INTERNAL_ERROR"}
    return {"error": "UNKNOWN_OPERATION"}
