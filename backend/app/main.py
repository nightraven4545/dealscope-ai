import json
import logging
import os
from datetime import date, datetime
from time import perf_counter
from typing import Annotated, Literal
from uuid import uuid4

from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import Depends, FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Select, func, select
from sqlalchemy.exc import ArgumentError, InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app import routes
from app.db import alembic_config
from app.models import (
    Company,
    Filing,
    SnapshotCompany,
    SnapshotFiling,
    SourceArtifact,
    SourceSnapshot,
)
from app.routes import ApiError, Db, Snapshot, published_snapshot, snapshot_query
from app.routes.benchmarks import router as benchmarks_router
from app.routes.brief import router as brief_router
from app.routes.ingestion_jobs import router as jobs_router
from app.routes.questions import router as questions_router
from app.routes.risks import router as risks_router
from app.routes.sources import router as source_router

logging.basicConfig(format="%(message)s", level=logging.INFO)
logger = logging.getLogger("dealscope.requests")
PREFIX = "/api/v1"
CUTOFF = date(2026, 11, 20)
WEB_ORIGIN = os.getenv("WEB_ORIGIN", "http://localhost:5173")


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class Ready(Snapshot):
    status: Literal["ready"] = "ready"
    database: Literal["ok"] = "ok"
    # Keep the wire name while avoiding BaseModel.schema().
    schema_state: Literal["current"] = Field(default="current", alias="schema")
    snapshot_id: str | None


class CompanyItem(BaseModel):
    ticker: str
    name: str
    cik: str | None
    filing_count: int
    latest_filed_date: date | None


class FilingItem(BaseModel):
    id: str
    form: str
    accession: str | None
    fiscal_year: int
    period_end: date
    filed_date: date
    canonical_url: str | None
    publication_status: Literal["published"] = "published"
    parse_status: str
    retrieved_at: datetime | None


class Page[Item](Snapshot):
    items: list[Item]
    total: int
    limit: int
    offset: int


class ListParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    limit: int = Field(default=25, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=2**63 - 1)


class FilingParams(ListParams):
    years: str | None = Field(default=None, pattern=r"^[1-9][0-9]{3}(,[1-9][0-9]{3})*$")


class ErrorInfo(BaseModel):
    code: str
    message: str
    details: list[dict[str, str]]
    request_id: str


class ErrorEnvelope(BaseModel):
    error: ErrorInfo


async def validate_get_body(request: Request) -> None:
    if request.method != "GET" or not (
        "content-length" in request.headers or "transfer-encoding" in request.headers
    ):
        return
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > 16 * 1024:
            raise ApiError(413, "payload_too_large", "The request body exceeds 16 KiB.")
    if size:
        raise ApiError(
            422,
            "invalid_request",
            "This route does not accept a request body.",
            [{"field": "body", "reason": "unexpected"}],
        )


app = FastAPI(
    title="DealScope AI",
    version="0.1.0",
    dependencies=[Depends(validate_get_body)],
    responses={code: {"model": ErrorEnvelope} for code in (404, 413, 422, 500, 503)},
)
app.include_router(source_router, prefix=PREFIX)
app.include_router(jobs_router, prefix=PREFIX)
app.include_router(benchmarks_router, prefix=PREFIX)
app.include_router(questions_router, prefix=PREFIX)
app.include_router(brief_router, prefix=PREFIX)
app.include_router(risks_router, prefix=PREFIX)


def error_response(request: Request, exc: ApiError) -> JSONResponse:
    request.state.error_code = exc.code
    return JSONResponse(
        {
            "error": {
                "code": exc.code,
                "message": exc.detail,
                "details": exc.details,
                "request_id": request.state.request_id,
            }
        },
        status_code=exc.status_code,
        headers=exc.headers,
    )


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    if isinstance(exc, ApiError):
        return error_response(request, exc)
    code = "not_found" if exc.status_code == 404 else "method_not_allowed"
    error = ApiError(exc.status_code, code, str(exc.detail))
    error.headers = exc.headers
    return error_response(request, error)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    details = []
    for issue in exc.errors():
        # Unknown query names can contain private client input.
        field = issue["loc"][-1]
        if field not in {
            "limit",
            "offset",
            "years",
            "tickers",
            "metrics",
            "ticker",
            "filing_id",
            "chunk_id",
            "snapshot_id",
            "question",
            "answer_mode",
            "retrieval_mode",
            "top_k",
            "sections",
            "filing_ids",
            "ciks",
            "company",
            "review_status",
            "id",
        }:
            field = "query"
        reason = issue["type"]
        if reason in {"greater_than_equal", "less_than_equal"}:
            reason = "out_of_range"
        details.append({"field": field, "reason": reason})
    return error_response(
        request,
        ApiError(422, "invalid_request", "One or more request fields are invalid.", details),
    )


@app.exception_handler(ArgumentError)
@app.exception_handler(InterfaceError)
@app.exception_handler(OperationalError)
@app.exception_handler(PoolTimeout)
async def database_unavailable(request: Request, exc: Exception):
    request.state.exception_type = type(exc).__name__
    ready = request.url.path == f"{PREFIX}/ready"
    return error_response(
        request,
        ApiError(
            503,
            "not_ready" if ready else "dataset_unavailable",
            "The database is unavailable.",
            [{"field": "database", "reason": "unavailable"}],
        ),
    )


