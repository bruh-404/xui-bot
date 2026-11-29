from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from aiogram.types import CallbackQuery

from bot.db.models import ReceiptStatus
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    CustomerRepository,
    ReceiptRepository,
)
from bot.handlers.middlewares import AuthMiddleware
from bot.services.wallet import WalletService, receipt_review_keyboard
from bot.ui.formatters import format_currency_amount, parse_user_amount_to_toman
from bot.ui.keyboards import (
    buy_packages_keyboard,
    checkout_confirm_keyboard,
    language_selector_keyboard,
    wallet_amounts_keyboard,
    wallet_menu_keyboard,
)
from bot.ui.keyboards import (
    test_config_types_keyboard as build_test_config_types_keyboard,
)


@pytest_asyncio.fixture
async def wallet_env(tmp_path):
    db_file = tmp_path / "curr_receipts.db"
    db_manager = DatabaseManager(f"sqlite:///{db_file}")
    await db_manager.init_db(super_admin_id=900001)

    mock_bot = AsyncMock()
    sent_msg = MagicMock()
    sent_msg.message_id = 321
    mock_bot.send_message.return_value = sent_msg
    mock_bot.send_photo.return_value = sent_msg

    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            card_number="6037-9911-4444-5555",
            card_holder_name="مدیر تست",
            receipt_channel_id=-100888777,
            eur_rate_toman=70000,
            usd_rate_toman=65000,
        )

    wallet_svc = WalletService(db_manager, bot=mock_bot)
    yield {"db": db_manager, "bot": mock_bot, "wallet": wallet_svc}
    await db_manager.close()


def test_bidi_isolation_across_fa_en_de_and_multi_currency_formatting():
    ct = SimpleNamespace(
        id=1,
        name="عادی",
        allow_custom_gb=True,
        price_per_gb=7000,
        test_volume_gb=0.1,
        test_duration_hours=2,
    )
    pkgs = [
        SimpleNamespace(
            id=1,
            name="نامحدود یک‌کاربره",
            volume_gb=100.0,
            limit_ip=1,
            duration_days=32,
            price_toman=180000,
        )
    ]

    kb_de = buy_packages_keyboard(ct, pkgs, lang="de", currency="EUR", eur_rate=70000)
    lbl_de = kb_de.inline_keyboard[0][0].text
    assert lbl_de.startswith("\u200e📦 ")
    assert "\u2068نامحدود یک‌کاربره\u2069" in lbl_de
    assert "\u2066100 GB • 1 IP • 32T\u2069" in lbl_de
    assert "€2.57" in lbl_de
    assert "\u2066€0.10\u2069/GB" in kb_de.inline_keyboard[1][0].text

    kb_en = buy_packages_keyboard(ct, pkgs, lang="en", currency="USD", usd_rate=60000)
    lbl_en = kb_en.inline_keyboard[0][0].text
    assert lbl_en.startswith("\u200e📦 ")
    assert "\u2068نامحدود یک‌کاربره\u2069" in lbl_en
    assert "\u2066100 GB • 1 IP • 32d\u2069" in lbl_en
    assert "$3.00" in lbl_en

    kb_fa = buy_packages_keyboard(ct, pkgs, lang="fa", currency="IRT")
    lbl_fa = kb_fa.inline_keyboard[0][0].text
    assert lbl_fa.startswith("\u200f📦 ")
    assert "GB" not in lbl_fa
    assert "۱۰۰ گیگ" in lbl_fa

    t_de = build_test_config_types_keyboard([ct], lang="de").inline_keyboard[0][0].text
    assert t_de.startswith("\u200e🧪 Test ")
    assert "\u20660.1 GB • 2Std\u2069" in t_de

    assert parse_user_amount_to_toman("150,000", "IRT") == 150000
    assert parse_user_amount_to_toman("2,50", "EUR", eur_rate=70000) == 175000
    assert parse_user_amount_to_toman("10.00", "USD", usd_rate=65000) == 650000
    assert "€2.00" in format_currency_amount(140000, "EUR", eur_rate=70000, lang="de")

    eur_kb = wallet_amounts_keyboard(lang="de", currency="EUR", eur_rate=70000)
    assert "€2" in eur_kb.inline_keyboard[0][0].text
    assert eur_kb.inline_keyboard[0][0].callback_data == "topup_amt:140000"

    lang_kb = language_selector_keyboard(current_lang="de", lang="de")
    assert not any(b.callback_data == "cust:currency" for r in lang_kb.inline_keyboard for b in r)
    wal_kb = wallet_menu_keyboard(lang="de", currency="EUR")
    assert not any(b.callback_data == "cust:currency" for r in wal_kb.inline_keyboard for b in r)

    ck_kb = checkout_confirm_keyboard(
        has_code=False, can_afford=False, lang="de", shortfall_display="€2.57"
    )
    assert any(b.callback_data == "checkout:direct_pay" for r in ck_kb.inline_keyboard for b in r)


