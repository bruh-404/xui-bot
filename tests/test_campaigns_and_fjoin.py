import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from aiogram.types import CallbackQuery, Message

from bot.db.models import CampaignType, DiscountType
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    CampaignRepository,
    ConfigTypeRepository,
    CustomerRepository,
    DiscountRepository,
    PackageRepository,
    RequiredChannelRepository,
)
from bot.handlers.middlewares import AuthMiddleware
from bot.handlers.store import cb_support_info
from bot.panel.client import PanelClient
from bot.panel.types import Inbound, PanelSettings
from bot.services.campaigns import CampaignService, verify_bot_in_chat
from bot.services.discounts import DiscountService
from bot.services.store import StoreService
from bot.services.users import UserService
from bot.services.wallet import WalletService
from bot.ui.keyboards import (
    buy_packages_keyboard,
)
from bot.ui.keyboards import (
    test_config_types_keyboard as build_test_config_types_keyboard,
)


@pytest_asyncio.fixture
async def env(tmp_path):
    db_file = tmp_path / "campaigns_fjoin.db"
    db_manager = DatabaseManager(f"sqlite:///{db_file}")
    await db_manager.init_db(super_admin_id=900001)

    mock_bot = AsyncMock()
    sent_msg = MagicMock()
    sent_msg.message_id = 777
    mock_bot.send_message.return_value = sent_msg
    mock_bot.send_photo.return_value = sent_msg
    mock_bot.get_me.return_value = SimpleNamespace(id=555000, username="TestShopBot")

    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            card_number="6037-9911-2222-3333",
            card_holder_name="تست",
            receipt_channel_id=-1009999999,
        )

    discount_svc = DiscountService(db_manager, bot=mock_bot)
    campaign_svc = CampaignService(db_manager, discount_service=discount_svc, bot=mock_bot)
    wallet_svc = WalletService(db_manager, bot=mock_bot, campaign_service=campaign_svc)

    panel_client = PanelClient("http://mock", "admin", "pass")
    mock_adapter = AsyncMock()
    mock_adapter.list_inbounds.return_value = [
        Inbound(id=1, port=443, protocol="vless", remark="Intl"),
        Inbound(id=2, port=8443, protocol="vless", remark="Tunnel"),
    ]
    mock_adapter.add_client.return_value = True
    mock_adapter.get_sub_links.return_value = ["vless://cfg@host:443#Sub"]
    mock_adapter.get_all_settings.return_value = PanelSettings(sub_uri="https://sub.test")
    panel_client.adapter = mock_adapter

    user_svc = UserService(db_manager, panel_client)
    store_svc = StoreService(
        db_manager,
        user_svc,
        discount_svc,
        super_admin_id=900001,
        campaign_service=campaign_svc,
    )

    yield {
        "db": db_manager,
        "bot": mock_bot,
        "discount": discount_svc,
        "campaign": campaign_svc,
        "wallet": wallet_svc,
        "store": store_svc,
    }
    await db_manager.close()


def test_rtl_keyboards_fix_bidi_and_show_dynamic_gb_alongside_fixed_packages():
    ct = SimpleNamespace(
        id=1,
        name="عادی",
        allow_custom_gb=True,
        price_per_gb=4000,
        test_volume_gb=0.05,
        test_duration_hours=2,
    )
    pkgs = [
        SimpleNamespace(
            id=10,
            name="نامحدود یک‌کاربره",
            volume_gb=100.0,
            limit_ip=1,
            duration_days=32,
            price_toman=180000,
        )
    ]
    kb = buy_packages_keyboard(ct, pkgs, lang="fa")
    pkg_btn_text = kb.inline_keyboard[0][0].text
    assert "GB" not in pkg_btn_text
    assert "گیگ" in pkg_btn_text
    assert "\u200f" in pkg_btn_text
    assert "۱۰۰ گیگ" in pkg_btn_text
    assert "۱ کاربره" in pkg_btn_text
    assert "۳۲ روز" in pkg_btn_text

    custom_btn = kb.inline_keyboard[1][0]
    assert custom_btn.callback_data == "buy_custom:1"
    assert "۴,۰۰۰" in custom_btn.text

    test_kb = build_test_config_types_keyboard([ct], lang="fa")
    test_btn_text = test_kb.inline_keyboard[0][0].text
    assert "GB" not in test_btn_text
    assert "۰.۰۵ گیگ" in test_btn_text
    assert "۲ ساعت" in test_btn_text
    assert "\u200f" in test_btn_text