@app.middleware("http")
async def unexpected_errors(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception as exc:
        request.state.exception_type = type(exc).__name__
        return error_response(
            request, ApiError(500, "internal_error", "An unexpected server error occurred.")
        )


# CORS wraps structured errors, and logging also covers CORS preflight responses.
class WriteBodyLimit:
    """Bound streamed JSON before FastAPI parses it."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in {"POST", "PATCH"}:
            return await self.app(scope, receive, send)
        request = Request(scope, receive)
        body = bytearray()
        async for block in request.stream():
            if len(body) + len(block) > 16384:
                response = error_response(
                    request, ApiError(413, "payload_too_large", "The request body exceeds 16 KiB.")
                )
                return await response(scope, receive, send)
            body.extend(block)
        if (
            body
            and request.headers.get("content-type", "").split(";")[0].lower() != "application/json"
        ):
            response = error_response(
                request, ApiError(422, "invalid_request", "Expected a JSON request.")
            )
            return await response(scope, receive, send)

        async def replay():
            nonlocal body
            if body is None:
                return await receive()
            data, body = bytes(body), None
            return {"type": "http.request", "body": data, "more_body": False}

        return await self.app(scope, replay, send)


app.add_middleware(WriteBodyLimit)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[WEB_ORIGIN],
    allow_methods=["GET", "POST", "PATCH"],
    expose_headers=["X-Request-ID"],
)


@app.middleware("http")
async def request_log(request: Request, call_next):
    request.state.request_id = uuid4().hex
    started = perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    route = request.scope.get("route")
    logger.info(
        json.dumps(
            {
                "event": "http_request",
                "request_id": request.state.request_id,
                "route": getattr(route, "path", None),
                "status": response.status_code,
                "duration_ms": round((perf_counter() - started) * 1000, 2),
                "error_code": getattr(request.state, "error_code", None),
                "exception_type": getattr(request.state, "exception_type", None),
            }
        )
    )
    return response


@app.get(f"{PREFIX}/health")
def health() -> Health:
    return Health()


@app.get(f"{PREFIX}/ready")
def ready(session: Db) -> Ready:
    applied = MigrationContext.configure(session.connection()).get_current_heads()
    expected = ScriptDirectory.from_config(alembic_config()).get_heads()
    if set(applied) != set(expected):
        raise ApiError(
            503,
            "not_ready",
            "The database schema is not current.",
            [{"field": "schema", "reason": "outdated"}],
        )
    snapshot = session.scalars(snapshot_query()).one_or_none()
    return Ready(
        dataset_mode=routes.MODE,
        snapshot_id=snapshot.id if snapshot else None,
        snapshot_date=snapshot.snapshot_date if snapshot else CUTOFF,
    )


def company_scope(snapshot: SourceSnapshot):
    return (
        select(Company)
        .join(SnapshotCompany, SnapshotCompany.company_id == Company.id)
        .where(SnapshotCompany.snapshot_id == snapshot.id, Company.dataset_mode == routes.MODE)
    )


def page(session: Session, snapshot: SourceSnapshot, rows: Select, params: ListParams):
    total = session.scalar(select(func.count()).select_from(rows.order_by(None).subquery()))
    items = session.execute(rows.limit(params.limit).offset(params.offset)).mappings().all()
    return {
        "dataset_mode": snapshot.dataset_mode,
        "snapshot_date": snapshot.snapshot_date,
        "snapshot_id": snapshot.id,
        "items": items,
        "total": total,
        "limit": params.limit,
        "offset": params.offset,
    }


@app.get(f"{PREFIX}/companies", response_model=Page[CompanyItem])
def companies(params: Annotated[ListParams, Query()], session: Db):
    snapshot = published_snapshot(session)
    counts = (
        select(
            Filing.company_id,
            func.count().label("filing_count"),
            func.max(Filing.filed_date).label("latest_filed_date"),
        )
        .join(SnapshotFiling, SnapshotFiling.filing_id == Filing.id)
        .where(SnapshotFiling.snapshot_id == snapshot.id)
        .group_by(Filing.company_id)
        .subquery()
    )
    rows = (
        company_scope(snapshot)
        .outerjoin(counts, counts.c.company_id == Company.id)
        .with_only_columns(
            Company.ticker,
            Company.name,
            Company.cik,
            func.coalesce(counts.c.filing_count, 0).label("filing_count"),
            counts.c.latest_filed_date,
        )
        .order_by(Company.ticker)
    )
    return page(session, snapshot, rows, params)


@app.get(f"{PREFIX}/companies/{{ticker}}/filings", response_model=Page[FilingItem])
def filings(
    ticker: Annotated[str, Path(pattern=r"^[A-Z][A-Z0-9.-]{0,9}$")],
    params: Annotated[FilingParams, Query()],
    session: Db,
):
    snapshot = published_snapshot(session)
    company_id = session.scalar(
        company_scope(snapshot).where(Company.ticker == ticker).with_only_columns(Company.id)
    )
    if company_id is None:
        raise ApiError(404, "not_found", "Company not found.")
    rows = (
        select(
            Filing.id,
            Filing.form,
            Filing.accession,
            Filing.fiscal_year,
            Filing.period_end,
            Filing.filed_date,
            Filing.canonical_url,
            Filing.parse_status,
            func.coalesce(SourceArtifact.retrieved_at, Filing.retrieved_at).label("retrieved_at"),
        )
        .join(SnapshotFiling, SnapshotFiling.filing_id == Filing.id)
        .outerjoin(SourceArtifact, SourceArtifact.id == SnapshotFiling.artifact_id)
        .where(SnapshotFiling.snapshot_id == snapshot.id, Filing.company_id == company_id)
        .order_by(Filing.period_end.desc(), Filing.accession, Filing.id)
    )
    if params.years is not None:
        rows = rows.where(Filing.fiscal_year.in_([int(year) for year in params.years.split(",")]))
    return page(session, snapshot, rows, params)
