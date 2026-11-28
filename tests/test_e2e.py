from datetime import datetime, timedelta, timezone
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock

import openpyxl
import pytest
import pytest_asyncio

from bot.db.models import DiscountType, ReferralMode, TestScope
from bot.db.repository import UserRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    ConfigTypeRepository,
    CustomerRepository,
    IranServerRepository,
    PackageRepository,
)
from bot.panel.client import PanelClient
from bot.panel.types import ClientStat, ClientTraffic, Inbound, PanelSettings
from bot.services.billing import BillingService
from bot.services.discounts import DiscountService
from bot.services.enforcer import EnforcerService
from bot.services.finance import FinanceService
from bot.services.store import StoreError, StoreService
from bot.services.users import UserService
from bot.services.wallet import WalletService


@pytest_asyncio.fixture
async def e2e_env(tmp_path):
    db_file = tmp_path / "test_full_e2e.db"
    db_manager = DatabaseManager(f"sqlite:///{db_file}")
    super_admin_id = 999999999
    await db_manager.init_db(super_admin_id=super_admin_id)

    panel_client = PanelClient(
        base_url="https://remote-panel.example.com:2053/sec",
        username="admin",
        password="secret",
    )
    mock_adapter = AsyncMock()
    mock_adapter.list_inbounds.return_value = [
        Inbound(id=1, port=443, protocol="vless", remark="Tunnel-Main"),
        Inbound(id=2, port=8443, protocol="vmess", remark="Tunnel-TestOnly"),
        Inbound(id=3, port=443, protocol="trojan", remark="Intl-Main"),
    ]
    mock_adapter.add_client.return_value = True
    mock_adapter.update_client.return_value = True
    mock_adapter.delete_client.return_value = True
    mock_adapter.reset_client_traffic.return_value = True
    mock_adapter.get_sub_links.return_value = [
        "vless://uuid@host:443?type=tcp#Tunnel",
        "vmess://base64@host:8443?type=ws#TestOnly",
    ]
    mock_adapter.get_client_traffic.return_value = ClientTraffic(up=0, down=0, total=0)
    mock_adapter.get_all_settings.return_value = PanelSettings(sub_uri="https://sub.remote.io")
    panel_client.adapter = mock_adapter

    mock_bot = AsyncMock()
    msg_stub = MagicMock()
    msg_stub.message_id = 777
    mock_bot.send_message.return_value = msg_stub
    mock_bot.send_photo.return_value = msg_stub
    mock_bot.send_document.return_value = msg_stub

    user_service = UserService(db_manager, panel_client)
    billing_service = BillingService(
        db_manager, panel_client, str(tmp_path / "billing"), str(tmp_path / "archive")
    )
    discount_service = DiscountService(db_manager, bot=mock_bot)
    wallet_service = WalletService(db_manager, bot=mock_bot)
    store_service = StoreService(db_manager, user_service, discount_service, super_admin_id)
    enforcer = EnforcerService(db_manager, panel_client, super_admin_id, bot=mock_bot)
    finance_service = FinanceService(db_manager, panel_client, super_admin_id, bot=mock_bot)

    yield {
        "db_manager": db_manager,
        "mock_adapter": mock_adapter,
        "mock_bot": mock_bot,
        "user_service": user_service,
        "billing_service": billing_service,
        "discount_service": discount_service,
        "wallet_service": wallet_service,
        "store_service": store_service,
        "enforcer": enforcer,
        "finance_service": finance_service,
        "super_admin_id": super_admin_id,
    }
    await db_manager.close()


