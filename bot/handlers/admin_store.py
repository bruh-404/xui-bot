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

from bot.db.models import DiscountType, ReferralMode, TestScope
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    ConfigTypeRepository,
    CustomerRepository,
    DiscountRepository,
    IranServerRepository,
    PackageRepository,
)
from bot.handlers.middlewares import safe_edit_message
from bot.panel.client import PanelClient
from bot.services.discounts import DiscountService
from bot.ui import texts_fa
from bot.ui.formatters import format_jalali_date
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

    pkg_add_name = State()
    pkg_add_vol = State()
    pkg_add_days = State()
    pkg_add_limit_ip = State()
    pkg_add_price = State()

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

    broadcast_msg = State()

    dc_code = State()
    dc_type = State()
    dc_val = State()
    dc_config_type = State()
    dc_target = State()
    dc_days = State()
    dc_max_uses = State()
    dc_first_only = State()

    ref_threshold = State()
    ref_reward_val = State()
    fp_val = State()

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
async def cb_ct_add_start(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.ct_add_name)
    await safe_edit_message(
        query,
        text="➕ نام نوع کانفیگ جدید را وارد کنید (مثلاً: <code>تانل</code> یا <code>بین‌الملل</code>):",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.ct_add_name)
async def msg_ct_add_name(message: Message, state: FSMContext):
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("⚠️ نام باید حداقل ۲ کاراکتر باشد.")
        return
    await state.update_data(ct_name=name)
    await state.set_state(AdminStoreSG.ct_add_price_gb)
    await message.answer(
        "💵 قیمت فروش <b>هر گیگابایت (حجم دلخواه)</b> به تومان چقدر باشد؟\n(اگر فروش گیگی نمی‌خواهید عدد <code>0</code> بزنید):"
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
        f"{ct.price_per_gb:,} تومان/گیگ"
        if (ct.allow_custom_gb and ct.price_per_gb > 0)
        else "غیرفعال"
    )
    cost_txt = f"{ct.cost_per_gb:,} تومان/گیگ" if ct.cost_per_gb > 0 else "رایگان (۰)"
    test_txt = (
        f"🟢 فعال ({ct.test_volume_gb:g}G / {ct.test_duration_hours}h)"
        if ct.test_enabled
        else "⚫ غیرفعال"
    )

    text = (
        f"🧩 <b>مدیریت نوع کانفیگ: {ct.name}</b>\n\n"
        f"📊 وضعیت: <b>{status_txt}</b>\n"
        f"🔌 اینباندهای متصل: <b>{len(ct.inbounds)} اینباند</b>\n"
        f"📦 تعداد بسته‌ها: <b>{len(ct.packages)} بسته</b>\n"
        f"✏️ تعرفه حجم دلخواه: <b>{custom_txt}</b>\n"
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


@router.callback_query(F.data.startswith("adm:ct_ib:"))
async def cb_ct_inbounds(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    panel_client: PanelClient,
):
    ct_id = int(query.data.split(":")[2])
    try:
        adapter = await panel_client.get_adapter()
        inbounds = await adapter.list_inbounds()
    except Exception:
        await query.answer(texts_fa.PANEL_COMMUNICATION_ERROR, show_alert=True)
        return

    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
    if not ct:
        await query.answer("⚠️ یافت نشد.", show_alert=True)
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
):
    parts = query.data.split(":")
    ct_id, ib_id = int(parts[2]), int(parts[3])
    async with db_manager.session() as session:
        await ConfigTypeRepository(session).toggle_inbound(ct_id, ib_id)
    query.data = f"adm:ct_ib:{ct_id}"
    await cb_ct_inbounds(query, db_manager, panel_client)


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
        vol = "نامحدود" if p.volume_gb <= 0 else f"{p.volume_gb:g}G"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"{icon} {p.name} ({vol} | {p.limit_ip}ک | {p.price_toman:,}ت)",
                    callback_data=f"adm:pkg_tog:{p.id}:{ct_id}",
                ),
                InlineKeyboardButton(text="🗑", callback_data=f"adm:pkg_del:{p.id}:{ct_id}"),
            ]
        )
    buttons.append(
        [InlineKeyboardButton(text="➕ افزودن بسته جدید", callback_data=f"adm:pkg_add:{ct_id}")]
    )
    buttons.append(
        [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"adm:ct_view:{ct_id}")]
    )
    await safe_edit_message(
        query,
        text=f"📦 <b>بسته‌های «{ct.name}»:</b>\nروی بسته بزنید تا فعال/غیرفعال شود:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:pkg_tog:"))
