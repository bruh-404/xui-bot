import asyncio
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from bot.db.models import TestScope
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    ConfigTypeRepository,
    CustomerRepository,
    IranServerRepository,
    PackageRepository,
    PanelServerRepository,
    RequiredChannelRepository,
)
from bot.handlers.middlewares import safe_edit_message
from bot.panel.client import PanelClient
from bot.panel.manager import PanelManager
from bot.panel.regions import format_region_label
from bot.services.campaigns import (
    parse_chat_identifier,
    verify_bot_in_chat,
)
from bot.ui import texts_fa
from bot.ui.formatters import (
    CURRENCY_LABELS,
    SUPPORTED_CURRENCIES,
    format_jalali_date,
    format_vol_short,
    rtl_join,
    to_persian_digits,
)
from bot.ui.keyboards import cancel_keyboard

if TYPE_CHECKING:
    from bot.services.finance import FinanceService

logger = logging.getLogger(__name__)

router = Router(name="admin_store_router")


class AdminStoreSG(StatesGroup):
    ct_add_name = State()
    ct_add_price_gb = State()
    ct_add_cost_gb = State()
    ct_add_cleanup = State()

    ct_edit_fin_cost = State()
    ct_edit_fin_price = State()
    ct_edit_fin_cleanup = State()
    ct_edit_xtraf_price = State()

    pkg_add_name = State()
    pkg_add_vol = State()
    pkg_add_days = State()
    pkg_add_limit_ip = State()
    pkg_add_price = State()
    pkg_edit_val = State()

    ct_test_vol = State()
    ct_test_hours = State()
    ct_test_limit_ip = State()
    ct_test_cleanup = State()

    set_card_num = State()
    set_card_holder = State()
    set_channel = State()
    set_support = State()
    set_welcome = State()
    set_test_cooldown_custom = State()
    antispam_max = State()
    antispam_window = State()
    antispam_ban = State()
    fjoin_add_chat = State()
    set_eur_rate = State()
    set_usd_rate = State()
    manual_ban_input = State()

    broadcast_msg = State()

    srv_add_name = State()
    srv_add_price = State()
    srv_add_days_to_renew = State()


def _slugify(name: str, fallback_id: int = 0) -> str:
    ascii_part = re.sub(r"[^a-zA-Z0-9_]+", "_", name.strip()).strip("_").lower()
    if len(ascii_part) >= 2:
        return ascii_part[:40]
    import secrets

    return f"ct_{fallback_id}_{secrets.token_hex(3)}"


def _back_to_admin_kb(back_cb: str = "nav:admin_panel") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=back_cb),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ]
        ]
    )


@router.callback_query(F.data == "adm:config_types")
async def cb_list_config_types(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
):
    await state.clear()
    async with db_manager.session() as session:
        cts = await ConfigTypeRepository(session).list_all(active_only=False)

    buttons = []
    for ct in cts:
        st_icon = "🟢" if ct.is_active else "⚫"
        cost_tag = f"{ct.cost_per_gb:,} ت/G" if ct.cost_per_gb > 0 else "رایگان"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"{st_icon} {ct.name} (اینباند: {len(ct.inbounds)} | هزینه: {cost_tag})",
                    callback_data=f"adm:ct_view:{ct.id}",
                )
            ]
        )
    buttons.append(
        [InlineKeyboardButton(text="➕ افزودن نوع کانفیگ جدید", callback_data="adm:ct_add")]
    )
    buttons.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin_panel"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query,
        text="🧩 <b>مدیریت انواع کانفیگ‌ها:</b>\nروی هر مورد کلیک کنید تا اینباندها، بسته‌ها، هزینه و تست آن را تنظیم کنید:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await query.answer()


