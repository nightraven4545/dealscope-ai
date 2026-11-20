"""Optional offline MiniLM encoder. Model files and Python packages are operator-provisioned."""

import json
import math
import os
import re
from functools import lru_cache
from pathlib import Path
from time import perf_counter

from sqlalchemy import Float, cast, func, literal, update

from app.models import DocumentChunk, Vector
from app.routes.sources import passage_rows, verified_passage

MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
REVISION = os.getenv("EMBEDDING_REVISION", "c9745ed1d9f207416be6d2e6f8de32d1f16199bf")
INDEX_REVISION = f"{MODEL}@{REVISION}:window254-token-weighted-v1"


class EmbeddingUnavailable(Exception):
    pass


@lru_cache(maxsize=1)
def load_encoder(cache):
    if (
        not cache
        or not Path(cache).is_dir()
        or not re.fullmatch(r"[0-9a-f]{40}", REVISION)
        or not re.fullmatch(r"[\w-]+/[\w.-]+", MODEL)
    ):
        raise EmbeddingUnavailable("embedding_unavailable")
    try:
        import torch
        from transformers import AutoModel, AutoTokenizer

        options = dict(
            revision=REVISION, local_files_only=True, cache_dir=cache, trust_remote_code=False
        )
        tokenizer = AutoTokenizer.from_pretrained(MODEL, **options)
        model = AutoModel.from_pretrained(MODEL, use_safetensors=True, **options).eval()
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        raise EmbeddingUnavailable("embedding_unavailable") from exc
    return torch, tokenizer, model


def encode(value):
    torch, tokenizer, model = load_encoder(os.getenv("EMBEDDING_CACHE_DIR"))
    try:
        ids = tokenizer.encode(value, add_special_tokens=False, truncation=False, verbose=False)
        if not ids:
            raise EmbeddingUnavailable("empty_embedding")
        width = 256 - tokenizer.num_special_tokens_to_add(pair=False)
        with torch.inference_mode():
            pooled = torch.zeros(384)
            for start in range(0, len(ids), width):
                window = ids[start : start + width]
                tokens = tokenizer.build_inputs_with_special_tokens(window)
                hidden = model(input_ids=torch.tensor([tokens])).last_hidden_state[0]
                pooled += hidden.mean(dim=0) * len(window)
            vector = torch.nn.functional.normalize(pooled, dim=0).tolist()
    except (ValueError, RuntimeError, OSError) as exc:
        raise EmbeddingUnavailable("embedding_unavailable") from exc
    return vector


def vector_literal(vector):
    if len(vector) != 384 or not all(math.isfinite(x) for x in vector) or not any(vector):
        raise EmbeddingUnavailable("invalid_embedding")
    return cast(literal(json.dumps(vector, allow_nan=False)), Vector())


def vector_ids(session, rows, question):
    compatible = (
        DocumentChunk.embedding_revision == INDEX_REVISION
    ) & DocumentChunk.embedding.is_not(None)
    total, ready = session.execute(
        rows.with_only_columns(func.count(), func.count().filter(compatible))
    ).one()
    if ready != total:
        raise EmbeddingUnavailable("embedding_unavailable")
    target = vector_literal(encode(question))
    distance = DocumentChunk.embedding.op("<=>", return_type=Float)(target)
    stmt = rows.with_only_columns(DocumentChunk.id).where(compatible, distance < 0.70)
    return list(session.scalars(stmt.order_by(distance, DocumentChunk.id).limit(20)))


def index_embeddings(session, snapshot):
    started = perf_counter()
    rows = passage_rows(snapshot)
    ready = (DocumentChunk.embedding_revision == INDEX_REVISION) & DocumentChunk.embedding.is_not(
        None
    )
    total, existing = session.execute(
        rows.with_only_columns(func.count(), func.count().filter(ready))
    ).one()
    count = existing
    status = "complete"
    try:
        with session.begin_nested():
            for row in session.execute(
                rows.where(ready.is_not(True))
                .order_by(DocumentChunk.id)
                .execution_options(yield_per=32)
            ):
                passage = verified_passage(snapshot, row)
                vector = vector_literal(encode(passage.excerpt))
                session.execute(
                    update(DocumentChunk)
                    .where(DocumentChunk.id == passage.chunk_id)
                    .values(embedding=vector, embedding_revision=INDEX_REVISION)
                )
                count += 1
    except EmbeddingUnavailable:
        # The savepoint rolls back this entire indexing attempt.
        status, count = "embedding_unavailable", existing
    disk = session.scalar(
        rows.with_only_columns(func.sum(func.pg_column_size(DocumentChunk.embedding))).where(ready)
    )
    return dict(
        snapshot_id=snapshot.id,
        status=status,
        model_revision=INDEX_REVISION,
        indexed=count,
        missing=total - count,
        vector_bytes=int(disk or 0),
        elapsed_seconds=round(perf_counter() - started, 3),
    )
