"""Store exact source observations and snapshot-scoped statement checks."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0003_financial_facts"
down_revision = "0002_ingestion"
branch_labels = None
depends_on = None


def fk(name, target, *, nullable=False):
    return sa.Column(
        name, sa.String(), sa.ForeignKey(target, ondelete="RESTRICT"), nullable=nullable
    )


def upgrade():
    op.create_table(
        "financial_fact",
        sa.Column("id", sa.String(), primary_key=True),
        fk("filing_id", "filing.id"),
        fk("artifact_id", "source_artifact.id", nullable=True),
        sa.Column("source_hash", sa.String(64), nullable=False),
        *(
            sa.Column(name, sa.String(), nullable=False)
            for name in ("source_locator", "taxonomy", "tag", "unit")
        ),
        sa.Column("start_date", sa.Date()),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("value", sa.Numeric(), nullable=False),
        sa.Column("filing_context", JSONB(), nullable=False),
        sa.UniqueConstraint("artifact_id", "source_locator", name="uq_fact_observation"),
        sa.CheckConstraint("start_date IS NULL OR start_date <= end_date", name="ck_fact_dates"),
    )
    op.create_index(
        "ix_fact_filing_tag_unit_end", "financial_fact", ["filing_id", "tag", "unit", "end_date"]
    )
    op.create_table(
        "fact_reconciliation",
        sa.Column("id", sa.Integer(), primary_key=True),
        fk("snapshot_id", "source_snapshot.id"),
        fk("company_id", "company.id"),
        sa.Column("fiscal_year", sa.Integer(), nullable=False),
        sa.Column("metric", sa.String(), nullable=False),
        fk("fact_id", "financial_fact.id", nullable=True),
        fk("filing_artifact_id", "source_artifact.id", nullable=True),
        sa.Column("period_start", sa.Date()),
        sa.Column("period_end", sa.Date()),
        sa.Column("disposition", sa.String(), nullable=False),
        sa.Column("reason", sa.String()),
        sa.Column("statement_reference", JSONB(), nullable=False),
        sa.UniqueConstraint("snapshot_id", "metric", "fact_id", name="uq_fact_review"),
        sa.CheckConstraint(
            "disposition IN ('selected','superseded','rejected','conflict','missing')",
            name="ck_review_disposition",
        ),
        sa.CheckConstraint("(fact_id IS NULL) = (disposition = 'missing')", name="ck_review_fact"),
        sa.CheckConstraint(
            "disposition = 'selected' OR reason IS NOT NULL", name="ck_review_reason"
        ),
    )
    op.create_index(
        "uq_review_cell",
        "fact_reconciliation",
        ["snapshot_id", "company_id", "fiscal_year", "metric"],
        unique=True,
        postgresql_where=sa.text("disposition IN ('selected','missing')"),
    )


def downgrade():
    op.drop_table("fact_reconciliation")
    op.drop_table("financial_fact")
