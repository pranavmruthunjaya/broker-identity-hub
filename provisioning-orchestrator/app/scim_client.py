from __future__ import annotations

import requests


class ScimClient:
    def __init__(self, base_url: str, token: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
        )

    def create_user(
        self,
        username: str,
        external_id: str | None,
        display_name: str | None,
        email: str | None,
        active: bool,
    ) -> dict:
        payload = {
            "userName": username,
            "externalId": external_id,
            "displayName": display_name,
            "active": active,
            "emails": [{"value": email}] if email else [],
        }
        resp = self.session.post(f"{self.base_url}/scim/v2/Users", json=payload, timeout=20)
        resp.raise_for_status()
        return resp.json()

    def patch_user_active(self, scim_user_id: str, active: bool) -> dict:
        payload = {
            "Operations": [
                {"op": "Replace", "path": "active", "value": active},
            ]
        }
        resp = self.session.patch(
            f"{self.base_url}/scim/v2/Users/{scim_user_id}", json=payload, timeout=20
        )
        resp.raise_for_status()
        return resp.json()

    def patch_user_profile(self, scim_user_id: str, display_name: str | None, email: str | None) -> dict:
        ops = []
        ops.append({"op": "Replace", "path": "displayName", "value": display_name})
        if email is not None:
            ops.append({"op": "Replace", "path": "emails", "value": [{"value": email}]})

        payload = {"Operations": ops}
        resp = self.session.patch(
            f"{self.base_url}/scim/v2/Users/{scim_user_id}", json=payload, timeout=20
        )
        resp.raise_for_status()
        return resp.json()

    def create_group(self, display_name: str) -> dict:
        payload = {"displayName": display_name}
        resp = self.session.post(f"{self.base_url}/scim/v2/Groups", json=payload, timeout=20)
        resp.raise_for_status()
        return resp.json()

    def add_member(self, scim_group_id: str, scim_user_id: str) -> dict:
        payload = {
            "Operations": [
                {"op": "Add", "path": "members", "value": [{"value": scim_user_id}]}
            ]
        }
        resp = self.session.patch(
            f"{self.base_url}/scim/v2/Groups/{scim_group_id}", json=payload, timeout=20
        )
        resp.raise_for_status()
        return resp.json()

    def remove_member(self, scim_group_id: str, scim_user_id: str) -> dict:
        path = f'members[value eq "{scim_user_id}"]'
        payload = {"Operations": [{"op": "Remove", "path": path}]}
        resp = self.session.patch(
            f"{self.base_url}/scim/v2/Groups/{scim_group_id}", json=payload, timeout=20
        )
        resp.raise_for_status()
        return resp.json()
    
    def list_groups(self) -> dict:
            resp = self.session.get(f"{self.base_url}/scim/v2/Groups", timeout=20)
            resp.raise_for_status()
            return resp.json()

    def find_group_id_by_display_name(self, display_name: str) -> str | None:
        data = self.list_groups()
        resources = data.get("Resources") or []
        for g in resources:
            if g.get("displayName") == display_name:
                return g.get("id")
        return None

    def list_users(self) -> dict:
        resp = self.session.get(f"{self.base_url}/scim/v2/Users", timeout=20)
        resp.raise_for_status()
        return resp.json()

    def find_user_id_by_username(self, username: str) -> str | None:
        data = self.list_users()
        resources = data.get("Resources") or []
        for u in resources:
            if u.get("userName") == username:
                return u.get("id")
        return None

