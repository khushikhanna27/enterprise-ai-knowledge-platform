from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app import models, schemas
from app.auth.dependencies import get_current_user, get_membership, require_workspace_permission
from app.services import document_service

router = APIRouter(prefix="/api/documents", tags=["documents"])


def _get_document_or_404(db: Session, document_id: int) -> models.Document:
    doc = db.query(models.Document).filter_by(id=document_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return doc


@router.post("", response_model=schemas.DocumentOut, status_code=status.HTTP_201_CREATED)
def create_document(
    workspace_id: int,
    payload: schemas.DocumentCreate,
    db: Session = Depends(get_db),
    _membership=Depends(require_workspace_permission("documents:write")),
    current_user: models.User = Depends(get_current_user),
):
    doc = document_service.create_document(
        db, workspace_id, payload.title, payload.content, current_user.id
    )
    return doc


@router.get("/by-workspace/{workspace_id}", response_model=List[schemas.DocumentSummaryOut])
def list_documents(
    workspace_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    membership = get_membership(db, current_user.id, workspace_id)
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")
    return db.query(models.Document).filter_by(workspace_id=workspace_id).order_by(
        models.Document.updated_at.desc()
    ).all()


@router.get("/{document_id}", response_model=schemas.DocumentOut)
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    doc = _get_document_or_404(db, document_id)
    membership = get_membership(db, current_user.id, doc.workspace_id)
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")
    return doc


@router.put("/{document_id}", response_model=schemas.DocumentOut)
def update_document(
    document_id: int,
    payload: schemas.DocumentUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    doc = _get_document_or_404(db, document_id)
    membership = get_membership(db, current_user.id, doc.workspace_id)
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")
    from app.auth.rbac import role_has_permission
    if not role_has_permission(membership.role, "documents:write"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You don't have edit access")

    return document_service.update_document(
        db, doc, payload.title, payload.content, payload.change_summary, current_user.id
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    doc = _get_document_or_404(db, document_id)
    membership = get_membership(db, current_user.id, doc.workspace_id)
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")
    from app.auth.rbac import role_has_permission
    if not role_has_permission(membership.role, "documents:delete"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You don't have delete access")

    db.delete(doc)
    db.commit()


@router.get("/{document_id}/versions", response_model=List[schemas.DocumentVersionOut])
def list_versions(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    doc = _get_document_or_404(db, document_id)
    membership = get_membership(db, current_user.id, doc.workspace_id)
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")

    return db.query(models.DocumentVersion).filter_by(document_id=document_id).order_by(
        models.DocumentVersion.version_number.desc()
    ).all()


@router.post("/{document_id}/rollback/{version_number}", response_model=schemas.DocumentOut)
def rollback(
    document_id: int,
    version_number: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    doc = _get_document_or_404(db, document_id)
    membership = get_membership(db, current_user.id, doc.workspace_id)
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")
    from app.auth.rbac import role_has_permission
    if not role_has_permission(membership.role, "documents:write"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You don't have edit access")

    try:
        return document_service.rollback_to_version(db, doc, version_number, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
