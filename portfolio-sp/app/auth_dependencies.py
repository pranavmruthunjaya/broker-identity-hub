from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from .db import get_db
from .models import User
from .auth_jwt import verify_access_token, extract_username, extract_realm_roles


def require_authenticated_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> tuple[dict, User]:
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")

    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0] != "Bearer":
        raise HTTPException(status_code=401, detail="Invalid Authorization header format")

    token = parts[1].strip()
    try:
        claims = verify_access_token(token)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))

    username = extract_username(claims)
    if not username:
        raise HTTPException(status_code=401, detail="Token missing username claim")

    user = db.scalar(select(User).where(User.user_name == username))
    if not user:
        raise HTTPException(status_code=403, detail="User not provisioned in Portfolio SP")

    if not user.active:
        raise HTTPException(status_code=403, detail="User is deprovisioned in Portfolio SP")

    return claims, user


def require_role(required_role: str):
    def _inner(data=Depends(require_authenticated_user)):
        claims, user = data
        roles = extract_realm_roles(claims)
        if required_role not in roles:
            raise HTTPException(status_code=403, detail=f"Missing role: {required_role}")
        return claims, user
    return _inner