async def cb_pkg_toggle(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    parts = query.data.split(":")
    pkg_id, ct_id = int(parts[2]), int(parts[3])
    async with db_manager.session() as session:
        await PackageRepository(session).toggle_active(pkg_id)
    query.data = f"adm:ct_pkgs:{ct_id}"
    await cb_ct_packages_list(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:pkg_del:"))
async def cb_pkg_delete(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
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
    await message.answer("⏳ مدت اعتبار بسته چند روز باشد؟ (مثلاً <code>30</code>):")


@router.message(AdminStoreSG.pkg_add_days)
async def msg_pkg_days(message: Message, state: FSMContext):
    raw = (message.text or "").strip()
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ تعداد روز باید عدد صحیح بزرگ‌تر از صفر باشد.")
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
    query: CallbackQuery, db_manager: DatabaseManager, panel_client: PanelClient
):
    ct_id = int(query.data.split(":")[2])
    adapter = await panel_client.get_adapter()
    all_ibs = {ib.id: ib for ib in await adapter.list_inbounds()}

    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
    if not ct:
        await query.answer("⚠️ یافت نشد.", show_alert=True)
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
    query: CallbackQuery, db_manager: DatabaseManager, panel_client: PanelClient
):
    parts = query.data.split(":")
    ct_id, ib_id = int(parts[2]), int(parts[3])
    async with db_manager.session() as session:
        await ConfigTypeRepository(session).toggle_test_inbound(ct_id, ib_id)
    query.data = f"adm:ct_test_ib:{ct_id}"
    await cb_ct_test_inbounds(query, db_manager, panel_client)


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
        [InlineKeyboardButton(text="🔍 جستجوی کاربر", callback_data="user_search:start")]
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

    text = (
        "⚙️ <b>تنظیمات ربات، پرداخت و تست</b>\n\n"
        f"💳 شماره کارت: <code>{s.card_number or 'تنظیم نشده'}</code> ({s.card_holder_name or '-'})\n"
        f"📢 کانال رسید پرداخت: <code>{s.receipt_channel_id or 'تنظیم نشده'}</code>\n"
        f"💬 آیدی پشتیبانی: {s.support_contacts or 'پیش‌فرض (آیدی ادمین)'}\n"
        f"🧪 محدودیت تست: <b>{scope_fa}</b> | بازه: <b>{cd_fa}</b>\n"
        f"🛡 ضداسپم: <b>{antispam_fa}</b>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="💳 تنظیم کارت بانکی", callback_data="adm:set_card"),
                InlineKeyboardButton(text="📢 کانال رسیدها", callback_data="adm:set_channel"),
            ],
            [
                InlineKeyboardButton(text="💬 آیدی پشتیبانی", callback_data="adm:set_support"),
                InlineKeyboardButton(text="👋 پیام خوش‌آمدگویی", callback_data="adm:set_welcome"),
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


@router.callback_query(F.data == "adm:set_channel")
async def cb_set_channel(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.set_channel)
    await safe_edit_message(
        query,
        text="📢 آیدی عددی کانال رسیدها را وارد کنید (مثلاً <code>-1001234567890</code>) یا یک پیام از آن کانال فوروارد نمایید:\n<i>(ربات باید ادمین آن کانال باشد)</i>",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.set_channel)
async def msg_set_channel(message: Message, state: FSMContext, db_manager: DatabaseManager):
    ch_id = None
    if message.forward_from_chat:
        ch_id = message.forward_from_chat.id
    elif message.text:
        t = message.text.strip()
        if re.match(r"^-?\d+$", t):
            ch_id = int(t)
    if not ch_id:
        await message.answer(
            "⚠️ شناسه کانال معتبر نیست. مثلاً <code>-100123456789</code> بفرستید یا پیام فوروارد کنید.",
            parse_mode="HTML",
        )
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(receipt_channel_id=ch_id)
    await message.answer(
        f"✅ کانال رسید پرداخت روی <code>{ch_id}</code> تنظیم شد.",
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


@router.callback_query(F.data == "adm:discounts")
async def cb_discounts_menu(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    from bot.services.discounts import format_discount_label

    async with db_manager.session() as session:
        codes = await DiscountRepository(session).list_all(limit=15)
        s = await BotSettingsRepository(session).get()
        ct_map = {ct.id: ct.name for ct in await ConfigTypeRepository(session).list_all()}

    lines = ["🎟 <b>مدیریت کدهای تخفیف و ایونت دعوت</b>\n"]
    if s.first_purchase_discount_enabled:
        fp_val = (
            f"{s.first_purchase_discount_value}٪"
            if s.first_purchase_discount_type == "percent"
            else f"{s.first_purchase_discount_value:,} ت"
        )
        lines.append(f"🎊 تخفیف خودکار خرید اول: <b>فعال ({fp_val})</b>")
    else:
        lines.append("🎊 تخفیف خودکار خرید اول: <b>غیرفعال</b>")

    ref_val = (
        f"{s.referral_reward_value:,} ت"
        if s.referral_reward_type == "fixed"
        else f"{s.referral_reward_value}٪"
    )
    lines.append(
        f"🤝 ایونت دعوت: <b>{'فعال' if s.referral_enabled else 'غیرفعال'}</b> "
        f"(هر {s.referral_threshold} {'عضویت' if s.referral_mode == 'signup' else 'خرید'} = {ref_val})"
    )

    code_buttons: list[list[InlineKeyboardButton]] = []
    if codes:
        lines.append("\n📋 <b>کدهای اخیر (برای مدیریت روی هر کد بزنید):</b>")
        for c in codes[:8]:
            ct_name = ct_map.get(c.target_config_type_id) if c.target_config_type_id else None
            lbl = format_discount_label(c.discount_type, c.value, ct_name)
            st_icon = "🟢" if c.is_active else "⚫"
            scope_icon = "👤" if c.owner_tg_id else "🌐"
            lines.append(
                f"• {st_icon}{scope_icon} <code>{c.code}</code> — {lbl} ({c.used_count}/{c.max_uses})"
            )
            code_buttons.append(
                [
                    InlineKeyboardButton(
                        text=f"{st_icon} {c.code} ({c.used_count}/{c.max_uses})",
                        callback_data=f"adm:dc_view:{c.id}",
                    )
                ]
            )

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ ساخت کد تخفیف / هدیه جدید", callback_data="adm:dc_add")],
            *code_buttons,
            [
                InlineKeyboardButton(
                    text="🤝 تنظیمات جایزه دعوت", callback_data="adm:ref_settings"
                ),
                InlineKeyboardButton(text="🎊 تخفیف اولین خرید", callback_data="adm:first_promo"),
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin_panel"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )
    await safe_edit_message(query, text="\n".join(lines), reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("adm:dc_view:"))
async def cb_dc_view(query: CallbackQuery, db_manager: DatabaseManager):
    dc_id = int(query.data.split(":")[2])
    from bot.services.discounts import format_discount_label

    async with db_manager.session() as session:
        dc = await DiscountRepository(session).get_by_id(dc_id)
        if not dc:
            await query.answer("❌ کد یافت نشد.", show_alert=True)
            return
        ct_name = None
        if dc.target_config_type_id:
            ct = await ConfigTypeRepository(session).get_by_id(dc.target_config_type_id)
            ct_name = ct.name if ct else f"#{dc.target_config_type_id}"
        owner_txt = "عمومی (همه کاربران)"
        if dc.owner_tg_id:
            cust = await CustomerRepository(session).get_by_id(dc.owner_tg_id)
            owner_txt = (
                f"{cust.full_name} (<code>{dc.owner_tg_id}</code>)"
                if cust
                else f"<code>{dc.owner_tg_id}</code>"
            )

    lbl = format_discount_label(dc.discount_type, dc.value, ct_name)
    exp_txt = format_jalali_date(dc.valid_until) if dc.valid_until else "بدون محدودیت زمان"
    text = (
        f"🎟 <b>جزئیات کد <code>{dc.code}</code></b>\n\n"
        f"📌 نوع و مقدار: <b>{lbl}</b>\n"
        f"👤 کاربر مجاز: {owner_txt}\n"
        f"⏳ انقضا: <b>{exp_txt}</b>\n"
        f"👥 ظرفیت مصرف: <b>{dc.used_count} / {dc.max_uses}</b>\n"
        f"🆕 محدود به خرید اول: <b>{'بله' if dc.is_first_purchase_only else 'خیر'}</b>\n"
        f"📊 وضعیت: <b>{'🟢 فعال' if dc.is_active else '🔴 غیرفعال'}</b>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⏸ غیرفعال کردن" if dc.is_active else "▶️ فعال کردن",
                    callback_data=f"adm:dc_tog:{dc.id}",
                ),
                InlineKeyboardButton(text="🗑 حذف کد", callback_data=f"adm:dc_del:{dc.id}"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:discounts")],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("adm:dc_tog:"))
async def cb_dc_toggle(query: CallbackQuery, db_manager: DatabaseManager):
    dc_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await DiscountRepository(session).toggle_active(dc_id)
    await cb_dc_view(query, db_manager)


@router.callback_query(F.data.startswith("adm:dc_del:"))
async def cb_dc_delete(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    dc_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await DiscountRepository(session).delete(dc_id)
    await query.answer("🗑 کد تخفیف حذف شد.", show_alert=False)
    await cb_discounts_menu(query, state, db_manager)


def _dc_type_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📊 درصدی (%)", callback_data="dc_t:percent"),
                InlineKeyboardButton(text="💵 مبلغ ثابت (تومان)", callback_data="dc_t:fixed"),
            ],
            [
                InlineKeyboardButton(
                    text="🎁 یک خرید رایگان از نوع کانفیگ خاص", callback_data="dc_t:free_config"
                )
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:discounts")],
        ]
    )


async def _ask_dc_config_type(
    target: CallbackQuery | Message, state: FSMContext, db_manager: DatabaseManager, required: bool
):
    async with db_manager.session() as session:
        cts = await ConfigTypeRepository(session).list_all(active_only=False)
    rows: list[list[InlineKeyboardButton]] = []
    if not required or not cts:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🌐 همه انواع کانفیگ (بدون محدودیت)", callback_data="dc_ct:0"
                )
            ]
        )
    for ct in cts:
        rows.append([InlineKeyboardButton(text=f"🧩 {ct.name}", callback_data=f"dc_ct:{ct.id}")])
    rows.append([InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:discounts")])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    await state.set_state(AdminStoreSG.dc_config_type)
    prompt = (
        "🎁 این کد <b>خرید رایگان</b> روی کدام نوع کانفیگ اعمال شود؟"
        if required
        else "🧩 این کد برای کدام نوع کانفیگ معتبر باشد؟"
    )
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=prompt, reply_markup=kb)
    else:
        await target.answer(prompt, reply_markup=kb, parse_mode="HTML")


async def _ask_dc_target_client(target: CallbackQuery | Message, state: FSMContext):
    await state.set_state(AdminStoreSG.dc_target)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🌐 عمومی (قابل استفاده برای همه)", callback_data="dc_tgt:all"
                )
            ],
            [
                InlineKeyboardButton(
                    text="📋 انتخاب از کاربران اخیر ربات", callback_data="dc_tgt:pick"
                )
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:discounts")],
        ]
    )
    prompt = (
        "👤 <b>محدودیت کاربر / کلاینت خاص:</b>\n\n"
        "یکی از گزینه‌های زیر را بزنید یا <b>آیدی عددی تلگرام</b>، <b>@username</b> یا <b>نام کانفیگ کاربر</b> (یا فوروارد پیام کاربر) را ارسال کنید:"
    )
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=prompt, reply_markup=kb)
    else:
        await target.answer(prompt, reply_markup=kb, parse_mode="HTML")