@pytest.mark.asyncio
async def test_support_admin_hides_super_admin_numeric_id(env):
    db = env["db"]
    query = MagicMock(spec=CallbackQuery)
    query.message = MagicMock(spec=Message)
    query.message.edit_text = AsyncMock()
    query.answer = AsyncMock()

    await cb_support_info(query, db, lang="fa")
    sent_text = query.message.edit_text.await_args.kwargs["text"]
    assert "900001" not in sent_text
    assert "تنظیم نشده" in sent_text

    async with db.session() as session:
        await BotSettingsRepository(session).update(support_contacts="@SupportDesk")

    query.message.edit_text.reset_mock()
    await cb_support_info(query, db, lang="fa")
    sent_text2 = query.message.edit_text.await_args.kwargs["text"]
    assert "@SupportDesk" in sent_text2
    assert "900001" not in sent_text2


@pytest.mark.asyncio
async def test_verify_bot_in_chat_and_forced_join_middleware(env):
    db = env["db"]
    bot = env["bot"]

    bot.get_chat.return_value = SimpleNamespace(
        id=-100111222, type="channel", title="NewsCh", username="newsch", invite_link=None
    )
    bot.get_chat_member.return_value = SimpleNamespace(status="left")
    ok_left, info_left, err_left = await verify_bot_in_chat(bot, "@newsch")
    assert ok_left is False
    assert info_left is None
    assert "ادمین" in err_left

    bot.get_chat_member.return_value = SimpleNamespace(status="administrator")
    ok_adm, info_adm, _ = await verify_bot_in_chat(bot, "@newsch")
    assert ok_adm is True
    assert info_adm["chat_id"] == -100111222
    assert info_adm["invite_link"] == "https://t.me/newsch"

    async with db.session() as session:
        await CustomerRepository(session).upsert_on_start(7000, "ref7000", "Referrer 7000")
        await BotSettingsRepository(session).update(force_join_enabled=True)
        await RequiredChannelRepository(session).upsert(
            chat_id=info_adm["chat_id"],
            title=info_adm["title"],
            username=info_adm["username"],
            invite_link=info_adm["invite_link"],
        )

    mw = AuthMiddleware(db, super_admin_id=900001)
    handler = AsyncMock(return_value="ok")

    bot.get_chat_member.return_value = SimpleNamespace(status="left")
    msg = MagicMock(spec=Message)
    msg.text = "/start ref_7000"
    msg.answer = AsyncMock()
    msg.bot = bot
    new_user = MagicMock(id=7001, username="u7001", full_name="User 7001", language_code="fa")

    res_blocked = await mw(handler, msg, {"event_from_user": new_user, "bot": bot})
    assert res_blocked is None
    handler.assert_not_called()
    msg.answer.assert_awaited_once()

    async with db.session() as session:
        c7001 = await CustomerRepository(session).get_by_id(7001)
        assert c7001 is not None
        assert c7001.referred_by_id == 7000

    bot.get_chat_member.return_value = SimpleNamespace(status="member")
    res_allowed = await mw(handler, msg, {"event_from_user": new_user, "bot": bot})
    assert res_allowed == "ok"

    bot.get_chat_member.return_value = SimpleNamespace(status="left")
    adm_user = MagicMock(id=900001, username="boss", full_name="Boss", language_code="fa")
    res_admin = await mw(handler, msg, {"event_from_user": adm_user, "bot": bot})
    assert res_admin == "ok"


