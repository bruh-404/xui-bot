from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from bot.db.models import DiscountType, ReferralMode
from bot.db.session import DatabaseManager
from bot.db.store_repository import BotSettingsRepository, CustomerRepository
from bot.services.discounts import DiscountService
from bot.services.wallet import WalletService


@pytest_asyncio.fixture
async def phase2_env(tmp_path):
    db_file = tmp_path / "test_phase2.db"
    db_manager = DatabaseManager(f"sqlite:///{db_file}")
    await db_manager.init_db(super_admin_id=111)

    mock_bot = AsyncMock()
    sent_msg = MagicMock()
    sent_msg.message_id = 555
    mock_bot.send_photo.return_value = sent_msg
    mock_bot.send_message.return_value = sent_msg

    async with db_manager.session() as session:
        s_repo = BotSettingsRepository(session)
        await s_repo.update(
            card_number="6037-9911-0000-1111",
            card_holder_name="امیرحسین",
            receipt_channel_id=-1001234567890,
            referral_enabled=True,
            referral_mode=ReferralMode.SIGNUP.value,
            referral_threshold=5,
            referral_reward_type=DiscountType.FIXED.value,
            referral_reward_value=50000,
            referral_lock_until_used=True,
        )

    wallet_svc = WalletService(db_manager, bot=mock_bot)
    discount_svc = DiscountService(db_manager, bot=mock_bot)

    yield {
        "db_manager": db_manager,
        "mock_bot": mock_bot,
        "wallet_svc": wallet_svc,
        "discount_svc": discount_svc,
    }
    await db_manager.close()


@pytest.mark.asyncio
async def test_wallet_topup_channel_accept_and_prevent_double_credit(phase2_env):
    db_manager = phase2_env["db_manager"]
    wallet_svc = phase2_env["wallet_svc"]
    mock_bot = phase2_env["mock_bot"]

    async with db_manager.session() as session:
        await CustomerRepository(session).upsert_on_start(2001, "user2001", "کاربر تست")

    receipt = await wallet_svc.submit_receipt(
        customer_tg_id=2001,
        amount_toman=250000,
        receipt_type="photo",
        receipt_file_id="file_id_abc",
    )
    assert receipt.id == 1
    mock_bot.send_photo.assert_awaited_once()
    assert mock_bot.send_photo.await_args.kwargs["chat_id"] == -1001234567890

    ok, bal, updated_r = await wallet_svc.approve_receipt(receipt.id, reviewer_id=111)
    assert ok is True
    assert bal == 250000

    ok2, bal2, updated_r2 = await wallet_svc.approve_receipt(receipt.id, reviewer_id=111)
    assert ok2 is False
    assert updated_r2 is None


@pytest.mark.asyncio
async def test_wallet_topup_reject(phase2_env):
    db_manager = phase2_env["db_manager"]
    wallet_svc = phase2_env["wallet_svc"]

    async with db_manager.session() as session:
        await CustomerRepository(session).upsert_on_start(2002, "user2002", "کاربر رد")

    receipt = await wallet_svc.submit_receipt(
        customer_tg_id=2002,
        amount_toman=100000,
        receipt_type="text",
        receipt_text="شماره پیگیری 999",
    )
    ok, _ = await wallet_svc.reject_receipt(receipt.id, reviewer_id=111, reason="رسید نامعتبر")
    assert ok is True

    async with db_manager.session() as session:
        cust = await CustomerRepository(session).get_by_id(2002)
        assert cust.wallet_balance == 0


