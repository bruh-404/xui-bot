from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from bot.db.models import UserStatus
from bot.db.repository import UserRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    ConfigTypeRepository,
    CustomerRepository,
    PackageRepository,
)
from bot.panel.client import PanelClient
from bot.panel.types import ClientStat, ClientTraffic, Inbound, PanelSettings
from bot.services.discounts import DiscountService
from bot.services.enforcer import EnforcerService
from bot.services.store import StoreError, StoreService
from bot.services.users import UserService
from bot.ui.keyboards import my_package_details_keyboard, my_packages_keyboard


@pytest_asyncio.fixture
async def renew_env(tmp_path):
    db_file = tmp_path / "renew_reminders.db"
    db_manager = DatabaseManager(f"sqlite:///{db_file}")
    await db_manager.init_db(super_admin_id=900001)

    panel_client = PanelClient("http://mock", "admin", "pass")
    mock_adapter = AsyncMock()
    mock_adapter.list_inbounds.return_value = [
        Inbound(id=1, port=443, protocol="vless", remark="Tunnel-1")
    ]
    mock_adapter.add_client.return_value = True
    mock_adapter.update_client.return_value = True
    mock_adapter.reset_client_traffic.return_value = True
    mock_adapter.get_sub_links.return_value = ["vless://u@h:443#A"]
    mock_adapter.get_client_traffic.return_value = ClientTraffic(up=0, down=0, total=0)
    mock_adapter.get_all_settings.return_value = PanelSettings(sub_uri="https://sub.test")
    panel_client.adapter = mock_adapter

    mock_bot = AsyncMock()
    user_svc = UserService(db_manager, panel_client)
    discount_svc = DiscountService(db_manager, bot=mock_bot)
    store_svc = StoreService(db_manager, user_svc, discount_svc, super_admin_id=900001)
    enforcer = EnforcerService(db_manager, panel_client, super_admin_id=900001, bot=mock_bot)

    yield {
        "db": db_manager,
        "adapter": mock_adapter,
        "bot": mock_bot,
        "store": store_svc,
        "enforcer": enforcer,
    }
    await db_manager.close()


def test_my_packages_keyboard_shows_config_type_for_test_and_brackets_for_paid():
    ct_tun = SimpleNamespace(name="تانل")
    ct_norm = SimpleNamespace(name="عادی")
    subs = [
        SimpleNamespace(
            id=1,
            name="tst516434_106b98",
            status=UserStatus.ACTIVE.value,
            is_test=True,
            total_bytes=int(0.1 * 1024**3),
            section="tunnel",
            config_type=ct_tun,
        ),
        SimpleNamespace(
            id=2,
            name="u516434_a7cd9b",
            status=UserStatus.ACTIVE.value,
            is_test=False,
            total_bytes=100 * 1024**3,
            section="normal",
            config_type=ct_norm,
        ),
    ]
    kb_fa = my_packages_keyboard(subs, lang="fa")
    test_lbl = kb_fa.inline_keyboard[0][0].text
    paid_lbl = kb_fa.inline_keyboard[1][0].text

    assert "[تست]" in test_lbl
    assert "تانل" in test_lbl
    assert "گیگ" not in test_lbl

    assert "[⁨عادی⁩]" in paid_lbl
    assert "۱۰۰ گیگ" in paid_lbl

    kb_no_renew = my_package_details_keyboard(2, lang="fa", can_renew=False)
    assert not any(
        b.callback_data == "mypkg:renew:2" for r in kb_no_renew.inline_keyboard for b in r
    )
    kb_can_renew = my_package_details_keyboard(2, lang="fa", can_renew=True)
    assert any(b.callback_data == "mypkg:renew:2" for r in kb_can_renew.inline_keyboard for b in r)


@pytest.mark.asyncio
async def test_renewal_rules_reset_time_volume_and_three_stage_reminders(renew_env):
    db = renew_env["db"]
    adapter = renew_env["adapter"]
    bot = renew_env["bot"]
    store = renew_env["store"]
    enforcer = renew_env["enforcer"]

    async with db.session() as session:
        ct_repo = ConfigTypeRepository(session)
        pkg_repo = PackageRepository(session)
        cust_repo = CustomerRepository(session)

        ct = await ct_repo.create("تانل", "tunnel", allow_custom_gb=False)
        await ct_repo.toggle_inbound(ct.id, 1)
        await ct_repo.update(ct.id, test_enabled=True, test_volume_gb=0.2, test_duration_hours=2)
        pkg = await pkg_repo.create(ct.id, "۵۰ گیگ ماهانه", 50.0, 30, 1, 150000)

        await cust_repo.upsert_on_start(4001, "u4001", "Ali")
        await cust_repo.credit_wallet(4001, 500000)

    test_user, _, _ = await store.claim_test_account(4001, ct.id)
    assert store.is_service_renewable(test_user) is False
    with pytest.raises(StoreError) as exc_test:
        await store.get_renewal_quote(4001, test_user.id)
    assert exc_test.value.code == "test_no_renew"

    paid_user, _, _, _ = await store.purchase_package(4001, pkg.id)
    assert store.is_service_renewable(paid_user) is False
    with pytest.raises(StoreError) as exc_early:
        await store.get_renewal_quote(4001, paid_user.id)
    assert exc_early.value.code == "renew_too_early"

    now = datetime.now(timezone.utc)
    adapter.list_inbounds.return_value = [
        Inbound(
            id=1,
            port=443,
            protocol="vless",
            remark="Tunnel-1",
            client_stats=[
                ClientStat(inbound_id=1, email=paid_user.name, up=100, down=100, enable=True),
                ClientStat(inbound_id=1, email=test_user.name, up=10, down=10, enable=True),
            ],
        )
    ]

    async with db.session() as session:
        await UserRepository(session).update_time(paid_user.id, 30, now + timedelta(hours=60))
    m1 = await enforcer.check_all_users()
    assert m1["alerts_sent"] == 1
    assert "۳ روز" in bot.send_message.await_args.kwargs["text"]
    m1_dup = await enforcer.check_all_users()
    assert m1_dup["alerts_sent"] == 0

    async with db.session() as session:
        await UserRepository(session).update_tracking_fields(paid_user.id, notified_3d=True)
        u_db = await UserRepository(session).get_by_id(paid_user.id)
        u_db.expiry_at = now + timedelta(hours=12)
    m2 = await enforcer.check_all_users()
    assert m2["alerts_sent"] == 1
    assert "۱ روز" in bot.send_message.await_args.kwargs["text"]
    m2_dup = await enforcer.check_all_users()
    assert m2_dup["alerts_sent"] == 0

    async with db.session() as session:
        u_db = await UserRepository(session).get_by_id(paid_user.id)
        u_db.expiry_at = now + timedelta(minutes=30)
    m3 = await enforcer.check_all_users()
    assert m3["alerts_sent"] == 1
    assert "۱ ساعت" in bot.send_message.await_args.kwargs["text"]
    m3_dup = await enforcer.check_all_users()
    assert m3_dup["alerts_sent"] == 0

    renewed, summary = await store.renew_service(4001, paid_user.id)
    assert summary["final_price"] == 150000
    assert summary["new_balance"] == 200000
    assert renewed.notified_3d is False
    assert renewed.notified_2d is False
    assert renewed.low_time_notified is False
    assert renewed.notified_1h is False
    assert renewed.reset_count == 1
    assert (renewed.expiry_at.replace(tzinfo=timezone.utc) - now) > timedelta(days=28)
    adapter.reset_client_traffic.assert_awaited_with(paid_user.name)
    adapter.update_client.assert_awaited()