async def _ask_dc_duration(target: CallbackQuery | Message, state: FSMContext):
    await state.set_state(AdminStoreSG.dc_days)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="♾ بدون محدودیت زمان", callback_data="dc_dur:0"),
                InlineKeyboardButton(text="⏱ ۶ ساعت", callback_data="dc_dur:6h"),
            ],
            [
                InlineKeyboardButton(text="📅 ۱ روز (۲۴ ساعت)", callback_data="dc_dur:1d"),
                InlineKeyboardButton(text="📅 ۷ روز", callback_data="dc_dur:7d"),
            ],
            [
                InlineKeyboardButton(text="🗓 ۳۰ روز", callback_data="dc_dur:30d"),
                InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:discounts"),
            ],
        ]
    )
    prompt = (
        "⏳ <b>محدودیت زمان اعتبار کد:</b>\n\n"
        "از دکمه‌های زیر انتخاب کنید یا مقدار دلخواه بفرستید (مثلاً <code>12h</code> برای ۱۲ ساعت، <code>3</code> یا <code>3d</code> برای ۳ روز، <code>0</code> برای نامحدود):"
    )
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=prompt, reply_markup=kb)
    else:
        await target.answer(prompt, reply_markup=kb, parse_mode="HTML")


async def _ask_dc_max_uses(target: CallbackQuery | Message, state: FSMContext):
    await state.set_state(AdminStoreSG.dc_max_uses)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="۱ کاربر", callback_data="dc_uses:1"),
                InlineKeyboardButton(text="۵ کاربر", callback_data="dc_uses:5"),
                InlineKeyboardButton(text="۱۰ کاربر", callback_data="dc_uses:10"),
            ],
            [
                InlineKeyboardButton(text="۵۰ کاربر", callback_data="dc_uses:50"),
                InlineKeyboardButton(text="۱۰۰ کاربر", callback_data="dc_uses:100"),
                InlineKeyboardButton(text="♾ ۹۹۹۹", callback_data="dc_uses:9999"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:discounts")],
        ]
    )
    prompt = (
        "👥 <b>محدودیت تعداد کاربران قابل استفاده:</b>\n\n"
        "ظرفیت را انتخاب کنید یا عدد دلخواه بفرستید (هر کاربر فقط یک‌بار می‌تواند استفاده کند):"
    )
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=prompt, reply_markup=kb)
    else:
        await target.answer(prompt, reply_markup=kb, parse_mode="HTML")


