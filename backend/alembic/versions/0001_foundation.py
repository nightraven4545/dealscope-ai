"""Publish the M1 company and filing fixture snapshot."""

import sqlalchemy as sa

from alembic import op

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public")
    op.create_table(
        "company",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("dataset_mode", sa.String(), nullable=False),
        sa.Column("ticker", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("cik", sa.String(10), unique=True),
        sa.UniqueConstraint("dataset_mode", "ticker", name="uq_company_mode_ticker"),
        sa.CheckConstraint(
            "(dataset_mode = 'fixture' AND cik IS NULL) OR "
            "(dataset_mode = 'sec' AND cik IS NOT NULL AND cik ~ '^[0-9]{10}$')",
            name="ck_company_mode_cik",
        ),
    )
    op.create_table(
        "filing",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column(
            "company_id",
            sa.String(),
            sa.ForeignKey("company.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("fixture_source_id", sa.String()),
        sa.Column("accession", sa.String()),
        sa.Column("canonical_url", sa.String()),
        sa.Column("form", sa.String(), nullable=False),
        sa.Column("fiscal_year", sa.Integer(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("filed_date", sa.Date(), nullable=False),
        sa.Column("parse_status", sa.String(), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True)),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        sa.Column(
            "original_filing_id", sa.String(), sa.ForeignKey("filing.id", ondelete="RESTRICT")
        ),
        sa.UniqueConstraint("company_id", "accession", name="uq_filing_company_accession"),
        sa.UniqueConstraint("company_id", "fixture_source_id", name="uq_filing_fixture_source"),
        sa.CheckConstraint(
            "(fixture_source_id IS NOT NULL AND accession IS NULL AND canonical_url IS NULL) OR "
            "(fixture_source_id IS NULL AND accession IS NOT NULL AND canonical_url IS NOT NULL)",
            name="ck_filing_source",
        ),
        sa.CheckConstraint("period_end <= filed_date", name="ck_filing_dates"),
    )
    op.create_index("ix_filing_company_period_form", "filing", ["company_id", "period_end", "form"])
    op.create_table(
        "source_snapshot",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("dataset_mode", sa.String(), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("manifest_digest", sa.String(64), nullable=False),
        sa.Column(
            "published_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("dataset_mode", "manifest_digest", name="uq_snapshot_manifest"),
        sa.CheckConstraint("dataset_mode IN ('fixture', 'sec')", name="ck_snapshot_mode"),
    )
    op.create_index(
        "uq_snapshot_active_mode",
        "source_snapshot",
        ["dataset_mode"],
        unique=True,
        postgresql_where=sa.text("active"),
    )
    op.create_table(
        "snapshot_company",
        sa.Column(
            "snapshot_id",
            sa.String(),
            sa.ForeignKey("source_snapshot.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "company_id",
            sa.String(),
            sa.ForeignKey("company.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
    )
    op.create_table(
        "snapshot_filing",
        sa.Column(
            "snapshot_id",
            sa.String(),
            sa.ForeignKey("source_snapshot.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "filing_id",
            sa.String(),
            sa.ForeignKey("filing.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
    )


def downgrade() -> None:
    for table in ("snapshot_filing", "snapshot_company", "source_snapshot", "filing", "company"):
        op.drop_table(table)
