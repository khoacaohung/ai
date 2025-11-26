"""
Utilities for initializing and migrating pgvector collections when the embedding
dimension changes (e.g. switching from OpenAI 1536-d to BGE 1024-d).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import importlib
import psycopg2
from psycopg2.extras import RealDictCursor

import langchain_postgres.vectorstores as lc_pgvector
from langchain_postgres.vectorstores import PGVector
from postgres_utils import get_postgres_connection_string

_EMBEDDING_DIM_CACHE: Dict[int, int] = {}


def _get_embedding_dimension(embeddings: Any) -> int:
    """Probe embeddings to determine output vector length (cached per instance)."""
    cache_key = id(embeddings)
    if cache_key in _EMBEDDING_DIM_CACHE:
        return _EMBEDDING_DIM_CACHE[cache_key]

    test_vector = embeddings.embed_query("dimension_probe_ping")
    dim = len(test_vector)
    _EMBEDDING_DIM_CACHE[cache_key] = dim
    return dim


def _fetch_collection_uuid(
    conn, collection_name: str
) -> Optional[str]:  # pragma: no cover - requires DB
    with conn.cursor() as cur:
        cur.execute(
            "SELECT uuid FROM langchain_pg_collection WHERE name = %s",
            (collection_name,),
        )
        row = cur.fetchone()
        return row[0] if row else None


def _get_db_vector_dimension(
    conn, collection_id: str
) -> Optional[int]:  # pragma: no cover - requires DB
    with conn.cursor() as cur:
        try:
            cur.execute(
                """
                SELECT vector_dims(embedding)
                FROM langchain_pg_embedding
                WHERE collection_id = %s
                LIMIT 1
                """,
                (collection_id,),
            )
            row = cur.fetchone()
            if row and row[0]:
                return int(row[0])
        except psycopg2.Error:
            # Fallback: try parsing pg_typeof() text (older pgvector <0.7)
            conn.rollback()
            cur.execute(
                """
                SELECT SUBSTRING(pg_typeof(embedding)::text FROM '\\d+')::int AS dim
                FROM langchain_pg_embedding
                WHERE collection_id = %s
                LIMIT 1
                """,
                (collection_id,),
            )
            row = cur.fetchone()
            if row and row[0]:
                return int(row[0])
    return None


def _dump_collection_rows(
    conn, collection_id: str
) -> List[Dict[str, Any]]:  # pragma: no cover - requires DB
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT id, document, cmetadata
            FROM langchain_pg_embedding
            WHERE collection_id = %s
            ORDER BY id
            """,
            (collection_id,),
        )
        rows = cur.fetchall()
        return [
            {
                "id": row["id"],
                "document": row["document"] or "",
                "metadata": row["cmetadata"] or {},
            }
            for row in rows
        ]


def _drop_pgvector_tables(conn) -> None:  # pragma: no cover - requires DB
    with conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS langchain_pg_embedding CASCADE;")
        cur.execute("DROP TABLE IF EXISTS langchain_pg_collection CASCADE;")
    conn.commit()


def _reinsert_documents(
    vectorstore: PGVector, documents: List[Dict[str, Any]], batch_size: int = 128
) -> int:
    restored = 0
    for offset in range(0, len(documents), batch_size):
        batch = documents[offset : offset + batch_size]
        texts = [doc["document"] for doc in batch]
        metadatas = [doc["metadata"] for doc in batch]
        ids = [doc["id"] for doc in batch]
        vectorstore.add_texts(texts=texts, metadatas=metadatas, ids=ids)
        restored += len(batch)
    return restored


def _reset_pgvector_class_cache() -> None:
    """
    langchain_postgres caches the Declarative models globally; reset the cache so we
    can recreate tables with a different vector dimension.
    """
    try:
        lc_pgvector._classes = None  # type: ignore[attr-defined]
    except Exception:
        # Fallback: reload module to ensure cache is cleared
        importlib.reload(lc_pgvector)


def init_pgvector_store(
    embeddings: Any,
    *,
    collection_name: str,
    use_jsonb: bool = True,
    pre_delete_collection: bool = False,
    **kwargs: Any,
) -> Tuple[PGVector, Dict[str, Any]]:
    """
    Initialize PGVector and automatically migrate the underlying table if the
    stored vector dimension differs from the active embedding dimension.
    """

    connection_string = get_postgres_connection_string()
    target_dim = _get_embedding_dimension(embeddings)
    migration_info: Dict[str, Any] = {
        "migrated": False,
        "restored": 0,
        "old_dim": None,
        "new_dim": target_dim,
    }

    documents: List[Dict[str, Any]] = []
    try:
        with psycopg2.connect(connection_string) as conn:
            conn.autocommit = True
            collection_id = _fetch_collection_uuid(conn, collection_name)
            if collection_id:
                existing_dim = _get_db_vector_dimension(conn, collection_id)
                migration_info["old_dim"] = existing_dim
                if existing_dim and existing_dim != target_dim:
                    print(
                        f"⚠️ [PGVector] Collection '{collection_name}' "
                        f"đang dùng vector {existing_dim}d, khác với embeddings {target_dim}d. "
                        "Đang migrate lại…"
                    )
                    documents = _dump_collection_rows(conn, collection_id)
                    _drop_pgvector_tables(conn)
                    _reset_pgvector_class_cache()
                    migration_info["migrated"] = True
    except psycopg2.Error as err:
        print(f"⚠️ [PGVector] Không thể kiểm tra kích thước vector: {err}")
        documents = []

    vectorstore = PGVector(
        connection=connection_string,
        embeddings=embeddings,
        collection_name=collection_name,
        use_jsonb=use_jsonb,
        pre_delete_collection=pre_delete_collection,
        embedding_length=target_dim,
        **kwargs,
    )

    if migration_info.get("migrated") and documents:
        restored = _reinsert_documents(vectorstore, documents)
        migration_info["restored"] = restored
        print(
            f"✅ [PGVector] Đã re-embed {restored} documents cho collection '{collection_name}'."
        )

    return vectorstore, migration_info

