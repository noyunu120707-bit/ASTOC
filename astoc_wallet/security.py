from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
import hmac
import secrets
from typing import Dict


OTP_EXPIRE_SECONDS = 180


@dataclass
class OTPEntry:
    code: str
    expires_at: datetime


class PasswordHasher:
    @staticmethod
    def hash_password(password: str, salt: str | None = None) -> str:
        salt = salt or secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000)
        return f"{salt}${digest.hex()}"

    @staticmethod
    def verify_password(password: str, hashed: str) -> bool:
        salt, digest_hex = hashed.split("$", 1)
        calc = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000)
        return hmac.compare_digest(calc.hex(), digest_hex)


class OTPManager:
    def __init__(self) -> None:
        self._entries: Dict[str, OTPEntry] = {}

    def issue_code(self, key: str) -> str:
        code = f"{secrets.randbelow(1_000_000):06d}"
        self._entries[key] = OTPEntry(code=code, expires_at=datetime.utcnow() + timedelta(seconds=OTP_EXPIRE_SECONDS))
        return code

    def verify_code(self, key: str, code: str) -> bool:
        entry = self._entries.get(key)
        if not entry:
            return False
        if datetime.utcnow() > entry.expires_at:
            self._entries.pop(key, None)
            return False
        is_ok = hmac.compare_digest(entry.code, code)
        if is_ok:
            self._entries.pop(key, None)
        return is_ok