async def _ask_dc_first_only(target: CallbackQuery | Message, state: FSMContext):
    await state.set_state(AdminStoreSG.dc_first_only)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ فقط خرید اول", callback_data="dc_fp:1"),
                InlineKeyboardButton(text="🌐 همه خریدها", callback_data="dc_fp:0"),
            ]
        ]
    )
    prompt = "آیا فقط مخصوص <b>اولین خرید</b> کاربران جدید باشد؟"
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=prompt, reply_markup=kb)
    else:
        await target.answer(prompt, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "adm:dc_add")
async def cb_dc_add_start(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.dc_code)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎲 تولید کد تصادفی", callback_data="dc_code_rand")],
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:discounts")],
        ]
    )
    await safe_edit_message(
        query,
        text="🎟 متن کد تخفیف را به انگلیسی وارد کنید (مثلاً <code>OFF20</code> یا <code>FREEINT</code>) یا کد تصادفی بسازید:",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(AdminStoreSG.dc_code, F.data == "dc_code_rand")
async def cb_dc_code_random(query: CallbackQuery, state: FSMContext):
    import secrets

    code = f"GIFT_{secrets.token_hex(3).upper()}"
    await state.update_data(dc_code=code)
    await state.set_state(AdminStoreSG.dc_type)
    await safe_edit_message(
        query,
        text=f"✅ کد انتخاب‌شده: <code>{code}</code>\n\nنوع تخفیف یا هدیه را انتخاب کنید:",
        reply_markup=_dc_type_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.dc_code)
async def msg_dc_code(message: Message, state: FSMContext):
    code = (message.text or "").strip().upper()
    if len(code) < 2:
        await message.answer("⚠️ کد معتبر وارد کنید.")
        return
    await state.update_data(dc_code=code)
    await state.set_state(AdminStoreSG.dc_type)
    await message.answer("نوع تخفیف یا هدیه را انتخاب کنید:", reply_markup=_dc_type_keyboard())


@router.callback_query(AdminStoreSG.dc_type, F.data.startswith("dc_t:"))
async def cb_dc_type(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    t = query.data.split(":")[1]
    await state.update_data(dc_type=t)
    if t == DiscountType.FREE_CONFIG.value:
        await state.update_data(dc_val=100)
        await _ask_dc_config_type(query, state, db_manager, required=True)
        await query.answer()
        return

    await state.set_state(AdminStoreSG.dc_val)
    msg = (
        "مقدار درصد تخفیف (مثلاً <code>20</code>):"
        if t == DiscountType.PERCENT.value
        else "مبلغ تخفیف به تومان (مثلاً <code>50000</code>):"
    )
    await safe_edit_message(query, text=msg, reply_markup=cancel_keyboard())
    await query.answer()


@router.message(AdminStoreSG.dc_val)
async def msg_dc_val(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (
        (message.text or "")
        .strip()
        .replace(",", "")
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ عدد صحیح مثبت وارد کنید.")
        return
    await state.update_data(dc_val=int(raw))
    await _ask_dc_config_type(message, state, db_manager, required=False)


@router.callback_query(AdminStoreSG.dc_config_type, F.data.startswith("dc_ct:"))
async def cb_dc_config_type(query: CallbackQuery, state: FSMContext):
    ct_id = int(query.data.split(":")[1])
    await state.update_data(dc_config_type_id=ct_id if ct_id > 0 else None)
    await _ask_dc_target_client(query, state)
    await query.answer()


@router.callback_query(AdminStoreSG.dc_target, F.data == "dc_tgt:all")
async def cb_dc_target_all(query: CallbackQuery, state: FSMContext):
    await state.update_data(dc_owner=None)
    await _ask_dc_duration(query, state)
    await query.answer()


@router.callback_query(AdminStoreSG.dc_target, F.data == "dc_tgt:pick")
async def cb_dc_target_pick(query: CallbackQuery, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        customers = await CustomerRepository(session).list_recent(limit=10)
    if not customers:
        await query.answer("کاربری ثبت نشده است.", show_alert=True)
        return
    rows = []
    for cu in customers:
        u_tag = f" (@{cu.username})" if cu.username else ""
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"👤 {cu.full_name}{u_tag} [{cu.telegram_id}]",
                    callback_data=f"dc_tgt_id:{cu.telegram_id}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="🌐 عمومی (همه)", callback_data="dc_tgt:all")])
    rows.append([InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:discounts")])
    await safe_edit_message(
        query,
        text="👥 کاربر مورد نظر را انتخاب کنید یا آیدی/@username را تایپ نمایید:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(AdminStoreSG.dc_target, F.data.startswith("dc_tgt_id:"))
async def cb_dc_target_picked(query: CallbackQuery, state: FSMContext):
    tg_id = int(query.data.split(":")[1])
    await state.update_data(dc_owner=tg_id)
    await _ask_dc_duration(query, state)
    await query.answer()


@router.message(AdminStoreSG.dc_target)
async def msg_dc_target(message: Message, state: FSMContext, db_manager: DatabaseManager):
    from bot.db.repository import UserRepository

    owner_id: int | None = None
    if message.forward_from:
        owner_id = message.forward_from.id
    else:
        raw = (
            (message.text or "")
            .strip()
            .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
        )
        if raw == "0":
            await state.update_data(dc_owner=None)
            await _ask_dc_duration(message, state)
            return
        if raw.isdigit() and int(raw) > 0:
            owner_id = int(raw)
        elif raw:
            async with db_manager.session() as session:
                cust = await CustomerRepository(session).get_by_username(raw)
                if cust:
                    owner_id = cust.telegram_id
                else:
                    bu = await UserRepository(session).get_by_name(raw)
                    if bu and bu.customer_tg_id:
                        owner_id = bu.customer_tg_id

    if not owner_id:
        await message.answer(
            "❌ کلاینت یافت نشد! آیدی عددی تلگرام، @username (برای کاربران استارت‌کرده) یا نام اشتراک کاربر را وارد کنید، یا روی «عمومی» بزنید."
        )
        return
    await state.update_data(dc_owner=owner_id)
    await _ask_dc_duration(message, state)


def _parse_duration_hours(raw: str) -> int | None:
    clean = (
        raw.strip().lower().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if clean == "0":
        return 0
    if clean.endswith("h") and clean[:-1].isdigit():
        return int(clean[:-1])
    if clean.endswith("d") and clean[:-1].isdigit():
        return int(clean[:-1]) * 24
    if clean.isdigit():
        return int(clean) * 24
    return None


@router.callback_query(AdminStoreSG.dc_days, F.data.startswith("dc_dur:"))
async def cb_dc_duration(query: CallbackQuery, state: FSMContext):
    hours = _parse_duration_hours(query.data.split(":")[1])
    await state.update_data(dc_hours=hours or 0)
    await _ask_dc_max_uses(query, state)
    await query.answer()


@router.message(AdminStoreSG.dc_days)
async def msg_dc_days(message: Message, state: FSMContext):
    hours = _parse_duration_hours(message.text or "")
    if hours is None or hours < 0:
        await message.answer(
            "⚠️ فرمت نامعتبر! مثلاً <code>12h</code>، <code>3d</code> یا <code>0</code> بزنید."
        )
        return
    await state.update_data(dc_hours=hours)
    await _ask_dc_max_uses(message, state)


@router.callback_query(AdminStoreSG.dc_max_uses, F.data.startswith("dc_uses:"))
async def cb_dc_max_uses(query: CallbackQuery, state: FSMContext):
    uses = int(query.data.split(":")[1])
    await state.update_data(dc_max_uses=max(1, uses))
    await _ask_dc_first_only(query, state)
    await query.answer()


@router.message(AdminStoreSG.dc_max_uses)
async def msg_dc_max_uses(message: Message, state: FSMContext):
    raw = (
        (message.text or "")
        .strip()
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ عدد صحیح مثبت وارد کنید.")
        return
    await state.update_data(dc_max_uses=int(raw))
    await _ask_dc_first_only(message, state)


@router.callback_query(AdminStoreSG.dc_first_only, F.data.startswith("dc_fp:"))
async def cb_dc_finalize(
    query: CallbackQuery, state: FSMContext, discount_service: DiscountService
):
    fp_only = query.data.split(":")[1] == "1"
    data = await state.get_data()
    await state.clear()

    hours = int(data.get("dc_hours", 0))
    now = datetime.now(timezone.utc)
    valid_until = now + timedelta(hours=hours) if hours > 0 else None

    dc = await discount_service.create_and_notify_discount(
        code=data["dc_code"],
        discount_type=data["dc_type"],
        value=int(data["dc_val"]),
        valid_from=now if hours > 0 else None,
        valid_until=valid_until,
        max_uses=int(data["dc_max_uses"]),
        owner_tg_id=data.get("dc_owner"),
        target_config_type_id=data.get("dc_config_type_id"),
        is_first_purchase_only=fp_only,
    )
    await safe_edit_message(
        query,
        text=f"✅ کد <code>{dc.code}</code> ساخته شد"
        + (" و به کلاینت انتخاب‌شده ارسال گردید!" if dc.owner_tg_id else "!"),
        reply_markup=_back_to_admin_kb("adm:discounts"),
    )
    await query.answer()


@router.callback_query(F.data == "adm:ref_settings")
async def cb_ref_settings(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()

    mode_fa = (
        "عضویت با لینک دعوت"
        if s.referral_mode == ReferralMode.SIGNUP.value
        else "خرید توسط فرد دعوت‌شده"
    )
    lock_fa = "🟢 قفل تا زمان مصرف جایزه قبلی" if s.referral_lock_until_used else "⚪ بدون قفل"
    text = (
        "🤝 <b>تنظیمات ایونت جایزهٔ دعوت دوستان</b>\n\n"
        f"📊 وضعیت: <b>{'فعال' if s.referral_enabled else 'غیرفعال'}</b>\n"
        f"🎯 مبنای محاسبه: <b>{mode_fa}</b>\n"
        f"🔢 حد نصاب: هر <b>{s.referral_threshold} نفر</b>\n"
        f"🎁 جایزه: <b>{s.referral_reward_value:,} تومان</b> (کد اختصاصی)\n"
        f"🔒 قانون قفل: <b>{lock_fa}</b>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⏸ غیرفعال" if s.referral_enabled else "▶️ فعال",
                    callback_data="adm:ref_tog",
                ),
                InlineKeyboardButton(
                    text="🔄 تغییر به خرید" if s.referral_mode == "signup" else "🔄 تغییر به عضویت",
                    callback_data="adm:ref_mode",
                ),
            ],
            [
                InlineKeyboardButton(text="🔒 تغییر قفل مصرف جایزه", callback_data="adm:ref_lock"),
                InlineKeyboardButton(text="✏️ تغییر حد نصاب و مبلغ", callback_data="adm:ref_edit"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:discounts")],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "adm:ref_tog")
async def cb_ref_tog(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        repo = BotSettingsRepository(session)
        s = await repo.get()
        await repo.update(referral_enabled=not s.referral_enabled)
    await cb_ref_settings(query, state, db_manager)


@router.callback_query(F.data == "adm:ref_mode")
async def cb_ref_mode(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        repo = BotSettingsRepository(session)
        s = await repo.get()
        nxt = (
            ReferralMode.PURCHASE.value
            if s.referral_mode == ReferralMode.SIGNUP.value
            else ReferralMode.SIGNUP.value
        )
        await repo.update(referral_mode=nxt)
    await cb_ref_settings(query, state, db_manager)


@router.callback_query(F.data == "adm:ref_lock")
async def cb_ref_lock(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        repo = BotSettingsRepository(session)
        s = await repo.get()
        await repo.update(referral_lock_until_used=not s.referral_lock_until_used)
    await cb_ref_settings(query, state, db_manager)


@router.callback_query(F.data == "adm:ref_edit")
async def cb_ref_edit(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.ref_threshold)
    await safe_edit_message(
        query,
        text="🔢 هر چند دعوت موفق یک کد تخفیف جایزه ساخته شود؟ (مثلاً <code>5</code>):",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.ref_threshold)
async def msg_ref_th(message: Message, state: FSMContext):
    raw = (message.text or "").strip()
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ عدد صحیح مثبت وارد کنید.")
        return
    await state.update_data(ref_th=int(raw))
    await state.set_state(AdminStoreSG.ref_reward_val)
    await message.answer("💵 مبلغ کد تخفیف جایزه به تومان چقدر باشد؟ (مثلاً <code>50000</code>):")


@router.message(AdminStoreSG.ref_reward_val)
async def msg_ref_rv(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (message.text or "").strip().replace(",", "")
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ عدد صحیح مثبت وارد کنید.")
        return
    data = await state.get_data()
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            referral_threshold=int(data["ref_th"]),
            referral_reward_type=DiscountType.FIXED.value,
            referral_reward_value=int(raw),
        )
    await message.answer(
        "✅ تنظیمات جایزه دعوت ذخیره شد.", reply_markup=_back_to_admin_kb("adm:ref_settings")
    )


@router.callback_query(F.data == "adm:first_promo")
async def cb_first_promo(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⏸ غیرفعال کردن" if s.first_purchase_discount_enabled else "▶️ فعال کردن",
                    callback_data="adm:fp_tog",
                ),
                InlineKeyboardButton(text="✏️ تنظیم درصد تخفیف", callback_data="adm:fp_edit"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:discounts")],
        ]
    )
    await safe_edit_message(
        query,
        text=f"🎊 <b>تخفیف خودکار اولین خرید کاربران جدید</b>\n\nوضعیت: <b>{'فعال' if s.first_purchase_discount_enabled else 'غیرفعال'}</b> ({s.first_purchase_discount_value}٪)",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data == "adm:fp_tog")
async def cb_fp_tog(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        repo = BotSettingsRepository(session)
        s = await repo.get()
        await repo.update(first_purchase_discount_enabled=not s.first_purchase_discount_enabled)
    await cb_first_promo(query, state, db_manager)


@router.callback_query(F.data == "adm:fp_edit")
async def cb_fp_edit(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStoreSG.fp_val)
    await safe_edit_message(
        query,
        text="🎊 درصد تخفیف خودکار خرید اول را وارد کنید (مثلاً <code>15</code>):",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(AdminStoreSG.fp_val)
async def msg_fp_val(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (message.text or "").strip()
    if not raw.isdigit() or int(raw) <= 0 or int(raw) > 100:
        await message.answer("⚠️ عددی بین 1 تا 100 وارد کنید.")
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            first_purchase_discount_enabled=True,
            first_purchase_discount_type=DiscountType.PERCENT.value,
            first_purchase_discount_value=int(raw),
        )
    await message.answer(
        "✅ تخفیف اولین خرید تنظیم و فعال شد.", reply_markup=_back_to_admin_kb("adm:first_promo")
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