@pytest.mark.asyncio
async def test_complete_storefront_financial_and_automation_e2e(e2e_env):
    db_manager = e2e_env["db_manager"]
    mock_adapter = e2e_env["mock_adapter"]
    mock_bot = e2e_env["mock_bot"]
    discount_svc = e2e_env["discount_service"]
    wallet_svc = e2e_env["wallet_service"]
    store_svc = e2e_env["store_service"]
    enforcer = e2e_env["enforcer"]
    finance_svc = e2e_env["finance_service"]
    user_svc = e2e_env["user_service"]
    super_admin_id = e2e_env["super_admin_id"]

    now = datetime.now(timezone.utc)

    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            card_number="6037-9975-0000-2222",
            card_holder_name="مدیر پنل",
            receipt_channel_id=-1009876543210,
            support_contacts="@AdminSupport",
            test_scope=TestScope.PER_TYPE.value,
            test_cooldown_days=7,
            referral_enabled=True,
            referral_mode=ReferralMode.SIGNUP.value,
            referral_threshold=5,
            referral_reward_type=DiscountType.FIXED.value,
            referral_reward_value=50000,
            referral_lock_until_used=True,
        )

        ct_repo = ConfigTypeRepository(session)
        pkg_repo = PackageRepository(session)
        srv_repo = IranServerRepository(session)

        ct_tun = await ct_repo.create("تانل", "tunnel", cost_per_gb=1000, auto_delete_days=2)
        await ct_repo.toggle_inbound(ct_tun.id, 1)
        await ct_repo.toggle_inbound(ct_tun.id, 2)
        await ct_repo.toggle_test_inbound(ct_tun.id, 2)
        await ct_repo.update(
            ct_tun.id,
            test_enabled=True,
            test_volume_gb=0.5,
            test_duration_hours=24,
            test_cleanup_days=1,
        )

        ct_intl = await ct_repo.create(
            "بین‌الملل", "international", cost_per_gb=0, auto_delete_days=3
        )
        await ct_repo.toggle_inbound(ct_intl.id, 3)
        await ct_repo.update(
            ct_intl.id, test_enabled=True, test_volume_gb=1.0, test_duration_hours=12
        )

        pkg_unlim = await pkg_repo.create(
            ct_tun.id,
            "نامحدود ۱ کاربره",
            volume_gb=0.0,
            duration_days=30,
            limit_ip=1,
            price_toman=200000,
        )

        await srv_repo.add_server(
            "سرور ایران ۱", 100000, now - timedelta(days=29), now + timedelta(days=1)
        )
        await srv_repo.add_server(
            "سرور ایران ۲", 200000, now - timedelta(days=10), now + timedelta(days=20)
        )

    async with db_manager.session() as session:
        await CustomerRepository(session).upsert_on_start(5000, "ali", "علی")

    for i in range(1, 6):
        uid = 5000 + i
        async with db_manager.session() as session:
            await CustomerRepository(session).upsert_on_start(
                uid, f"f{i}", f"F{i}", referred_by_id=5000
            )
        reward = await discount_svc.handle_referral_trigger(uid, ReferralMode.SIGNUP.value)

    assert reward is not None
    assert reward.value == 50000

    promos = await discount_svc.build_active_promos_summary(5000)
    assert reward.code in promos

    rcpt = await wallet_svc.submit_receipt(5000, 250000, "photo", receipt_file_id="img_receipt")
    ok_rcpt, bal, _ = await wallet_svc.approve_receipt(rcpt.id, super_admin_id)
    assert ok_rcpt is True
    assert bal == 250000

    sub_user, links, sub_url, info = await store_svc.purchase_package(
        customer_tg_id=5000, package_id=pkg_unlim.id, discount_code=reward.code
    )
    assert info["final_price"] == 150000
    assert info["new_balance"] == 100000
    assert sub_user.total_bytes == 0
    assert sub_user.limit_ip == 1
    assert len(links) == 2

    async with db_manager.session() as session:
        c5000 = await CustomerRepository(session).get_by_id(5000)
        assert c5000.active_referral_discount_id is None

    t_tun, _, _ = await store_svc.claim_test_account(5000, ct_tun.id)
    assert [c.inbound_id for c in t_tun.clients] == [2]
    with pytest.raises(StoreError):
        await store_svc.claim_test_account(5000, ct_tun.id)
    t_intl, _, _ = await store_svc.claim_test_account(5000, ct_intl.id)
    assert [c.inbound_id for c in t_intl.clients] == [3]

    mock_adapter.list_inbounds.return_value = [
        Inbound(
            id=1,
            port=443,
            protocol="vless",
            client_stats=[
                ClientStat(
                    inbound_id=1,
                    email=f"{sub_user.name}-1",
                    up=15 * 1024**3,
                    down=10 * 1024**3,
                    enable=True,
                )
            ],
        ),
        Inbound(
            id=2,
            port=8443,
            protocol="vmess",
            client_stats=[
                ClientStat(inbound_id=2, email=f"{sub_user.name}-2", up=0, down=0, enable=True),
                ClientStat(inbound_id=2, email=f"{t_tun.name}-2", up=100, down=100, enable=True),
            ],
        ),
        Inbound(
            id=3,
            port=443,
            protocol="trojan",
            client_stats=[
                ClientStat(inbound_id=3, email=f"{t_intl.name}-3", up=50, down=50, enable=True)
            ],
        ),
    ]

    async with db_manager.session() as session:
        await UserRepository(session).update_time(sub_user.id, 30, now + timedelta(hours=10))

    enf_res = await enforcer.check_all_users()
    assert enf_res["depleted"] == 0
    assert enf_res["alerts_sent"] == 1

    assert await user_svc.add_time(sub_user.id, 10, super_admin_id, True) is True

    fin_summary, fin_bytes, fin_name = await finance_svc.generate_monthly_financial_excel()
    assert fin_summary["total_revenue_toman"] == 150000
    assert fin_summary["fixed_server_cost_toman"] == 300000
    assert fin_summary["dynamic_gb_cost_toman"] == 25000
    assert fin_summary["net_profit_toman"] == 150000 - 325000

    wb = openpyxl.load_workbook(BytesIO(fin_bytes))
    assert wb.active.views.sheetView[0].rightToLeft is True

    rem_cnt = await finance_svc.check_server_renewals()
    assert rem_cnt == 1
    mock_bot.send_document.assert_awaited_once()