@pytest.mark.asyncio
async def test_package_scoped_free_config_and_atomic_usage_and_package_edit(env):
    db = env["db"]
    discount = env["discount"]
    store = env["store"]

    async with db.session() as session:
        ct_repo = ConfigTypeRepository(session)
        pkg_repo = PackageRepository(session)
        cust_repo = CustomerRepository(session)

        intl = await ct_repo.create("بین‌الملل", "intl", allow_custom_gb=True, price_per_gb=3000)
        await ct_repo.toggle_inbound(intl.id, 1)
        p_small = await pkg_repo.create(intl.id, "۲۰ گیگ", 20.0, 30, 1, 100000)
        p_big = await pkg_repo.create(intl.id, "۲۰۰ گیگ", 200.0, 30, 2, 500000)

        updated = await pkg_repo.update(p_small.id, name="۲۵ گیگ اقتصادی", price_toman=120000)
        assert updated.name == "۲۵ گیگ اقتصادی"
        assert updated.price_toman == 120000

        await cust_repo.upsert_on_start(8001, "buyer1", "خریدار ۱")

    dc = await discount.create_and_notify_discount(
        code="ONLYSMALL",
        discount_type=DiscountType.FREE_CONFIG.value,
        value=100,
        max_uses=1,
        owner_tg_id=8001,
        target_config_type_id=intl.id,
        allowed_package_ids=str(p_small.id),
    )

    ok_big, _, _, err_big = await discount.validate_code(
        "ONLYSMALL", 8001, 500000, config_type_id=intl.id, package_id=p_big.id
    )
    assert ok_big is False
    assert "۲۵ گیگ اقتصادی" in (err_big or "")

    ok_custom, _, _, _ = await discount.validate_code(
        "ONLYSMALL", 8001, 60000, config_type_id=intl.id, package_id=None
    )
    assert ok_custom is False

    _, _, _, info = await store.purchase_package(8001, p_small.id, discount_code="ONLYSMALL")
    assert info["final_price"] == 0

    with pytest.raises(ValueError, match="discount_exhausted"):
        async with db.session() as session:
            await DiscountRepository(session).record_usage(dc.id, 8001, 120000)


