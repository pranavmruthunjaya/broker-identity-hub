import time
from typing import Any

import requests
from jose import jwt
from jose.exceptions import JWTError

from .auth_config import KEYCLOAK_BASE_URL, KEYCLOAK_REALM, OIDC_AUDIENCE, JWKS_CACHE_SECONDS


_JWKS_CACHE: dict[str, Any] = {"jwks": None, "expires_at": 0}


def _issuer() -> str:
    return f"{KEYCLOAK_BASE_URL.rstrip('/')}/realms/{KEYCLOAK_REALM}"


def _jwks_url() -> str:
    return f"{_issuer()}/protocol/openid-connect/certs"


def _get_jwks() -> dict:
    now = int(time.time())
    if _JWKS_CACHE["jwks"] is not None and now < int(_JWKS_CACHE["expires_at"]):
        return _JWKS_CACHE["jwks"]

    resp = requests.get(_jwks_url(), timeout=10)
    resp.raise_for_status()
    jwks = resp.json()

    _JWKS_CACHE["jwks"] = jwks
    _JWKS_CACHE["expires_at"] = now + JWKS_CACHE_SECONDS
    return jwks


def verify_access_token(token: str) -> dict:
    """
    Verifies signature using Keycloak JWKS and validates core claims.
    Returns decoded claims dict if valid, raises ValueError if invalid.
    """
    try:
        jwks = _get_jwks()
        claims = jwt.decode(
            token,
            jwks,
            algorithms=["RS256"],
            audience=OIDC_AUDIENCE,
            issuer=_issuer(),
            options={
                "verify_aud": True,
                "verify_iss": True,
                "verify_exp": True,
            },
        )
        return claims
    except JWTError as e:
        raise ValueError(f"Invalid token: {e}") from e


def extract_username(claims: dict) -> str | None:
    # Keycloak commonly provides preferred_username.
    return claims.get("preferred_username") or claims.get("username") or claims.get("sub")


def extract_realm_roles(claims: dict) -> set[str]:
    realm_access = claims.get("realm_access") or {}
    roles = realm_access.get("roles") or []
    return set([r for r in roles if isinstance(r, str)])
