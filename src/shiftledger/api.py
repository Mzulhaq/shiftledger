"""Local-only API adapter. Reference registration remains a trusted CLI operation."""

import re
import sqlite3

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from shiftledger.core import MAX_BYTES, ContractError, parse_json


def create_app(database):
    app = FastAPI(title="ShiftLedger", version="0.1.0")

    @app.exception_handler(ContractError)
    async def contract_error(_, exc):
        return JSONResponse({"error": exc.code}, status_code=exc.status)

    @app.exception_handler(sqlite3.Error)
    async def database_error(_, exc):
        return JSONResponse({"error": "storage_unavailable"}, status_code=503)

    @app.get("/health")
    def health():
        return database.health()

    @app.get("/v1/metrics")
    def metrics():
        return database.metrics()

    @app.get("/v1/references/{identifier}")
    def get_reference(identifier: str):
        return database.get_reference(identifier)

    @app.get("/v1/reports/{identifier}")
    def get_report(identifier: str):
        return database.get_report(identifier)

    @app.post("/v1/reports", status_code=201)
    async def create_report(request: Request):
        if (
            request.headers.get("content-type", "").split(";")[0].strip().lower()
            != "application/json"
            or request.headers.get("content-encoding", "identity") != "identity"
        ):
            raise ContractError("unsupported_media_type", 415)
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > MAX_BYTES:
                raise ContractError("body_too_large", 413)
            data.extend(chunk)
        payload = parse_json(data)
        if (
            not isinstance(payload, dict)
            or set(payload) != {"reference_id", "rows"}
            or not isinstance(payload["reference_id"], str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", payload["reference_id"])
        ):
            raise ContractError("invalid_report")
        return await run_in_threadpool(
            database.create_report, payload["reference_id"], payload["rows"]
        )

    return app
