from __future__ import annotations

from datetime import datetime, timedelta

from astoc_wallet.models import AuditEvent, State, Transaction, TransactionType, User, Wallet, new_id, now_iso
from astoc_wallet.security import OTPManager, PasswordHasher
from astoc_wallet.store import JSONStore


class BusinessRuleError(Exception):
    pass


class ASTOCWalletService:
    ADMIN_EMAIL = "noyunu120707@gmail.com"
    EXTERNAL_WITHDRAW_FEE_RATE = 0.01

    def __init__(self, store: JSONStore) -> None:
        self.store = store
        self.state = store.load()
        self.otp = OTPManager()

    def _save(self) -> None:
        self.store.save(self.state)

    def _audit(self, actor_user_id: str | None, action: str, detail: str) -> None:
        event = AuditEvent(id=new_id("audit"), actor_user_id=actor_user_id, action=action, detail=detail, created_at=now_iso())
        self.state.audit_log[event.id] = event

    def register_user(self, email: str, phone_number: str, password: str, google_account_email: str | None = None) -> tuple[User, Wallet]:
        if any(u.email == email for u in self.state.users.values()):
            raise BusinessRuleError("이미 존재하는 이메일입니다.")
        user = User(
            id=new_id("usr"),
            email=email,
            phone_number=phone_number,
            password_hash=PasswordHasher.hash_password(password),
            google_account_email=google_account_email,
            is_admin=(email == self.ADMIN_EMAIL),
        )
        wallet = Wallet(id=new_id("wlt"), user_id=user.id)
        self.state.users[user.id] = user
        self.state.wallets[wallet.id] = wallet
        self._audit(user.id, "register_user", f"email={email}")
        self._save()
        return user, wallet

    def request_phone_verification(self, user_id: str) -> str:
        self._ensure_user(user_id)
        code = self.otp.issue_code(user_id)
        self._audit(user_id, "request_phone_verification", "otp_issued")
        self._save()
        return code

    def verify_phone(self, user_id: str, code: str) -> bool:
        user = self._ensure_user(user_id)
        verified = self.otp.verify_code(user_id, code)
        if verified:
            user.phone_verified = True
            self._audit(user_id, "verify_phone", "verified=true")
            self._save()
        return verified

    def authenticate(self, email: str, password: str) -> User:
        user = next((u for u in self.state.users.values() if u.email == email), None)
        if not user:
            raise BusinessRuleError("로그인 실패")
        if user.locked_until and datetime.utcnow() < datetime.fromisoformat(user.locked_until):
            raise BusinessRuleError("계정이 잠겨있습니다. 잠시 후 다시 시도하세요.")
        if not PasswordHasher.verify_password(password, user.password_hash):
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= 5:
                user.locked_until = (datetime.utcnow() + timedelta(minutes=10)).isoformat()
            self._save()
            raise BusinessRuleError("로그인 실패")
        user.failed_login_attempts = 0
        user.locked_until = None
        self._save()
        return user

    def internal_transfer(self, from_user_id: str, to_wallet_id: str, amount: float) -> Transaction:
        if not self.state.feature_flags.internal_transfer_enabled:
            raise BusinessRuleError("현재 내부 송금이 잠겨 있습니다.")
        if amount <= 0:
            raise BusinessRuleError("송금 금액은 0보다 커야 합니다.")
        from_user = self._ensure_user(from_user_id)
        if not from_user.phone_verified:
            raise BusinessRuleError("전화번호 인증이 필요합니다.")
        from_wallet = self._wallet_by_user_id(from_user_id)
        to_wallet = self._ensure_wallet(to_wallet_id)
        if from_wallet.balance < amount:
            raise BusinessRuleError("잔액 부족")
        from_wallet.balance -= amount
        to_wallet.balance += amount
        tx = Transaction(
            id=new_id("tx"),
            tx_type=TransactionType.INTERNAL_TRANSFER,
            from_wallet_id=from_wallet.id,
            to_wallet_id=to_wallet.id,
            to_external_address=None,
            amount=amount,
            fee=0.0,
            created_at=now_iso(),
            memo="internal fee-free transfer",
        )
        self.state.transactions[tx.id] = tx
        self._audit(from_user_id, "internal_transfer", f"to_wallet={to_wallet.id},amount={amount}")
        self._save()
        return tx

    def external_withdraw(self, from_user_id: str, external_address: str, amount: float, use_coupon: bool = False) -> Transaction:
        if not self.state.feature_flags.withdraw_enabled:
            raise BusinessRuleError("현재 외부 출금이 잠겨 있습니다.")
        if amount <= 0:
            raise BusinessRuleError("출금 금액은 0보다 커야 합니다.")
        user = self._ensure_user(from_user_id)
        if not user.phone_verified:
            raise BusinessRuleError("전화번호 인증이 필요합니다.")
        wallet = self._wallet_by_user_id(from_user_id)
        fee = amount * self.EXTERNAL_WITHDRAW_FEE_RATE
        if use_coupon:
            if user.fee_coupon_count <= 0:
                raise BusinessRuleError("수수료 쿠폰이 없습니다.")
            fee = 0.0
            user.fee_coupon_count -= 1
        total = amount + fee
        if wallet.balance < total:
            raise BusinessRuleError("잔액 부족")
        wallet.balance -= total
        tx = Transaction(
            id=new_id("tx"),
            tx_type=TransactionType.EXTERNAL_WITHDRAW,
            from_wallet_id=wallet.id,
            to_wallet_id=None,
            to_external_address=external_address,
            amount=amount,
            fee=fee,
            created_at=now_iso(),
            memo="external withdraw",
        )
        self.state.transactions[tx.id] = tx
        self._audit(from_user_id, "external_withdraw", f"to={external_address},amount={amount},fee={fee}")
        self._save()
        return tx

    def set_staking_daily_distribution(self, user_id: str, daily_amount: float) -> Wallet:
        if not self.state.feature_flags.staking_enabled:
            raise BusinessRuleError("현재 스태킹 기능이 잠겨 있습니다.")
        if daily_amount < 0:
            raise BusinessRuleError("일일 분배량은 음수가 될 수 없습니다.")
        self._ensure_user(user_id)
        wallet = self._wallet_by_user_id(user_id)
        wallet.staking_daily_distribution = daily_amount
        self._audit(user_id, "set_staking_daily_distribution", f"daily_amount={daily_amount}")
        self._save()
        return wallet

    def distribute_staking_rewards(self, days: int = 1) -> None:
        if days <= 0:
            raise BusinessRuleError("days는 1 이상이어야 합니다.")
        if not self.state.feature_flags.staking_enabled:
            raise BusinessRuleError("현재 스태킹 기능이 잠겨 있습니다.")
        for wallet in self.state.wallets.values():
            reward = wallet.staking_daily_distribution * days
            if reward <= 0:
                continue
            wallet.balance += reward
            tx = Transaction(
                id=new_id("tx"),
                tx_type=TransactionType.STAKING_REWARD,
                from_wallet_id=None,
                to_wallet_id=wallet.id,
                to_external_address=None,
                amount=reward,
                fee=0.0,
                created_at=now_iso(),
                memo=f"staking reward for {days} day(s)",
            )
            self.state.transactions[tx.id] = tx
            self._audit(wallet.user_id, "staking_reward", f"wallet={wallet.id},reward={reward}")
        self._save()

    def admin_set_feature_lock(self, admin_user_id: str, feature_name: str, enabled: bool) -> None:
        admin = self._ensure_user(admin_user_id)
        if not admin.is_admin:
            raise BusinessRuleError("관리자 권한이 없습니다.")
        if not hasattr(self.state.feature_flags, feature_name):
            raise BusinessRuleError("존재하지 않는 기능입니다.")
        setattr(self.state.feature_flags, feature_name, enabled)
        self._audit(admin_user_id, "admin_set_feature_lock", f"{feature_name}={enabled}")
        self._save()

    def admin_mint(self, admin_user_id: str, to_wallet_id: str, amount: float) -> Transaction:
        admin = self._ensure_user(admin_user_id)
        if not admin.is_admin:
            raise BusinessRuleError("관리자 권한이 없습니다.")
        if amount <= 0:
            raise BusinessRuleError("발행량은 0보다 커야 합니다.")
        wallet = self._ensure_wallet(to_wallet_id)
        wallet.balance += amount
        tx = Transaction(
            id=new_id("tx"),
            tx_type=TransactionType.ADMIN_MINT,
            from_wallet_id=None,
            to_wallet_id=wallet.id,
            to_external_address=None,
            amount=amount,
            fee=0.0,
            created_at=now_iso(),
            memo="admin mint",
        )
        self.state.transactions[tx.id] = tx
        self._audit(admin_user_id, "admin_mint", f"to_wallet={wallet.id},amount={amount}")
        self._save()
        return tx

    def _ensure_user(self, user_id: str) -> User:
        user = self.state.users.get(user_id)
        if not user:
            raise BusinessRuleError("사용자를 찾을 수 없습니다.")
        return user

    def _ensure_wallet(self, wallet_id: str) -> Wallet:
        wallet = self.state.wallets.get(wallet_id)
        if not wallet:
            raise BusinessRuleError("지갑을 찾을 수 없습니다.")
        return wallet

    def _wallet_by_user_id(self, user_id: str) -> Wallet:
        for wallet in self.state.wallets.values():
            if wallet.user_id == user_id:
                return wallet
        raise BusinessRuleError("사용자 지갑을 찾을 수 없습니다.")
