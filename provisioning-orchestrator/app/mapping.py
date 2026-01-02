from __future__ import annotations

from keycloak_client import KeycloakUser


def display_name(u: KeycloakUser) -> str:
    parts = []
    if u.first_name:
        parts.append(u.first_name)
    if u.last_name:
        parts.append(u.last_name)
    if parts:
        return " ".join(parts)
    return u.username


def external_id(u: KeycloakUser) -> str | None:
    return u.employee_id
