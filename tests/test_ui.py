from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.types import Message

from bot.db.models import AdminRole, BotUser, UserStatus
from bot.handlers.middlewares import AuthMiddleware
from bot.ui import texts_fa
from bot.ui.formatters import (
    bytes_to_gb_float,
    format_bytes,
    format_jalali_date,
    format_progress_bar,
    format_remaining_time,
    gb_to_bytes,
    split_long_message,
    to_persian_digits,
)
from bot.ui.keyboards import (
    admin_panel_keyboard,
    back_home_keyboard,
    choose_section_keyboard,
    confirm_keyboard,
    customer_menu_keyboard,
    main_menu_keyboard,
    quick_duration_keyboard,
    quick_volume_keyboard,
    store_admin_dashboard_keyboard,
    user_card_keyboard,
    users_list_keyboard,
)


def test_persian_digits():
    assert to_persian_digits("12345") == "۱۲۳۴۵"
    assert to_persian_digits(42) == "۴۲"


def test_format_bytes():

    ten_gb = 10 * (1024**3)
    formatted = format_bytes(ten_gb, use_persian_digits=False)
    assert formatted == "10.00 GB"

    two_and_half_gb = int(2.5 * (1024**3))
    assert format_bytes(two_and_half_gb, use_persian_digits=False) == "2.50 GB"

    assert format_bytes(0, use_persian_digits=False) == "0.00 GB"


def test_gb_conversions():
    ten_gb_bytes = gb_to_bytes(10.0)
    assert ten_gb_bytes == 10 * 1024 * 1024 * 1024
    assert bytes_to_gb_float(ten_gb_bytes) == 10.0


def test_format_remaining_time():
    now = datetime.now(timezone.utc)

    future = now + timedelta(days=10, hours=5)
    rem = format_remaining_time(future)
    assert "روز" in rem and "ساعت" in rem

    past = now - timedelta(days=1)
    assert format_remaining_time(past) == "منقضی شده"


def test_format_jalali_date():

    dt = datetime(2026, 10, 28, 12, 0, tzinfo=timezone.utc)
    jalali_str = format_jalali_date(dt)
    assert jalali_str is not None

    assert "۱۴۰۵" in jalali_str


def test_format_progress_bar():

    bar_0 = format_progress_bar(0, 100)
    assert bar_0.startswith("░░░░░░░░░░")

    bar_50 = format_progress_bar(50, 100)
    assert bar_50.startswith("▓▓▓▓▓░░░░░")

    bar_100 = format_progress_bar(100, 100)
    assert bar_100.startswith("▓▓▓▓▓▓▓▓▓▓")


def test_split_long_message():
    short_text = "Hello world"
    assert split_long_message(short_text, max_length=50) == [short_text]

    multiline = "\n".join([f"Line {i}" for i in range(100)])
    chunks = split_long_message(multiline, max_length=150)
    assert len(chunks) > 1

    reconstructed = "\n".join(chunks)
    assert len(reconstructed.splitlines()) == 100


def test_keyboard_builders():

    kb_admin = main_menu_keyboard(is_super_admin=False)
    assert len(kb_admin.inline_keyboard) == 2

    kb_super = main_menu_keyboard(is_super_admin=True)
    assert len(kb_super.inline_keyboard) == 3

    assert len(back_home_keyboard().inline_keyboard[0]) == 2
    assert len(choose_section_keyboard().inline_keyboard) == 2
    assert len(quick_volume_keyboard().inline_keyboard) == 4
    assert len(quick_duration_keyboard().inline_keyboard) == 4
    assert len(confirm_keyboard("confirm").inline_keyboard[0]) == 2
    assert len(admin_panel_keyboard().inline_keyboard) == 5

    sample_user = BotUser(
        id=1,
        name="test_user",
        section="tunnel",
        sub_id="s1",
        owner_admin_id=123,
        total_bytes=1000,
        duration_days=30,
        expiry_at=datetime.now(timezone.utc),
        status=UserStatus.ACTIVE.value,
    )
    users_kb = users_list_keyboard([sample_user], page=1, total_count=1)
    assert len(users_kb.inline_keyboard) >= 3

    card_kb = user_card_keyboard(sample_user)
    assert len(card_kb.inline_keyboard) == 6

    assert len(customer_menu_keyboard(is_super_admin=False).inline_keyboard) == 3
    assert len(customer_menu_keyboard(is_super_admin=True).inline_keyboard) == 4
    assert len(store_admin_dashboard_keyboard().inline_keyboard) == 6


