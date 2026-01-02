from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import requests

from config import (
    KEYCLOAK_BASE_URL,
    KEYCLOAK_REALM,
    KEYCLOAK_ADMIN_REALM,
    KEYCLOAK_ADMIN_CLIENT_ID,
    KEYCLOAK_ADMIN_USERNAME,
    KEYCLOAK_ADMIN_PASSWORD,
    MANAGED_GROUPS,
)


@dataclass(frozen=True)
class KeycloakUser:
    kc_id: str
    username: str
    email: str | None
    first_name: str | None
    last_name: str | None
    enabled: bool
    employee_id: str | None
    groups: set[str]


class KeycloakClient:
    def __init__(self) -> None:
        self.base_url = KEYCLOAK_BASE_URL.rstrip("/")
        self.session = requests.Session()
        self.access_token: Optional[str] = None

    def login_admin(self) -> None:
        token_url = f"{self.base_url}/realms/{KEYCLOAK_ADMIN_REALM}/protocol/openid-connect/token"
        data = {
            "grant_type": "password",
            "client_id": KEYCLOAK_ADMIN_CLIENT_ID,
            "username": KEYCLOAK_ADMIN_USERNAME,
            "password": KEYCLOAK_ADMIN_PASSWORD,
        }
        resp = self.session.post(token_url, data=data, timeout=20)
        resp.raise_for_status()
        self.access_token = resp.json()["access_token"]
        self.session.headers.update({"Authorization": f"Bearer {self.access_token}"})

    def _admin_url(self, path: str) -> str:
        return f"{self.base_url}/admin{path}"

    def list_users(self) -> list[dict]:
        url = self._admin_url(f"/realms/{KEYCLOAK_REALM}/users")
        users: list[dict] = []
        first = 0
        max_items = 200
        while True:
            resp = self.session.get(url, params={"first": first, "max": max_items}, timeout=20)
            resp.raise_for_status()
            batch = resp.json()
            if not batch:
                break
            users.extend(batch)
            first += max_items
        return users

    def get_user_groups(self, user_id: str) -> list[dict]:
        url = self._admin_url(f"/realms/{KEYCLOAK_REALM}/users/{user_id}/groups")
        resp = self.session.get(url, timeout=20)
        resp.raise_for_status()
        return resp.json()

    @staticmethod
    def _extract_employee_id(user: dict) -> str | None:
        attrs = user.get("attributes") or {}
        values = attrs.get("employeeId")
        if isinstance(values, list) and values:
            return str(values[0])
        return None

    def fetch_state(self) -> dict[str, KeycloakUser]:
        """
        Returns a dict keyed by Keycloak user id.
        """
        result: dict[str, KeycloakUser] = {}
        for u in self.list_users():
            kc_id = u.get("id")
            username = u.get("username")
            if not kc_id or not username:
                continue

            groups_raw = self.get_user_groups(kc_id)
            group_names = {g.get("name") for g in groups_raw if g.get("name")}
            managed = {g for g in group_names if g in MANAGED_GROUPS}

            ku = KeycloakUser(
                kc_id=kc_id,
                username=username,
                email=u.get("email"),
                first_name=u.get("firstName"),
                last_name=u.get("lastName"),
                enabled=bool(u.get("enabled", False)),
                employee_id=self._extract_employee_id(u),
                groups=managed,
            )
            result[kc_id] = ku
        return result
