from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from astoc_wallet.models import (
    AuditEvent,
    FeatureFlags,
    State,
    Transaction,
    User,
    Wallet,
    dataclass_to_dict,
)


class JSONStore:
    def __init__(self, path: str = "data/state.json") -> None:
        self.path = Path(path)

    def load(self) -> State:
        if not self.path.exists():
            return State()
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        state = State()
        state.feature_flags = FeatureFlags(**raw.get("feature_flags", {}))
        state.users = {k: User(**v) for k, v in raw.get("users", {}).items()}
        state.wallets = {k: Wallet(**v) for k, v in raw.get("wallets", {}).items()}
        state.transactions = {k: Transaction(**v) for k, v in raw.get("transactions", {}).items()}
        state.audit_log = {k: AuditEvent(**v) for k, v in raw.get("audit_log", {}).items()}
        return state

    def save(self, state: State) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, Any] = {
            "feature_flags": dataclass_to_dict(state.feature_flags),
            "users": {k: dataclass_to_dict(v) for k, v in state.users.items()},
            "wallets": {k: dataclass_to_dict(v) for k, v in state.wallets.items()},
            "transactions": {k: dataclass_to_dict(v) for k, v in state.transactions.items()},
            "audit_log": {k: dataclass_to_dict(v) for k, v in state.audit_log.items()},
        }
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