@router.callback_query(F.data == "adm:ct_add")
async def cb_ct_add_start(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        panels = await PanelServerRepository(session).list_all(active_only=True)
    if panels:
        rows: list[list[InlineKeyboardButton]] = []
        for p in panels:
            reg = format_region_label(p.region_code, p.region_flag, p.region_name, lang="fa")
            reg_s = f" ({reg})" if reg else ""
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"\u200f🖥 {p.name}{reg_s}",
                        callback_data=f"adm:ct_add_p:{p.id}",
                    )
                ]
            )
        rows.append(
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:config_types")]
        )
        await safe_edit_message(
            query,
            text="🖥 <b>ابتدا پنل سنایی مقصد را انتخاب کنید:</b>\n(پرچم و نام ریجن این پنل کنار نام نوع کانفیگ نمایش داده خواهد شد)",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        )
        await query.answer()
        return

    await state.update_data(ct_panel_id=None)
    await state.set_state(AdminStoreSG.ct_add_name)
    await safe_edit_message(
        query,
        text="➕ نام نوع کانفیگ جدید را وارد کنید (مثلاً: <code>تانل</code> یا <code>بین‌الملل</code>):",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:ct_add_p:"))
async def cb_ct_add_pick_panel(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    panel_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        p = await PanelServerRepository(session).get_by_id(panel_id)
    reg = format_region_label(p.region_code, p.region_flag, p.region_name, lang="fa") if p else ""
    reg_hint = f"\n🌍 ریجن پنل انتخابی: <b>{reg}</b>" if reg else ""
    await state.update_data(ct_panel_id=panel_id, ct_panel_reg=reg)
    await state.set_state(AdminStoreSG.ct_add_name)
    await safe_edit_message(
        query,
        text=(
            f"🖥 پنل انتخاب‌شده: <b>{p.name if p else panel_id}</b>{reg_hint}\n\n"
            "➕ حالا نام نوع کانفیگ جدید را وارد کنید (مثلاً: <code>تانل</code> یا <code>بین‌الملل</code>):"
        ),
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.ct_add_name)
async def msg_ct_add_name(message: Message, state: FSMContext):
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("⚠️ نام باید حداقل ۲ کاراکتر باشد.")
        return
    data = await state.get_data()
    reg = data.get("ct_panel_reg") or ""
    preview_lbl = f"<b>{name}</b> ({reg})" if reg else f"<b>{name}</b>"
    await state.update_data(ct_name=name)
    await state.set_state(AdminStoreSG.ct_add_price_gb)
    await message.answer(
        f"✅ نام ثبت‌شده: {preview_lbl}\n\n"
        "💵 قیمت فروش <b>هر گیگابایت (حجم دلخواه)</b> به تومان چقدر باشد؟\n(اگر فروش گیگی نمی‌خواهید عدد <code>0</code> بزنید):",
        parse_mode="HTML",
    )


@router.message(AdminStoreSG.ct_add_price_gb)
async def msg_ct_add_price_gb(message: Message, state: FSMContext):
    raw = (message.text or "").strip().replace(",", "")
    if not raw.isdigit():
        await message.answer("⚠️ لطفاً یک عدد صحیح غیرمنفی وارد کنید.")
        return
    await state.update_data(ct_price_gb=int(raw))
    await state.set_state(AdminStoreSG.ct_add_cost_gb)
    await message.answer(
        "📉 هزینهٔ دیتاسنتر <b>هر گیگابایت مصرفی</b> این نوع کانفیگ به تومان چقدر می‌افتد؟\n"
        "(مثلاً برای تانل <code>1000</code> یا برای بین‌الملل/عادی <code>0</code> وارد کنید):"
    )


@router.message(AdminStoreSG.ct_add_cost_gb)
async def msg_ct_add_cost_gb(message: Message, state: FSMContext):
    raw = (message.text or "").strip().replace(",", "")
    if not raw.isdigit():
        await message.answer("⚠️ لطفاً یک عدد صحیح غیرمنفی وارد کنید.")
        return
    await state.update_data(ct_cost_gb=int(raw))
    await state.set_state(AdminStoreSG.ct_add_cleanup)
    await message.answer(
        "🗑 چند روز پس از اتمام حجم یا تاریخ انقضا، کلاینت‌ها به‌صورت خودکار از پنل پاک شوند؟\n"
        "(مثلاً <code>3</code> یا <code>0</code> برای پاک‌شدن همان روز):"
    )


@router.message(AdminStoreSG.ct_add_cleanup)
async def msg_ct_add_cleanup(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("⚠️ لطفاً یک عدد صحیح غیرمنفی وارد کنید.")
        return

    data = await state.get_data()
    await state.clear()
    price_gb = int(data["ct_price_gb"])

    async with db_manager.session() as session:
        ct_repo = ConfigTypeRepository(session)
        existing_all = await ct_repo.list_all()
        slug = _slugify(data["ct_name"], len(existing_all) + 1)
        ct = await ct_repo.create(
            name=data["ct_name"],
            slug=slug,
            panel_id=data.get("ct_panel_id"),
            allow_custom_gb=price_gb > 0,
            price_per_gb=price_gb,
            cost_per_gb=int(data["ct_cost_gb"]),
            auto_delete_days=int(raw),
        )

    await message.answer(
        f"✅ نوع کانفیگ <b>{ct.name}</b> ساخته شد!\n"
        "حالا از لیست زیر روی آن کلیک کنید تا اینباندها و بسته‌هایش را انتخاب کنید:",
        reply_markup=_back_to_admin_kb(f"adm:ct_view:{ct.id}"),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("adm:ct_view:"))
async def cb_ct_view(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    ct_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
    if not ct:
        await query.answer("⚠️ یافت نشد.", show_alert=True)
        return

    status_txt = "🟢 فعال" if ct.is_active else "⚫ غیرفعال"
    custom_txt = (
        f"🟢 فعال ({ct.price_per_gb:,} تومان/گیگ — کنار بسته‌های ثابت نمایش داده می‌شود)"
        if (ct.allow_custom_gb and ct.price_per_gb > 0)
        else "⚫ غیرفعال"
    )
    cost_txt = f"{ct.cost_per_gb:,} تومان/گیگ" if ct.cost_per_gb > 0 else "رایگان (۰)"
    test_txt = (
        f"🟢 فعال ({format_vol_short(ct.test_volume_gb, 'fa')} • {to_persian_digits(ct.test_duration_hours)} ساعت)"
        if ct.test_enabled
        else "⚫ غیرفعال"
    )

    panel_txt = "پنل پیش‌فرض"
    if ct.panel:
        reg = format_region_label(ct.panel.region_code, ct.panel.region_flag, ct.panel.region_name)
        panel_txt = f"{ct.panel.name} ({reg})" if reg else ct.panel.name
    cat_txt = ct.category.name if ct.category else "بدون پکیج (دسته‌بندی)"
    xtraf_txt = (
        f"🟢 فعال ({ct.extra_traffic_price_per_gb:,} ت/گیگ)"
        if ct.allow_extra_traffic and ct.extra_traffic_price_per_gb > 0
        else "⚫ غیرفعال"
    )

    text = (
        f"🧩 <b>مدیریت نوع کانفیگ: {ct.name}</b>\n\n"
        f"🖥 پنل متصل: <b>{panel_txt}</b>\n"
        f"📦 پکیج (دسته‌بندی): <b>{cat_txt}</b>\n"
        f"📊 وضعیت: <b>{status_txt}</b>\n"
        f"🔌 اینباندهای متصل: <b>{len(ct.inbounds)} اینباند</b>\n"
        f"📦 بسته‌های ثابت: <b>{len(ct.packages)} بسته</b>\n"
        f"✏️ فروش گیگی (داینامیک): <b>{custom_txt}</b>\n"
        f"➕ خرید ترافیک اضافه: <b>{xtraf_txt}</b>\n"
        f"📉 هزینه دیتاسنتر: <b>{cost_txt}</b>\n"
        f"🗑 پاکسازی پس از پایان: <b>{ct.auto_delete_days} روز</b>\n"
        f"🧪 وضعیت تست این نوع: <b>{test_txt}</b>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔌 انتخاب اینباندها", callback_data=f"adm:ct_ib:{ct.id}"
                ),
                InlineKeyboardButton(text="📦 بسته‌های فروش", callback_data=f"adm:ct_pkgs:{ct.id}"),
            ],
            [
                InlineKeyboardButton(
                    text="🧪 تنظیمات تست این نوع", callback_data=f"adm:ct_test:{ct.id}"
                ),
                InlineKeyboardButton(
                    text="💵 هزینه / حذف خودکار", callback_data=f"adm:ct_edit_fin:{ct.id}"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="➕ تعرفه ترافیک اضافه", callback_data=f"adm:ct_xtraf:{ct.id}"
                ),
                InlineKeyboardButton(
                    text="🖥 تغییر پنل متصل", callback_data=f"adm:ct_chpanel:{ct.id}"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⏸ غیرفعال" if ct.is_active else "▶️ فعال",
                    callback_data=f"adm:ct_tog:{ct.id}",
                ),
                InlineKeyboardButton(text="🗑 حذف کامل", callback_data=f"adm:ct_del:{ct.id}"),
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:config_types"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("adm:ct_tog:"))
async def cb_ct_toggle_active(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    ct_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        repo = ConfigTypeRepository(session)
        ct = await repo.get_by_id(ct_id)
        if ct:
            await repo.update(ct_id, is_active=not ct.is_active)
    query.data = f"adm:ct_view:{ct_id}"
    await cb_ct_view(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:ct_del:"))
async def cb_ct_delete(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    ct_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await ConfigTypeRepository(session).delete(ct_id)
    await query.answer("🗑 حذف شد.", show_alert=True)
    await cb_list_config_types(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:ct_xtraf:"))
async def cb_ct_xtraf_start(query: CallbackQuery, state: FSMContext):
    ct_id = int(query.data.split(":")[2])
    await state.update_data(ct_id=ct_id)
    await state.set_state(AdminStoreSG.ct_edit_xtraf_price)
    await safe_edit_message(
        query,
        text="➕ تعرفهٔ <b>خرید ترافیک اضافه به ازای هر گیگابایت (تومان)</b> برای این نوع کانفیگ را وارد کنید (<code>0</code> = غیرفعال):",
        reply_markup=_back_to_admin_kb(f"adm:ct_view:{ct_id}"),
    )
    await query.answer()


@router.message(AdminStoreSG.ct_edit_xtraf_price)
async def msg_ct_xtraf_price(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (
        (message.text or "")
        .strip()
        .replace(",", "")
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if not raw.isdigit():
        await message.answer("⚠️ عدد صحیح غیرمنفی وارد کنید.")
        return
    data = await state.get_data()
    ct_id = int(data["ct_id"])
    price = int(raw)
    await state.clear()
    async with db_manager.session() as session:
        await ConfigTypeRepository(session).update(
            ct_id, allow_extra_traffic=(price > 0), extra_traffic_price_per_gb=price
        )
    await message.answer(
        "✅ تعرفهٔ ترافیک اضافه ذخیره شد.", reply_markup=_back_to_admin_kb(f"adm:ct_view:{ct_id}")
    )


@router.callback_query(F.data.startswith("adm:ct_chpanel:"))
async def cb_ct_change_panel(query: CallbackQuery, db_manager: DatabaseManager):
    ct_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        panels = await PanelServerRepository(session).list_all(active_only=True)
    rows = []
    for p in panels:
        reg = format_region_label(p.region_code, p.region_flag, p.region_name)
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"\u200f🖥 {p.name}" + (f" ({reg})" if reg else ""),
                    callback_data=f"adm:ct_setp:{ct_id}:{p.id}",
                )
            ]
        )
    rows.append(
        [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"adm:ct_view:{ct_id}")]
    )
    await safe_edit_message(
        query,
        text="🖥 پنل جدید برای این نوع کانفیگ را انتخاب کنید:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:ct_setp:"))
async def cb_ct_set_panel(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    parts = query.data.split(":")
    ct_id, pid = int(parts[2]), int(parts[3])
    async with db_manager.session() as session:
        await ConfigTypeRepository(session).update(ct_id, panel_id=pid)
    await query.answer("✅ پنل تغییر کرد.")
    query.data = f"adm:ct_view:{ct_id}"
    await cb_ct_view(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:ct_ib:"))
async def cb_ct_inbounds(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    panel_client: PanelClient,
    panel_manager: PanelManager | None = None,
):
    ct_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
    if not ct:
        await query.answer("⚠️ یافت نشد.", show_alert=True)
        return
    try:
        adapter = (
            await panel_manager.get_adapter(ct.panel_id)
            if panel_manager is not None
            else await panel_client.get_adapter()
        )
        inbounds = await adapter.list_inbounds()
    except Exception:
        await query.answer(texts_fa.PANEL_COMMUNICATION_ERROR, show_alert=True)
        return

    selected = {i.inbound_id for i in ct.inbounds}
    buttons = []
    for ib in inbounds:
        icon = "🟢" if ib.id in selected else "⬜"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"{icon} #{ib.id} | {ib.remark or 'inbound'} ({ib.protocol}:{ib.port})",
                    callback_data=f"adm:ct_ib_tog:{ct_id}:{ib.id}",
                )
            ]
        )
    buttons.append(
        [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"adm:ct_view:{ct_id}")]
    )
    await safe_edit_message(
        query,
        text=f"🔌 <b>اینباندهای متعلق به «{ct.name}»:</b>\nروی هر اینباند بزنید تا متصل/قطع شود:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:ct_ib_tog:"))
async def cb_ct_inbound_toggle(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    panel_client: PanelClient,
    panel_manager: PanelManager | None = None,
):
    parts = query.data.split(":")
    ct_id, ib_id = int(parts[2]), int(parts[3])
    async with db_manager.session() as session:
        await ConfigTypeRepository(session).toggle_inbound(ct_id, ib_id)
    query.data = f"adm:ct_ib:{ct_id}"
    await cb_ct_inbounds(query, db_manager, panel_client, panel_manager)


@router.callback_query(F.data.startswith("adm:ct_edit_fin:"))
async def cb_ct_edit_fin_start(query: CallbackQuery, state: FSMContext):
    ct_id = int(query.data.split(":")[2])
    await state.set_state(AdminStoreSG.ct_edit_fin_price)
    await state.update_data(ct_id=ct_id)
    await safe_edit_message(
        query,
        text="💵 قیمت جدید فروش <b>هر گیگابایت (تومان)</b> را وارد کنید (<code>0</code> = غیرفعال کردن فروش گیگی):",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.ct_edit_fin_price)
async def msg_ct_edit_fin_price(message: Message, state: FSMContext):
    raw = (message.text or "").strip().replace(",", "")
    if not raw.isdigit():
        await message.answer("⚠️ عدد صحیح وارد کنید.")
        return
    await state.update_data(new_price_gb=int(raw))
    await state.set_state(AdminStoreSG.ct_edit_fin_cost)
    await message.answer(
        "📉 هزینه جدید دیتاسنتر <b>هر گیگابایت (تومان)</b> را وارد کنید (<code>0</code> = رایگان):"
    )


@router.message(AdminStoreSG.ct_edit_fin_cost)
async def msg_ct_edit_fin_cost(message: Message, state: FSMContext):
    raw = (message.text or "").strip().replace(",", "")
    if not raw.isdigit():
        await message.answer("⚠️ عدد صحیح وارد کنید.")
        return
    await state.update_data(new_cost_gb=int(raw))
    await state.set_state(AdminStoreSG.ct_edit_fin_cleanup)
    await message.answer("🗑 تعداد روز ماندگاری پس از اتمام حجم/زمان تا پاک‌شدن خودکار از پنل:")


@router.message(AdminStoreSG.ct_edit_fin_cleanup)
async def msg_ct_edit_fin_cleanup(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("⚠️ عدد صحیح وارد کنید.")
        return
    data = await state.get_data()
    await state.clear()
    ct_id = int(data["ct_id"])
    price_gb = int(data["new_price_gb"])
    async with db_manager.session() as session:
        await ConfigTypeRepository(session).update(
            ct_id,
            price_per_gb=price_gb,
            allow_custom_gb=price_gb > 0,
            cost_per_gb=int(data["new_cost_gb"]),
            auto_delete_days=int(raw),
        )
    await message.answer(
        "✅ تنظیمات مالی و پاکسازی خودکار این نوع کانفیگ ذخیره شد.",
        reply_markup=_back_to_admin_kb(f"adm:ct_view:{ct_id}"),
    )


@router.callback_query(F.data.startswith("adm:ct_pkgs:"))
async def cb_ct_packages_list(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    ct_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
        pkgs = await PackageRepository(session).list_for_config_type(ct_id, active_only=False)
    if not ct:
        await query.answer("⚠️ یافت نشد.", show_alert=True)
        return

    buttons = []
    for p in pkgs:
        icon = "🟢" if p.is_active else "⚫"
        vol_txt = format_vol_short(p.volume_gb, lang="fa")
        lim_txt = f"{to_persian_digits(p.limit_ip)} کاربره" if p.limit_ip > 0 else "نامحدود کاربر"
        days_txt = f"{to_persian_digits(p.duration_days)} روز"
        price_txt = f"{to_persian_digits(f'{p.price_toman:,}')} ت"
        meta = rtl_join([vol_txt, lim_txt, days_txt], lang="fa", sep=" • ")
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"\u200f{icon} {p.name} ({meta}) — {price_txt}",
                    callback_data=f"adm:pkg_view:{p.id}",
                )
            ]
        )
    buttons.append(
        [InlineKeyboardButton(text="➕ افزودن بسته جدید", callback_data=f"adm:pkg_add:{ct_id}")]
    )
    buttons.append(
        [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"adm:ct_view:{ct_id}")]
    )
    dyn_note = (
        f"\n✏️ فروش گیگی داینامیک کنار بسته‌ها: <b>فعال ({ct.price_per_gb:,} تومان/گیگ)</b>"
        if (ct.allow_custom_gb and ct.price_per_gb > 0)
        else "\n✏️ فروش گیگی داینامیک کنار بسته‌ها: <b>غیرفعال</b> (از بخش «هزینه / حذف خودکار» فعال کنید)"
    )
    await safe_edit_message(
        query,
        text=(
            f"📦 <b>بسته‌های «{ct.name}»:</b>{dyn_note}\n\n"
            "روی هر بسته کلیک کنید تا اطلاعات کامل آن نمایش داده شود و بتوانید آن را ویرایش یا حذف کنید:"
        ),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await query.answer()


async def _render_pkg_view(
    target: CallbackQuery | Message, pkg_id: int, db_manager: DatabaseManager
) -> bool:
    async with db_manager.session() as session:
        pkg = await PackageRepository(session).get_by_id(pkg_id)
        if not pkg:
            return False
        ct = await ConfigTypeRepository(session).get_by_id(pkg.config_type_id)

    ct_name = ct.name if ct else f"#{pkg.config_type_id}"
    vol_txt = format_vol_short(pkg.volume_gb, lang="fa")
    lim_txt = (
        f"{to_persian_digits(pkg.limit_ip)} کاربر هم‌زمان" if pkg.limit_ip > 0 else "نامحدود (۰)"
    )
    st_txt = "🟢 فعال" if pkg.is_active else "⚫ غیرفعال"
    dur_txt = (
        "♾ بدون محدودیت زمانی"
        if pkg.duration_days <= 0
        else f"{to_persian_digits(pkg.duration_days)} روز"
    )
    fu_txt = (
        f"🟢 بله (سقف فرمالیته {vol_txt} | ریست پس از {pkg.fair_use_reset_days} روز)"
        if pkg.is_fair_use_unlimited
        else "خیر (بسته حجمی عادی)"
    )
    xt_txt = (
        f"🟢 فعال ({pkg.extra_traffic_price_per_gb:,} ت/گیگ)"
        if pkg.allow_extra_traffic
        else "⚫ غیرفعال"
    )
    text = (
        f"📦 <b>اطلاعات بسته: {pkg.name}</b>\n\n"
        f"🧩 نوع کانفیگ: <b>{ct_name}</b>\n"
        f"📊 وضعیت: <b>{st_txt}</b>\n"
        f"💾 حجم: <b>{vol_txt}</b>\n"
        f"⏳ مدت اعتبار: <b>{dur_txt}</b>\n"
        f"👥 محدودیت کاربر: <b>{lim_txt}</b>\n"
        f"💵 قیمت: <b>{to_persian_digits(f'{pkg.price_toman:,}')} تومان</b>\n"
        f"♾ نوع نامحدود (منصفانه): <b>{fu_txt}</b>\n"
        f"➕ خرید ترافیک اضافه: <b>{xt_txt}</b>\n\n"
        "برای تغییر هر فیلد روی دکمهٔ مربوطه کلیک کنید:"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✏️ تغییر نام", callback_data=f"adm:pkg_edit:{pkg.id}:name"
                ),
                InlineKeyboardButton(
                    text="💾 تغییر حجم", callback_data=f"adm:pkg_edit:{pkg.id}:vol"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⏳ تغییر مدت (0=نامحدود)", callback_data=f"adm:pkg_edit:{pkg.id}:days"
                ),
                InlineKeyboardButton(
                    text="👥 تغییر تعداد کاربر", callback_data=f"adm:pkg_edit:{pkg.id}:limit_ip"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="💵 تغییر قیمت (تومان)", callback_data=f"adm:pkg_edit:{pkg.id}:price"
                ),
                InlineKeyboardButton(
                    text=f"♾ نامحدود: {'بله' if pkg.is_fair_use_unlimited else 'خیر'}",
                    callback_data=f"adm:pkg_fu_tog:{pkg.id}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text=f"📅 بازه ریست منصفانه ({pkg.fair_use_reset_days} روز)",
                    callback_data=f"adm:pkg_edit:{pkg.id}:fu_days",
                ),
                InlineKeyboardButton(
                    text=f"➕ ترافیک اضافه: {'فعال' if pkg.allow_extra_traffic else 'خاموش'}",
                    callback_data=f"adm:pkg_xt_tog:{pkg.id}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="💵 تعرفه هر گیگ ترافیک اضافه",
                    callback_data=f"adm:pkg_edit:{pkg.id}:xt_price",
                )
            ],
            [
                InlineKeyboardButton(
                    text="⏸ غیرفعال کردن" if pkg.is_active else "▶️ فعال کردن",
                    callback_data=f"adm:pkg_tog:{pkg.id}",
                ),
                InlineKeyboardButton(text="🗑 حذف بسته", callback_data=f"adm:pkg_del_ask:{pkg.id}"),
            ],
            [
                InlineKeyboardButton(
                    text=texts_fa.BTN_BACK, callback_data=f"adm:ct_pkgs:{pkg.config_type_id}"
                )
            ],
        ]
    )
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=text, reply_markup=kb)
    else:
        await target.answer(text=text, reply_markup=kb, parse_mode="HTML")
    return True