@pytest.mark.asyncio
async def test_referral_milestone_reward_and_lock_until_used(phase2_env):

    db_manager = phase2_env["db_manager"]
    discount_svc = phase2_env["discount_svc"]
    mock_bot = phase2_env["mock_bot"]

    async with db_manager.session() as session:
        await CustomerRepository(session).upsert_on_start(3000, "referrer", "دعوت‌کننده")

    for idx in range(1, 5):
        uid = 3000 + idx
        async with db_manager.session() as session:
            await CustomerRepository(session).upsert_on_start(
                uid, f"u{idx}", f"U{idx}", referred_by_id=3000
            )
        reward = await discount_svc.handle_referral_trigger(uid, ReferralMode.SIGNUP.value)
        assert reward is None

    async with db_manager.session() as session:
        await CustomerRepository(session).upsert_on_start(3005, "u5", "U5", referred_by_id=3000)
    reward = await discount_svc.handle_referral_trigger(3005, ReferralMode.SIGNUP.value)
    assert reward is not None
    assert reward.value == 50000
    assert reward.owner_tg_id == 3000
    assert reward.is_referral_reward is True
    mock_bot.send_message.assert_awaited()

    ok_stranger, _, _, err_msg = await discount_svc.validate_code(reward.code, 3001, 200000)
    assert ok_stranger is False
    assert "اختصاصی" in (err_msg or "")

    for idx in range(6, 12):
        uid = 3000 + idx
        async with db_manager.session() as session:
            await CustomerRepository(session).upsert_on_start(
                uid, f"u{idx}", f"U{idx}", referred_by_id=3000
            )
        r2 = await discount_svc.handle_referral_trigger(uid, ReferralMode.SIGNUP.value)
        assert r2 is None

    async with db_manager.session() as session:
        cust = await CustomerRepository(session).get_by_id(3000)
        ok_own, disc_amt, final_price, _, dc_obj = await discount_svc.validate_code_in_session(
            session, reward.code, cust, 200000
        )
        assert ok_own is True
        assert disc_amt == 50000
        assert final_price == 150000
        await discount_svc.consume_discount_in_session(session, cust, dc_obj, disc_amt)
        assert cust.active_referral_discount_id is None

    second_reward = None
    for idx in range(12, 17):
        uid = 3000 + idx
        async with db_manager.session() as session:
            await CustomerRepository(session).upsert_on_start(
                uid, f"u{idx}", f"U{idx}", referred_by_id=3000
            )
        second_reward = await discount_svc.handle_referral_trigger(uid, ReferralMode.SIGNUP.value)
    assert second_reward is not None
    assert second_reward.code != reward.code


@pytest.mark.asyncio
async def test_date_limited_and_first_purchase_discounts(phase2_env):
    db_manager = phase2_env["db_manager"]
    discount_svc = phase2_env["discount_svc"]

    async with db_manager.session() as session:
        c, _ = await CustomerRepository(session).upsert_on_start(4001, "buyer", "خریدار")

    now = datetime.now(timezone.utc)

    await discount_svc.create_and_notify_discount(
        code="FLASH20",
        discount_type="percent",
        value=20,
        max_discount_toman=30000,
        valid_from=now - timedelta(hours=1),
        valid_until=now + timedelta(hours=5),
        max_uses=50,
        is_first_purchase_only=True,
    )

    ok, disc_amt, final_price, _ = await discount_svc.validate_code("flash20", 4001, 200000)
    assert ok is True
    assert disc_amt == 30000
    assert final_price == 170000

    async with db_manager.session() as session:
        cust = await CustomerRepository(session).get_by_id(4001)
        cust.has_purchased = True

    ok_after, _, _, err = await discount_svc.validate_code("FLASH20", 4001, 200000)
    assert ok_after is False
    assert "اولین خرید" in (err or "")


