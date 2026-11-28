from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio

from bot.db.models import ReceiptStatus, TestScope, WalletTxType
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    ConfigTypeRepository,
    CustomerRepository,
    DiscountRepository,
    IranServerRepository,
    PackageRepository,
    ReceiptRepository,
    TestClaimRepository,
    WalletRepository,
)


@pytest_asyncio.fixture
async def store_db(tmp_path):
    db_file = tmp_path / "test_store.db"
    db_manager = DatabaseManager(f"sqlite:///{db_file}")
    await db_manager.init_db(super_admin_id=100001)
    yield db_manager
    await db_manager.close()


@pytest.mark.asyncio
async def test_settings_and_customer_wallet_atomicity(store_db):
    async with store_db.session() as session:
        settings_repo = BotSettingsRepository(session)
        s = await settings_repo.get()
        assert s.test_scope == TestScope.PER_TYPE.value
        assert s.referral_threshold == 5
        assert s.referral_reward_value == 50000

        cust_repo = CustomerRepository(session)
        c1, is_new = await cust_repo.upsert_on_start(5001, "ali_user", "علی")
        assert is_new is True
        c1_again, is_new2 = await cust_repo.upsert_on_start(5001, "ali_new", "علی جدید")
        assert is_new2 is False
        assert c1_again.username == "ali_new"

        bal = await cust_repo.credit_wallet(5001, 200000)
        assert bal == 200000

        ok, rem = await cust_repo.debit_wallet_if_sufficient(5001, 250000)
        assert ok is False
        assert rem == 200000

        ok2, rem2 = await cust_repo.debit_wallet_if_sufficient(5001, 150000)
        assert ok2 is True
        assert rem2 == 50000


@pytest.mark.asyncio
async def test_config_type_and_test_inbound_subset_invariant(store_db):
    async with store_db.session() as session:
        ct_repo = ConfigTypeRepository(session)
        pkg_repo = PackageRepository(session)

        ct = await ct_repo.create("تانل", "tunnel", price_per_gb=10000, cost_per_gb=1000)
        await ct_repo.toggle_inbound(ct.id, 1)
        await ct_repo.toggle_inbound(ct.id, 2)

        added, status = await ct_repo.toggle_test_inbound(ct.id, 1)
        assert added is True
        assert status == "ok"

        added2, status2 = await ct_repo.toggle_test_inbound(ct.id, 99)
        assert added2 is False
        assert status2 == "not_in_parent_inbounds"

        await ct_repo.toggle_inbound(ct.id, 1)
        ct_refreshed = await ct_repo.get_by_id(ct.id)
        assert ct_repo.get_effective_inbound_ids(ct_refreshed) == [2]
        assert ct_repo.get_effective_test_inbound_ids(ct_refreshed) == [2]

        pkg = await pkg_repo.create(
            config_type_id=ct.id,
            name="نامحدود یک کاربره",
            volume_gb=0.0,
            duration_days=30,
            limit_ip=1,
            price_toman=200000,
        )
        assert pkg.volume_gb == 0.0
        assert pkg.limit_ip == 1
        assert pkg.price_toman == 200000


@pytest.mark.asyncio
async def test_receipt_atomic_resolution_and_test_claims(store_db):
    async with store_db.session() as session:
        cust_repo = CustomerRepository(session)
        ct_repo = ConfigTypeRepository(session)
        rec_repo = ReceiptRepository(session)
        wal_repo = WalletRepository(session)
        claim_repo = TestClaimRepository(session)
        disc_repo = DiscountRepository(session)
        srv_repo = IranServerRepository(session)

        await cust_repo.upsert_on_start(7001, "reza", "رضا")
        ct1 = await ct_repo.create("تانل", "tunnel")
        ct2 = await ct_repo.create("بین الملل", "international")

        r = await rec_repo.create(7001, 100000, "text", receipt_text="واریز شد")
        approved = await rec_repo.resolve_if_pending(r.id, ReceiptStatus.APPROVED.value, 100001)
        assert approved is not None

        duplicate = await rec_repo.resolve_if_pending(r.id, ReceiptStatus.APPROVED.value, 100001)
        assert duplicate is None

        await wal_repo.add_transaction(7001, WalletTxType.TOPUP.value, 100000, receipt_id=r.id)

        await claim_repo.record_claim(7001, ct1.id, None)
        ok_ct1, _ = await claim_repo.check_eligibility(7001, ct1.id, TestScope.PER_TYPE.value, 0)
        ok_ct2, _ = await claim_repo.check_eligibility(7001, ct2.id, TestScope.PER_TYPE.value, 0)
        ok_global, _ = await claim_repo.check_eligibility(7001, ct2.id, TestScope.GLOBAL.value, 0)
        assert ok_ct1 is False
        assert ok_ct2 is True
        assert ok_global is False

        dc = await disc_repo.create("TODAY50", "fixed", 50000, owner_tg_id=7001)
        assert dc.code == "TODAY50"

        now = datetime.now(timezone.utc)
        srv = await srv_repo.add_server("سرور ایران ۱", 100000, now, now + timedelta(days=30))
        assert srv.monthly_price_toman == 100000