@router.callback_query(F.data.startswith("adm:pkg_view:"))
async def cb_pkg_view(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    pkg_id = int(query.data.split(":")[2])
    ok = await _render_pkg_view(query, pkg_id, db_manager)
    if not ok:
        await query.answer("⚠️ بسته یافت نشد.", show_alert=True)
        return
    await query.answer()


@router.callback_query(F.data.startswith("adm:pkg_tog:"))
async def cb_pkg_toggle(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    pkg_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await PackageRepository(session).toggle_active(pkg_id)
    await _render_pkg_view(query, pkg_id, db_manager)
    await query.answer("✅ وضعیت بسته تغییر کرد.")


@router.callback_query(F.data.startswith("adm:pkg_fu_tog:"))
async def cb_pkg_fair_use_toggle(query: CallbackQuery, db_manager: DatabaseManager):
    pkg_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        repo = PackageRepository(session)
        pkg = await repo.get_by_id(pkg_id)
        if not pkg:
            await query.answer("بسته یافت نشد.", show_alert=True)
            return
        await repo.update(pkg_id, is_fair_use_unlimited=not pkg.is_fair_use_unlimited)
    await _render_pkg_view(query, pkg_id, db_manager)
    await query.answer("✅ حالت نامحدود منصفانه تغییر کرد.")


@router.callback_query(F.data.startswith("adm:pkg_xt_tog:"))
async def cb_pkg_extra_traffic_toggle(query: CallbackQuery, db_manager: DatabaseManager):
    pkg_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        repo = PackageRepository(session)
        pkg = await repo.get_by_id(pkg_id)
        if not pkg:
            await query.answer("بسته یافت نشد.", show_alert=True)
            return
        await repo.update(pkg_id, allow_extra_traffic=not pkg.allow_extra_traffic)
    await _render_pkg_view(query, pkg_id, db_manager)
    await query.answer("✅ قابلیت خرید ترافیک اضافه تغییر کرد.")


_PKG_EDIT_PROMPTS = {
    "name": "✏️ نام جدید بسته را وارد کنید:",
    "vol": "💾 حجم جدید بسته به گیگابایت را وارد کنید (<code>0</code> = نامحدود):",
    "days": "⏳ مدت اعتبار جدید بسته به روز را وارد کنید (<code>0</code> = بدون محدودیت زمانی):",
    "limit_ip": "👥 محدودیت کاربر هم‌زمان جدید را وارد کنید (<code>0</code> = نامحدود):",
    "price": "💵 قیمت جدید بسته به تومان را وارد کنید (مثلاً <code>250000</code>):",
    "fu_days": "📅 بازهٔ زمانی ریست خودکار/مجاز برای بسته نامحدود چند روز باشد؟ (مثلاً <code>14</code>):",
    "xt_price": "➕ قیمت هر گیگابایت ترافیک اضافه (تومان) برای این بسته چقدر باشد؟ (<code>0</code> = استفاده از تعرفه نوع کانفیگ):",
}


@router.callback_query(F.data.startswith("adm:pkg_edit:"))
async def cb_pkg_edit_start(query: CallbackQuery, state: FSMContext):
    parts = query.data.split(":")
    pkg_id, field = int(parts[2]), parts[3]
    prompt = _PKG_EDIT_PROMPTS.get(field)
    if not prompt:
        await query.answer("⚠️ فیلد نامعتبر است.", show_alert=True)
        return
    await state.set_state(AdminStoreSG.pkg_edit_val)
    await state.update_data(edit_pkg_id=pkg_id, edit_pkg_field=field)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data=f"adm:pkg_view:{pkg_id}")]
        ]
    )
    await safe_edit_message(query, text=prompt, reply_markup=kb)
    await query.answer()