@pytest.mark.asyncio
async def test_free_config_specific_type_and_client_and_limits(phase2_env):
    from bot.db.store_repository import ConfigTypeRepository, PackageRepository
    from bot.panel.client import PanelClient
    from bot.panel.types import Inbound, PanelSettings
    from bot.services.store import StoreService
    from bot.services.users import UserService

    db_manager = phase2_env["db_manager"]
    discount_svc = phase2_env["discount_svc"]
    mock_bot = phase2_env["mock_bot"]

    async with db_manager.session() as session:
        ct_repo = ConfigTypeRepository(session)
        pkg_repo = PackageRepository(session)
        cust_repo = CustomerRepository(session)

        intl = await ct_repo.create("بین الملل", "intl", allow_custom_gb=False)
        await ct_repo.toggle_inbound(intl.id, 1)
        intl_pkg = await pkg_repo.create(
            intl.id,
            "بین الملل ۲۰ گیگ",
            volume_gb=20.0,
            duration_days=30,
            limit_ip=1,
            price_toman=120000,
        )

        tunnel = await ct_repo.create("تانل", "tunnel", allow_custom_gb=False)
        await ct_repo.toggle_inbound(tunnel.id, 2)
        await pkg_repo.create(
            tunnel.id,
            "تانل ۲۰ گیگ",
            volume_gb=20.0,
            duration_days=30,
            limit_ip=1,
            price_toman=180000,
        )

        await cust_repo.upsert_on_start(5001, "vip_client", "مشتری ویژه")
        await cust_repo.upsert_on_start(5002, "other_client", "مشتری دیگر")

    now = datetime.now(timezone.utc)
    await discount_svc.create_and_notify_discount(
        code="FREEINTL",
        discount_type=DiscountType.FREE_CONFIG.value,
        value=100,
        valid_from=now - timedelta(minutes=5),
        valid_until=now + timedelta(hours=2),
        max_uses=1,
        owner_tg_id=5001,
        target_config_type_id=intl.id,
    )
    assert "بین الملل" in mock_bot.send_message.await_args.args[1]

    ok_other, _, _, err_other = await discount_svc.validate_code(
        "FREEINTL", 5002, 120000, config_type_id=intl.id
    )
    assert ok_other is False
    assert "اختصاصی" in (err_other or "")

    ok_wrong_ct, _, _, err_wrong_ct = await discount_svc.validate_code(
        "FREEINTL", 5001, 180000, config_type_id=tunnel.id
    )
    assert ok_wrong_ct is False
    assert "بین الملل" in (err_wrong_ct or "")

    panel_client = PanelClient("http://mock", "admin", "pass")
    mock_adapter = AsyncMock()
    mock_adapter.list_inbounds.return_value = [
        Inbound(id=1, port=443, protocol="vless", remark="Intl"),
        Inbound(id=2, port=8443, protocol="vless", remark="Tunnel"),
    ]
    mock_adapter.add_client.return_value = True
    mock_adapter.get_sub_links.return_value = ["vless://free@host:443#Free"]
    mock_adapter.get_all_settings.return_value = PanelSettings(sub_uri="https://sub.test")
    panel_client.adapter = mock_adapter

    user_svc = UserService(db_manager, panel_client)
    store_svc = StoreService(db_manager, user_svc, discount_svc, super_admin_id=111)

    preview = await store_svc.preview_checkout_price(
        customer_tg_id=5001,
        gross_price_toman=120000,
        discount_code="FREEINTL",
        config_type_id=intl.id,
    )
    assert preview["discount_amount"] == 120000
    assert preview["final_price"] == 0
    assert preview["can_afford"] is True

    _, _, _, info = await store_svc.purchase_package(
        customer_tg_id=5001,
        package_id=intl_pkg.id,
        discount_code="FREEINTL",
    )
    assert info["final_price"] == 0
    assert info["new_balance"] == 0

    ok_reused, _, _, _ = await discount_svc.validate_code(
        "FREEINTL", 5001, 120000, config_type_id=intl.id
    )
    assert ok_reused is False

    await discount_svc.create_and_notify_discount(
        code="EXPIRED1",
        discount_type=DiscountType.PERCENT.value,
        value=50,
        valid_from=now - timedelta(hours=3),
        valid_until=now - timedelta(hours=1),
        max_uses=5,
    )
    ok_exp, _, _, err_exp = await discount_svc.validate_code(
        "EXPIRED1", 5002, 100000, config_type_id=intl.id
    )
    assert ok_exp is False
    assert "پایان" in (err_exp or "")
