from __future__ import annotations

import json
import os
from dataclasses import asdict
from typing import Any

from config import STATE_PATH
from keycloak_client import KeycloakUser


def _default_state() -> dict[str, Any]:
    return {
        "last_snapshot": {},

        "portfolio": {"users": {}, "groups": {}},
        "support": {"users": {}, "groups": {}},
    }


class StateStore:
    def __init__(self, path: str = STATE_PATH) -> None:
        self.path = path

    def load(self) -> dict[str, Any]:
        if not os.path.exists(self.path):
            return _default_state()
        with open(self.path, "r", encoding="utf-8") as f:
            return json.load(f)

    def save(self, state: dict[str, Any]) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, sort_keys=True)

    @staticmethod
    def snapshot_from_keycloak(kc_state: dict[str, KeycloakUser]) -> dict[str, Any]:
        snap: dict[str, Any] = {}
        for kc_id, u in kc_state.items():
            d = asdict(u)
            d["groups"] = sorted(list(u.groups))
            snap[kc_id] = d
        return snap
