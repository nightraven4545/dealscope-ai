from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict

from app import routes
from app.models import IngestionJob
from app.routes import ApiError, Db, ResourceId

router = APIRouter()


class JobQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Failure(BaseModel):
    code: str
    stage: str
    retryable: bool
    retry_at: datetime | None = None
    ticker: str | None = None
    fiscal_year: int | None = None
    source_role: str | None = None
    http_status: int | None = None
    attempts: int | None = None


class Job(BaseModel):
    id: str
    state: Literal["queued", "fetching", "parsing", "committed", "failed"]
    dataset_mode: Literal["sec"] = "sec"
    snapshot_date: date
    snapshot_id: str | None
    retryable: bool
    started_at: datetime
    finished_at: datetime | None
    counts: dict[str, int]
    failure: Failure | None


@router.get("/ingestion-jobs/{id}")
def ingestion_job(id: ResourceId, params: Annotated[JobQuery, Query()], session: Db) -> Job:
    job = session.get(IngestionJob, id) if routes.MODE == "sec" else None
    if job is None:
        raise ApiError(404, "not_found", "Job not found.")
    profile = job.profile
    failure = Failure(**profile["errors"][0]) if profile["errors"] else None
    return Job(
        id=job.id,
        state=job.state,
        snapshot_date=profile["as_of"],
        snapshot_id=job.snapshot_id,
        retryable=bool(failure and failure.retryable),
        started_at=job.started_at,
        finished_at=job.finished_at,
        counts=profile["counts"],
        failure=failure,
    )
