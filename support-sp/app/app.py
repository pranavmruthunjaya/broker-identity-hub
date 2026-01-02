import uuid
import os
from flask import Flask, request, jsonify, session, redirect
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .db import engine, Base, get_db_session
from .models import User, Group, GroupMember
from .scim_auth import require_scim_auth
from .scim_helpers import scim_user_response, scim_group_response, scim_list_response

from onelogin.saml2.auth import OneLogin_Saml2_Auth
from .saml.settings import build_saml_settings
from .saml.flask_saml import build_saml_request_data
from .authz import require_local_active_user, user_in_group

app = Flask(__name__)
app.secret_key = os.getenv("SUPPORT_FLASK_SECRET", "dev-secret-change-me")

def saml_auth() -> OneLogin_Saml2_Auth:
    req_data = build_saml_request_data(request)

    # python3-saml expects the settings dict as the SECOND POSITIONAL ARGUMENT.
    settings = build_saml_settings()

    return OneLogin_Saml2_Auth(req_data, settings)

@app.get("/saml/metadata")
def saml_metadata():
    auth = saml_auth()
    settings = auth.get_settings()
    metadata = settings.get_sp_metadata()
    errors = settings.validate_metadata(metadata)
    if errors:
        return {"errors": errors}, 500
    return metadata, 200, {"Content-Type": "text/xml"}

@app.get("/login")
def login():
    auth = saml_auth()
    url = auth.login("http://127.0.0.1:9003/support")
    return redirect(url)


@app.post("/saml/acs")
def saml_acs():
    """
    Keycloak posts SAMLResponse here.
    We validate it and create a Flask session.
    """
    auth = saml_auth()
    auth.process_response()

    errors = auth.get_errors()
    if errors:
        return {"detail": f"SAML response errors: {errors}"}, 401

    if not auth.is_authenticated():
        return {"detail": "SAML authentication failed"}, 401

    nameid = auth.get_nameid()
    attrs = auth.get_attributes()
    print("SAML NameID:", nameid, flush=True)
    print("SAML attrs keys:", list(attrs.keys()), flush=True)

    # For this lab, we treat NameID as username.
    # If your NameID is email, you can map it differently.
    session["username"] = nameid
    session["saml_attributes"] = attrs

    return redirect("/support")

@app.get("/logout")
def logout():
    """
    Local logout. Clears Flask session.
    SLO can be added later.
    """
    session.clear()
    return {"status": "logged_out"}

@app.get("/support")
def support_home():
    """
    A protected endpoint that demonstrates SAML authentication plus SCIM-based RBAC.
    Only active users provisioned into Support SP and in group 'support' are allowed.
    """
    db = get_db_session()
    try:
        try:
            user = require_local_active_user(db)
        except PermissionError:
            return redirect("/login")

        if not user_in_group(db, user, "support"):
            return {"detail": "Forbidden: requires support group"}, 403

        return {
            "message": "Welcome to Support Dashboard",
            "user": user.user_name,
            "active": user.active,
        }
    finally:
        db.close()



# Create DB tables on startup for lab simplicity.
Base.metadata.create_all(bind=engine)


@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/scim/v2/Users")
def create_user():
    require_scim_auth()

    db = get_db_session()
    try:
        payload = request.get_json(force=True) or {}
        user_name = payload.get("userName")
        if not user_name:
            return {"detail": "userName is required"}, 400

        existing = db.scalar(select(User).where(User.user_name == user_name))
        if existing:
            return {"detail": "User already exists"}, 409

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

        base_url = request.host_url.rstrip("/")
        return jsonify(scim_user_response(base_url, user))
    finally:
        db.close()

@app.get("/scim/v2/Users")
def list_users():
    require_scim_auth()

    db = get_db_session()
    try:
        users = db.scalars(select(User)).all()
        base_url = request.host_url.rstrip("/")
        resources = [scim_user_response(base_url, u) for u in users]
        return jsonify(scim_list_response(resources))
    finally:
        db.close()

@app.get("/scim/v2/Users/<user_id>")
def get_user(user_id: str):
    require_scim_auth()

    db = get_db_session()
    try:
        user = db.get(User, user_id)
        if not user:
            return {"detail": "User not found"}, 404

        base_url = request.host_url.rstrip("/")
        return jsonify(scim_user_response(base_url, user))
    finally:
        db.close()

@app.patch("/scim/v2/Users/<user_id>")
def patch_user(user_id: str):
    require_scim_auth()

    db = get_db_session()
    try:
        user = db.get(User, user_id)
        if not user:
            return {"detail": "User not found"}, 404

        payload = request.get_json(force=True) or {}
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

        base_url = request.host_url.rstrip("/")
        return jsonify(scim_user_response(base_url, user))
    finally:
        db.close()

@app.delete("/scim/v2/Users/<user_id>")
def delete_user(user_id: str):
    require_scim_auth()

    db = get_db_session()
    try:
        user = db.get(User, user_id)
        if not user:
            return {"detail": "User not found"}, 404

        user.active = False
        db.add(user)
        db.commit()
        return {"status": "deleted", "id": user_id}
    finally:
        db.close()

@app.post("/scim/v2/Groups")
def create_group():
    require_scim_auth()

    db = get_db_session()
    try:
        payload = request.get_json(force=True) or {}
        display_name = payload.get("displayName")
        if not display_name:
            return {"detail": "displayName is required"}, 400

        existing = db.scalar(select(Group).where(Group.display_name == display_name))
        if existing:
            return {"detail": "Group already exists"}, 409

        group = Group(id=uuid.uuid4().hex, display_name=display_name)
        db.add(group)
        db.commit()

        base_url = request.host_url.rstrip("/")
        return jsonify(scim_group_response(base_url, group, []))
    finally:
        db.close()

@app.get("/scim/v2/Groups")
def list_groups():
    require_scim_auth()

    db = get_db_session()
    try:
        groups = db.scalars(select(Group)).all()
        base_url = request.host_url.rstrip("/")

        resources = []
        for g in groups:
            members = db.scalars(select(GroupMember).where(GroupMember.group_id == g.id)).all()
            member_ids = [m.user_id for m in members]
            resources.append(scim_group_response(base_url, g, member_ids))

        return jsonify(scim_list_response(resources))
    finally:
        db.close()

@app.patch("/scim/v2/Groups/<group_id>")
def patch_group(group_id: str):
    require_scim_auth()

    db = get_db_session()
    try:
        group = db.get(Group, group_id)
        if not group:
            return {"detail": "Group not found"}, 404

        payload = request.get_json(force=True) or {}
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
                            if user:
                                existing = db.get(
                                    GroupMember,
                                    {"group_id": group.id, "user_id": user.id},
                                )
                                if not existing:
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
            db.rollback()


        members = db.scalars(select(GroupMember).where(GroupMember.group_id == group.id)).all()
        member_ids = [m.user_id for m in members]

        base_url = request.host_url.rstrip("/")
        return jsonify(scim_group_response(base_url, group, member_ids))
    finally:
        db.close()
