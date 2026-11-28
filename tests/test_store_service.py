from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from bot.db.models import DiscountType, ReferralMode, TestScope
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    ConfigTypeRepository,
    CustomerRepository,
    PackageRepository,
)
from bot.panel.client import PanelClient
from bot.panel.types import ClientTraffic, Inbound, PanelSettings
from bot.services.discounts import DiscountService
from bot.services.store import StoreError, StoreService
from bot.services.users import UserService


@pytest_asyncio.fixture
async def store_svc_env(tmp_path):
    db_file = tmp_path / "test_store_svc.db"
    db_manager = DatabaseManager(f"sqlite:///{db_file}")
    super_admin_id = 111
    await db_manager.init_db(super_admin_id=super_admin_id)

    panel_client = PanelClient(
        base_url="http://mockpanel.local",
        username="admin",
        password="pw",
    )
    mock_adapter = AsyncMock()
    mock_adapter.list_inbounds.return_value = [
        Inbound(id=1, port=443, protocol="vless", remark="Tunnel-Main"),
        Inbound(id=2, port=8443, protocol="vmess", remark="Tunnel-TestOnly"),
        Inbound(id=3, port=443, protocol="trojan", remark="Intl-Main"),
    ]
    mock_adapter.add_client.return_value = True
    mock_adapter.delete_client.return_value = True
    mock_adapter.get_sub_links.return_value = ["vless://u@h:443#A"]
    mock_adapter.get_client_traffic.return_value = ClientTraffic(up=100, down=200, total=0)
    mock_adapter.get_all_settings.return_value = PanelSettings(sub_uri="https://sub.test.io")
    panel_client.adapter = mock_adapter

    user_svc = UserService(db_manager, panel_client)
    discount_svc = DiscountService(db_manager)
    store_svc = StoreService(db_manager, user_svc, discount_svc, super_admin_id=super_admin_id)

    async with db_manager.session() as session:
        ct_repo = ConfigTypeRepository(session)
        pkg_repo = PackageRepository(session)

        ct_tun = await ct_repo.create(
            "تانل",
            "tunnel",
            allow_custom_gb=True,
            price_per_gb=10000,
            cost_per_gb=1000,
            auto_delete_days=3,
        )
        await ct_repo.toggle_inbound(ct_tun.id, 1)
        await ct_repo.toggle_inbound(ct_tun.id, 2)
        await ct_repo.toggle_test_inbound(ct_tun.id, 2)
        await ct_repo.update(
            ct_tun.id,
            test_enabled=True,
            test_volume_gb=0.5,
            test_duration_hours=24,
            test_limit_ip=1,
            test_cleanup_days=1,
        )

        ct_intl = await ct_repo.create(
            "بین‌الملل",
            "international",
            allow_custom_gb=True,
            price_per_gb=5000,
            cost_per_gb=0,
        )
        await ct_repo.toggle_inbound(ct_intl.id, 3)
        await ct_repo.update(
            ct_intl.id,
            test_enabled=True,
            test_volume_gb=1.0,
            test_duration_hours=12,
            test_limit_ip=2,
        )

        pkg_unlim = await pkg_repo.create(
            config_type_id=ct_tun.id,
            name="نامحدود یک‌کاربره",
            volume_gb=0.0,
            duration_days=30,
            limit_ip=1,
            price_toman=200000,
        )

        await BotSettingsRepository(session).update(
            test_scope=TestScope.PER_TYPE.value,
            test_cooldown_days=7,
            referral_enabled=True,
            referral_mode=ReferralMode.PURCHASE.value,
            referral_threshold=1,
            referral_reward_type=DiscountType.FIXED.value,
            referral_reward_value=25000,
        )

    yield {
        "db_manager": db_manager,
        "mock_adapter": mock_adapter,
        "store_svc": store_svc,
        "discount_svc": discount_svc,
        "user_svc": user_svc,
        "ct_tun_id": ct_tun.id,
        "ct_intl_id": ct_intl.id,
        "pkg_unlim_id": pkg_unlim.id,
    }
    await db_manager.close()


