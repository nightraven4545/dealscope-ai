from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    FetchedValue,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.dialects.postgresql.base import ischema_names
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import UserDefinedType


class Vector(UserDefinedType):
    cache_ok = True

    def __init__(self, dimensions=384):
        self.dimensions = int(dimensions)

    def get_col_spec(self, **kw):
        return f"VECTOR({self.dimensions})"


ischema_names["vector"] = Vector


class Base(DeclarativeBase):
    pass


class Company(Base):
    __tablename__ = "company"
    __table_args__ = (
        UniqueConstraint("dataset_mode", "ticker", name="uq_company_mode_ticker"),
        CheckConstraint(
            "(dataset_mode = 'fixture' AND cik IS NULL) OR "
            "(dataset_mode = 'sec' AND cik IS NOT NULL AND cik ~ '^[0-9]{10}$')",
            name="ck_company_mode_cik",
        ),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    dataset_mode: Mapped[str]
    ticker: Mapped[str]
    name: Mapped[str]
    cik: Mapped[str | None] = mapped_column(String(10), unique=True)


class Filing(Base):
    __tablename__ = "filing"
    __table_args__ = (
        UniqueConstraint("company_id", "accession", name="uq_filing_company_accession"),
        UniqueConstraint("company_id", "fixture_source_id", name="uq_filing_fixture_source"),
        CheckConstraint(
            "(fixture_source_id IS NOT NULL AND accession IS NULL AND canonical_url IS NULL) OR "
            "(fixture_source_id IS NULL AND accession IS NOT NULL AND canonical_url IS NOT NULL)",
            name="ck_filing_source",
        ),
        CheckConstraint("period_end <= filed_date", name="ck_filing_dates"),
        Index("ix_filing_company_period_form", "company_id", "period_end", "form"),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("company.id", ondelete="RESTRICT"))
    fixture_source_id: Mapped[str | None]
    accession: Mapped[str | None]
    canonical_url: Mapped[str | None]
    form: Mapped[str]
    fiscal_year: Mapped[int]
    period_end: Mapped[date]
    filed_date: Mapped[date]
    parse_status: Mapped[str]
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    original_filing_id: Mapped[str | None] = mapped_column(
        ForeignKey("filing.id", ondelete="RESTRICT")
    )


class SourceSnapshot(Base):
    __tablename__ = "source_snapshot"
    __table_args__ = (
        UniqueConstraint("dataset_mode", "manifest_digest", name="uq_snapshot_manifest"),
        CheckConstraint("dataset_mode IN ('fixture', 'sec')", name="ck_snapshot_mode"),
        Index(
            "uq_snapshot_active_mode", "dataset_mode", unique=True, postgresql_where=text("active")
        ),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    dataset_mode: Mapped[str]
    snapshot_date: Mapped[date]
    manifest_digest: Mapped[str] = mapped_column(String(64))
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    active: Mapped[bool] = mapped_column(server_default=false())
    parser_version: Mapped[str | None]
    chunker_version: Mapped[str | None]
    mapping_version: Mapped[str | None]
    coverage: Mapped[dict | None] = mapped_column(JSONB)


class SnapshotCompany(Base):
    """A published company remains visible even when it has no filings."""

    __tablename__ = "snapshot_company"

    snapshot_id: Mapped[str] = mapped_column(
        ForeignKey("source_snapshot.id", ondelete="RESTRICT"), primary_key=True
    )
    company_id: Mapped[str] = mapped_column(
        ForeignKey("company.id", ondelete="RESTRICT"), primary_key=True
    )


class SnapshotFiling(Base):
    __tablename__ = "snapshot_filing"

    snapshot_id: Mapped[str] = mapped_column(
        ForeignKey("source_snapshot.id", ondelete="RESTRICT"), primary_key=True
    )
    filing_id: Mapped[str] = mapped_column(
        ForeignKey("filing.id", ondelete="RESTRICT"), primary_key=True
    )
    artifact_id: Mapped[str | None] = mapped_column(
        ForeignKey("source_artifact.id", ondelete="RESTRICT")
    )
    parser_version: Mapped[str | None]
    chunker_version: Mapped[str | None]
    role: Mapped[str | None]


class SourceArtifact(Base):
    __tablename__ = "source_artifact"
    __table_args__ = (
        UniqueConstraint("url", "sha256", name="uq_artifact_url_digest"),
        CheckConstraint("source_bytes >= 0", name="ck_artifact_bytes"),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    role: Mapped[str]
    url: Mapped[str]
    sha256: Mapped[str] = mapped_column(String(64))
    source_bytes: Mapped[int]
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    http_status: Mapped[int]
    content_type: Mapped[str | None]
    etag: Mapped[str | None]
    last_modified: Mapped[str | None]


class SnapshotArtifact(Base):
    __tablename__ = "snapshot_artifact"

    snapshot_id: Mapped[str] = mapped_column(
        ForeignKey("source_snapshot.id", ondelete="RESTRICT"), primary_key=True
    )
    artifact_id: Mapped[str] = mapped_column(
        ForeignKey("source_artifact.id", ondelete="RESTRICT"), primary_key=True
    )


class FilingSection(Base):
    __tablename__ = "filing_section"
    __table_args__ = (
        UniqueConstraint(
            "filing_id", "artifact_id", "parser_version", "section_key", name="uq_section_source"
        ),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    filing_id: Mapped[str] = mapped_column(ForeignKey("filing.id", ondelete="RESTRICT"))
    artifact_id: Mapped[str | None] = mapped_column(
        ForeignKey("source_artifact.id", ondelete="RESTRICT")
    )
    parser_version: Mapped[str]
    section_key: Mapped[str]
    label: Mapped[str]
    ordinal: Mapped[int]
    content: Mapped[str]
    sha256: Mapped[str] = mapped_column(String(64))


class DocumentChunk(Base):
    __tablename__ = "document_chunk"
    __table_args__ = (
        UniqueConstraint(
            "section_id",
            "chunker_version",
            "start_offset",
            "end_offset",
            name="uq_chunk_coordinates",
        ),
        CheckConstraint("start_offset >= 0 AND end_offset > start_offset", name="ck_chunk_offsets"),
        Index("ix_chunk_search", "search_vector", postgresql_using="gin"),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    section_id: Mapped[str] = mapped_column(
        ForeignKey("filing_section.id", ondelete="RESTRICT"), index=True
    )
    chunker_version: Mapped[str]
    start_offset: Mapped[int]
    end_offset: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR, server_default=FetchedValue(), deferred=True
    )
    embedding: Mapped[str | None] = mapped_column(Vector(), deferred=True)
    embedding_revision: Mapped[str | None]


class DiligenceQuery(Base):
    __tablename__ = "diligence_query"
    __table_args__ = (Index("ix_query_snapshot_created", "snapshot_id", "created_at"),)
    id: Mapped[str] = mapped_column(primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("source_snapshot.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    request: Mapped[dict] = mapped_column(JSONB)
    result: Mapped[dict] = mapped_column(JSONB)


class Finding(Base):
    __tablename__ = "finding"
    __table_args__ = (
        CheckConstraint(
            "review_status IN ('pending','accepted','rejected')", name="ck_finding_status"
        ),
        Index("ix_finding_query", "query_id"),
    )
    id: Mapped[str] = mapped_column(primary_key=True)
    query_id: Mapped[str] = mapped_column(ForeignKey("diligence_query.id", ondelete="RESTRICT"))
    text: Mapped[str]
    tickers: Mapped[list] = mapped_column(JSONB)
    kind: Mapped[str]
    metric_evidence: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    review_status: Mapped[str] = mapped_column(default="pending")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FindingCitation(Base):
    __tablename__ = "finding_citation"
    __table_args__ = (
        CheckConstraint(
            "start_offset >= 0 AND end_offset > start_offset", name="ck_citation_offsets"
        ),
    )
    finding_id: Mapped[str] = mapped_column(
        ForeignKey("finding.id", ondelete="RESTRICT"), primary_key=True
    )
    chunk_id: Mapped[str] = mapped_column(
        ForeignKey("document_chunk.id", ondelete="RESTRICT"), primary_key=True
    )
    start_offset: Mapped[int] = mapped_column(primary_key=True)
    end_offset: Mapped[int] = mapped_column(primary_key=True)


class EvaluationRun(Base):
    __tablename__ = "evaluation_run"
    id: Mapped[str] = mapped_column(primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("source_snapshot.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    report: Mapped[dict] = mapped_column(JSONB)
    digest: Mapped[str] = mapped_column(String(64))


class IngestionJob(Base):
    __tablename__ = "ingestion_job"
    __table_args__ = (
        CheckConstraint(
            "state IN ('queued','fetching','parsing','committed','failed')", name="ck_job_state"
        ),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    state: Mapped[str]
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[str | None] = mapped_column(
        ForeignKey("source_snapshot.id", ondelete="RESTRICT")
    )
    profile: Mapped[dict] = mapped_column(JSONB)


class FinancialFact(Base):
    __tablename__ = "financial_fact"
    __table_args__ = (
        UniqueConstraint("artifact_id", "source_locator", name="uq_fact_observation"),
        CheckConstraint("start_date IS NULL OR start_date <= end_date", name="ck_fact_dates"),
        Index("ix_fact_filing_tag_unit_end", "filing_id", "tag", "unit", "end_date"),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    filing_id: Mapped[str] = mapped_column(ForeignKey("filing.id", ondelete="RESTRICT"))
    artifact_id: Mapped[str | None] = mapped_column(
        ForeignKey("source_artifact.id", ondelete="RESTRICT")
    )
    source_hash: Mapped[str] = mapped_column(String(64))
    source_locator: Mapped[str]
    taxonomy: Mapped[str]
    tag: Mapped[str]
    unit: Mapped[str]
    start_date: Mapped[date | None]
    end_date: Mapped[date]
    value: Mapped[Decimal] = mapped_column(Numeric())
    filing_context: Mapped[dict] = mapped_column(JSONB)


class FactReconciliation(Base):
    __tablename__ = "fact_reconciliation"
    __table_args__ = (
        UniqueConstraint("snapshot_id", "metric", "fact_id", name="uq_fact_review"),
        CheckConstraint(
            "disposition IN ('selected','superseded','rejected','conflict','missing')",
            name="ck_review_disposition",
        ),
        CheckConstraint("(fact_id IS NULL) = (disposition = 'missing')", name="ck_review_fact"),
        CheckConstraint("disposition = 'selected' OR reason IS NOT NULL", name="ck_review_reason"),
        Index(
            "uq_review_cell",
            "snapshot_id",
            "company_id",
            "fiscal_year",
            "metric",
            unique=True,
            postgresql_where=text("disposition IN ('selected','missing')"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("source_snapshot.id", ondelete="RESTRICT"))
    company_id: Mapped[str] = mapped_column(ForeignKey("company.id", ondelete="RESTRICT"))
    fiscal_year: Mapped[int]
    metric: Mapped[str]
    fact_id: Mapped[str | None] = mapped_column(
        ForeignKey("financial_fact.id", ondelete="RESTRICT")
    )
    filing_artifact_id: Mapped[str | None] = mapped_column(
        ForeignKey("source_artifact.id", ondelete="RESTRICT")
    )
    period_start: Mapped[date | None]
    period_end: Mapped[date | None]
    disposition: Mapped[str]
    reason: Mapped[str | None]
    statement_reference: Mapped[dict] = mapped_column(JSONB)
