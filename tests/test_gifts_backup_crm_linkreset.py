from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from bot.db.extra_repository import BackupRecordRepository, GiftVoucherRepository
from bot.db.models import (
    GiftDeliveryMode,
    GiftStatus,
    GiftType,
    TicketStatus,
    UserStatus,
    utc_now,
)
from bot.db.repository import UserRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    ConfigTypeRepository,
    CustomerRepository,
    PackageRepository,
    PanelServerRepository,
    RequiredChannelRepository,
)
from bot.handlers.middlewares import AuthMiddleware
from bot.panel.types import Inbound, PanelSettings
from bot.services.backup import BackupService, validate_sqlite_bytes
from bot.services.discounts import DiscountService
from bot.services.gifts import GiftError, GiftService
from bot.services.store import StoreError, StoreService
from bot.services.support_crm import SupportCRMService
from bot.services.users import UserService
from bot.services.wallet import WalletService


@pytest_asyncio.fixture
async def phase123_env(tmp_path):
    db_path = tmp_path / "phase123_test.db"
    db = DatabaseManager(f"sqlite:///{db_path}")
    await db.init_db(super_admin_id=999)

    adapter = AsyncMock()
    adapter.list_inbounds = AsyncMock(
        return_value=[Inbound(id=1, port=443, protocol="vless", remark="DE-1")]
    )
    adapter.add_client = AsyncMock(return_value=True)
    adapter.update_client = AsyncMock(return_value=True)
    adapter.delete_client = AsyncMock(return_value=True)
    adapter.reset_client_traffic = AsyncMock(return_value=True)
    adapter.get_sub_links = AsyncMock(return_value=["vless://test@example.com:443#cfg"])
    adapter.get_all_settings = AsyncMock(
        return_value=PanelSettings(sub_uri="https://sub.example.com/sub")
    )
    adapter.download_db_backup = AsyncMock(return_value=b"SQLite format 3\x00" + b"\x00" * 512)
    adapter.import_db_backup = AsyncMock(return_value=True)

    panel_client = MagicMock()
    panel_client.base_url = "https://panel.example.com:2053"
    panel_client.adapter = adapter
    panel_client.get_adapter = AsyncMock(return_value=adapter)
    panel_client.fetch_subscription_links = AsyncMock(return_value=[])

    bot = AsyncMock()
    msg_counter = {"n": 100}

    def _next_msg(*args, **kwargs):
        msg_counter["n"] += 1
        return SimpleNamespace(message_id=msg_counter["n"], chat=SimpleNamespace(username=None))

    bot.send_message = AsyncMock(side_effect=_next_msg)
    bot.send_document = AsyncMock(side_effect=_next_msg)
    bot.send_photo = AsyncMock(side_effect=_next_msg)
    bot.edit_message_text = AsyncMock(return_value=True)
    bot.delete_message = AsyncMock(return_value=True)
    bot.pin_chat_message = AsyncMock(return_value=True)
    bot.create_forum_topic = AsyncMock(return_value=SimpleNamespace(message_thread_id=777))
    bot.get_chat = AsyncMock(
        return_value=SimpleNamespace(id=5005, first_name="New", last_name="Friend", username="newf")
    )

    user_service = UserService(db_manager=db, panel_client=panel_client)
    discount_service = DiscountService(db_manager=db, bot=bot)
    store_service = StoreService(
        db_manager=db,
        user_service=user_service,
        discount_service=discount_service,
        super_admin_id=999,
        bot=bot,
    )
    gift_service = GiftService(db_manager=db, store_service=store_service, bot=bot)
    backup_service = BackupService(db_manager=db, panel_client=panel_client, bot=bot)
    crm_service = SupportCRMService(db_manager=db, bot=bot)
    wallet_service = WalletService(db_manager=db, bot=bot, support_crm_service=crm_service)

    yield {
        "db": db,
        "db_path": db_path,
        "adapter": adapter,
        "bot": bot,
        "store": store_service,
        "gifts": gift_service,
        "backup": backup_service,
        "crm": crm_service,
        "wallet": wallet_service,
    }
    await db.close()


