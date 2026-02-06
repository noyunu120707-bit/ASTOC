from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from typing import Dict, Optional
import uuid


class TransactionType(str, Enum):
    INTERNAL_TRANSFER = "internal_transfer"
    EXTERNAL_WITHDRAW = "external_withdraw"
    STAKING_REWARD = "staking_reward"
    ADMIN_MINT = "admin_mint"


@dataclass
class FeatureFlags:
    withdraw_enabled: bool = True
    internal_transfer_enabled: bool = True
    staking_enabled: bool = True


@dataclass
class User:
    id: str
    email: str
    phone_number: str
    password_hash: str
    phone_verified: bool = False
    google_account_email: Optional[str] = None
    fee_coupon_count: int = 1
    is_admin: bool = False
    failed_login_attempts: int = 0
    locked_until: Optional[str] = None


@dataclass
class Wallet:
    id: str
    user_id: str
    coin_symbol: str = "ASTOC"
    balance: float = 0.0
    staking_daily_distribution: float = 0.0


@dataclass
class Transaction:
    id: str
    tx_type: TransactionType
    from_wallet_id: Optional[str]
    to_wallet_id: Optional[str]
    to_external_address: Optional[str]
    amount: float
    fee: float
    created_at: str
    memo: str = ""


@dataclass
class AuditEvent:
    id: str
    actor_user_id: Optional[str]
    action: str
    detail: str
    created_at: str


@dataclass
class State:
    users: Dict[str, User] = field(default_factory=dict)
    wallets: Dict[str, Wallet] = field(default_factory=dict)
    transactions: Dict[str, Transaction] = field(default_factory=dict)
    feature_flags: FeatureFlags = field(default_factory=FeatureFlags)
    audit_log: Dict[str, AuditEvent] = field(default_factory=dict)



def now_iso() -> str:
    return datetime.utcnow().isoformat()



def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"



def dataclass_to_dict(obj):
    return asdict(obj)
