"""
Handles document create/update with full version history and automatic
re-chunking + re-embedding whenever content changes, so semantic search and
RAG always reflect the latest saved content.
"""
from typing import Optional
from sqlalchemy.orm import Session

from app import models
from app.config import openai_configured
from app.rag.chunking import chunk_text
from app.rag.embeddings import embed_texts
from app.rag.vector_store import index_document_chunks


def _reindex_document(db: Session, document: models.Document):
    """Best-effort re-embedding; skipped gracefully if OpenAI isn't configured."""
    if not openai_configured():
        return
    chunks = chunk_text(document.current_content)
    if not chunks:
        return
    vectors = embed_texts(chunks)
    index_document_chunks(db, document, chunks, vectors)


def create_document(db: Session, workspace_id: int, title: str, content: str, user_id: int) -> models.Document:
    document = models.Document(
        workspace_id=workspace_id,
        title=title,
        current_content=content,
        current_version=1,
        created_by=user_id,
        updated_by=user_id,
    )
    db.add(document)
    db.flush()  # get document.id before creating the version row

    db.add(models.DocumentVersion(
        document_id=document.id,
        version_number=1,
        content=content,
        edited_by=user_id,
        change_summary="Initial version",
    ))
    db.commit()
    db.refresh(document)

    _reindex_document(db, document)
    return document


def update_document(
    db: Session,
    document: models.Document,
    title: Optional[str],
    content: Optional[str],
    change_summary: Optional[str],
    user_id: int,
) -> models.Document:
    if title is not None:
        document.title = title

    if content is not None and content != document.current_content:
        new_version = document.current_version + 1
        db.add(models.DocumentVersion(
            document_id=document.id,
            version_number=new_version,
            content=content,
            edited_by=user_id,
            change_summary=change_summary or f"Update to version {new_version}",
        ))
        document.current_content = content
        document.current_version = new_version

    document.updated_by = user_id
    db.commit()
    db.refresh(document)

    if content is not None:
        _reindex_document(db, document)
    return document


def rollback_to_version(db: Session, document: models.Document, version_number: int, user_id: int) -> models.Document:
    version = db.query(models.DocumentVersion).filter_by(
        document_id=document.id, version_number=version_number
    ).first()
    if version is None:
        raise ValueError(f"Version {version_number} not found for document {document.id}")

    return update_document(
        db, document,
        title=None,
        content=version.content,
        change_summary=f"Rolled back to version {version_number}",
        user_id=user_id,
    )
