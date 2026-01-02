import csv
import sys
from dataclasses import dataclass
from typing import Optional

import requests


KEYCLOAK_BASE_URL = "http://localhost:8080"
TARGET_REALM = "broker-hub"

ADMIN_REALM = "master"
ADMIN_CLIENT_ID = "admin-cli"

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin"


DEPARTMENT_TO_GROUP = {
    "clients": "clients",
    "support": "support",
    "risk": "risk",
    "ops": "ops",
}

DEPARTMENT_TO_ROLE = {
    "clients": "client",
    "support": "support_agent",
    "risk": "risk_admin",
    "ops": "ops_admin",
}


@dataclass
class HrEmployee:
    employee_id: str
    username: str
    email: str
    first_name: str
    last_name: str
    department: str
    status: str


class KeycloakAdmin:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.access_token: Optional[str] = None

    def login_admin(self, username: str, password: str) -> None:
        """
        Get an admin access token so we can call Keycloak Admin API.
        """
        token_url = (
            f"{self.base_url}/realms/{ADMIN_REALM}/protocol/openid-connect/token"
        )

        data = {
            "grant_type": "password",
            "client_id": ADMIN_CLIENT_ID,
            "username": username,
            "password": password,
        }

        resp = self.session.post(token_url, data=data, timeout=20)
        if resp.status_code != 200:
            raise RuntimeError(
                f"Admin login failed. Status {resp.status_code}. Body: {resp.text}"
            )

        self.access_token = resp.json()["access_token"]
        self.session.headers.update({"Authorization": f"Bearer {self.access_token}"})

    def _admin_url(self, path: str) -> str:
        return f"{self.base_url}/admin{path}"

    def find_user_by_username(self, realm: str, username: str) -> Optional[dict]:
        url = self._admin_url(f"/realms/{realm}/users")
        resp = self.session.get(url, params={"username": username, "exact": "true"}, timeout=20)
        if resp.status_code != 200:
            raise RuntimeError(f"Find user failed. Status {resp.status_code}. Body: {resp.text}")

        users = resp.json()
        if not users:
            return None
        return users[0]

    def create_user(self, realm: str, user_payload: dict) -> str:
        url = self._admin_url(f"/realms/{realm}/users")
        resp = self.session.post(url, json=user_payload, timeout=20)
        if resp.status_code not in (201, 204):
            raise RuntimeError(f"Create user failed. Status {resp.status_code}. Body: {resp.text}")

        location = resp.headers.get("Location")
        if location and "/" in location:
            return location.rstrip("/").split("/")[-1]

        created = self.find_user_by_username(realm, user_payload["username"])
        if not created:
            raise RuntimeError("User created but could not be found afterwards.")
        return created["id"]

    def update_user(self, realm: str, user_id: str, user_payload: dict) -> None:
        url = self._admin_url(f"/realms/{realm}/users/{user_id}")
        resp = self.session.put(url, json=user_payload, timeout=20)
        if resp.status_code != 204:
            raise RuntimeError(f"Update user failed. Status {resp.status_code}. Body: {resp.text}")

    def get_user_groups(self, realm: str, user_id: str) -> list[dict]:
        url = self._admin_url(f"/realms/{realm}/users/{user_id}/groups")
        resp = self.session.get(url, timeout=20)
        if resp.status_code != 200:
            raise RuntimeError(f"Get user groups failed. Status {resp.status_code}. Body: {resp.text}")
        return resp.json()

    def find_group_by_name(self, realm: str, group_name: str) -> Optional[dict]:
        """
        Keycloak groups are hierarchical. We fetch top level groups and match by name.
        """
        url = self._admin_url(f"/realms/{realm}/groups")
        resp = self.session.get(url, timeout=20)
        if resp.status_code != 200:
            raise RuntimeError(f"List groups failed. Status {resp.status_code}. Body: {resp.text}")

        for g in resp.json():
            if g.get("name") == group_name:
                return g
        return None

    def add_user_to_group(self, realm: str, user_id: str, group_id: str) -> None:
        url = self._admin_url(f"/realms/{realm}/users/{user_id}/groups/{group_id}")
        resp = self.session.put(url, timeout=20)
        if resp.status_code != 204:
            raise RuntimeError(f"Add user to group failed. Status {resp.status_code}. Body: {resp.text}")

    def remove_user_from_group(self, realm: str, user_id: str, group_id: str) -> None:
        url = self._admin_url(f"/realms/{realm}/users/{user_id}/groups/{group_id}")
        resp = self.session.delete(url, timeout=20)
        if resp.status_code != 204:
            raise RuntimeError(f"Remove user from group failed. Status {resp.status_code}. Body: {resp.text}")

    def get_realm_role(self, realm: str, role_name: str) -> dict:
        url = self._admin_url(f"/realms/{realm}/roles/{role_name}")
        resp = self.session.get(url, timeout=20)
        if resp.status_code != 200:
            raise RuntimeError(f"Get role failed. Status {resp.status_code}. Body: {resp.text}")
        return resp.json()

    def get_user_realm_roles(self, realm: str, user_id: str) -> list[dict]:
        url = self._admin_url(f"/realms/{realm}/users/{user_id}/role-mappings/realm")
        resp = self.session.get(url, timeout=20)
        if resp.status_code != 200:
            raise RuntimeError(f"Get user realm roles failed. Status {resp.status_code}. Body: {resp.text}")
        return resp.json()

    def add_realm_roles_to_user(self, realm: str, user_id: str, roles: list[dict]) -> None:
        url = self._admin_url(f"/realms/{realm}/users/{user_id}/role-mappings/realm")
        resp = self.session.post(url, json=roles, timeout=20)
        if resp.status_code != 204:
            raise RuntimeError(f"Add realm role failed. Status {resp.status_code}. Body: {resp.text}")

    def remove_realm_roles_from_user(self, realm: str, user_id: str, roles: list[dict]) -> None:
        url = self._admin_url(f"/realms/{realm}/users/{user_id}/role-mappings/realm")
        resp = self.session.delete(url, json=roles, timeout=20)
        if resp.status_code != 204:
            raise RuntimeError(f"Remove realm role failed. Status {resp.status_code}. Body: {resp.text}")


