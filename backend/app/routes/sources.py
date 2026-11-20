from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.models import (
    Company,
    DocumentChunk,
    Filing,
    FilingSection,
    SnapshotArtifact,
    SnapshotCompany,
    SnapshotFiling,
    SourceArtifact,
)
from app.routes import ID_PATTERN, ApiError, Db, ResourceId, Snapshot, published_snapshot
from app.sec.parser import digest

router = APIRouter()


class SourceQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    snapshot_id: str | None = Field(default=None, pattern=ID_PATTERN)


class Passage(Snapshot):
    filing_id: str
    chunk_id: str
    ticker: str
    cik: str | None
    fiscal_year: int
    period_end: date
    filed_date: date
    accession: str | None
    canonical_url: str | None
    source_version_id: str
    section: str
    section_id: str
    start_offset: int
    end_offset: int
    excerpt: str


@router.get("/filings/{filing_id}/sources/{chunk_id}")
def source(
    filing_id: ResourceId,
    chunk_id: ResourceId,
    params: Annotated[SourceQuery, Query()],
    session: Db,
) -> Passage:
    snapshot = published_snapshot(session, params.snapshot_id)
    row = session.execute(
        passage_rows(snapshot).where(DocumentChunk.id == chunk_id, Filing.id == filing_id)
    ).one_or_none()
    if row is None:
        raise ApiError(404, "not_found", "Source not found.")
    return verified_passage(snapshot, row)


def passage_rows(snapshot):
    rows = (
        select(DocumentChunk, FilingSection, Filing, Company)
        .select_from(DocumentChunk)
        .join(FilingSection, FilingSection.id == DocumentChunk.section_id)
        .join(Filing, Filing.id == FilingSection.filing_id)
        .join(Company, Company.id == Filing.company_id)
        .join(SnapshotFiling, SnapshotFiling.filing_id == Filing.id)
        .join(SnapshotCompany, SnapshotCompany.company_id == Company.id)
        .where(
            SnapshotFiling.snapshot_id == snapshot.id,
            SnapshotCompany.snapshot_id == snapshot.id,
            Company.dataset_mode == snapshot.dataset_mode,
            SnapshotFiling.artifact_id.is_not_distinct_from(FilingSection.artifact_id),
            SnapshotFiling.parser_version == FilingSection.parser_version,
            SnapshotFiling.chunker_version == DocumentChunk.chunker_version,
        )
    )
    if snapshot.dataset_mode == "sec":
        rows = (
            rows.join(SourceArtifact, SourceArtifact.id == FilingSection.artifact_id)
            .join(SnapshotArtifact, SnapshotArtifact.artifact_id == SourceArtifact.id)
            .where(
                SnapshotArtifact.snapshot_id == snapshot.id,
                SourceArtifact.role == "filing_html",
                SourceArtifact.url == Filing.canonical_url,
            )
        )
    return rows


def verified_passage(snapshot, row):
    chunk, section, filing, company = row
    excerpt = section.content[chunk.start_offset : chunk.end_offset]
    if (
        chunk.end_offset > len(section.content)
        or digest(section.content) != section.sha256
        or digest(excerpt) != chunk.sha256
    ):
        raise ApiError(503, "dataset_unavailable", "The stored passage could not be verified.")
    return Passage(
        dataset_mode=snapshot.dataset_mode,
        snapshot_date=snapshot.snapshot_date,
        snapshot_id=snapshot.id,
        filing_id=filing.id,
        chunk_id=chunk.id,
        ticker=company.ticker,
        cik=company.cik,
        fiscal_year=filing.fiscal_year,
        period_end=filing.period_end,
        filed_date=filing.filed_date,
        accession=filing.accession,
        canonical_url=filing.canonical_url,
        source_version_id=section.artifact_id or filing.fixture_source_id,
        section=section.label,
        section_id=section.id,
        start_offset=chunk.start_offset,
        end_offset=chunk.end_offset,
        excerpt=excerpt,
    )