@pytest.mark.asyncio
async def test_auth_middleware_gates_admin_and_registers_customers(tmp_path):
    from aiogram.types import CallbackQuery

    from bot.db.session import DatabaseManager

    db_path = tmp_path / "auth_test.db"
    manager = DatabaseManager(f"sqlite:///{db_path}")
    await manager.init_db(super_admin_id=999999999)

    middleware = AuthMiddleware(manager, super_admin_id=999999999)

    mock_handler = AsyncMock(return_value="cust_ok")
    mock_msg = MagicMock(spec=Message)
    mock_msg.text = "/menu"
    mock_msg.answer = AsyncMock()
    cust_user = MagicMock(id=12345678, username="ali", full_name="Ali")
    data = {"event_from_user": cust_user}

    res_cust = await middleware(mock_handler, mock_msg, data)
    assert res_cust == "cust_ok"
    assert data["is_super_admin"] is False
    assert data["customer"].telegram_id == 12345678

    mock_handler.reset_mock()
    mock_cb = MagicMock(spec=CallbackQuery)
    mock_cb.data = "adm:config_types"
    mock_cb.answer = AsyncMock()
    data = {"event_from_user": cust_user}

    res_blocked = await middleware(mock_handler, mock_cb, data)
    assert res_blocked is None
    mock_handler.assert_not_called()
    mock_cb.answer.assert_called_once_with(texts_fa.ACCESS_DENIED, show_alert=True)

    user_auth = MagicMock(id=999999999, username="admin", full_name="Boss")
    data = {"event_from_user": user_auth}
    mock_handler.reset_mock()
    mock_cb.answer.reset_mock()

    res_auth = await middleware(mock_handler, mock_cb, data)
    assert res_auth == "cust_ok"
    mock_handler.assert_called_once()
    assert data["is_super_admin"] is True
    assert data["admin"].role == AdminRole.SUPER_ADMIN.value

    await manager.close()


@pytest.mark.asyncio
async def test_anti_spam_blocks_flood_and_toggles_and_exempts_admin(tmp_path):
    from aiogram.types import CallbackQuery

    from bot.db.session import DatabaseManager
    from bot.db.store_repository import BotSettingsRepository
    from bot.services.anti_spam import SlidingWindowRateLimiter

    limiter = SlidingWindowRateLimiter()
    assert limiter.check(1, 3, 10, 60, now=100.0).allowed is True
    assert limiter.check(1, 3, 10, 60, now=101.0).allowed is True
    assert limiter.check(1, 3, 10, 60, now=102.0).allowed is True
    blocked = limiter.check(1, 3, 10, 60, now=103.0)
    assert blocked.allowed is False
    assert blocked.notify is True
    muted = limiter.check(1, 3, 10, 60, now=104.0)
    assert muted.allowed is False
    assert muted.notify is False
    assert limiter.check(1, 3, 10, 60, now=165.0).allowed is True

    db_path = tmp_path / "antispam_test.db"
    manager = DatabaseManager(f"sqlite:///{db_path}")
    await manager.init_db(super_admin_id=999999999)

    async with manager.session() as session:
        await BotSettingsRepository(session).update(
            anti_spam_enabled=True,
            anti_spam_max_requests=3,
            anti_spam_window_seconds=10,
            anti_spam_ban_seconds=60,
        )

    middleware = AuthMiddleware(manager, super_admin_id=999999999)
    mock_handler = AsyncMock(return_value="ok")
    cust_user = MagicMock(id=555666777, username="spammer", full_name="Spammer")
    mock_cb = MagicMock(spec=CallbackQuery)
    mock_cb.data = "nav:menu"
    mock_cb.answer = AsyncMock()

    for _ in range(3):
        res = await middleware(mock_handler, mock_cb, {"event_from_user": cust_user})
        assert res == "ok"

    res_blocked = await middleware(mock_handler, mock_cb, {"event_from_user": cust_user})
    assert res_blocked is None
    assert mock_cb.answer.call_count == 1
    assert mock_cb.answer.call_args.kwargs.get("show_alert") is True

    res_silent = await middleware(mock_handler, mock_cb, {"event_from_user": cust_user})
    assert res_silent is None
    assert mock_cb.answer.call_count == 1

    admin_user = MagicMock(id=999999999, username="admin", full_name="Admin")
    for _ in range(6):
        res_adm = await middleware(mock_handler, mock_cb, {"event_from_user": admin_user})
        assert res_adm == "ok"

    async with manager.session() as session:
        await BotSettingsRepository(session).update(anti_spam_enabled=False)

    other_user = MagicMock(id=888777666, username="normal", full_name="Normal")
    for _ in range(6):
        res_ok = await middleware(mock_handler, mock_cb, {"event_from_user": other_user})
        assert res_ok == "ok"

    await manager.close()


