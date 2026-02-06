import tempfile
import unittest

from astoc_wallet.service import ASTOCWalletService, BusinessRuleError
from astoc_wallet.store import JSONStore


class WalletServiceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = JSONStore(path=f"{self.tmp.name}/state.json")
        self.service = ASTOCWalletService(self.store)

        self.admin, self.admin_wallet = self.service.register_user(
            email="noyunu120707@gmail.com", phone_number="010-0000-0000", password="Admin!234"
        )
        self.user1, self.wallet1 = self.service.register_user(
            email="u1@example.com", phone_number="010-1234-5678", password="Pass!234", google_account_email="u1@gmail.com"
        )
        self.user2, self.wallet2 = self.service.register_user(
            email="u2@example.com", phone_number="010-4444-5678", password="Pass!234"
        )
        for u in [self.admin, self.user1, self.user2]:
            code = self.service.request_phone_verification(u.id)
            self.assertTrue(self.service.verify_phone(u.id, code))

    def tearDown(self):
        self.tmp.cleanup()

    def test_internal_transfer_has_no_fee(self):
        self.service.admin_mint(self.admin.id, self.wallet1.id, 1000)
        tx = self.service.internal_transfer(self.user1.id, self.wallet2.id, 100)
        self.assertEqual(0.0, tx.fee)
        self.assertEqual(900, self.service.state.wallets[self.wallet1.id].balance)
        self.assertEqual(100, self.service.state.wallets[self.wallet2.id].balance)

    def test_external_withdraw_fee_coupon_once(self):
        self.service.admin_mint(self.admin.id, self.wallet1.id, 1000)
        tx1 = self.service.external_withdraw(self.user1.id, "0xMetaMaskAddr", 100, use_coupon=True)
        self.assertEqual(0.0, tx1.fee)
        self.assertEqual(0, self.service.state.users[self.user1.id].fee_coupon_count)

        tx2 = self.service.external_withdraw(self.user1.id, "0xMetaMaskAddr", 100)
        self.assertGreater(tx2.fee, 0)

    def test_phone_verification_required(self):
        user3, wallet3 = self.service.register_user(
            email="u3@example.com", phone_number="010-9999-1111", password="Pass!234"
        )
        self.service.admin_mint(self.admin.id, wallet3.id, 100)
        with self.assertRaises(BusinessRuleError):
            self.service.external_withdraw(user3.id, "0xmeta", 10)

    def test_admin_can_lock_withdraw(self):
        self.service.admin_set_feature_lock(self.admin.id, "withdraw_enabled", False)
        self.service.admin_mint(self.admin.id, self.wallet1.id, 100)
        with self.assertRaises(BusinessRuleError):
            self.service.external_withdraw(self.user1.id, "0xmeta", 10)

    def test_staking_distribution(self):
        self.service.set_staking_daily_distribution(self.user1.id, 5)
        self.service.distribute_staking_rewards(days=3)
        self.assertEqual(15, self.service.state.wallets[self.wallet1.id].balance)


if __name__ == "__main__":
    unittest.main()
