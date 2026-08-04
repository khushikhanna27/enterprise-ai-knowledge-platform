from typing import List
from sqlalchemy.orm import Session

from app import models


def get_user_workspace_ids(db: Session, user_id: int) -> List[int]:
    """All workspace IDs the user is a member of, regardless of role."""
    rows = db.query(models.WorkspaceMember.workspace_id).filter_by(user_id=user_id).all()
    return [r[0] for r in rows]


def get_user_role_in_workspace(db: Session, user_id: int, workspace_id: int) -> str | None:
    member = db.query(models.WorkspaceMember).filter_by(user_id=user_id, workspace_id=workspace_id).first()
    return member.role if member else None