def read_employees(csv_path: str) -> list[HrEmployee]:
    employees: list[HrEmployee] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if not row.get("employee_id"):
                continue
            employees.append(
                HrEmployee(
                    employee_id=row["employee_id"].strip(),
                    username=row["username"].strip(),
                    email=row["email"].strip(),
                    first_name=row["first_name"].strip(),
                    last_name=row["last_name"].strip(),
                    department=row["department"].strip(),
                    status=row["status"].strip(),
                )
            )
    return employees


def validate_employee(e: HrEmployee) -> None:
    if e.department not in DEPARTMENT_TO_GROUP:
        raise ValueError(f"Invalid department for {e.username}: {e.department}")
    if e.status not in ("active", "terminated"):
        raise ValueError(f"Invalid status for {e.username}: {e.status}")


def desired_group_name(e: HrEmployee) -> str:
    return DEPARTMENT_TO_GROUP[e.department]


def desired_role_name(e: HrEmployee) -> str:
    return DEPARTMENT_TO_ROLE[e.department]


def sync_one_employee(kc: KeycloakAdmin, e: HrEmployee) -> None:
    validate_employee(e)

    desired_group = desired_group_name(e)
    desired_role = desired_role_name(e)

    enabled = e.status == "active"

    user = kc.find_user_by_username(TARGET_REALM, e.username)

    if not user:
        user_payload = {
            "username": e.username,
            "enabled": enabled,
            "email": e.email,
            "emailVerified": True,
            "firstName": e.first_name,
            "lastName": e.last_name,
            "attributes": {
                "employeeId": [e.employee_id],
            },
        }
        user_id = kc.create_user(TARGET_REALM, user_payload)
        print(f"Created user {e.username} with id {user_id}", flush=True)
    else:
        user_id = user["id"]
        user_payload = {
            "username": e.username,
            "enabled": enabled,
            "email": e.email,
            "emailVerified": True,
            "firstName": e.first_name,
            "lastName": e.last_name,
            "attributes": {
                "employeeId": [e.employee_id],
            },
        }
        kc.update_user(TARGET_REALM, user_id, user_payload)
        print(f"Updated user {e.username} with id {user_id}", flush=True)

    group_obj = kc.find_group_by_name(TARGET_REALM, desired_group)
    if not group_obj:
        raise RuntimeError(
            f"Group {desired_group} not found in Keycloak realm {TARGET_REALM}. "
            "You should already have it from realm import."
        )

    current_groups = kc.get_user_groups(TARGET_REALM, user_id)
    current_group_names = {g.get("name") for g in current_groups}

    for g in current_groups:
        name = g.get("name")
        gid = g.get("id")
        if name in DEPARTMENT_TO_GROUP.values() and name != desired_group:
            kc.remove_user_from_group(TARGET_REALM, user_id, gid)
            print(f"Removed {e.username} from group {name}", flush=True)

    if desired_group not in current_group_names:
        kc.add_user_to_group(TARGET_REALM, user_id, group_obj["id"])
        print(f"Added {e.username} to group {desired_group}", flush=True)
    current_roles = kc.get_user_realm_roles(TARGET_REALM, user_id)
    current_role_names = {r.get("name") for r in current_roles}

    managed_role_names = set(DEPARTMENT_TO_ROLE.values())

    roles_to_remove = [r for r in current_roles if r.get("name") in managed_role_names and r.get("name") != desired_role]
    if roles_to_remove:
        kc.remove_realm_roles_from_user(TARGET_REALM, user_id, roles_to_remove)
        removed_names = [r.get("name") for r in roles_to_remove]
        print(f"Removed roles from {e.username}: {removed_names}", flush=True)

    if desired_role not in current_role_names:
        role_rep = kc.get_realm_role(TARGET_REALM, desired_role)
        kc.add_realm_roles_to_user(TARGET_REALM, user_id, [role_rep])
        print(f"Added role {desired_role} to {e.username}", flush=True)


def main() -> int:
    print("Starting HR import...", flush=True)

    if len(sys.argv) != 2:
        print("Usage: python import_to_keycloak.py employees.csv", flush=True)
        return 2

    csv_path = sys.argv[1]

    employees = read_employees(csv_path)
    if not employees:
        print("No employees found in CSV.", flush=True)
        return 1

    kc = KeycloakAdmin(KEYCLOAK_BASE_URL)
    kc.login_admin(ADMIN_USERNAME, ADMIN_PASSWORD)

    for e in employees:
        sync_one_employee(kc, e)

    print("HR import complete.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