@pytest.mark.asyncio
async def test_receipt_5_buttons_direct_order_oneshot_reply_price_edit_and_ban_unban(wallet_env):
    db = wallet_env["db"]
    bot = wallet_env["bot"]
    wallet = wallet_env["wallet"]

    async with db.session() as session:
        await CustomerRepository(session).upsert_on_start(
            5001, "amir_test", "Amir", language_code="de"
        )

    receipt = await wallet.submit_receipt(
        customer_tg_id=5001,
        amount_toman=180000,
        expected_amount_toman=180000,
        receipt_type="photo",
        receipt_file_id="photo_xyz",
        receipt_text="واریز شد",
        order_mode="package",
        order_package_id=10,
        order_config_type_id=1,
        order_label="عادی — ۳۰ گیگ",
    )
    bot.send_photo.assert_awaited_once()
    cap = bot.send_photo.await_args.kwargs["caption"]
    assert "@amir_test" in cap
    assert "180,000" in cap
    assert "عادی — ۳۰ گیگ" in cap

    kb = receipt_review_keyboard(receipt.id, customer_tg_id=5001)
    cb_datas = [b.callback_data for row in kb.inline_keyboard for b in row]
    assert f"rcpt:accept:{receipt.id}" in cb_datas
    assert f"rcpt:reject:{receipt.id}" in cb_datas
    assert f"rcpt:reply:{receipt.id}" in cb_datas
    assert f"rcpt:edit_price:{receipt.id}" in cb_datas
    assert f"rcpt:ban:{receipt.id}:5001" in cb_datas

    ok_r1, _ = await wallet.send_admin_reply_to_user(
        receipt.id, admin_id=900001, text="مبلغ ناقص است"
    )
    assert ok_r1 is True

    ok_u1, _ = await wallet.submit_user_reply_to_channel(
        receipt.id, reply_round=1, user_tg_id=5001, text="الان بقیه را می‌فرستم"
    )
    assert ok_u1 is True
    bot.edit_message_reply_markup.assert_awaited()

    ok_u2, err_u2 = await wallet.submit_user_reply_to_channel(
        receipt.id, reply_round=1, user_tg_id=5001, text="اسپم دوم"
    )
    assert ok_u2 is False
    assert err_u2 == "already_used"

    ok_r2, _ = await wallet.send_admin_reply_to_user(receipt.id, admin_id=900001, text="باشه بفرست")
    assert ok_r2 is True
    ok_u3, _ = await wallet.submit_user_reply_to_channel(
        receipt.id, reply_round=2, user_tg_id=5001, text="فرستادم"
    )
    assert ok_u3 is True

    ok_adj, new_bal, adj_rcpt = await wallet.approve_receipt(
        receipt.id, reviewer_id=900001, override_amount_toman=150000
    )
    assert ok_adj is True
    assert new_bal == 150000
    assert adj_rcpt.amount_toman == 150000
    assert adj_rcpt.expected_amount_toman == 180000

    receipt2 = await wallet.submit_receipt(
        customer_tg_id=5001,
        amount_toman=100000,
        receipt_type="text",
        receipt_text="fake receipt",
    )
    ok_ban, _ = await wallet.ban_customer_from_receipt(receipt2.id, 5001, admin_id=900001)
    assert ok_ban is True

    async with db.session() as session:
        r2_db = await ReceiptRepository(session).get_by_id(receipt2.id)
        assert r2_db.status == ReceiptStatus.REJECTED.value
        blocked_list = await CustomerRepository(session).list_blocked()
        assert any(c.telegram_id == 5001 for c in blocked_list)

    mw = AuthMiddleware(db, super_admin_id=900001)
    handler = AsyncMock(return_value="ok")
    banned_user = MagicMock(id=5001, username="amir_test", full_name="Amir", language_code="de")
    cb = MagicMock(spec=CallbackQuery)
    cb.data = "cust:wallet"
    cb.answer = AsyncMock()

    assert await mw(handler, cb, {"event_from_user": banned_user}) is None
    handler.assert_not_called()

    async with db.session() as session:
        await CustomerRepository(session).set_blocked(5001, False)

    assert await mw(handler, cb, {"event_from_user": banned_user}) == "ok"


