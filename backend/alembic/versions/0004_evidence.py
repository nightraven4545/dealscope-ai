"""Index retained passages and persist evidence, review decisions and evaluation runs."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR

from alembic import op

revision = "0004_evidence"
down_revision = "0003_financial_facts"
branch_labels = None
depends_on = None


def fk(name, target):
    return sa.Column(name, sa.String(), sa.ForeignKey(target, ondelete="RESTRICT"), nullable=False)


def created_at():
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def upgrade():
    op.add_column("document_chunk", sa.Column("search_vector", TSVECTOR()))
    op.execute("ALTER TABLE document_chunk ADD COLUMN embedding vector(384)")
    op.add_column("document_chunk", sa.Column("embedding_revision", sa.String()))
    # Both existing and future chunks derive the index from the same Unicode slice.
    op.execute("""
        CREATE FUNCTION index_chunk_text() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          SELECT to_tsvector('english', substr(content, NEW.start_offset + 1,
                                                NEW.end_offset - NEW.start_offset))
            INTO STRICT NEW.search_vector FROM filing_section WHERE id = NEW.section_id;
          RETURN NEW;
        END $$""")
    op.execute("""CREATE TRIGGER index_chunk BEFORE INSERT OR UPDATE OF section_id,start_offset,end_offset
                  ON document_chunk FOR EACH ROW EXECUTE FUNCTION index_chunk_text()""")
    op.execute("UPDATE document_chunk SET start_offset = start_offset")
    op.alter_column("document_chunk", "search_vector", nullable=False)
    op.create_index("ix_chunk_search", "document_chunk", ["search_vector"], postgresql_using="gin")
    op.create_table(
        "diligence_query",
        sa.Column("id", sa.String(), primary_key=True),
        fk("snapshot_id", "source_snapshot.id"),
        created_at(),
        sa.Column("request", JSONB(), nullable=False),
        sa.Column("result", JSONB(), nullable=False),
    )
    op.create_index("ix_query_snapshot_created", "diligence_query", ["snapshot_id", "created_at"])
    op.create_table(
        "finding",
        sa.Column("id", sa.String(), primary_key=True),
        fk("query_id", "diligence_query.id"),
        sa.Column("tickers", JSONB(), nullable=False),
        sa.Column("text", sa.String(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("metric_evidence", JSONB(none_as_null=True)),
        sa.Column("review_status", sa.String(), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "review_status IN ('pending','accepted','rejected')", name="ck_finding_status"
        ),
    )
    op.create_index("ix_finding_query", "finding", ["query_id"])
    op.create_table(
        "finding_citation",
        fk("finding_id", "finding.id"),
        fk("chunk_id", "document_chunk.id"),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("finding_id", "chunk_id", "start_offset", "end_offset"),
        sa.CheckConstraint(
            "start_offset >= 0 AND end_offset > start_offset", name="ck_citation_offsets"
        ),
    )
    op.create_table(
        "evaluation_run",
        sa.Column("id", sa.String(), primary_key=True),
        fk("snapshot_id", "source_snapshot.id"),
        created_at(),
        sa.Column("report", JSONB(), nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
    )


def downgrade():
    for table in ("evaluation_run", "finding_citation", "finding", "diligence_query"):
        op.drop_table(table)
    op.execute("DROP TRIGGER index_chunk ON document_chunk")
    op.execute("DROP FUNCTION index_chunk_text()")
    for column in ("embedding_revision", "embedding", "search_vector"):
        op.drop_column("document_chunk", column)