@pytest.mark.asyncio
async def test_gift_direct_and_timed_code_regen_and_lock(phase123_env):
    db = phase123_env["db"]
    gifts = phase123_env["gifts"]
    bot = phase123_env["bot"]

    async with db.session() as session:
        cust_repo = CustomerRepository(session)
        await cust_repo.upsert_on_start(1001, "sender1", "Sender")
        await cust_repo.upsert_on_start(1002, "recv1", "Receiver")
        await cust_repo.credit_wallet(1001, 500000)

    res_direct = await gifts.purchase_gift(
        sender_tg_id=1001,
        gift_type=GiftType.WALLET.value,
        delivery_mode=GiftDeliveryMode.DIRECT.value,
        amount_toman=120000,
        recipient_tg_id=1002,
        message_text="تولدت مبارک!",
    )
    assert res_direct["delivered_now"] is True
    async with db.session() as session:
        c1 = await CustomerRepository(session).get_by_id(1001)
        c2 = await CustomerRepository(session).get_by_id(1002)
        assert c1.wallet_balance == 380000
        assert c2.wallet_balance == 120000
    assert any(
        "تولدت مبارک!" in str(call.kwargs.get("text", ""))
        for call in bot.send_message.await_args_list
    )

    res_pend = await gifts.purchase_gift(
        sender_tg_id=1001,
        gift_type=GiftType.WALLET.value,
        delivery_mode=GiftDeliveryMode.DIRECT.value,
        amount_toman=50000,
        recipient_tg_id=5005,
        recipient_username="newf",
        message_text="خوش اومدی",
    )
    assert res_pend["delivered_now"] is False
    assert res_pend["voucher"].status == GiftStatus.PENDING_CLAIM.value

    async with db.session() as session:
        await CustomerRepository(session).upsert_on_start(5005, "newf", "New Friend")
    delivered_list = await gifts.deliver_pending_gifts_for_customer(5005, "newf")
    assert len(delivered_list) == 1
    async with db.session() as session:
        c5 = await CustomerRepository(session).get_by_id(5005)
        assert c5.wallet_balance == 50000

    res_code = await gifts.purchase_gift(
        sender_tg_id=1001,
        gift_type=GiftType.WALLET.value,
        delivery_mode=GiftDeliveryMode.CODE.value,
        amount_toman=80000,
    )
    v = res_code["voucher"]
    assert v.code.startswith("GIFT-")
    assert len(v.code) >= 35
    old_code = v.code

    async with db.session() as session:
        gv = await GiftVoucherRepository(session).get_by_id(v.id)
        gv.code_expires_at = utc_now() - timedelta(hours=1)

    with pytest.raises(GiftError) as exc_exp:
        await gifts.redeem_gift_code(1002, old_code)
    assert exc_exp.value.code == "code_expired"

    regen_v = await gifts.regenerate_gift_code(1001, v.id)
    assert regen_v.code != old_code
    assert regen_v.regen_count == 1

    with pytest.raises(GiftError) as exc_old:
        await gifts.redeem_gift_code(1002, old_code)
    assert exc_old.value.code == "invalid_code"

    await gifts.redeem_gift_code(1002, regen_v.code)
    async with db.session() as session:
        c2_after = await CustomerRepository(session).get_by_id(1002)
        assert c2_after.wallet_balance == 200000

    with pytest.raises(GiftError) as exc_lock:
        await gifts.regenerate_gift_code(1001, v.id)
    assert exc_lock.value.code == "already_redeemed"


