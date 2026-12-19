from datetime import datetime, timedelta, timezone
from typing import Iterable

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db

bearer_scheme = HTTPBearer()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def create_access_token(user_id: int, email: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {"sub": str(user_id), "email": email, "exp": expire}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> dict:
    try:
        payload = jwt.decode(
            creds.credentials, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token"
        )

    user = db.execute(
        text("SELECT id, email, display_name FROM users WHERE id = :id"),
        {"id": user_id},
    ).mappings().first()

    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return dict(user)


def require_project_role(allowed_roles: Iterable[str]):
    """Dependency factory that enforces project membership and role."""
    def _checker(
        project_id: int,
        user: dict = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> dict:
        row = db.execute(
            text(
                """
                SELECT pm.role, p.is_public
                FROM projects p
                LEFT JOIN project_members pm
                  ON pm.project_id = p.id AND pm.user_id = :uid
                WHERE p.id = :pid
                """
            ),
            {"pid": project_id, "uid": user["id"]},
        ).mappings().first()

        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

        role = row["role"]
        # Allow any authenticated user to view public projects
        if role is None and row["is_public"] and "viewer" in allowed_roles:
            return {"user": user, "role": "viewer"}

        if role not in allowed_roles:
            raise HTTPException(
                status_code=403, detail="Insufficient permissions for this project"
            )
        return {"user": user, "role": role}

    return _checker
