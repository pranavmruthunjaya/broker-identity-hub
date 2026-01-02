from __future__ import annotations
import requests
from config import (
    PORTFOLIO_SCIM_BASE_URL,
    SUPPORT_SCIM_BASE_URL,
    PORTFOLIO_SCIM_TOKEN,
    SUPPORT_SCIM_TOKEN,
    MANAGED_GROUPS,
)
from keycloak_client import KeycloakClient, KeycloakUser
from scim_client import ScimClient
from state_store import StateStore
from mapping import display_name, external_id


def ensure_groups(scim: ScimClient, state: dict, sp_key: str) -> None:
    groups_map = state[sp_key]["groups"]

    for g in sorted(MANAGED_GROUPS):
        if g in groups_map:
            continue

        try:
            created = scim.create_group(g)
            groups_map[g] = created["id"]
            print(f"{sp_key}: created group {g}", flush=True)
        except requests.exceptions.HTTPError as e:
            if e.response is not None and e.response.status_code == 409:
                existing_id = scim.find_group_id_by_display_name(g)
                if not existing_id:
                    raise RuntimeError(f"{sp_key}: group {g} exists but could not be found via GET /Groups")
                groups_map[g] = existing_id
                print(f"{sp_key}: group {g} already exists, reused id", flush=True)
            else:
                raise



def ensure_user_in_sp(
    scim: ScimClient,
    state: dict,
    sp_key: str,
    u: KeycloakUser,
) -> str:
    users_map = state[sp_key]["users"]

    # If we already know the mapping, reuse it
    if u.kc_id in users_map:
        return users_map[u.kc_id]

    # Otherwise attempt to create
    try:
        created = scim.create_user(
            username=u.username,
            external_id=external_id(u),
            display_name=display_name(u),
            email=u.email,
            active=bool(u.enabled),
        )
        users_map[u.kc_id] = created["id"]
        print(f"{sp_key}: created user {u.username}", flush=True)
        return created["id"]

    except requests.exceptions.HTTPError as e:
        # If already exists, look it up and store mapping
        if e.response is not None and e.response.status_code == 409:
            existing_id = scim.find_user_id_by_username(u.username)
            if not existing_id:
                raise RuntimeError(
                    f"{sp_key}: user {u.username} exists but could not be found via GET /Users"
                )
            users_map[u.kc_id] = existing_id
            print(f"{sp_key}: user {u.username} already exists, reused id", flush=True)
            return existing_id
        raise



def sync_user_profile(scim: ScimClient, sp_key: str, scim_user_id: str, u: KeycloakUser) -> None:
    scim.patch_user_profile(scim_user_id, display_name(u), u.email)
    print(f"{sp_key}: updated profile {u.username}", flush=True)


def sync_user_active(scim: ScimClient, sp_key: str, scim_user_id: str, u: KeycloakUser) -> None:
    scim.patch_user_active(scim_user_id, bool(u.enabled))
    print(f"{sp_key}: set active={u.enabled} for {u.username}", flush=True)


def sync_memberships(
    scim: ScimClient,
    state: dict,
    sp_key: str,
    u: KeycloakUser,
    scim_user_id: str,
    prev_groups: set[str],
) -> None:
    """
    Apply membership differences for one user.
    """
    group_ids = state[sp_key]["groups"]

    added = u.groups - prev_groups
    removed = prev_groups - u.groups

    for g in sorted(added):
        scim_group_id = group_ids[g]
        scim.add_member(scim_group_id, scim_user_id)
        print(f"{sp_key}: added {u.username} to {g}", flush=True)

    for g in sorted(removed):
        scim_group_id = group_ids[g]
        scim.remove_member(scim_group_id, scim_user_id)
        print(f"{sp_key}: removed {u.username} from {g}", flush=True)


def load_prev_groups(last_snapshot: dict, kc_id: str) -> set[str]:
    prev = last_snapshot.get(kc_id)
    if not prev:
        return set()
    gs = prev.get("groups") or []
    return set(gs)


def main_once() -> None:
    store = StateStore()
    state = store.load()

    kc = KeycloakClient()
    kc.login_admin()
    kc_state = kc.fetch_state()

    portfolio = ScimClient(PORTFOLIO_SCIM_BASE_URL, PORTFOLIO_SCIM_TOKEN)
    support = ScimClient(SUPPORT_SCIM_BASE_URL, SUPPORT_SCIM_TOKEN)

    ensure_groups(portfolio, state, "portfolio")
    ensure_groups(support, state, "support")

    last_snapshot: dict = state.get("last_snapshot", {})

    for kc_id, u in kc_state.items():
        prev_groups = load_prev_groups(last_snapshot, kc_id)

        p_user_id = ensure_user_in_sp(portfolio, state, "portfolio", u)
        s_user_id = ensure_user_in_sp(support, state, "support", u)

        # Profile and active sync every run for simplicity and determinism.
        sync_user_profile(portfolio, "portfolio", p_user_id, u)
        sync_user_profile(support, "support", s_user_id, u)

        sync_user_active(portfolio, "portfolio", p_user_id, u)
        sync_user_active(support, "support", s_user_id, u)

        sync_memberships(portfolio, state, "portfolio", u, p_user_id, prev_groups)
        sync_memberships(support, state, "support", u, s_user_id, prev_groups)

    # Save snapshot for next run
    state["last_snapshot"] = store.snapshot_from_keycloak(kc_state)
    store.save(state)

    print("Provisioning run complete.", flush=True)


if __name__ == "__main__":
    main_once()
