"""Rank only the passages belonging to the selected immutable filing versions."""

import re
from collections import Counter
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, or_

from app.embeddings import EmbeddingUnavailable, vector_ids
from app.models import Company, DocumentChunk, Filing, FilingSection
from app.routes import ID_PATTERN
from app.routes.sources import passage_rows, verified_passage

Ticker = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9.-]{0,9}$")]
Year = Annotated[int, Field(strict=True, ge=1000, le=9999)]
Mode = Literal["keyword", "vector", "hybrid"]


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=2000, pattern=r"^[^\x00]+$")
    tickers: list[Ticker] = Field(default_factory=list, max_length=4)
    ciks: list[Annotated[str, Field(pattern=r"^[0-9]{10}$")]] = Field(
        default_factory=list, max_length=4
    )
    years: list[Year] = Field(default_factory=list, max_length=8)
    filing_ids: list[Annotated[str, Field(pattern=ID_PATTERN)]] = Field(
        default_factory=list, max_length=8
    )
    sections: list[
        Annotated[str, StringConstraints(min_length=1, max_length=160, pattern=r"^[^\x00]+$")]
    ] = Field(default_factory=list, max_length=8)
    answer_mode: Literal["passages", "synthesize"] = "passages"
    retrieval_mode: Mode = "hybrid"
    top_k: int = Field(default=5, strict=True, ge=1, le=10)


def scoped_rows(snapshot, q):
    rows = passage_rows(snapshot)
    for column, values in (
        (Company.ticker, q.tickers),
        (Company.cik, q.ciks),
        (Filing.fiscal_year, q.years),
        (Filing.id, q.filing_ids),
    ):
        if values:
            rows = rows.where(column.in_(values))
    if q.sections:
        rows = rows.where(
            or_(FilingSection.section_key.in_(q.sections), FilingSection.label.in_(q.sections))
        )
    return rows


def keyword_ids(session, rows, question):
    # Bound plain lexical terms. User punctuation cannot become a query operator.
    terms = re.findall(r"[^\W_]+", question.lower())
    terms = [
        t
        for t in dict.fromkeys(terms)
        if t not in {"company", "filing", "does", "what", "report", "annual", "disclose"}
    ]
    query = func.websearch_to_tsquery("english", " OR ".join(terms))
    stems = func.tsvector_to_array(func.to_tsvector("english", " ".join(terms)))
    # Require a majority of distinct non-stopword stems. A lone generic hit should
    # not turn a multi-topic question into a reviewable result.
    vector = DocumentChunk.search_vector
    hits = func.length(vector) - func.length(func.ts_delete(vector, stems))
    rank = func.ts_rank_cd(DocumentChunk.search_vector, query)
    statement = rows.with_only_columns(DocumentChunk.id).where(
        vector.bool_op("@@")(query), hits * 2 > func.cardinality(stems)
    )
    return list(session.scalars(statement.order_by(rank.desc(), DocumentChunk.id).limit(20)))


def retrieve(session, snapshot, q, *, strict_mode=False):
    rows = scoped_rows(snapshot, q)
    # A public 10-K cannot establish the contents of a requested private record.
    private_record = re.search(
        r"\bcustomer.by.customer\b|\b(?:unpublished|nonpublic|confidential|unredacted)\b"
        r".{0,80}\b(?:contracts?|terms|rates?|spreadsheets?|ledgers?|records?|summar(?:y|ies)|lists?|data|forecasts?)\b",
        q.question,
        re.I,
    )
    mode = q.retrieval_mode
    warnings = []
    if mode in {"hybrid", "vector"}:
        try:
            vector = vector_ids(session, rows, q.question)
        except EmbeddingUnavailable:
            if strict_mode:
                raise
            mode = "keyword"
            warnings.append("embedding_unavailable")
    if mode in {"hybrid", "keyword"}:
        keyword = keyword_ids(session, rows, q.question)
    if mode == "hybrid":
        scores = Counter()
        for channel in (keyword, vector):
            for rank, chunk_id in enumerate(channel, 1):
                scores[chunk_id] += 1 / (60 + rank)
        ids = sorted(scores, key=lambda i: (-scores[i], i))
    else:
        ids = keyword if mode == "keyword" else vector
    ids = ids[: q.top_k]
    if private_record:
        return [], mode, [*warnings, "private_record_outside_sources"]
    found = {
        row[0].id: verified_passage(snapshot, row)
        for row in session.execute(rows.where(DocumentChunk.id.in_(ids)))
    }
    return [found[i] for i in ids], mode, warnings


def source_ref(passage):
    return {
        **passage.model_dump(mode="json"),
        "href": f"/api/v1/filings/{passage.filing_id}/sources/{passage.chunk_id}?snapshot_id={passage.snapshot_id}",
    }
