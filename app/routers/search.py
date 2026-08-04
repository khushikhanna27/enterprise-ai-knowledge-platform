from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app import models, schemas
from app.auth.dependencies import get_current_user
from app.services.rbac_service import get_user_workspace_ids
from app.rag.vector_store import similarity_search

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("/semantic", response_model=List[schemas.SearchResult])
def semantic_search(
    q: str = Query(..., min_length=2),
    workspace_id: Optional[int] = None,
    top_k: int = Query(5, le=20),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    accessible = get_user_workspace_ids(db, current_user.id)
    if workspace_id is not None and workspace_id not in accessible:
        return []
    results = similarity_search(
        db, q, accessible_workspace_ids=accessible, workspace_id=workspace_id, top_k=top_k
    )
    return results


@router.get("/keyword", response_model=List[schemas.DocumentSummaryOut])
def keyword_search(
    q: str = Query(..., min_length=1),
    workspace_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Simple ILIKE-based fallback search that works with zero external dependencies."""
    accessible = get_user_workspace_ids(db, current_user.id)
    if not accessible:
        return []

    query = db.query(models.Document).filter(models.Document.workspace_id.in_(accessible))
    if workspace_id is not None:
        query = query.filter(models.Document.workspace_id == workspace_id)

    like = f"%{q}%"
    query = query.filter(
        (models.Document.title.ilike(like)) | (models.Document.current_content.ilike(like))
    )
    return query.limit(50).all()