@pytest.mark.asyncio
async def test_link_reset_rotates_uuid_sub_id_and_enforces_cooldown(phase123_env):
    db = phase123_env["db"]
    store = phase123_env["store"]
    adapter = phase123_env["adapter"]

    async with db.session() as session:
        ct = await ConfigTypeRepository(session).create("عادی", "normal", allow_custom_gb=False)
        await ConfigTypeRepository(session).toggle_inbound(ct.id, 1)
        pkg = await PackageRepository(session).create(ct.id, "۲۰ گیگ", 20.0, 30, 1, 100000)
        await CustomerRepository(session).upsert_on_start(2001, "u2001", "Reza")
        await CustomerRepository(session).credit_wallet(2001, 200000)

    user, _, _ = (await store.purchase_package(2001, pkg.id))[:3]
    old_sub = user.sub_id
    old_uuid = user.clients[0].client_uuid
    old_total = user.total_bytes

    updated, links, sub_url = await store.reset_customer_subscription_link(2001, user.id)
    assert updated.sub_id != old_sub
    assert updated.clients[0].client_uuid != old_uuid
    assert updated.total_bytes == old_total
    assert updated.sub_id in sub_url
    assert adapter.update_client.await_count >= 1

    with pytest.raises(StoreError) as exc_cd:
        await store.reset_customer_subscription_link(2001, user.id)
    assert exc_cd.value.code == "link_reset_cooldown"


@pytest.mark.asyncio
async def test_force_join_scope_test_only(phase123_env):
    from aiogram.types import CallbackQuery, Message

    db = phase123_env["db"]
    async with db.session() as session:
        await BotSettingsRepository(session).update(
            force_join_enabled=True, force_join_scope="test_only"
        )
        await RequiredChannelRepository(session).upsert(-100999, "News", "news_ch")

    mw = AuthMiddleware(db, super_admin_id=999)
    bot_mock = AsyncMock()
    bot_mock.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="left"))
    cust_user = MagicMock(id=3001, username="u3001", full_name="Sara")
    handler = AsyncMock(return_value="passed")

    msg = MagicMock(spec=Message)
    msg.text = "/menu"
    msg.chat = SimpleNamespace(type="private", id=3001)
    msg.answer = AsyncMock()
    res_menu = await mw(handler, msg, {"event_from_user": cust_user, "bot": bot_mock})
    assert res_menu == "passed"

    cb = MagicMock(spec=CallbackQuery)
    cb.data = "cust:test"
    cb.answer = AsyncMock()
    cb.message = MagicMock(spec=Message)
    cb.message.answer = AsyncMock()
    res_test = await mw(handler, cb, {"event_from_user": cust_user, "bot": bot_mock})
    assert res_test is None
    cb.answer.assert_awaited_once()


@pytest.mark.asyncio
async def test_backup_period_retention_and_safe_restore(phase123_env):
    db = phase123_env["db"]
    backup = phase123_env["backup"]
    bot = phase123_env["bot"]

    async with db.session() as session:
        await BotSettingsRepository(session).update(
            backup_enabled=True,
            backup_source="both",
            backup_interval_unit="months",
            backup_interval_value=1,
            backup_retention_periods=2,
            backup_chat_id=-100555666,
            backup_thread_id=42,
        )
        await PanelServerRepository(session).create(
            "DE-Panel", "https://de.example.com", "admin", "pass", region_code="DE"
        )

    r1 = await backup.run_backup(record_for_retention=True, update_last_run=True)
    assert r1["sent_files"] == 2
    assert r1["deleted_old"] == 0

    r2 = await backup.run_backup(record_for_retention=True, update_last_run=True)
    assert r2["sent_files"] == 2
    assert r2["deleted_old"] == 0

    r3 = await backup.run_backup(record_for_retention=True, update_last_run=True)
    assert r3["sent_files"] == 2
    assert r3["deleted_old"] == 2
    assert bot.delete_message.await_count == 2

    async with db.session() as session:
        kept_periods = await BackupRecordRepository(session).count_distinct_periods(-100555666)
        assert kept_periods == 2

    bot_bytes = await backup.extract_bot_db_bytes()
    valid, _ = validate_sqlite_bytes(bot_bytes, required_tables=("bot_settings", "customers"))
    assert valid is True

    bad_ok, _ = await backup.restore_bot_db(b"not a database", actor_id=999)
    assert bad_ok is False

    good_ok, _ = await backup.restore_bot_db(bot_bytes, actor_id=999)
    assert good_ok is True

    panel_ok, _ = await backup.restore_panel_db(None, bot_bytes, actor_id=999)
    assert panel_ok is True