@router.message(AdminStoreSG.pkg_edit_val)
async def msg_pkg_edit_val(message: Message, state: FSMContext, db_manager: DatabaseManager):
    data = await state.get_data()
    pkg_id = int(data["edit_pkg_id"])
    field = str(data["edit_pkg_field"])
    raw = (
        (message.text or "")
        .strip()
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    kwargs: dict = {}
    if field == "name":
        if len(raw) < 2:
            await message.answer("⚠️ نام بسته باید حداقل ۲ کاراکتر باشد.")
            return
        kwargs["name"] = (message.text or "").strip()
    elif field == "vol":
        try:
            v = float(raw)
            if v < 0:
                raise ValueError()
        except ValueError:
            await message.answer("⚠️ عدد نامنفی وارد کنید (0 = نامحدود).")
            return
        kwargs["volume_gb"] = v
    elif field == "days":
        if not raw.isdigit():
            await message.answer("⚠️ عدد صحیح غیرمنفی وارد کنید (0 = بدون محدودیت زمانی).")
            return
        kwargs["duration_days"] = int(raw)
    elif field == "fu_days":
        if not raw.isdigit() or int(raw) <= 0:
            await message.answer("⚠️ عدد صحیح مثبت وارد کنید (مثلاً 14).")
            return
        kwargs["fair_use_reset_days"] = int(raw)
    elif field == "xt_price":
        clean = raw.replace(",", "")
        if not clean.isdigit():
            await message.answer("⚠️ مبلغ صحیح به تومان وارد کنید.")
            return
        p_val = int(clean)
        kwargs["extra_traffic_price_per_gb"] = p_val
        if p_val > 0:
            kwargs["allow_extra_traffic"] = True
    elif field == "limit_ip":
        if not raw.isdigit():
            await message.answer("⚠️ عدد صحیح غیرمنفی وارد کنید.")
            return
        kwargs["limit_ip"] = int(raw)
    elif field == "price":
        clean = raw.replace(",", "")
        if not clean.isdigit():
            await message.answer("⚠️ مبلغ صحیح به تومان وارد کنید.")
            return
        kwargs["price_toman"] = int(clean)

    await state.clear()
    async with db_manager.session() as session:
        await PackageRepository(session).update(pkg_id, **kwargs)
    await message.answer("✅ تغییر ذخیره شد.")
    await _render_pkg_view(message, pkg_id, db_manager)


@router.callback_query(F.data.startswith("adm:pkg_del_ask:"))
async def cb_pkg_delete_ask(query: CallbackQuery, db_manager: DatabaseManager):
    pkg_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        pkg = await PackageRepository(session).get_by_id(pkg_id)
    if not pkg:
        await query.answer("⚠️ بسته یافت نشد.", show_alert=True)
        return
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ بله، حذف شود",
                    callback_data=f"adm:pkg_del_ok:{pkg.id}:{pkg.config_type_id}",
                ),
                InlineKeyboardButton(
                    text=texts_fa.BTN_CANCEL, callback_data=f"adm:pkg_view:{pkg.id}"
                ),
            ]
        ]
    )
    await safe_edit_message(
        query,
        text=f"⚠️ آیا مطمئن هستید می‌خواهید بسته <b>«{pkg.name}»</b> را حذف کنید؟",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:pkg_del_ok:"))
async def cb_pkg_delete_ok(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    parts = query.data.split(":")
    pkg_id, ct_id = int(parts[2]), int(parts[3])
    async with db_manager.session() as session:
        await PackageRepository(session).delete(pkg_id)
    await query.answer("🗑 بسته حذف شد.")
    query.data = f"adm:ct_pkgs:{ct_id}"
    await cb_ct_packages_list(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:pkg_add:"))
async def cb_pkg_add_start(query: CallbackQuery, state: FSMContext):
    ct_id = int(query.data.split(":")[2])
    await state.set_state(AdminStoreSG.pkg_add_name)
    await state.update_data(ct_id=ct_id)
    await safe_edit_message(
        query,
        text="📦 نام بسته را وارد کنید (مثلاً: <code>نامحدود یک‌کاربره</code> یا <code>۵۰ گیگ ماهانه</code>):",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.pkg_add_name)
async def msg_pkg_name(message: Message, state: FSMContext):
    await state.update_data(pkg_name=(message.text or "").strip())
    await state.set_state(AdminStoreSG.pkg_add_vol)
    await message.answer(
        "📦 حجم بسته به GB را وارد کنید (برای <b>حجم نامحدود</b> عدد <code>0</code> بزنید):",
        parse_mode="HTML",
    )


@router.message(AdminStoreSG.pkg_add_vol)
async def msg_pkg_vol(message: Message, state: FSMContext):
    try:
        v = float((message.text or "").strip())
        if v < 0:
            raise ValueError()
    except ValueError:
        await message.answer("⚠️ عدد نامنفی وارد کنید (0 = نامحدود).")
        return
    await state.update_data(pkg_vol=v)
    await state.set_state(AdminStoreSG.pkg_add_days)
    await message.answer(
        "⏳ مدت اعتبار بسته چند روز باشد؟ (مثلاً <code>30</code> یا <code>0</code> برای <b>بدون محدودیت زمانی</b>):",
        parse_mode="HTML",
    )


@router.message(AdminStoreSG.pkg_add_days)
async def msg_pkg_days(message: Message, state: FSMContext):
    raw = (
        (message.text or "")
        .strip()
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if not raw.isdigit():
        await message.answer("⚠️ عدد صحیح غیرمنفی وارد کنید (0 = بدون محدودیت زمانی).")
        return
    await state.update_data(pkg_days=int(raw))
    await state.set_state(AdminStoreSG.pkg_add_limit_ip)
    await message.answer(
        "👥 محدودیت کاربر هم‌زمان (`limitIp`) چند کاربر باشد؟ (مثلاً <code>1</code> یا <code>2</code>؛ <code>0</code> = نامحدود):"
    )


@router.message(AdminStoreSG.pkg_add_limit_ip)
async def msg_pkg_limit_ip(message: Message, state: FSMContext):
    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("⚠️ عدد صحیح وارد کنید.")
        return
    await state.update_data(pkg_limit_ip=int(raw))
    await state.set_state(AdminStoreSG.pkg_add_price)
    await message.answer(
        "💵 قیمت بسته را به <b>تومان</b> وارد کنید (مثلاً <code>200000</code>):", parse_mode="HTML"
    )


@router.message(AdminStoreSG.pkg_add_price)
async def msg_pkg_price(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (message.text or "").strip().replace(",", "")
    if not raw.isdigit() or int(raw) < 0:
        await message.answer("⚠️ مبلغ صحیح به تومان وارد کنید.")
        return
    data = await state.get_data()
    await state.clear()
    ct_id = int(data["ct_id"])

    async with db_manager.session() as session:
        pkg = await PackageRepository(session).create(
            config_type_id=ct_id,
            name=data["pkg_name"],
            volume_gb=float(data["pkg_vol"]),
            duration_days=int(data["pkg_days"]),
            limit_ip=int(data["pkg_limit_ip"]),
            price_toman=int(raw),
        )
    await message.answer(
        f"✅ بسته <b>{pkg.name}</b> با قیمت <b>{pkg.price_toman:,} تومان</b> اضافه شد!",
        reply_markup=_back_to_admin_kb(f"adm:ct_pkgs:{ct_id}"),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("adm:ct_test:"))
async def cb_ct_test_settings(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    ct_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        repo = ConfigTypeRepository(session)
        ct = await repo.get_by_id(ct_id)
        if not ct:
            await query.answer("⚠️ یافت نشد.", show_alert=True)
            return
        test_ibs = repo.get_effective_test_inbound_ids(ct)

    st = "🟢 فعال" if ct.test_enabled else "⚫ غیرفعال"
    custom_sub = (
        f"{len(ct.test_inbounds)} اینباند انتخاب‌شده"
        if ct.test_inbounds
        else f"همهٔ {len(test_ibs)} اینباندِ این نوع"
    )
    text = (
        f"🧪 <b>تنظیمات اکانت تست برای «{ct.name}»</b>\n\n"
        f"📊 وضعیت: <b>{st}</b>\n"
        f"📦 حجم تست: <b>{ct.test_volume_gb:g} GB</b>\n"
        f"⏳ مدت اعتبار: <b>{ct.test_duration_hours} ساعت</b>\n"
        f"👥 محدودیت کاربر: <b>{ct.test_limit_ip}</b>\n"
        f"🗑 حذف خودکار بعد اتمام: <b>{ct.test_cleanup_days} روز</b>\n"
        f"🔌 اینباندهای تست (زیرمجموعه {ct.name}): <b>{custom_sub}</b>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⏸ غیرفعال کردن تست" if ct.test_enabled else "▶️ فعال کردن تست",
                    callback_data=f"adm:ct_test_tog:{ct_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔌 انتخاب اینباندهای تست (زیرمجموعه)",
                    callback_data=f"adm:ct_test_ib:{ct_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="✏️ ویرایش حجم، ساعت، کاربر و پاکسازی تست",
                    callback_data=f"adm:ct_test_edit:{ct_id}",
                )
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"adm:ct_view:{ct_id}")],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("adm:ct_test_tog:"))
async def cb_ct_test_tog(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    ct_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        repo = ConfigTypeRepository(session)
        ct = await repo.get_by_id(ct_id)
        if ct:
            await repo.update(ct_id, test_enabled=not ct.test_enabled)
    query.data = f"adm:ct_test:{ct_id}"
    await cb_ct_test_settings(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:ct_test_ib:"))
async def cb_ct_test_inbounds(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    panel_client: PanelClient,
    panel_manager: PanelManager | None = None,
):
    ct_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
    if not ct:
        await query.answer("⚠️ یافت نشد.", show_alert=True)
        return

    try:
        adapter = (
            await panel_manager.get_adapter(ct.panel_id)
            if panel_manager is not None
            else await panel_client.get_adapter()
        )
        all_ibs = {ib.id: ib for ib in await adapter.list_inbounds()}
    except Exception:
        await query.answer(texts_fa.PANEL_COMMUNICATION_ERROR, show_alert=True)
        return

    parent_ids = [i.inbound_id for i in ct.inbounds]
    if not parent_ids:
        await query.answer("⚠️ ابتدا برای خود این نوع کانفیگ اینباند انتخاب کنید!", show_alert=True)
        return

    selected_test = {t.inbound_id for t in ct.test_inbounds}
    buttons = []
    for ib_id in parent_ids:
        ib = all_ibs.get(ib_id)
        label_info = f"{ib.remark} ({ib.protocol}:{ib.port})" if ib else f"Inbound #{ib_id}"
        icon = "🟢" if ib_id in selected_test else "⬜"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"{icon} #{ib_id} | {label_info}",
                    callback_data=f"adm:ct_test_ib_tog:{ct_id}:{ib_id}",
                )
            ]
        )
    buttons.append(
        [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"adm:ct_test:{ct_id}")]
    )
    await safe_edit_message(
        query,
        text=(
            f"🔌 <b>اینباندهای تست برای «{ct.name}»</b> (صرفاً از زیرمجموعهٔ اینباندهای همین بخش):\n"
            "اگر هیچ‌کدام تیک نخورند، به‌طور خودکار همهٔ اینباندهای بخش استفاده می‌شوند:"
        ),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:ct_test_ib_tog:"))
async def cb_ct_test_inbound_toggle(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    panel_client: PanelClient,
    panel_manager: PanelManager | None = None,
):
    parts = query.data.split(":")
    ct_id, ib_id = int(parts[2]), int(parts[3])
    async with db_manager.session() as session:
        await ConfigTypeRepository(session).toggle_test_inbound(ct_id, ib_id)
    query.data = f"adm:ct_test_ib:{ct_id}"
    await cb_ct_test_inbounds(query, db_manager, panel_client, panel_manager)


@router.callback_query(F.data.startswith("adm:ct_test_edit:"))
async def cb_ct_test_edit_start(query: CallbackQuery, state: FSMContext):
    ct_id = int(query.data.split(":")[2])
    await state.set_state(AdminStoreSG.ct_test_vol)
    await state.update_data(ct_id=ct_id)
    await safe_edit_message(
        query,
        text="📦 حجم تست (به گیگابایت، مثلاً <code>0.5</code> یا <code>1</code>) را وارد کنید:",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.ct_test_vol)
async def msg_ct_test_vol(message: Message, state: FSMContext):
    try:
        v = float((message.text or "").strip())
        if v <= 0:
            raise ValueError()
    except ValueError:
        await message.answer("⚠️ عدد مثبت وارد کنید.")
        return
    await state.update_data(t_vol=v)
    await state.set_state(AdminStoreSG.ct_test_hours)
    await message.answer(
        "⏳ مدت زمان تست به <b>ساعت</b> (مثلاً <code>24</code> یا <code>12</code>):",
        parse_mode="HTML",
    )


@router.message(AdminStoreSG.ct_test_hours)
async def msg_ct_test_hours(message: Message, state: FSMContext):
    raw = (message.text or "").strip()
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ عدد صحیح مثبت (ساعت) وارد کنید.")
        return
    await state.update_data(t_hours=int(raw))
    await state.set_state(AdminStoreSG.ct_test_limit_ip)
    await message.answer("👥 محدودیت کاربر هم‌زمان تست (مثلاً <code>1</code>):")


@router.message(AdminStoreSG.ct_test_limit_ip)
async def msg_ct_test_limit(message: Message, state: FSMContext):
    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("⚠️ عدد صحیح وارد کنید.")
        return
    await state.update_data(t_limit=int(raw))
    await state.set_state(AdminStoreSG.ct_test_cleanup)
    await message.answer(
        "🗑 چند روز پس از اتمام زمان/حجم تست، اکانت تست از پنل پاک شود؟ (مثلاً <code>1</code>):"
    )


@router.message(AdminStoreSG.ct_test_cleanup)
async def msg_ct_test_cleanup(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("⚠️ عدد صحیح غیرمنفی وارد کنید.")
        return
    data = await state.get_data()
    await state.clear()
    ct_id = int(data["ct_id"])
    async with db_manager.session() as session:
        await ConfigTypeRepository(session).update(
            ct_id,
            test_volume_gb=float(data["t_vol"]),
            test_duration_hours=int(data["t_hours"]),
            test_limit_ip=int(data["t_limit"]),
            test_cleanup_days=int(raw),
        )
    await message.answer(
        "✅ تنظیمات تست این نوع کانفیگ ذخیره شد.",
        reply_markup=_back_to_admin_kb(f"adm:ct_test:{ct_id}"),
    )


@router.callback_query(F.data == "adm:users_filter")
async def cb_admin_users_filter(query: CallbackQuery, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        cts = await ConfigTypeRepository(session).list_all()

    buttons = [
        [
            InlineKeyboardButton(text="👥 همهٔ کاربران", callback_data="nav:users_flt:all:1"),
            InlineKeyboardButton(text="🧪 کاربران تست", callback_data="nav:users_flt:test:1"),
        ]
    ]
    for ct in cts:
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"🔹 کاربران {ct.name}", callback_data=f"nav:users_flt:ct_{ct.id}:1"
                )
            ]
        )
    buttons.append(
        [
            InlineKeyboardButton(text="🔍 جستجوی کاربر", callback_data="user_search:start"),
            InlineKeyboardButton(text="🚫 کاربران بن‌شده (آن‌بن)", callback_data="adm:banned_users"),
        ]
    )
    buttons.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin_panel"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query,
        text="👥 <b>مدیریت کاربران:</b>\nدسته‌بندی مورد نظر را انتخاب کنید:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await query.answer()


@router.callback_query(F.data == "adm:broadcast")
async def cb_broadcast_prompt(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        ids = await CustomerRepository(session).list_all_ids()
    await state.set_state(AdminStoreSG.broadcast_msg)
    await safe_edit_message(
        query,
        text=(
            f"📢 <b>ارسال پیام همگانی</b> (مخاطبان ثبت‌شده: <b>{len(ids)} نفر</b>)\n\n"
            "پیام متنی، عکس یا هر پست دلخواه را ارسال کنید تا برای تمام کاربران ربات فرستاده شود:"
        ),
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.broadcast_msg)
async def msg_execute_broadcast(message: Message, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        user_ids = await CustomerRepository(session).list_all_ids()

    status_msg = await message.answer(f"⏳ در حال ارسال به {len(user_ids)} کاربر...")
    sent_ok = 0
    failed = 0
    for uid in user_ids:
        try:
            await message.bot.copy_message(
                chat_id=uid,
                from_chat_id=message.chat.id,
                message_id=message.message_id,
            )
            sent_ok += 1
            await asyncio.sleep(0.05)
        except Exception:
            failed += 1

    await status_msg.edit_text(
        f"✅ <b>ارسال پیام همگانی به پایان رسید!</b>\n\n"
        f"🟢 ارسال موفق: <b>{sent_ok}</b>\n"
        f"🔴 ناموفق (بلاک/حذف): <b>{failed}</b>",
        reply_markup=_back_to_admin_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "adm:store_settings")
async def cb_store_settings(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
        req_chs = await RequiredChannelRepository(session).list_all(active_only=False)

    scope_fa = (
        "مستقل به ازای هر نوع کانفیگ"
        if s.test_scope == TestScope.PER_TYPE.value
        else "یکسان برای کل ربات"
    )
    cd_fa = "فقط یک‌بار همیشگی" if s.test_cooldown_days <= 0 else f"هر {s.test_cooldown_days} روز"
    antispam_fa = (
        f"🟢 فعال ({s.anti_spam_max_requests} درخواست / {s.anti_spam_window_seconds} ثانیه | بن {s.anti_spam_ban_seconds} ثانیه)"
        if s.anti_spam_enabled
        else "🔴 غیرفعال"
    )
    fjoin_fa = (
        f"🟢 فعال ({len(req_chs)} کانال/گروه)"
        if s.force_join_enabled
        else f"🔴 غیرفعال ({len(req_chs)} کانال/گروه)"
    )

    text = (
        "⚙️ <b>تنظیمات ربات، پرداخت و تست</b>\n\n"
        f"💳 شماره کارت: <code>{s.card_number or 'تنظیم نشده'}</code> ({s.card_holder_name or '-'})\n"
        f"👥 گروه رسید پرداخت: <code>{s.receipt_channel_id or 'تنظیم نشده'}</code>\n"
        f"💬 ادمین پشتیبانی (تماس با ادمین): {s.support_contacts or 'تنظیم نشده (آیدی ادمین مدیریت مخفی است)'}\n"
        f"📣 عضویت اجباری کانال/گروه: <b>{fjoin_fa}</b>\n"
        f"💱 واحد پول ربات: <b>{CURRENCY_LABELS.get(s.active_currency, s.active_currency)}</b> "
        f"(€1 = {s.eur_rate_toman:,} ت | $1 = {s.usd_rate_toman:,} ت)\n"
        f"🧪 محدودیت تست: <b>{scope_fa}</b> | بازه: <b>{cd_fa}</b>\n"
        f"🛡 ضداسپم: <b>{antispam_fa}</b>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🎛 کنترل قابلیت‌ها (ریجن / تمدید خودکار / کادو / ریست لینک)",
                    callback_data="adm:feature_toggles",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🗂 گروه‌ها و تاپیک‌ها (رسید / بکاپ / پشتیبانی / آموزش)",
                    callback_data="adm:hubs",
                ),
                InlineKeyboardButton(text="💾 بکاپ و بازیابی", callback_data="adm:backups"),
            ],
            [
                InlineKeyboardButton(
                    text="💳 درگاه‌های پرداخت (ایرانی/خارجی)", callback_data="adm:gateways"
                ),
                InlineKeyboardButton(text="📱 اپلیکیشن‌ها و آموزش‌ها", callback_data="adm:apps_menu"),
            ],
            [
                InlineKeyboardButton(text="💳 تنظیم کارت بانکی", callback_data="adm:set_card"),
                InlineKeyboardButton(text="👥 گروه رسیدها", callback_data="adm:set_channel"),
            ],
            [
                InlineKeyboardButton(
                    text="💬 تنظیم ادمین پشتیبانی", callback_data="adm:set_support"
                ),
                InlineKeyboardButton(text="👋 پیام خوش‌آمدگویی", callback_data="adm:set_welcome"),
            ],
            [
                InlineKeyboardButton(text="📣 عضویت اجباری کانال/گروه", callback_data="adm:fjoin"),
                InlineKeyboardButton(
                    text="💱 واحد پول و نرخ ارز", callback_data="adm:currency_rates"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🚫 مدیریت بن / آن‌بن کاربران", callback_data="adm:banned_users"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🧪 محدودیت تست (مستقل/مشترک و دوره)",
                    callback_data="adm:set_test_global",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🛡 تنظیمات ضداسپم و محدودیت درخواست",
                    callback_data="adm:set_antispam",
                )
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin_panel"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "adm:fjoin")
async def cb_force_join_menu(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
        chs = await RequiredChannelRepository(session).list_all(active_only=False)

    st_txt = "🟢 فعال" if s.force_join_enabled else "🔴 غیرفعال"
    scope_txt = (
        "🧪 فقط هنگام دریافت اکانت تست"
        if getattr(s, "force_join_scope", "all") == "test_only"
        else "🌐 کل ربات (اجباری برای همه بخش‌ها)"
    )
    lines = [
        "📣 <b>تنظیمات عضویت اجباری کانال / گروه</b>\n",
        f"📊 وضعیت فعلی: <b>{st_txt}</b>",
        f"🎯 محدوده اعمال: <b>{scope_txt}</b>",
        "<i>کاربران عادی پیش از استفاده باید عضو تمام کانال‌ها/گروه‌های زیر باشند (ادمین‌ها معاف‌اند).</i>",
    ]
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="🔴 غیرفعال کردن عضویت اجباری"
                if s.force_join_enabled
                else "🟢 فعال کردن عضویت اجباری",
                callback_data="adm:fjoin_tog",
            )
        ],
        [
            InlineKeyboardButton(
                text="🎯 تغییر محدوده (کل ربات ⇄ فقط تست)",
                callback_data="adm:fjoin_scope",
            )
        ],
    ]
    if chs:
        lines.append("\n📋 <b>کانال‌ها و گروه‌های ثبت‌شده:</b>")
        for ch in chs:
            u = f" (@{ch.username})" if ch.username else ""
            lines.append(f"• <b>{ch.title}</b>{u} [<code>{ch.chat_id}</code>]")
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"🗑 حذف {ch.title}", callback_data=f"adm:fjoin_del:{ch.id}"
                    )
                ]
            )
    rows.append(
        [InlineKeyboardButton(text="➕ افزودن کانال / گروه", callback_data="adm:fjoin_add")]
    )
    rows.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:store_settings"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query, text="\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await query.answer()


