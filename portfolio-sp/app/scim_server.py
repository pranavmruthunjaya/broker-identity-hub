import uuid
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .db import get_db
from .models import User, Group, GroupMember
from .scim_auth import require_scim_auth
from .scim_schemas import ScimUser, ScimGroup, ScimMeta, ScimListResponse

router = APIRouter(prefix="/scim/v2", tags=["scim"])

def _user_location(request: Request, user_id: str) -> str:
    return str(request.base_url).rstrip("/") + f"/scim/v2/Users/{user_id}"

def _group_location(request: Request, group_id: str) -> str:
    return str(request.base_url).rstrip("/") + f"/scim/v2/Groups/{group_id}"

def _to_scim_user(request: Request, u: User) -> ScimUser:
    return ScimUser(
        id=u.id,
        externalId=u.external_id,
        userName=u.user_name,
        displayName=u.display_name,
        active=u.active,
        emails=[{"value": u.email}] if u.email else [],
        meta=ScimMeta(resourceType="User", location=_user_location(request, u.id)),
    )

def _to_scim_group(request: Request, g: Group, member_ids: list[str]) -> ScimGroup:
    return ScimGroup(
        id=g.id,
        displayName=g.display_name,
        members=[{"value": mid} for mid in member_ids],
        meta=ScimMeta(resourceType="Group", location=_group_location(request, g.id)),
    )

@router.post("/Users", dependencies=[Depends(require_scim_auth)])
def create_user(payload: dict, request: Request, db: Session = Depends(get_db)):
    user_name = payload.get("userName")
    if not user_name:
        raise HTTPException(status_code=400, detail="userName is required")

    existing = db.scalar(select(User).where(User.user_name == user_name))
    if existing:
        raise HTTPException(status_code=409, detail="User already exists")

    emails = payload.get("emails") or []
    email_value = None
    if isinstance(emails, list) and emails and isinstance(emails[0], dict):
        email_value = emails[0].get("value")

    user = User(
        id=uuid.uuid4().hex,
        external_id=payload.get("externalId"),
        user_name=user_name,
        display_name=payload.get("displayName"),
        email=email_value,
        active=bool(payload.get("active", True)),
    )
    db.add(user)
    db.commit()

    return _to_scim_user(request, user)

@router.get("/Users", dependencies=[Depends(require_scim_auth)])
def list_users(request: Request, db: Session = Depends(get_db)):
    users = db.scalars(select(User)).all()
    resources = [_to_scim_user(request, u) for u in users]
    return ScimListResponse(totalResults=len(resources), itemsPerPage=len(resources), Resources=resources)

@router.get("/Users/{user_id}", dependencies=[Depends(require_scim_auth)])
def get_user(user_id: str, request: Request, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return _to_scim_user(request, user)

@router.patch("/Users/{user_id}", dependencies=[Depends(require_scim_auth)])
def patch_user(user_id: str, payload: dict, request: Request, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    operations = payload.get("Operations") or []
    for op in operations:
        if not isinstance(op, dict):
            continue

        op_name = str(op.get("op", "")).lower()
        if op_name != "replace":
            continue

        path = op.get("path")
        value = op.get("value")

        if path == "active":
            user.active = bool(value)
        elif path == "displayName":
            user.display_name = str(value) if value is not None else None
        elif path == "userName":
            user.user_name = str(value)
        elif path == "emails":
            if isinstance(value, list) and value and isinstance(value[0], dict):
                user.email = value[0].get("value")

    db.add(user)
    db.commit()

    return _to_scim_user(request, user)

@router.delete("/Users/{user_id}", dependencies=[Depends(require_scim_auth)])
def delete_user(user_id: str, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Soft delete by setting active=false
    user.active = False
    db.add(user)
    db.commit()
    return {"status": "deleted", "id": user_id}

@router.post("/Groups", dependencies=[Depends(require_scim_auth)])
def create_group(payload: dict, request: Request, db: Session = Depends(get_db)):
    display_name = payload.get("displayName")
    if not display_name:
        raise HTTPException(status_code=400, detail="displayName is required")

    existing = db.scalar(select(Group).where(Group.display_name == display_name))
    if existing:
        raise HTTPException(status_code=409, detail="Group already exists")

    group = Group(id=uuid.uuid4().hex, display_name=display_name)
    db.add(group)
    db.commit()

    return _to_scim_group(request, group, [])

@router.get("/Groups", dependencies=[Depends(require_scim_auth)])
def list_groups(request: Request, db: Session = Depends(get_db)):
    groups = db.scalars(select(Group)).all()

    resources = []
    for g in groups:
        members = db.scalars(select(GroupMember).where(GroupMember.group_id == g.id)).all()
        member_ids = [m.user_id for m in members]
        resources.append(_to_scim_group(request, g, member_ids))

    return ScimListResponse(totalResults=len(resources), itemsPerPage=len(resources), Resources=resources)

@router.patch("/Groups/{group_id}", dependencies=[Depends(require_scim_auth)])
def patch_group(group_id: str, payload: dict, request: Request, db: Session = Depends(get_db)):
    group = db.get(Group, group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")

    operations = payload.get("Operations") or []
    for op in operations:
        if not isinstance(op, dict):
            continue

        op_name = str(op.get("op", "")).lower()
        path = op.get("path")
        value = op.get("value")

        if op_name == "add" and path == "members":
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, dict) and item.get("value"):
                        user_id = item["value"]
                        user = db.get(User, user_id)
                        if not user:
                            continue
                        # Idempotency: if membership exists, do nothing
                        existing = db.get(
                            GroupMember,
                            {"group_id": group.id, "user_id": user.id},
                        )
                        if existing:
                            continue
                        db.add(GroupMember(group_id=group.id, user_id=user.id))

        if op_name == "remove" and isinstance(path, str) and "members" in path:
            # Example: members[value eq "<userId>"]
            if "\"" in path:
                user_id = path.split("\"")[1]
                member = db.get(GroupMember, {"group_id": group.id, "user_id": user_id})
                if member:
                    db.delete(member)

    try:
        db.commit()
    except IntegrityError:
        # Another request or a retry might have created the same membership.
        # SCIM should be idempotent, so we treat this as success.
        db.rollback()


    members = db.scalars(select(GroupMember).where(GroupMember.group_id == group.id)).all()
    member_ids = [m.user_id for m in members]
    return _to_scim_group(request, group, member_ids)
