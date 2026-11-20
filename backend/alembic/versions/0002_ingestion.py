"""Add immutable filing evidence and resumable local SEC jobs."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0002_ingestion"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def ref(name, target, *, primary=False, nullable=False):
    return sa.Column(
        name,
        sa.String(),
        sa.ForeignKey(target, ondelete="RESTRICT"),
        primary_key=primary,
        nullable=nullable,
    )


def upgrade():
    op.create_table(
        "source_artifact",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("url", sa.String(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("source_bytes", sa.Integer(), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=False),
        sa.Column("content_type", sa.String()),
        sa.Column("etag", sa.String()),
        sa.Column("last_modified", sa.String()),
        sa.UniqueConstraint("url", "sha256", name="uq_artifact_url_digest"),
        sa.CheckConstraint("source_bytes >= 0", name="ck_artifact_bytes"),
    )
    for name in ("parser_version", "chunker_version", "mapping_version"):
        op.add_column("source_snapshot", sa.Column(name, sa.String()))
    op.add_column("source_snapshot", sa.Column("coverage", JSONB()))
    op.add_column("snapshot_filing", ref("artifact_id", "source_artifact.id", nullable=True))
    for name in ("parser_version", "chunker_version", "role"):
        op.add_column("snapshot_filing", sa.Column(name, sa.String()))
    op.create_table(
        "snapshot_artifact",
        ref("snapshot_id", "source_snapshot.id", primary=True),
        ref("artifact_id", "source_artifact.id", primary=True),
    )
    op.create_table(
        "filing_section",
        sa.Column("id", sa.String(), primary_key=True),
        ref("filing_id", "filing.id"),
        ref("artifact_id", "source_artifact.id", nullable=True),
        sa.Column("parser_version", sa.String(), nullable=False),
        sa.Column("section_key", sa.String(), nullable=False),
        sa.Column("label", sa.String(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("content", sa.String(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.UniqueConstraint(
            "filing_id", "artifact_id", "parser_version", "section_key", name="uq_section_source"
        ),
    )
    op.create_table(
        "document_chunk",
        sa.Column("id", sa.String(), primary_key=True),
        ref("section_id", "filing_section.id"),
        sa.Column("chunker_version", sa.String(), nullable=False),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.UniqueConstraint(
            "section_id",
            "chunker_version",
            "start_offset",
            "end_offset",
            name="uq_chunk_coordinates",
        ),
        sa.CheckConstraint(
            "start_offset >= 0 AND end_offset > start_offset", name="ck_chunk_offsets"
        ),
    )
    op.create_index("ix_document_chunk_section_id", "document_chunk", ["section_id"])
    op.create_table(
        "ingestion_job",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("retry_at", sa.DateTime(timezone=True)),
        ref("snapshot_id", "source_snapshot.id", nullable=True),
        sa.Column("profile", JSONB(), nullable=False),
        sa.CheckConstraint(
            "state IN ('queued','fetching','parsing','committed','failed')", name="ck_job_state"
        ),
    )


def downgrade():
    for table in ("ingestion_job", "document_chunk", "filing_section", "snapshot_artifact"):
        op.drop_table(table)
    for name in ("role", "chunker_version", "parser_version", "artifact_id"):
        op.drop_column("snapshot_filing", name)
    for name in ("coverage", "mapping_version", "chunker_version", "parser_version"):
        op.drop_column("source_snapshot", name)
    op.drop_table("source_artifact")