@router.callback_query(F.data == "adm:fjoin_tog")
async def cb_force_join_toggle(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    async with db_manager.session() as session:
        repo = BotSettingsRepository(session)
        s = await repo.get()
        await repo.update(force_join_enabled=not s.force_join_enabled)
    await cb_force_join_menu(query, state, db_manager)


@router.callback_query(F.data == "adm:fjoin_scope")
async def cb_force_join_scope_toggle(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    async with db_manager.session() as session:
        repo = BotSettingsRepository(session)
        s = await repo.get()
        cur = getattr(s, "force_join_scope", "all") or "all"
        nxt = "test_only" if cur == "all" else "all"
        await repo.update(force_join_scope=nxt)
    await cb_force_join_menu(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:fjoin_del:"))
async def cb_force_join_del(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    row_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await RequiredChannelRepository(session).delete(row_id)
    await query.answer("🗑 کانال/گروه حذف شد.")
    await cb_force_join_menu(query, state, db_manager)


@router.callback_query(F.data == "adm:fjoin_add")
async def cb_force_join_add_start(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.fjoin_add_chat)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:fjoin")]
        ]
    )
    await safe_edit_message(
        query,
        text=(
            "➕ <b>افزودن کانال یا گروه برای عضویت اجباری</b>\n\n"
            "آیدی (<code>@ChannelUsername</code>)، آیدی عددی (<code>-100...</code>) یا یک پیام فورواردشده از کانال/گروه را ارسال کنید:\n\n"
            "<i>⚠️ ربات ابتدا بررسی می‌کند که خودش در کانال ادمین (یا در گروه عضو) باشد؛ اگر عضو نباشد خطا می‌دهد تا اول عضو کنید.</i>"
        ),
        reply_markup=kb,
    )
    await query.answer()


@router.message(AdminStoreSG.fjoin_add_chat)
async def msg_force_join_add_chat(message: Message, state: FSMContext, db_manager: DatabaseManager):
    chat_ident: int | str | None = None
    if message.forward_from_chat:
        chat_ident = message.forward_from_chat.id
    elif message.text:
        chat_ident = parse_chat_identifier(message.text)

    if chat_ident is None:
        await message.answer(
            "⚠️ شناسه معتبر نیست! لطفاً <code>@username</code>، آیدی عددی <code>-100...</code> یا پیام فورواردشده ارسال کنید.",
            parse_mode="HTML",
        )
        return

    ok, info, err = await verify_bot_in_chat(message.bot, chat_ident)
    if not ok or not info:
        await message.answer(err, parse_mode="HTML")
        return

    await state.clear()
    async with db_manager.session() as session:
        await RequiredChannelRepository(session).upsert(
            chat_id=info["chat_id"],
            title=info["title"],
            username=info["username"],
            invite_link=info["invite_link"],
        )
    await message.answer(
        f"✅ کانال/گروه <b>{info['title']}</b> (<code>{info['chat_id']}</code>) تأیید و به لیست عضویت اجباری اضافه شد!",
        reply_markup=_back_to_admin_kb("adm:fjoin"),
        parse_mode="HTML",
    )


_ANTISPAM_STATE_FIELDS = {
    AdminStoreSG.antispam_max.state: ("anti_spam_max_requests", 3, 200),
    AdminStoreSG.antispam_window.state: ("anti_spam_window_seconds", 2, 300),
    AdminStoreSG.antispam_ban.state: ("anti_spam_ban_seconds", 5, 86400),
}

_ANTISPAM_EDIT_PROMPTS = {
    "max": (
        AdminStoreSG.antispam_max,
        "🔢 حداکثر تعداد درخواست مجاز در بازه را وارد کنید (بین ۳ تا ۲۰۰، مثلاً <code>15</code>):",
    ),
    "window": (
        AdminStoreSG.antispam_window,
        "⏱ بازه زمانی سنجش اسپم را به ثانیه وارد کنید (بین ۲ تا ۳۰۰، مثلاً <code>10</code>):",
    ),
    "ban": (
        AdminStoreSG.antispam_ban,
        "⏳ مدت محدودیت موقت کاربر متخلف را به ثانیه وارد کنید (بین ۵ تا ۸۶۴۰۰، مثلاً <code>60</code>):",
    ),
}


def _build_antispam_view(s) -> tuple[str, InlineKeyboardMarkup]:
    status_fa = "🟢 فعال" if s.anti_spam_enabled else "🔴 غیرفعال"
    toggle_label = "🔴 غیرفعال کردن ضداسپم" if s.anti_spam_enabled else "🟢 فعال کردن ضداسپم"
    text = (
        "🛡 <b>تنظیمات محافظت ضداسپم (آنتی‌اسپم)</b>\n\n"
        f"🔹 وضعیت فعلی: <b>{status_fa}</b>\n"
        f"🔹 سقف درخواست مجاز: <b>{s.anti_spam_max_requests}</b> درخواست\n"
        f"🔹 بازه زمانی سنجش: <b>{s.anti_spam_window_seconds}</b> ثانیه\n"
        f"🔹 مدت مسدودسازی موقت: <b>{s.anti_spam_ban_seconds}</b> ثانیه\n\n"
        "<i>در صورت فعال بودن، کاربرانی که درخواست‌های پیاپی و رگباری ارسال کنند موقتاً مسدود می‌شوند (ادمین اصلی معاف است).</i>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=toggle_label, callback_data="adm:antispam_tog")],
            [
                InlineKeyboardButton(
                    text="🔢 تغییر سقف درخواست", callback_data="adm:antispam_edit:max"
                ),
                InlineKeyboardButton(
                    text="⏱ تغییر بازه زمانی", callback_data="adm:antispam_edit:window"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⏳ تغییر مدت بن موقت", callback_data="adm:antispam_edit:ban"
                )
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:store_settings"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )
    return text, kb


@router.callback_query(F.data == "adm:set_antispam")
async def cb_set_antispam(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    text, kb = _build_antispam_view(s)
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "adm:antispam_tog")
async def cb_antispam_toggle(query: CallbackQuery, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        repo = BotSettingsRepository(session)
        s = await repo.get()
        s = await repo.update(anti_spam_enabled=not s.anti_spam_enabled)
    text, kb = _build_antispam_view(s)
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer("وضعیت ضداسپم به‌روزرسانی شد.")


@router.callback_query(F.data.startswith("adm:antispam_edit:"))
async def cb_antispam_edit(query: CallbackQuery, state: FSMContext):
    key = query.data.split(":")[-1]
    if key not in _ANTISPAM_EDIT_PROMPTS:
        await query.answer("گزینه نامعتبر است.", show_alert=True)
        return
    target_state, prompt = _ANTISPAM_EDIT_PROMPTS[key]
    await state.set_state(target_state)
    await safe_edit_message(query, text=prompt, reply_markup=cancel_keyboard())
    await query.answer()


@router.message(AdminStoreSG.antispam_max)
@router.message(AdminStoreSG.antispam_window)
@router.message(AdminStoreSG.antispam_ban)
async def msg_antispam_value(message: Message, state: FSMContext, db_manager: DatabaseManager):
    current_state = await state.get_state()
    meta = _ANTISPAM_STATE_FIELDS.get(current_state or "")
    if not meta:
        await state.clear()
        return
    field_name, min_val, max_val = meta
    raw = (
        (message.text or "")
        .strip()
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    try:
        val = int(raw)
        if not (min_val <= val <= max_val):
            raise ValueError
    except ValueError:
        await message.answer(
            f"❌ لطفاً یک عدد صحیح بین {min_val} تا {max_val} ارسال کنید.",
            reply_markup=cancel_keyboard(),
        )
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(**{field_name: val})
    await message.answer(
        "✅ تنظیمات ضداسپم ذخیره شد.", reply_markup=_back_to_admin_kb("adm:set_antispam")
    )


@router.callback_query(F.data == "adm:set_card")
async def cb_set_card(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.set_card_num)
    await safe_edit_message(
        query, text="💳 شماره کارت بانکی را ارسال کنید:", reply_markup=cancel_keyboard()
    )
    await query.answer()


@router.message(AdminStoreSG.set_card_num)
async def msg_set_card_num(message: Message, state: FSMContext):
    await state.update_data(card_num=(message.text or "").strip())
    await state.set_state(AdminStoreSG.set_card_holder)
    await message.answer("👤 نام کامل صاحب کارت را وارد کنید:")


@router.message(AdminStoreSG.set_card_holder)
async def msg_set_card_holder(message: Message, state: FSMContext, db_manager: DatabaseManager):
    data = await state.get_data()
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            card_number=data["card_num"], card_holder_name=(message.text or "").strip()
        )
    await message.answer(
        "✅ اطلاعات کارت ذخیره شد.", reply_markup=_back_to_admin_kb("adm:store_settings")
    )


async def verify_receipt_group(
    bot, chat_identifier: int | str
) -> tuple[bool, int | None, str, str]:
    try:
        chat = await bot.get_chat(chat_identifier)
    except Exception as e:
        logger.warning("verify_receipt_group get_chat failed for %s: %s", chat_identifier, e)
        return (
            False,
            None,
            "",
            "⚠️ ربات به این گروه دسترسی ندارد! ابتدا ربات را در گروه عضو و ادمین کنید، سپس دوباره تلاش نمایید.",
        )

    chat_type = str(getattr(chat, "type", "")).lower()
    if chat_type == "channel":
        return (
            False,
            None,
            "",
            "⚠️ این شناسه مربوط به <b>«کانال»</b> است!\n"
            "برای امکان ارسال پاسخ، تغییر قیمت و حذف خودکار پیام شما، محل رسیدها باید یک <b>گروه (Group/Supergroup)</b> باشد.\n\n"
            "یک گروه بسازید، ربات را با دسترسی <b>حذف پیام</b> ادمین گروه کنید و داخل گروه دستور <code>/setreceiptgroup</code> را بفرستید.",
        )
    if chat_type not in ("group", "supergroup"):
        return (
            False,
            None,
            "",
            "⚠️ شناسه واردشده مربوط به یک گروه نیست! لطفاً آیدی یک گروه یا سوپرگروه را ارسال کنید.",
        )

    try:
        me = await bot.get_me()
        member = await bot.get_chat_member(chat.id, me.id)
    except Exception as e:
        logger.warning("verify_receipt_group get_chat_member failed for %s: %s", chat.id, e)
        return (
            False,
            None,
            "",
            "⚠️ ربات عضو این گروه نیست! ابتدا ربات را عضو و ادمین گروه کنید.",
        )

    status = str(getattr(member, "status", "")).lower()
    if status not in ("administrator", "creator"):
        return (
            False,
            None,
            "",
            "⚠️ ربات باید در این گروه <b>ادمین</b> باشد تا پیام‌های پاسخ/تغییر قیمت شما را بخواند و بلافاصله پاک کند.",
        )
    if status == "administrator" and getattr(member, "can_delete_messages", True) is False:
        return (
            False,
            None,
            "",
            "⚠️ لطفاً دسترسی <b>حذف پیام‌ها (Delete Messages)</b> را برای ربات در این گروه فعال کنید تا پیام‌های موقت شما پس از ارسال پاک شوند.",
        )

    title = str(getattr(chat, "title", None) or chat.id)
    return True, int(chat.id), title, ""


@router.message(F.text.regexp(r"^/(setreceiptgroup|setreceipts)(@\w+)?$"))
async def cmd_set_receipt_group(
    message: Message,
    db_manager: DatabaseManager,
    is_super_admin: bool = False,
    is_admin: bool = False,
):
    if not (is_admin or is_super_admin):
        return
    if not message.chat or message.chat.type not in ("group", "supergroup"):
        await message.answer(
            "👥 برای تنظیم خودکار، دستور <code>/setreceipts</code> یا <code>/setreceiptgroup</code> را داخل <b>گروه یا تاپیک رسیدها</b> (جایی که ربات ادمین است) ارسال کنید.",
            parse_mode="HTML",
        )
        return
    ok, chat_id, title, err = await verify_receipt_group(message.bot, message.chat.id)
    if not ok or not chat_id:
        await message.answer(err, parse_mode="HTML")
        return
    thread_id = getattr(message, "message_thread_id", None)
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            receipt_channel_id=chat_id, receipt_thread_id=thread_id
        )
    try:
        await message.delete()
    except Exception:
        pass
    t_note = f" (تاپیک #{thread_id})" if thread_id else ""
    await message.answer(
        f"✅ گروه <b>«{title}»</b> (<code>{chat_id}</code>{t_note}) با موفقیت به‌عنوان <b>محل بررسی رسیدها</b> ثبت شد!\n"
        "از این پس رسیدهای پرداخت در این گروه/تاپیک ارسال می‌شوند و پیام‌های پاسخ/تغییر قیمت شما پس از ارسال، خودکار پاک و زیر رسید ثبت خواهند شد.",
        parse_mode="HTML",
    )


@router.callback_query(F.data == "adm:set_channel")
async def cb_set_channel(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.set_channel)
    await safe_edit_message(
        query,
        text=(
            "👥 <b>تنظیم گروه بررسی رسیدهای پرداخت</b>\n\n"
            "برای اینکه بتوانید مستقیماً روی رسیدها پاسخ بدهید یا قیمت را اصلاح کنید و پیامتان خودکار پاک شود، محل رسیدها باید یک <b>گروه</b> باشد:\n\n"
            "1️⃣ <b>روش سریع (پیشنهادی):</b> ربات را در گروه مورد نظر <b>ادمین</b> کنید (با دسترسی حذف پیام) و داخل خود گروه دستور <code>/setreceiptgroup</code> را بفرستید.\n"
            "2️⃣ <b>روش دستی:</b> آیدی عددی گروه (مثلاً <code>-1001234567890</code>) یا <code>@username</code> گروه را همینجا بفرستید."
        ),
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.set_channel)
async def msg_set_channel(message: Message, state: FSMContext, db_manager: DatabaseManager):
    ident: int | str | None = None
    if message.forward_from_chat:
        ident = message.forward_from_chat.id
    elif message.text:
        ident = parse_chat_identifier(message.text)
    if ident is None:
        await message.answer(
            "⚠️ شناسه گروه معتبر نیست. آیدی عددی گروه (مثل <code>-100123456789</code>) بفرستید یا داخل خود گروه دستور <code>/setreceiptgroup</code> را بزنید.",
            parse_mode="HTML",
        )
        return
    ok, chat_id, title, err = await verify_receipt_group(message.bot, ident)
    if not ok or not chat_id:
        await message.answer(err, parse_mode="HTML")
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(receipt_channel_id=chat_id)
    await message.answer(
        f"✅ گروه رسید پرداخت روی <b>«{title}»</b> (<code>{chat_id}</code>) تنظیم شد.",
        reply_markup=_back_to_admin_kb("adm:store_settings"),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "adm:set_support")
async def cb_set_support(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.set_support)
    await safe_edit_message(
        query,
        text="💬 آیدی یا متن اطلاعات تماس ادمین/پشتیبانی را ارسال کنید (مثلاً <code>@YourAdminID</code>):",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.set_support)
async def msg_set_support(message: Message, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(support_contacts=(message.text or "").strip())
    await message.answer(
        "✅ اطلاعات پشتیبانی ذخیره شد.", reply_markup=_back_to_admin_kb("adm:store_settings")
    )


@router.callback_query(F.data == "adm:set_welcome")
async def cb_set_welcome(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.set_welcome)
    await safe_edit_message(
        query,
        text="👋 متن خوش‌آمدگویی هنگام `/start` را ارسال کنید (تخفیف‌های فعال خودکار زیر آن اضافه می‌شوند):",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.set_welcome)
async def msg_set_welcome(message: Message, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(welcome_message=(message.text or "").strip())
    await message.answer(
        "✅ متن خوش‌آمدگویی ذخیره شد.", reply_markup=_back_to_admin_kb("adm:store_settings")
    )


@router.callback_query(F.data == "adm:set_test_global")
async def cb_set_test_global(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    is_indep = s.test_scope == TestScope.PER_TYPE.value
    scope_txt = (
        "🟢 مستقل به ازای هر نوع (هر نوع جدا)" if is_indep else "🔵 یکسان (کل ربات ۱ محدودیت)"
    )
    cd_txt = "همیشگی (فقط یک‌بار)" if s.test_cooldown_days <= 0 else f"هر {s.test_cooldown_days} روز"

    text = (
        "🧪 <b>تنظیمات سراسری محدودیت اکانت تست</b>\n\n"
        f"📌 حالت محدودیت: <b>{scope_txt}</b>\n"
        f"⏳ دورهٔ تکرار: <b>{cd_txt}</b>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔄 تغییر به یکسان" if is_indep else "🔄 تغییر به مستقل به ازای هر نوع",
                    callback_data="adm:toggle_test_scope",
                )
            ],
            [
                InlineKeyboardButton(text="♾ همیشگی (۱ بار)", callback_data="adm:set_test_cd:0"),
                InlineKeyboardButton(text="📅 هفتگی (۷ روز)", callback_data="adm:set_test_cd:7"),
            ],
            [
                InlineKeyboardButton(text="🗓 ماهانه (۳۰ روز)", callback_data="adm:set_test_cd:30"),
                InlineKeyboardButton(
                    text="✏️ عدد روز دلخواه", callback_data="adm:set_test_cd_custom"
                ),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:store_settings")],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "adm:toggle_test_scope")
async def cb_toggle_test_scope(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    async with db_manager.session() as session:
        repo = BotSettingsRepository(session)
        s = await repo.get()
        nxt = (
            TestScope.GLOBAL.value
            if s.test_scope == TestScope.PER_TYPE.value
            else TestScope.PER_TYPE.value
        )
        await repo.update(test_scope=nxt)
    await cb_set_test_global(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:set_test_cd:"))
async def cb_set_test_cd(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    days = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(test_cooldown_days=days)
    await cb_set_test_global(query, state, db_manager)


@router.callback_query(F.data == "adm:set_test_cd_custom")
async def cb_set_test_cd_custom(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.set_test_cooldown_custom)
    await safe_edit_message(
        query,
        text="⏳ چند روز بعد از آخرین تست بتواند دوباره تست بگیرد؟",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.set_test_cooldown_custom)
async def msg_set_test_cd_custom(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("⚠️ عدد صحیح غیرمنفی وارد کنید.")
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(test_cooldown_days=int(raw))
    await message.answer(
        "✅ دوره تست تنظیم شد.", reply_markup=_back_to_admin_kb("adm:set_test_global")
    )


@router.callback_query(F.data == "adm:finance")
async def cb_finance_menu(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        servers = await IranServerRepository(session).list_active()

    total_fixed = sum(srv.monthly_price_toman for srv in servers)
    lines = [
        "🖥 <b>مدیریت سرورهای ایران و گزارش مالی ماهانه</b>\n",
        f"💵 مجموع هزینه ثابت ماهانه سرورها: <b>{total_fixed:,} تومان</b>",
    ]
    buttons = []
    for srv in servers:
        ren_str = format_jalali_date(srv.next_renewal_date, include_time=False)
        lines.append(f"• <b>{srv.name}</b> — {srv.monthly_price_toman:,} ت | سررسید: {ren_str}")
        buttons.append(
            [InlineKeyboardButton(text=f"🗑 حذف {srv.name}", callback_data=f"adm:srv_del:{srv.id}")]
        )

    buttons.append([InlineKeyboardButton(text="➕ افزودن سرور ایران", callback_data="adm:srv_add")])
    buttons.append(
        [
            InlineKeyboardButton(
                text="📊 دریافت اکسل مالی و سود ماهانه", callback_data="adm:finance_excel"
            )
        ]
    )
    buttons.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin_panel"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query, text="\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )
    await query.answer()


@router.callback_query(F.data == "adm:srv_add")
async def cb_srv_add_start(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.srv_add_name)
    await safe_edit_message(
        query,
        text="🖥 نام سرور ایران را وارد کنید (مثلاً <code>سرور ۱</code>):",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.srv_add_name)
async def msg_srv_name(message: Message, state: FSMContext):
    await state.update_data(srv_name=(message.text or "").strip())
    await state.set_state(AdminStoreSG.srv_add_price)
    await message.answer(
        "💵 هزینه ثابت ماهانه این سرور به <b>تومان</b> چقدر است؟ (مثلاً <code>100000</code>):",
        parse_mode="HTML",
    )


@router.message(AdminStoreSG.srv_add_price)
async def msg_srv_price(message: Message, state: FSMContext):
    raw = (message.text or "").strip().replace(",", "")
    if not raw.isdigit() or int(raw) < 0:
        await message.answer("⚠️ مبلغ صحیح وارد کنید.")
        return
    await state.update_data(srv_price=int(raw))
    await state.set_state(AdminStoreSG.srv_add_days_to_renew)
    await message.answer(
        "📅 چند روز دیگر تا سررسید تمدید ماهانه بعدی باقی مانده است؟ (مثلاً <code>30</code> برای سرور تازه‌خریداری‌شده):"
    )


@router.message(AdminStoreSG.srv_add_days_to_renew)
async def msg_srv_renew(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (message.text or "").strip()
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ عدد صحیح مثبت وارد کنید.")
        return
    data = await state.get_data()
    await state.clear()
    now = datetime.now(timezone.utc)
    days_left = int(raw)
    next_renew = now + timedelta(days=days_left)
    purchase_dt = next_renew - timedelta(days=30)

    async with db_manager.session() as session:
        await IranServerRepository(session).add_server(
            name=data["srv_name"],
            monthly_price_toman=int(data["srv_price"]),
            purchase_date=purchase_dt,
            next_renewal_date=next_renew,
        )
    await message.answer(
        f"✅ سرور <b>{data['srv_name']}</b> ثبت شد (یادآوری و اکسل مالی ۲ روز قبل از سررسید ارسال می‌شود).",
        reply_markup=_back_to_admin_kb("adm:finance"),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("adm:srv_del:"))
async def cb_srv_del(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    srv_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await IranServerRepository(session).delete_server(srv_id)
    await query.answer("🗑 سرور حذف شد.")
    await cb_finance_menu(query, state, db_manager)


@router.callback_query(F.data.in_({"adm:finance_excel", "adm:monthly_sales_excel"}))
async def cb_send_finance_or_sales_excel(
    query: CallbackQuery,
    finance_service: "FinanceService | None" = None,
):
    if finance_service is None:
        await query.answer("⚠️ سرویس گزارش مالی متصل نیست.", show_alert=True)
        return
    await query.answer("⏳ در حال محاسبه و تولید فایل اکسل مالی ماهانه...")
    summary, excel_bytes, filename = await finance_service.generate_monthly_financial_excel()
    doc = BufferedInputFile(excel_bytes, filename=filename)
    caption = (
        "📊 <b>گزارش مالی و فروش ماهانه (تومان)</b>\n\n"
        f"💵 درآمد کل: <b>{summary['total_revenue_toman']:,} تومان</b>\n"
        f"🖥 هزینه ثابت سرورها: <b>{summary['fixed_server_cost_toman']:,} تومان</b>\n"
        f"📈 هزینه دینامیک تانل/ترافیک: <b>{summary['dynamic_gb_cost_toman']:,} تومان</b>\n"
        f"💰 <b>سود خالص باقیمانده: {summary['net_profit_toman']:,} تومان</b>"
    )
    if query.message:
        await query.message.answer_document(doc, caption=caption, parse_mode="HTML")


@router.callback_query(F.data == "adm:currency_rates")
async def cb_currency_rates_menu(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    await state.clear()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    active_lbl = CURRENCY_LABELS.get(s.active_currency, s.active_currency)
    text = (
        "💱 <b>تنظیم واحد پول ربات و نرخ ارزها</b>\n\n"
        f"📌 واحد پول فعال فعلی (برای تمام کاربران): <b>{active_lbl}</b>\n"
        f"🇪🇺 نرخ هر ۱ یورو (EUR): <b>{s.eur_rate_toman:,} تومان</b>\n"
        f"🇺🇸 نرخ هر ۱ دلار (USD): <b>{s.usd_rate_toman:,} تومان</b>\n\n"
        "<i>تعیین واحد پول فقط توسط ادمین انجام می‌شود و روی تمام بخش‌های فروشگاه اعمال می‌گردد.</i>"
    )
    curr_buttons = [
        InlineKeyboardButton(
            text=("✅ " if s.active_currency == c else "") + CURRENCY_LABELS[c],
            callback_data=f"adm:set_bot_curr:{c}",
        )
        for c in SUPPORTED_CURRENCIES
    ]
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            curr_buttons,
            [
                InlineKeyboardButton(text="🇪🇺 تغییر نرخ یورو (EUR)", callback_data="adm:set_eur"),
                InlineKeyboardButton(text="🇺🇸 تغییر نرخ دلار (USD)", callback_data="adm:set_usd"),
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:store_settings"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("adm:set_bot_curr:"))
async def cb_set_bot_active_currency(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    chosen = query.data.split(":")[2].upper()
    if chosen not in SUPPORTED_CURRENCIES:
        await query.answer("⚠️ واحد پول نامعتبر است.", show_alert=True)
        return
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(active_currency=chosen)
    await query.answer(f"✅ واحد پول ربات روی {CURRENCY_LABELS[chosen]} تنظیم شد.")
    await cb_currency_rates_menu(query, state, db_manager)


@router.callback_query(F.data == "adm:set_eur")
async def cb_set_eur_start(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.set_eur_rate)
    await safe_edit_message(
        query,
        text="🇪🇺 قیمت هر <b>۱ یورو (EUR)</b> به تومان را وارد کنید (مثلاً <code>75000</code>):",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:currency_rates")]
            ]
        ),
    )
    await query.answer()


@router.message(AdminStoreSG.set_eur_rate)
async def msg_set_eur_rate(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (
        (message.text or "")
        .strip()
        .replace(",", "")
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if not raw.isdigit() or int(raw) < 1000:
        await message.answer("⚠️ لطفاً یک عدد صحیح معتبر (حداقل ۱۰۰۰ تومان) وارد کنید.")
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(eur_rate_toman=int(raw))
    await message.answer(
        f"✅ نرخ ۱ یورو روی <b>{int(raw):,} تومان</b> ذخیره شد.",
        reply_markup=_back_to_admin_kb("adm:currency_rates"),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "adm:set_usd")
async def cb_set_usd_start(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.set_usd_rate)
    await safe_edit_message(
        query,
        text="🇺🇸 قیمت هر <b>۱ دلار (USD)</b> به تومان را وارد کنید (مثلاً <code>68000</code>):",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:currency_rates")]
            ]
        ),
    )
    await query.answer()


@router.message(AdminStoreSG.set_usd_rate)
async def msg_set_usd_rate(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (
        (message.text or "")
        .strip()
        .replace(",", "")
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if not raw.isdigit() or int(raw) < 1000:
        await message.answer("⚠️ لطفاً یک عدد صحیح معتبر (حداقل ۱۰۰۰ تومان) وارد کنید.")
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(usd_rate_toman=int(raw))
    await message.answer(
        f"✅ نرخ ۱ دلار روی <b>{int(raw):,} تومان</b> ذخیره شد.",
        reply_markup=_back_to_admin_kb("adm:currency_rates"),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "adm:banned_users")
async def cb_banned_users_menu(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    await state.clear()
    async with db_manager.session() as session:
        blocked = await CustomerRepository(session).list_blocked(limit=50)

    lines = [
        f"🚫 <b>مدیریت کاربران بن‌شده ({len(blocked)} نفر)</b>\n",
        "روی دکمهٔ «✅ آن‌بن» کنار هر کاربر کلیک کنید تا دسترسی او به ربات مجدداً باز شود:",
    ]
    rows: list[list[InlineKeyboardButton]] = []
    for u in blocked[:20]:
        u_tag = f" (@{u.username})" if u.username else ""
        lines.append(f"• <b>{u.full_name}</b>{u_tag} — <code>{u.telegram_id}</code>")
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"✅ آن‌بن: {u.full_name}{u_tag}",
                    callback_data=f"adm:unban:{u.telegram_id}",
                )
            ]
        )
    if not blocked:
        lines.append("\n<i>در حال حاضر هیچ کاربری بن نیست.</i>")

    rows.append(
        [
            InlineKeyboardButton(
                text="➕ بن یا آن‌بن دستی با آیدی / یوزرنیم", callback_data="adm:manual_ban"
            )
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:store_settings"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query, text="\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:unban:"))
async def cb_unban_user(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    tg_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await CustomerRepository(session).set_blocked(tg_id, False)
    await query.answer("✅ کاربر با موفقیت آن‌بن شد.", show_alert=True)
    await cb_banned_users_menu(query, state, db_manager)


@router.callback_query(F.data == "adm:manual_ban")
async def cb_manual_ban_start(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.manual_ban_input)
    await safe_edit_message(
        query,
        text=(
            "🚫 <b>بن / آن‌بن دستی کاربر</b>\n\n"
            "آیدی عددی تلگرام یا <code>@username</code> کاربر را ارسال کنید (اگر بن باشد آن‌بن می‌شود و اگر آزاد باشد بن می‌شود):"
        ),
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:banned_users")]
            ]
        ),
    )
    await query.answer()


@router.message(AdminStoreSG.manual_ban_input)
async def msg_manual_ban_input(message: Message, state: FSMContext, db_manager: DatabaseManager):
    from bot.db.repository import AdminRepository

    raw = (
        (message.text or "")
        .strip()
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    async with db_manager.session() as session:
        cust_repo = CustomerRepository(session)
        cust = (
            await cust_repo.get_by_id(int(raw))
            if raw.isdigit()
            else await cust_repo.get_by_username(raw)
        )
        if not cust:
            await message.answer("⚠️ کاربری با این آیدی یا یوزرنیم در دیتابیس یافت نشد.")
            return
        adm = await AdminRepository(session).get_by_id(cust.telegram_id)
        if adm and adm.is_active:
            await message.answer("⛔ امکان بن کردن ادمین وجود ندارد.")
            return
        new_state = not cust.is_blocked
        await cust_repo.set_blocked(cust.telegram_id, new_state)
        name = cust.full_name
        tg_id = cust.telegram_id

    await state.clear()
    status_msg = "🚫 بن شد" if new_state else "✅ آن‌بن شد"
    await message.answer(
        f"کاربر <b>{name}</b> (<code>{tg_id}</code>) با موفقیت {status_msg}.",
        reply_markup=_back_to_admin_kb("adm:banned_users"),
        parse_mode="HTML",
    )