@pytest.mark.asyncio
async def test_support_crm_forum_topics_general_queue_and_3day_directory(phase123_env):
    db = phase123_env["db"]
    crm = phase123_env["crm"]
    bot = phase123_env["bot"]
    wallet = phase123_env["wallet"]

    async with db.session() as session:
        await BotSettingsRepository(session).update(
            support_forum_chat_id=-100888999,
            receipt_channel_id=-100777888,
            receipt_thread_id=55,
        )
        cust_repo = CustomerRepository(session)
        await cust_repo.upsert_on_start(4001, "active_u", "Active User")
        await cust_repo.upsert_on_start(4002, "old_u", "Old Inactive")
        u_repo = UserRepository(session)
        now = utc_now()
        await u_repo.create_user(
            name="cfg_active",
            section="normal",
            sub_id="sub_act_1",
            customer_tg_id=4001,
            owner_admin_id=999,
            total_bytes=10 * (1024**3),
            duration_days=30,
            expiry_at=now + timedelta(days=20),
            client_instances=[],
        )
        u_old = await u_repo.create_user(
            name="cfg_old_expired",
            section="normal",
            sub_id="sub_old_1",
            customer_tg_id=4002,
            owner_admin_id=999,
            total_bytes=10 * (1024**3),
            duration_days=30,
            expiry_at=now - timedelta(days=10),
            client_instances=[],
        )
        await u_repo.update_status(
            u_old.id, UserStatus.EXPIRED.value, expired_or_depleted_at=now - timedelta(days=5)
        )

    chunks = await crm.build_master_directory_chunks()
    dir_text = "\n".join(chunks)
    assert "Active User" in dir_text
    assert "1 کانفیگ فعال" in dir_text
    assert "Old Inactive" in dir_text
    old_line = [ln for ln in dir_text.splitlines() if "Old Inactive" in ln][0]
    assert "کانفیگ" not in old_line
    assert "cfg_old_expired" not in old_line

    old_topic_card = await crm.build_customer_profile_card_text(4002)
    assert "cfg_old_expired" in old_topic_card

    ticket = await crm.submit_customer_ticket_message(4001, "سلام نیاز به کمک دارم")
    assert ticket.id >= 1
    assert ticket.status == TicketStatus.OPEN.value
    assert ticket.topic_thread_id == 777
    assert ticket.general_queue_msg_id is not None
    gen_mid = ticket.general_queue_msg_id

    bot.delete_message.reset_mock()
    handled = await crm.handle_admin_forum_reply(
        forum_chat_id=-100888999,
        admin_tg_id=999,
        message_thread_id=777,
        reply_to_message_id=None,
        admin_message_id=9001,
        text="سلام در خدمتم!",
    )
    assert handled is True
    bot.delete_message.assert_any_await(chat_id=-100888999, message_id=gen_mid)

    t2 = await crm.submit_customer_ticket_message(4001, "سوال دوم")
    gen_mid2 = t2.general_queue_msg_id
    bot.delete_message.reset_mock()
    handled2 = await crm.handle_admin_forum_reply(
        forum_chat_id=-100888999,
        admin_tg_id=999,
        message_thread_id=None,
        reply_to_message_id=gen_mid2,
        admin_message_id=9002,
        text="پاسخ از جنرال",
    )
    assert handled2 is True
    bot.delete_message.assert_any_await(chat_id=-100888999, message_id=gen_mid2)
    bot.delete_message.assert_any_await(chat_id=-100888999, message_id=9002)

    bot.send_message.reset_mock()
    await wallet.submit_receipt(
        customer_tg_id=4001, amount_toman=100000, receipt_type="text", receipt_text="رسید تستی"
    )
    assert bot.send_message.await_args.kwargs.get("message_thread_id") == 55
