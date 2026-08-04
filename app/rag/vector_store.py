"""
Semantic search over document_chunks using pgvector's cosine distance
operator. Scoped by workspace membership so retrieval (and therefore RAG
answers) never leaks content across workspaces a user can't access.
"""
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select

from app import models
from app.config import settings
from app.rag.embeddings import embed_query


def similarity_search(
    db: Session,
    query: str,
    accessible_workspace_ids: List[int],
    workspace_id: Optional[int] = None,
    document_id: Optional[int] = None,
    top_k: int = None,
) -> List[dict]:
    """
    Returns the top_k most similar chunks to `query`, restricted to workspaces
    the caller has access to (and optionally further narrowed to one
    workspace or one document).
    """
    top_k = top_k or settings.RETRIEVAL_TOP_K
    if not accessible_workspace_ids:
        return []

    query_embedding = embed_query(query)

    q = db.query(
        models.DocumentChunk,
        models.DocumentChunk.embedding.cosine_distance(query_embedding).label("distance"),
    ).filter(models.DocumentChunk.workspace_id.in_(accessible_workspace_ids))

    if workspace_id is not None:
        q = q.filter(models.DocumentChunk.workspace_id == workspace_id)
    if document_id is not None:
        q = q.filter(models.DocumentChunk.document_id == document_id)

    q = q.order_by("distance").limit(top_k)
    rows = q.all()

    results = []
    for chunk, distance in rows:
        doc = chunk.document
        results.append({
            "document_id": chunk.document_id,
            "document_title": doc.title if doc else "Unknown",
            "workspace_id": chunk.workspace_id,
            "chunk_content": chunk.content,
            "similarity": round(1 - float(distance), 4),  # cosine distance -> similarity
        })
    return results


def delete_chunks_for_document(db: Session, document_id: int):
    db.query(models.DocumentChunk).filter_by(document_id=document_id).delete()
    db.commit()


def index_document_chunks(db: Session, document, chunk_texts: List[str], embeddings: List[List[float]]):
    """Replaces all chunks for a document with a freshly embedded set (called on create/update)."""
    delete_chunks_for_document(db, document.id)
    for idx, (text, vector) in enumerate(zip(chunk_texts, embeddings)):
        db.add(models.DocumentChunk(
            document_id=document.id,
            workspace_id=document.workspace_id,
            chunk_index=idx,
            content=text,
            embedding=vector,
        ))
    db.commit()
