from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app import models
from app.auth.security import decode_access_token
from app.auth.rbac import role_has_permission

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    payload = decode_access_token(token)
    if payload is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    user_id = payload.get("sub")
    user = db.query(models.User).filter(models.User.id == int(user_id)).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


def get_membership(db: Session, user_id: int, workspace_id: int):
    return db.query(models.WorkspaceMember).filter_by(
        user_id=user_id, workspace_id=workspace_id
    ).first()


def require_workspace_permission(permission: str):
    """
    Returns a FastAPI dependency that checks the current user's role within
    the workspace referenced by the `workspace_id` path/query/body param and
    raises 403 if their role lacks the given permission.
    """
    def dependency(
        workspace_id: int,
        db: Session = Depends(get_db),
        current_user: models.User = Depends(get_current_user),
    ) -> models.WorkspaceMember:
        membership = get_membership(db, current_user.id, workspace_id)
        if membership is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")
        if not role_has_permission(membership.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{membership.role}' lacks permission '{permission}'",
            )
        return membership

    return dependency