@pytest.mark.asyncio
async def test_purchase_unlimited_package_and_my_packages(store_svc_env):
    db_manager = store_svc_env["db_manager"]
    store_svc = store_svc_env["store_svc"]
    discount_svc = store_svc_env["discount_svc"]
    mock_adapter = store_svc_env["mock_adapter"]
    pkg_id = store_svc_env["pkg_unlim_id"]

    async with db_manager.session() as session:
        c_repo = CustomerRepository(session)
        await c_repo.upsert_on_start(1001, "ref_owner", "معرف")
        await c_repo.upsert_on_start(1002, "buyer", "خریدار", referred_by_id=1001)
        await c_repo.credit_wallet(1002, 250000)

    await discount_svc.create_and_notify_discount(
        code="GIFT50", discount_type="fixed", value=50000, owner_tg_id=1002
    )

    bot_user, links, sub_url, info = await store_svc.purchase_package(
        customer_tg_id=1002,
        package_id=pkg_id,
        discount_code="GIFT50",
    )
    assert info["gross_price"] == 200000
    assert info["discount_amount"] == 50000
    assert info["final_price"] == 150000
    assert info["new_balance"] == 100000
    assert bot_user.total_bytes == 0
    assert bot_user.limit_ip == 1
    assert len(bot_user.clients) == 2
    assert mock_adapter.add_client.await_count == 1
    assert mock_adapter.add_client.await_args.args[0] == [1, 2]
    assert "https://sub.test.io/" in sub_url

    async with db_manager.session() as session:
        ref = await CustomerRepository(session).get_by_id(1001)
        assert ref.active_referral_discount_id is not None

    pkgs = await store_svc.list_customer_packages(1002)
    assert len(pkgs) == 1
    details = await store_svc.get_customer_package_details(1002, bot_user.id)
    assert details["is_unlimited"] is True
    assert details["remaining_bytes"] == -1
    assert details["status_fa"] == "فعال"


@pytest.mark.asyncio
async def test_purchase_custom_gb_and_rollback_on_failure(store_svc_env):
    db_manager = store_svc_env["db_manager"]
    store_svc = store_svc_env["store_svc"]
    mock_adapter = store_svc_env["mock_adapter"]
    ct_tun_id = store_svc_env["ct_tun_id"]

    async with db_manager.session() as session:
        c_repo = CustomerRepository(session)
        await c_repo.upsert_on_start(2001, "custom_buyer", "خریدار حجم")
        await c_repo.credit_wallet(2001, 500000)

    user, _, _, info = await store_svc.purchase_custom_gb(2001, ct_tun_id, volume_gb=15)
    assert info["final_price"] == 150000
    assert user.total_bytes == 15 * 1024**3

    mock_adapter.add_client.side_effect = RuntimeError("Inbound 2 down")
    with pytest.raises(RuntimeError):
        await store_svc.purchase_custom_gb(2001, ct_tun_id, volume_gb=10)

    async with db_manager.session() as session:
        cust = await CustomerRepository(session).get_by_id(2001)
        assert cust.wallet_balance == 350000


@pytest.mark.asyncio
async def test_per_type_vs_global_test_claims_and_subset_inbounds(store_svc_env):
    db_manager = store_svc_env["db_manager"]
    store_svc = store_svc_env["store_svc"]
    ct_tun_id = store_svc_env["ct_tun_id"]
    ct_intl_id = store_svc_env["ct_intl_id"]

    async with db_manager.session() as session:
        await CustomerRepository(session).upsert_on_start(3001, "tester", "تستر")

    t_tun, _, _ = await store_svc.claim_test_account(3001, ct_tun_id)
    assert t_tun.is_test is True
    assert [c.inbound_id for c in t_tun.clients] == [2]

    with pytest.raises(StoreError) as exc:
        await store_svc.claim_test_account(3001, ct_tun_id)
    assert exc.value.code == "test_limit_reached"
    assert exc.value.next_available_at is not None

    t_intl, _, _ = await store_svc.claim_test_account(3001, ct_intl_id)
    assert [c.inbound_id for c in t_intl.clients] == [3]

    async with db_manager.session() as session:
        await CustomerRepository(session).upsert_on_start(3002, "tester2", "تستر۲")
        await BotSettingsRepository(session).update(test_scope=TestScope.GLOBAL.value)

    await store_svc.claim_test_account(3002, ct_tun_id)
    with pytest.raises(StoreError) as exc2:
        await store_svc.claim_test_account(3002, ct_intl_id)
    assert exc2.value.code == "test_limit_reached"