@pytest.mark.asyncio
async def test_all_six_campaigns_and_anti_abuse_invariants(env):
    db = env["db"]
    bot = env["bot"]
    campaign = env["campaign"]
    wallet = env["wallet"]
    store = env["store"]

    async with db.session() as session:
        ct_repo = ConfigTypeRepository(session)
        pkg_repo = PackageRepository(session)
        cust_repo = CustomerRepository(session)

        ct = await ct_repo.create("تانل", "tunnel", allow_custom_gb=False)
        await ct_repo.toggle_inbound(ct.id, 2)
        await ct_repo.update(ct.id, test_enabled=True, test_volume_gb=0.1, test_duration_hours=2)
        pkg_ok = await pkg_repo.create(ct.id, "بسته پایه", 30.0, 30, 1, 100000)

        await cust_repo.upsert_on_start(1000, "ref_owner", "معرف")
        await cust_repo.credit_wallet(1000, 1_000_000)

        ch_list_6 = [
            {
                "chat_id": -100100 - i,
                "title": f"Ch{i}",
                "username": f"ch{i}",
                "invite_link": f"https://t.me/ch{i}",
            }
            for i in range(6)
        ]

        camp_repo = CampaignRepository(session)
        c_join = await camp_repo.create(
            name="عضویت کانال",
            campaign_type=CampaignType.CHANNEL_JOIN.value,
            channels_json=json.dumps([ch_list_6[0]]),
            reward_discount_type=DiscountType.PERCENT.value,
            reward_value=20,
        )
        c_chref = await camp_repo.create(
            name="جذب ۶ کانال",
            campaign_type=CampaignType.CHANNEL_REFERRAL.value,
            channels_json=json.dumps(ch_list_6),
            threshold=2,
            reward_discount_type=DiscountType.FREE_CONFIG.value,
            reward_value=100,
            reward_config_type_id=ct.id,
            reward_allowed_package_ids=str(pkg_ok.id),
        )
        now = datetime.now(timezone.utc)
        c_event_active = await camp_repo.create(
            name="ایونت فعال",
            campaign_type=CampaignType.TIME_EVENT.value,
            starts_at=now - timedelta(hours=1),
            ends_at=now + timedelta(hours=2),
            reward_discount_type=DiscountType.FIXED.value,
            reward_value=25000,
        )
        c_event_expired = await camp_repo.create(
            name="ایونت منقضی",
            campaign_type=CampaignType.TIME_EVENT.value,
            starts_at=now - timedelta(hours=5),
            ends_at=now - timedelta(hours=1),
            reward_discount_type=DiscountType.FIXED.value,
            reward_value=25000,
        )
        await camp_repo.create(
            name="خرید پنجم تخفیف",
            campaign_type=CampaignType.REPEAT_PURCHASE.value,
            threshold=4,
            min_amount_toman=50000,
            reward_discount_type=DiscountType.PERCENT.value,
            reward_value=30,
        )
        await camp_repo.create(
            name="پاداش اولین شارژ زیرمجموعه",
            campaign_type=CampaignType.REFERRAL_FIRST_TOPUP.value,
            threshold=1,
            min_amount_toman=100000,
            reward_discount_type=DiscountType.FIXED.value,
            reward_value=40000,
        )

    bot.get_chat_member.return_value = SimpleNamespace(status="left")
    ok_j1, _, dc_j1, missing_j1 = await campaign.claim_channel_join_or_event(c_join.id, 1000)
    assert ok_j1 is False and dc_j1 is None and len(missing_j1) == 1

    bot.get_chat_member.return_value = SimpleNamespace(status="member")
    ok_j2, _, dc_j2, _ = await campaign.claim_channel_join_or_event(c_join.id, 1000)
    assert ok_j2 is True and dc_j2 is not None

    ok_j3, _, dc_j3, _ = await campaign.claim_channel_join_or_event(c_join.id, 1000)
    assert ok_j3 is False and dc_j3 is None

    ok_ev_ok, _, dc_ev, _ = await campaign.claim_channel_join_or_event(c_event_active.id, 1000)
    assert ok_ev_ok is True and dc_ev is not None
    ok_ev_dup, _, _, _ = await campaign.claim_channel_join_or_event(c_event_active.id, 1000)
    assert ok_ev_dup is False
    ok_ev_exp, _, _, _ = await campaign.claim_channel_join_or_event(c_event_expired.id, 1000)
    assert ok_ev_exp is False

    async with db.session() as session:
        await CustomerRepository(session).upsert_on_start(1001, "inv1", "Inv1", referred_by_id=1000)
        await CustomerRepository(session).upsert_on_start(1002, "inv2", "Inv2", referred_by_id=1000)

    def _partial_member(chat_id, user_id):
        if user_id == 1001 and chat_id == -100105:
            return SimpleNamespace(status="left")
        return SimpleNamespace(status="member")

    bot.get_chat_member.side_effect = _partial_member
    prog1, th1, rew1 = await campaign.check_referrer_channel_invites(1000, c_chref.id)
    assert prog1 == 1 and th1 == 2 and rew1 is None

    bot.get_chat_member.side_effect = None
    bot.get_chat_member.return_value = SimpleNamespace(status="member")
    prog2, _, rew2 = await campaign.check_referrer_channel_invites(1000, c_chref.id)
    assert prog2 == 0 and rew2 is not None
    assert rew2.allowed_package_ids == str(pkg_ok.id)

    await store.claim_test_account(1000, ct.id)
    _, _, _, free_info = await store.purchase_package(1000, pkg_ok.id, discount_code=rew2.code)
    assert free_info["final_price"] == 0

    for _ in range(3):
        await store.purchase_package(1000, pkg_ok.id)

    async with db.session() as session:
        codes_before_4th = await DiscountRepository(session).list_active_public_and_user_codes(1000)
        repeat_codes_before = [c for c in codes_before_4th if c.value == 30]
        assert len(repeat_codes_before) == 0

    await store.purchase_package(1000, pkg_ok.id)
    async with db.session() as session:
        codes_after_4th = await DiscountRepository(session).list_active_public_and_user_codes(1000)
        repeat_codes_after = [c for c in codes_after_4th if c.value == 30]
        assert len(repeat_codes_after) == 1

    r_small = await wallet.submit_receipt(1001, 50000, "text", receipt_text="small")
    await wallet.approve_receipt(r_small.id, reviewer_id=900001)

    r_rej = await wallet.submit_receipt(1001, 200000, "text", receipt_text="fake")
    await wallet.reject_receipt(r_rej.id, reviewer_id=900001, reason="fake")

    async with db.session() as session:
        topup_codes_0 = [
            c
            for c in await DiscountRepository(session).list_active_public_and_user_codes(1000)
            if c.value == 40000
        ]
        assert len(topup_codes_0) == 0

    r_ok1 = await wallet.submit_receipt(1001, 150000, "text", receipt_text="real1")
    await wallet.approve_receipt(r_ok1.id, reviewer_id=900001)
    r_ok2 = await wallet.submit_receipt(1001, 250000, "text", receipt_text="real2")
    await wallet.approve_receipt(r_ok2.id, reviewer_id=900001)

    async with db.session() as session:
        topup_codes_1 = [
            c
            for c in await DiscountRepository(session).list_active_public_and_user_codes(1000)
            if c.value == 40000
        ]
        assert len(topup_codes_1) == 1
