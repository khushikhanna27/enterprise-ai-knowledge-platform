from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app import models, schemas
from app.auth.dependencies import get_current_user, get_membership, require_workspace_permission

router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


@router.post("", response_model=schemas.WorkspaceOut, status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: schemas.WorkspaceCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    workspace = models.Workspace(
        name=payload.name, description=payload.description, created_by=current_user.id
    )
    db.add(workspace)
    db.commit()
    db.refresh(workspace)

    db.add(models.WorkspaceMember(workspace_id=workspace.id, user_id=current_user.id, role="admin"))
    db.commit()

    out = schemas.WorkspaceOut.model_validate(workspace)
    out.my_role = "admin"
    out.document_count = 0
    return out


@router.get("", response_model=List[schemas.WorkspaceOut])
def list_my_workspaces(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    rows = (
        db.query(models.Workspace, models.WorkspaceMember.role)
        .join(models.WorkspaceMember, models.WorkspaceMember.workspace_id == models.Workspace.id)
        .filter(models.WorkspaceMember.user_id == current_user.id)
        .all()
    )
    results = []
    for workspace, role in rows:
        doc_count = db.query(func.count(models.Document.id)).filter_by(workspace_id=workspace.id).scalar() or 0
        out = schemas.WorkspaceOut.model_validate(workspace)
        out.my_role = role
        out.document_count = doc_count
        results.append(out)
    return results


@router.get("/{workspace_id}", response_model=schemas.WorkspaceOut)
def get_workspace(
    workspace_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    membership = get_membership(db, current_user.id, workspace_id)
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")

    workspace = db.query(models.Workspace).filter_by(id=workspace_id).first()
    if not workspace:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")

    doc_count = db.query(func.count(models.Document.id)).filter_by(workspace_id=workspace_id).scalar() or 0
    out = schemas.WorkspaceOut.model_validate(workspace)
    out.my_role = membership.role
    out.document_count = doc_count
    return out


@router.post("/{workspace_id}/members", response_model=schemas.MemberOut)
def add_member(
    workspace_id: int,
    payload: schemas.MemberAdd,
    db: Session = Depends(get_db),
    _membership=Depends(require_workspace_permission("members:manage")),
):
    user = db.query(models.User).filter_by(email=payload.email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No user with that email")

    existing = db.query(models.WorkspaceMember).filter_by(workspace_id=workspace_id, user_id=user.id).first()
    if existing:
        existing.role = payload.role
        db.commit()
        member = existing
    else:
        member = models.WorkspaceMember(workspace_id=workspace_id, user_id=user.id, role=payload.role)
        db.add(member)
        db.commit()
        db.refresh(member)

    return schemas.MemberOut(user_id=user.id, email=user.email, full_name=user.full_name, role=member.role)


@router.get("/{workspace_id}/members", response_model=List[schemas.MemberOut])
def list_members(
    workspace_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    membership = get_membership(db, current_user.id, workspace_id)
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")

    rows = (
        db.query(models.WorkspaceMember, models.User)
        .join(models.User, models.User.id == models.WorkspaceMember.user_id)
        .filter(models.WorkspaceMember.workspace_id == workspace_id)
        .all()
    )
    return [
        schemas.MemberOut(user_id=u.id, email=u.email, full_name=u.full_name, role=m.role)
        for m, u in rows
    ]


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workspace(
    workspace_id: int,
    db: Session = Depends(get_db),
    _membership=Depends(require_workspace_permission("workspace:delete")),
):
    workspace = db.query(models.Workspace).filter_by(id=workspace_id).first()
    if workspace:
        db.delete(workspace)
        db.commit()
