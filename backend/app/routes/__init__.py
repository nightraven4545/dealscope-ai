"""Versioned read endpoints."""

import os
from datetime import date
from typing import Annotated, Literal

from fastapi import Depends, Path
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app.db import get_session
from app.models import SourceSnapshot

MODE = os.getenv("DATASET_MODE", "fixture")
if MODE not in {"fixture", "sec"}:
    raise ValueError("DATASET_MODE must be fixture or sec")
Db = Annotated[Session, Depends(get_session)]
ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$"
ResourceId = Annotated[str, Path(pattern=ID_PATTERN)]


class Snapshot(BaseModel):
    dataset_mode: Literal["fixture", "sec"]
    snapshot_date: date
    snapshot_id: str


class ApiError(HTTPException):
    def __init__(self, status: int, code: str, message: str, details=None):
        super().__init__(status, message)
        self.code = code
        self.details = details or []


def snapshot_query():
    return select(SourceSnapshot).where(SourceSnapshot.dataset_mode == MODE, SourceSnapshot.active)


def published_snapshot(session: Session, snapshot_id=None, *, lock=False):
    if snapshot_id is not None:
        version = session.get(SourceSnapshot, snapshot_id)
        if version is None or version.dataset_mode != MODE:
            raise ApiError(404, "not_found", "Source not found.")
        return version
    rows = snapshot_query()
    snapshot = session.scalars(rows.with_for_update(read=True) if lock else rows).one_or_none()
    if snapshot is None:
        raise ApiError(503, "dataset_unavailable", "No snapshot is published for this dataset.")
    return snapshot