@pytest.mark.asyncio
async def test_in_group_reply_and_edit_price_and_underscore_divider_log(wallet_env):
    from aiogram.types import Message

    from bot.handlers.admin_store import verify_receipt_group
    from bot.handlers.wallet import (
        _PENDING_CHANNEL_ACTIONS,
        cb_channel_edit_price_start,
        cb_channel_reply_start,
        on_group_message_receipt_input,
    )
    from bot.services.wallet import RECEIPT_LOG_DIVIDER, append_receipt_action_log

    assert RECEIPT_LOG_DIVIDER == "____________"
    log1 = append_receipt_action_log("رسید\n📊 وضعیت: ⏳ در انتظار بررسی", "💬 پاسخ ارسال شد")
    assert "____________" in log1
    assert log1.endswith("💬 پاسخ ارسال شد")
    log2 = append_receipt_action_log(log1, "🚫 کاربر بن شد", status_replacement="🚫 بن شد")
    assert log2.count("____________") == 1
    assert "🚫 بن شد" in log2
    assert "🚫 کاربر بن شد" in log2

    long_base = "توضیح طولانی کاربر " + ("الف" * 1100)
    capped = append_receipt_action_log(long_base, "✏️ تغییر قیمت انجام شد", max_len=1024)
    assert len(capped) <= 1024
    assert "____________" in capped
    assert "✏️ تغییر قیمت انجام شد" in capped

    db = wallet_env["db"]
    bot = wallet_env["bot"]
    wallet = wallet_env["wallet"]

    async with db.session() as session:
        await CustomerRepository(session).upsert_on_start(6001, "ch_user", "Channel User")

    rcpt = await wallet.submit_receipt(
        customer_tg_id=6001,
        amount_toman=200000,
        receipt_type="photo",
        receipt_file_id="ph_1",
        receipt_text="واریز شد",
    )

    grp_photo_msg = MagicMock(spec=Message)
    grp_photo_msg.chat = SimpleNamespace(id=-100888777, type="supergroup")
    grp_photo_msg.message_id = 555
    grp_photo_msg.photo = [SimpleNamespace(file_id="ph_1")]
    grp_photo_msg.caption = "💳 رسید #1\n📊 وضعیت: ⏳ در انتظار بررسی\n\n📝 توضیح:\nواریز شد"
    grp_photo_msg.html_text = grp_photo_msg.caption
    grp_photo_msg.edit_reply_markup = AsyncMock()

    q_reply = MagicMock(spec=CallbackQuery)
    q_reply.data = f"rcpt:reply:{rcpt.id}"
    q_reply.from_user = SimpleNamespace(id=900001)
    q_reply.message = grp_photo_msg
    q_reply.answer = AsyncMock()

    await cb_channel_reply_start(q_reply, wallet, is_super_admin=True)
    assert -100888777 in _PENDING_CHANNEL_ACTIONS
    assert _PENDING_CHANNEL_ACTIONS[-100888777]["mode"] == "reply"
    assert _PENDING_CHANNEL_ACTIONS[-100888777]["is_photo"] is True
    grp_photo_msg.edit_reply_markup.assert_awaited()

    post_reply = MagicMock(spec=Message)
    post_reply.chat = SimpleNamespace(id=-100888777, type="supergroup")
    post_reply.sender_chat = None
    post_reply.photo = None
    post_reply.text = "رسید واضح نیست"
    post_reply.bot = bot
    post_reply.delete = AsyncMock()

    await on_group_message_receipt_input(post_reply, wallet, is_super_admin=True)
    assert -100888777 not in _PENDING_CHANNEL_ACTIONS
    post_reply.delete.assert_awaited_once()
    edited_cap = bot.edit_message_caption.await_args.kwargs["caption"]
    assert "____________" in edited_cap
    assert "رسید واضح نیست" in edited_cap

    send_msg_before = bot.send_message.await_count
    ok_u, _ = await wallet.submit_user_reply_to_channel(
        rcpt.id, reply_round=1, user_tg_id=6001, text="الان واضح‌تر می‌فرستم"
    )
    assert ok_u is True
    assert bot.send_message.await_count == send_msg_before
    after_user_cap = bot.edit_message_caption.await_args.kwargs["caption"]
    assert after_user_cap.count("____________") == 1
    assert "رسید واضح نیست" in after_user_cap
    assert "الان واضح‌تر می‌فرستم" in after_user_cap

    ok_r2, _ = await wallet.send_admin_reply_to_user(rcpt.id, admin_id=900001, text="عکس بفرست")
    assert ok_r2 is True
    bot.send_photo.return_value = SimpleNamespace(
        message_id=987, chat=SimpleNamespace(id=-100888777, username=None)
    )
    ok_u_ph, _ = await wallet.submit_user_reply_to_channel(
        rcpt.id, reply_round=2, user_tg_id=6001, photo_file_id="ph_attach_2"
    )
    assert ok_u_ph is True
    after_photo_cap = bot.edit_message_caption.await_args.kwargs["caption"]
    assert '<a href="https://t.me/c/888777/987">تصویر پیوست ارسال کرد</a>' in after_photo_cap

    grp_photo_msg.caption = after_photo_cap
    grp_photo_msg.html_text = after_photo_cap

    q_price = MagicMock(spec=CallbackQuery)
    q_price.data = f"rcpt:edit_price:{rcpt.id}"
    q_price.from_user = SimpleNamespace(id=900001)
    q_price.message = grp_photo_msg
    q_price.answer = AsyncMock()

    await cb_channel_edit_price_start(q_price, wallet, is_super_admin=True)
    assert _PENDING_CHANNEL_ACTIONS[-100888777]["mode"] == "edit_price"

    post_price = MagicMock(spec=Message)
    post_price.chat = SimpleNamespace(id=-100888777, type="supergroup")
    post_price.sender_chat = None
    post_price.photo = None
    post_price.text = "160,000"
    post_price.bot = bot
    post_price.delete = AsyncMock()

    await on_group_message_receipt_input(post_price, wallet, is_super_admin=True)
    assert -100888777 not in _PENDING_CHANNEL_ACTIONS
    post_price.delete.assert_awaited_once()
    edited_price_cap = bot.edit_message_caption.await_args.kwargs["caption"]
    assert edited_price_cap.count("____________") == 1
    assert "رسید واضح نیست" in edited_price_cap
    assert "160,000" in edited_price_cap

    async with db.session() as session:
        c6001 = await CustomerRepository(session).get_by_id(6001)
        assert c6001.wallet_balance == 160000

    mock_bot = MagicMock()
    mock_bot.get_me = AsyncMock(return_value=SimpleNamespace(id=777))
    mock_bot.get_chat = AsyncMock(
        return_value=SimpleNamespace(id=-1001, type="channel", title="Ch")
    )
    ok_ch, _, _, err_ch = await verify_receipt_group(mock_bot, -1001)
    assert ok_ch is False
    assert "کانال" in err_ch

    mock_bot.get_chat = AsyncMock(
        return_value=SimpleNamespace(id=-1002, type="supergroup", title="Receipts Group")
    )
    mock_bot.get_chat_member = AsyncMock(
        return_value=SimpleNamespace(status="administrator", can_delete_messages=False)
    )
    ok_nodel, _, _, err_nodel = await verify_receipt_group(mock_bot, -1002)
    assert ok_nodel is False
    assert "حذف" in err_nodel

    mock_bot.get_chat_member = AsyncMock(
        return_value=SimpleNamespace(status="administrator", can_delete_messages=True)
    )
    ok_grp, gid, gtitle, _ = await verify_receipt_group(mock_bot, -1002)
    assert ok_grp is True
    assert gid == -1002
    assert gtitle == "Receipts Group"

    async with db.session() as session:
        await BotSettingsRepository(session).update(active_currency="EUR")

    mw = AuthMiddleware(db, super_admin_id=900001)
    handler = AsyncMock(return_value="ok")
    cust_user = MagicMock(id=6001, username="ch_user", full_name="Channel User", language_code="fa")
    cb_test = MagicMock(spec=CallbackQuery)
    cb_test.data = "cust:wallet"
    cb_test.answer = AsyncMock()
    ctx = {"event_from_user": cust_user}
    await mw(handler, cb_test, ctx)
    assert ctx["currency"] == "EUR"