@pytest.mark.asyncio
async def test_auth_middleware_added_admin_access_and_deactivation(tmp_path):
    from aiogram.types import CallbackQuery

    from bot.db.repository import AdminRepository
    from bot.db.session import DatabaseManager

    db_path = tmp_path / "added_admin_test.db"
    manager = DatabaseManager(f"sqlite:///{db_path}")
    await manager.init_db(super_admin_id=999999999)

    async with manager.session() as session:
        await AdminRepository(session).add_admin(
            telegram_id=777888999,
            role=AdminRole.ADMIN.value,
            display_name="SubAdmin",
            created_by=999999999,
        )

    middleware = AuthMiddleware(manager, super_admin_id=999999999)
    sub_user = MagicMock(id=777888999, username="subadmin", full_name="SubAdmin")
    mock_handler = AsyncMock(return_value="admin_ok")
    mock_cb = MagicMock(spec=CallbackQuery)
    mock_cb.data = "adm:discounts"
    mock_cb.answer = AsyncMock()

    data = {"event_from_user": sub_user}
    res = await middleware(mock_handler, mock_cb, data)
    assert res == "admin_ok"
    assert data["is_admin"] is True
    assert data["is_super_admin"] is False

    super_kb = store_admin_dashboard_keyboard(is_super_admin=True)
    sub_kb = store_admin_dashboard_keyboard(is_super_admin=False)
    assert len(super_kb.inline_keyboard) == 6
    assert len(sub_kb.inline_keyboard) == 6
    assert any(b.callback_data == "adm:admins:1" for r in super_kb.inline_keyboard for b in r)
    assert not any(b.callback_data == "adm:admins:1" for r in sub_kb.inline_keyboard for b in r)

    async with manager.session() as session:
        await AdminRepository(session).set_active(777888999, False)

    mock_handler.reset_mock()
    mock_cb.answer.reset_mock()
    data2 = {"event_from_user": sub_user}
    res_revoked = await middleware(mock_handler, mock_cb, data2)
    assert res_revoked is None
    assert data2["is_admin"] is False
    mock_handler.assert_not_called()
    mock_cb.answer.assert_called_once_with(texts_fa.ACCESS_DENIED, show_alert=True)

    await manager.close()


@pytest.mark.asyncio
async def test_i18n_en_fa_de_switching_and_middleware_and_formatters(tmp_path):
    from aiogram.types import CallbackQuery

    from bot.db.session import DatabaseManager
    from bot.db.store_repository import CustomerRepository
    from bot.ui.formatters import format_date_localized, format_progress_bar
    from bot.ui.i18n import tr
    from bot.ui.keyboards import customer_menu_keyboard, language_selector_keyboard

    assert tr("en", "BTN_CUST_BUY") == "🛒 Buy Service / Plan"
    assert tr("de", "BTN_CUST_BUY") == "🛒 Dienst / Paket kaufen"
    assert tr("fa", "BTN_CUST_BUY") == texts_fa.BTN_CUST_BUY
    assert format_bytes(1024**3, lang="en") == "1.00 GB"
    assert format_bytes(1024**3, lang="de") == "1.00 GB"
    assert (
        format_remaining_time(datetime.now(timezone.utc) - timedelta(seconds=1), lang="en")
        == "Expired"
    )
    assert (
        format_remaining_time(datetime.now(timezone.utc) - timedelta(seconds=1), lang="de")
        == "Abgelaufen"
    )
    assert format_progress_bar(50, 100, lang="de").endswith("50%")
    assert "UTC" in format_date_localized(datetime.now(timezone.utc), lang="en")

    en_kb = customer_menu_keyboard(is_super_admin=False, lang="en")
    de_kb = customer_menu_keyboard(is_super_admin=False, lang="de")
    assert len(en_kb.inline_keyboard) == 3
    assert en_kb.inline_keyboard[0][0].text == "🛒 Buy Service / Plan"
    assert de_kb.inline_keyboard[0][0].text == "🛒 Dienst / Paket kaufen"
    lang_kb = language_selector_keyboard(current_lang="de", lang="de")
    assert any(b.callback_data == "set_lang:en" for r in lang_kb.inline_keyboard for b in r)

    db_path = tmp_path / "i18n_test.db"
    manager = DatabaseManager(f"sqlite:///{db_path}")
    await manager.init_db(super_admin_id=999999999)

    middleware = AuthMiddleware(manager, super_admin_id=999999999)
    en_user = MagicMock(id=444555666, username="john", full_name="John", language_code="en-US")
    mock_handler = AsyncMock(return_value="ok")
    mock_cb = MagicMock(spec=CallbackQuery)
    mock_cb.data = "cust:wallet"
    mock_cb.answer = AsyncMock()

    data = {"event_from_user": en_user}
    res = await middleware(mock_handler, mock_cb, data)
    assert res == "ok"
    assert data["lang"] == "en"

    async with manager.session() as session:
        new_lang = await CustomerRepository(session).set_language(444555666, "de")
    assert new_lang == "de"

    mock_cb.data = "adm:discounts"
    data_de = {"event_from_user": en_user}
    blocked = await middleware(mock_handler, mock_cb, data_de)
    assert blocked is None
    assert data_de["lang"] == "de"
    mock_cb.answer.assert_called_once_with(tr("de", "ACCESS_DENIED"), show_alert=True)

    await manager.close()


@pytest.mark.asyncio
async def test_safe_edit_message_falls_back_to_answer_on_photo_message():
    from aiogram.types import CallbackQuery

    from bot.handlers.middlewares import safe_edit_message

    photo_msg = MagicMock(spec=Message)
    photo_msg.text = None
    photo_msg.photo = [MagicMock()]
    photo_msg.answer = AsyncMock()
    photo_msg.edit_text = AsyncMock()

    cb = MagicMock(spec=CallbackQuery)
    cb.message = photo_msg

    await safe_edit_message(cb, text="<b>Menu</b>")
    photo_msg.edit_text.assert_not_awaited()
    photo_msg.answer.assert_awaited_once_with(
        text="<b>Menu</b>", reply_markup=None, parse_mode="HTML"
    )
