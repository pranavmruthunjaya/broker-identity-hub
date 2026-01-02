import os
from flask import request, abort

SCIM_BEARER_TOKEN = os.getenv("SUPPORT_SCIM_TOKEN", "support-scim-token")

def require_scim_auth():
    """
    Flask version of SCIM auth check.
    Aborts with correct HTTP code if auth is missing or invalid.
    """
    auth = request.headers.get("Authorization")
    if not auth:
        abort(401, description="Missing Authorization header")

    parts = auth.split(" ", 1)
    if len(parts) != 2 or parts[0] != "Bearer":
        abort(401, description="Invalid Authorization header format")

    token = parts[1].strip()
    if token != SCIM_BEARER_TOKEN:
        abort(403, description="Invalid SCIM token")
