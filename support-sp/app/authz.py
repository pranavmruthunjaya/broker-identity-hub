from flask import session
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import User, Group, GroupMember

def get_logged_in_username() -> str | None:
    return session.get("username")

def require_local_active_user(db: Session) -> User:
    username = get_logged_in_username()
    if not username:
        raise PermissionError("Not logged in")

    user = db.scalar(select(User).where(User.user_name == username))
    if not user:
        raise PermissionError("User not provisioned in Support SP")

    if not user.active:
        raise PermissionError("User is deprovisioned in Support SP")

    return user

def user_in_group(db: Session, user: User, group_name: str) -> bool:
    group = db.scalar(select(Group).where(Group.display_name == group_name))
    if not group:
        return False

    member = db.get(GroupMember, {"group_id": group.id, "user_id": user.id})
    return member is not None
