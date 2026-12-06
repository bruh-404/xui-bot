import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    ConfigTypeRepository,
    PanelServerRepository,
    StoreCategoryRepository,
)
from bot.handlers.middlewares import safe_edit_message
from bot.panel.client import PanelClient
from bot.panel.manager import PanelManager
from bot.panel.regions import REGION_CATALOG, detect_region_for_url, format_region_label
from bot.services.store import StoreService
from bot.ui import texts_fa

logger = logging.getLogger(__name__)

router = Router(name="admin_panels_router")


class AdminPanelsSG(StatesGroup):
    panel_add_name = State()
    panel_add_url = State()
    panel_add_user = State()
    panel_add_pass = State()
    panel_add_region_custom = State()

    cat_add_name = State()
    cat_rename = State()
    set_gift_ttl = State()
    set_lreset_cd = State()


def _back_kb(back_cb: str = "nav:admin_panel") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=back_cb),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ]
        ]
    )


def _region_picker_keyboard(callback_prefix: str, back_cb: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    codes = list(REGION_CATALOG.keys())
    for i in range(0, len(codes), 3):
        row = []
        for cc in codes[i : i + 3]:
            flag, names = REGION_CATALOG[cc]
            row.append(
                InlineKeyboardButton(
                    text=f"{flag} {names['fa']}",
                    callback_data=f"{callback_prefix}:{cc}",
                )
            )
        rows.append(row)
    rows.append(
        [InlineKeyboardButton(text="➖ بدون ریجن", callback_data=f"{callback_prefix}:NONE")]
    )
    rows.append([InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=back_cb)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(F.data == "adm:panels")
async def cb_panels_list(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        panels = await PanelServerRepository(session).list_all(active_only=False)

    lines = [
        "🖥 <b>مدیریت پنل‌های سنایی (3x-ui)</b>\n",
        "می‌توانید چندین پنل با ریجن‌های مختلف به ربات متصل کنید و هنگام ساخت نوع کانفیگ، پنل مورد نظر را انتخاب نمایید.",
    ]
    rows: list[list[InlineKeyboardButton]] = []
    for p in panels:
        st = "🟢" if p.is_active else "⚫"
        def_tag = " ⭐" if p.is_default else ""
        reg = format_region_label(p.region_code, p.region_flag, p.region_name, lang="fa")
        reg_part = f" ({reg})" if reg else ""
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"\u200f{st} {p.name}{reg_part}{def_tag}",
                    callback_data=f"adm:panel_view:{p.id}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="➕ افزودن پنل جدید", callback_data="adm:panel_add")])
    rows.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin_panel"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query, text="\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await query.answer()


async def _render_panel_detail(
    target: CallbackQuery | Message, db_manager: DatabaseManager, panel_id: int
) -> None:
    async with db_manager.session() as session:
        p = await PanelServerRepository(session).get_by_id(panel_id)
    if not p:
        if isinstance(target, CallbackQuery):
            await target.answer("پنل یافت نشد.", show_alert=True)
        return
    reg = (
        format_region_label(p.region_code, p.region_flag, p.region_name, lang="fa") or "تنظیم نشده"
    )
    st_lbl = "🟢 فعال" if p.is_active else "⚫ غیرفعال"
    text = (
        f"🖥 <b>مشخصات پنل: {p.name}</b>\n\n"
        f"🌍 ریجن: <b>{reg}</b>\n"
        f"🔗 آدرس: <code>{p.base_url}</code>\n"
        f"👤 نام کاربری: <code>{p.username}</code>\n"
        f"⭐ پیش‌فرض: <b>{'بله' if p.is_default else 'خیر'}</b>  |  وضعیت: <b>{st_lbl}</b>"
    )
    rows = [
        [
            InlineKeyboardButton(text="🔍 تست اتصال پنل", callback_data=f"adm:panel_test:{p.id}"),
            InlineKeyboardButton(
                text="🌍 تغییر ریجن و پرچم", callback_data=f"adm:panel_reg:{p.id}"
            ),
        ],
        [
            InlineKeyboardButton(
                text="🔴 غیرفعال" if p.is_active else "🟢 فعال",
                callback_data=f"adm:panel_tog:{p.id}",
            ),
            InlineKeyboardButton(text="⭐ تنظیم پیش‌فرض", callback_data=f"adm:panel_def:{p.id}"),
        ],
    ]
    if not p.is_default:
        rows.append([InlineKeyboardButton(text="🗑 حذف پنل", callback_data=f"adm:panel_del:{p.id}")])
    rows.append(
        [
            InlineKeyboardButton(text="🔙 لیست پنل‌ها", callback_data="adm:panels"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=text, reply_markup=kb)
    else:
        await target.answer(text=text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data.startswith("adm:panel_view:"))
async def cb_panel_view(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    pid = int(query.data.split(":")[2])
    await _render_panel_detail(query, db_manager, pid)
    await query.answer()


@router.callback_query(F.data.startswith("adm:panel_test:"))
async def cb_panel_test(
    query: CallbackQuery, db_manager: DatabaseManager, panel_manager: PanelManager | None = None
):
    pid = int(query.data.split(":")[2])
    await query.answer("⏳ در حال تست اتصال به پنل...")
    try:
        if panel_manager is not None:
            adapter = await panel_manager.get_adapter(pid)
            inbounds = await adapter.list_inbounds()
            await query.message.answer(
                f"✅ اتصال موفق بود! نسخه آداپتر: <b>{adapter.version_name}</b> | تعداد اینباند: <b>{len(inbounds)}</b>",
                parse_mode="HTML",
            )
    except Exception as e:
        await query.message.answer(
            f"❌ خطا در اتصال به پنل:\n<code>{str(e)[:250]}</code>", parse_mode="HTML"
        )


@router.callback_query(F.data.startswith("adm:panel_reg:"))
async def cb_panel_change_region(query: CallbackQuery):
    pid = int(query.data.split(":")[2])
    await safe_edit_message(
        query,
        text="🌍 کشور / ریجن این پنل را انتخاب کنید:",
        reply_markup=_region_picker_keyboard(f"adm:panel_setreg:{pid}", f"adm:panel_view:{pid}"),
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:panel_setreg:"))
async def cb_panel_set_region(query: CallbackQuery, db_manager: DatabaseManager):
    parts = query.data.split(":")
    pid, cc = int(parts[2]), parts[3]
    if cc == "NONE":
        flag, rname, rcode = "", "", ""
    else:
        flag, names = REGION_CATALOG.get(cc, ("", {"en": cc}))
        rname = names["en"]
        rcode = cc
    async with db_manager.session() as session:
        await PanelServerRepository(session).update(
            pid, region_code=rcode, region_flag=flag, region_name=rname
        )
    await query.answer("✅ ریجن پنل به‌روزرسانی شد.")
    await _render_panel_detail(query, db_manager, pid)


@router.callback_query(F.data.startswith("adm:panel_tog:"))
async def cb_panel_toggle(
    query: CallbackQuery, db_manager: DatabaseManager, panel_manager: PanelManager | None = None
):
    pid = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        repo = PanelServerRepository(session)
        p = await repo.get_by_id(pid)
        if not p:
            await query.answer("پنل یافت نشد.", show_alert=True)
            return
        await repo.update(pid, is_active=not p.is_active)
    if panel_manager:
        await panel_manager.invalidate(pid)
    await query.answer("✅ وضعیت پنل تغییر کرد.")
    await _render_panel_detail(query, db_manager, pid)


@router.callback_query(F.data.startswith("adm:panel_def:"))
async def cb_panel_set_default(query: CallbackQuery, db_manager: DatabaseManager):
    pid = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await PanelServerRepository(session).update(pid, is_default=True)
    await query.answer("⭐ به‌عنوان پنل پیش‌فرض تنظیم شد.")
    await _render_panel_detail(query, db_manager, pid)


@router.callback_query(F.data.startswith("adm:panel_del:"))
async def cb_panel_delete(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    panel_manager: PanelManager | None = None,
):
    pid = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        repo = PanelServerRepository(session)
        p = await repo.get_by_id(pid)
        if not p or p.is_default:
            await query.answer("⚠️ پنل پیش‌فرض قابل حذف نیست.", show_alert=True)
            return
        await repo.delete(pid)
    if panel_manager:
        await panel_manager.invalidate(pid)
    await query.answer("🗑 پنل حذف شد.")
    await cb_panels_list(query, state, db_manager)


@router.callback_query(F.data == "adm:panel_add")
async def cb_panel_add_start(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminPanelsSG.panel_add_name)
    await safe_edit_message(
        query,
        text="🖥 نام دلخواه برای این پنل وارد کنید (مثلاً <code>پنل آلمان ۱</code>):",
        reply_markup=_back_kb("adm:panels"),
    )
    await query.answer()


@router.message(AdminPanelsSG.panel_add_name)
async def msg_panel_add_name(message: Message, state: FSMContext):
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("⚠️ نام معتبر وارد کنید.")
        return
    await state.update_data(p_name=name)
    await state.set_state(AdminPanelsSG.panel_add_url)
    await message.answer(
        "🔗 آدرس کامل پنل 3x-ui را بفرستید (شامل پورت و webBasePath، مثلاً <code>https://de.example.com:2053/panelpath</code>):",
        parse_mode="HTML",
    )


@router.message(AdminPanelsSG.panel_add_url)
async def msg_panel_add_url(message: Message, state: FSMContext):
    url = (message.text or "").strip().rstrip("/")
    if not (url.startswith("http://") or url.startswith("https://")):
        await message.answer("⚠️ آدرس باید با http:// یا https:// شروع شود.")
        return
    await state.update_data(p_url=url)
    await state.set_state(AdminPanelsSG.panel_add_user)
    await message.answer("👤 نام کاربری (Username) ورود به پنل را وارد کنید:")


@router.message(AdminPanelsSG.panel_add_user)
async def msg_panel_add_user(message: Message, state: FSMContext):
    await state.update_data(p_user=(message.text or "").strip())
    await state.set_state(AdminPanelsSG.panel_add_pass)
    await message.answer("🔑 رمز عبور (Password) ورود به پنل را وارد کنید:")


@router.message(AdminPanelsSG.panel_add_pass)
async def msg_panel_add_pass(message: Message, state: FSMContext, db_manager: DatabaseManager):
    pwd = (message.text or "").strip()
    try:
        await message.delete()
    except Exception:
        pass
    data = await state.get_data()
    test_client = PanelClient(
        base_url=data["p_url"],
        username=data["p_user"],
        password=pwd,
        verify_ssl=False,
        timeout=15.0,
    )
    try:
        adapter = await test_client.detect_version_and_init_adapter()
        ver = adapter.version_name
    except Exception as e:
        await test_client.close()
        await message.answer(
            f"❌ اتصال به پنل ناموفق بود:\n<code>{str(e)[:250]}</code>\nلطفاً دوباره رمز را بفرستید یا انصراف دهید.",
            reply_markup=_back_kb("adm:panels"),
            parse_mode="HTML",
        )
        return
    await test_client.close()

    cc, flag, cname = await detect_region_for_url(data["p_url"])
    async with db_manager.session() as session:
        panel = await PanelServerRepository(session).create(
            name=data["p_name"],
            base_url=data["p_url"],
            username=data["p_user"],
            password=pwd,
            region_code=cc,
            region_flag=flag,
            region_name=cname,
            is_default=False,
        )
    await state.clear()
    reg_disp = format_region_label(cc, flag, cname, lang="fa") or "تشخیص داده نشد"
    await message.answer(
        f"✅ پنل <b>«{panel.name}»</b> متصل و ذخیره شد! (نسخه: {ver})\n"
        f"🌍 ریجن تشخیص‌داده‌شده: <b>{reg_disp}</b>\n\n"
        "<i>در صورت نیاز می‌توانید ریجن را همینجا تغییر دهید:</i>",
        reply_markup=_region_picker_keyboard(
            f"adm:panel_setreg:{panel.id}", f"adm:panel_view:{panel.id}"
        ),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "adm:categories")
async def cb_categories_list(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        cats = await StoreCategoryRepository(session).list_all(active_only=False)

    lines = [
        "📦 <b>مدیریت پکیج‌ها (دسته‌بندی صفحه اول خرید)</b>\n",
        "<i>وقتی پکیج بسازید، در صفحه اول خرید به‌جای نمایش مستقیم انواع کانفیگ، ابتدا پکیج‌ها و سپس داخل هر پکیج انواع کانفیگ و بسته‌های آن نمایش داده می‌شوند.</i>",
    ]
    rows: list[list[InlineKeyboardButton]] = []
    for cat in cats:
        st = "🟢" if cat.is_active else "⚫"
        cnt = len(cat.config_types)
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"\u200f{st} 📦 {cat.name} ({cnt} نوع کانفیگ)",
                    callback_data=f"adm:cat_view:{cat.id}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="➕ ساخت پکیج جدید", callback_data="adm:cat_add")])
    rows.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin_panel"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query, text="\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await query.answer()


async def _render_cat_detail(
    target: CallbackQuery | Message, db_manager: DatabaseManager, cat_id: int
) -> None:
    async with db_manager.session() as session:
        cat = await StoreCategoryRepository(session).get_by_id(cat_id)
        cts = await ConfigTypeRepository(session).list_all(active_only=False)
    if not cat:
        if isinstance(target, CallbackQuery):
            await target.answer("پکیج یافت نشد.", show_alert=True)
        return
    st_lbl = "🟢 فعال" if cat.is_active else "⚫ غیرفعال"
    text = (
        f"📦 <b>مدیریت پکیج: {cat.name}</b>\n"
        f"وضعیت: <b>{st_lbl}</b>\n\n"
        "<i>روی هر نوع کانفیگ بزنید تا به این پکیج اضافه یا از آن جدا شود:</i>"
    )
    rows: list[list[InlineKeyboardButton]] = []
    for ct in cts:
        mark = "✅" if ct.category_id == cat.id else "⬜"
        reg = (
            format_region_label(ct.panel.region_code, ct.panel.region_flag, ct.panel.region_name)
            if ct.panel
            else ""
        )
        reg_s = f" ({reg})" if reg else ""
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"\u200f{mark} {ct.name}{reg_s}",
                    callback_data=f"adm:cat_ct:{cat.id}:{ct.id}",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(text="✏️ تغییر نام", callback_data=f"adm:cat_ren:{cat.id}"),
            InlineKeyboardButton(
                text="🔴 غیرفعال" if cat.is_active else "🟢 فعال",
                callback_data=f"adm:cat_tog:{cat.id}",
            ),
        ]
    )
    rows.append([InlineKeyboardButton(text="🗑 حذف پکیج", callback_data=f"adm:cat_del:{cat.id}")])
    rows.append(
        [
            InlineKeyboardButton(text="🔙 لیست پکیج‌ها", callback_data="adm:categories"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=text, reply_markup=kb)
    else:
        await target.answer(text=text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "adm:cat_add")
async def cb_cat_add_start(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminPanelsSG.cat_add_name)
    await safe_edit_message(
        query,
        text="📦 نام پکیج جدید را وارد کنید (مثلاً <code>پکیج اقتصادی</code> یا <code>پکیج VIP</code>):",
        reply_markup=_back_kb("adm:categories"),
    )
    await query.answer()


@router.message(AdminPanelsSG.cat_add_name)
async def msg_cat_add_name(message: Message, state: FSMContext, db_manager: DatabaseManager):
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("⚠️ نام معتبر وارد کنید.")
        return
    await state.clear()
    async with db_manager.session() as session:
        cat = await StoreCategoryRepository(session).create(name=name)
    await _render_cat_detail(message, db_manager, cat.id)


@router.callback_query(F.data.startswith("adm:cat_view:"))
async def cb_cat_view(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    cat_id = int(query.data.split(":")[2])
    await _render_cat_detail(query, db_manager, cat_id)
    await query.answer()


@router.callback_query(F.data.startswith("adm:cat_ct:"))
async def cb_cat_toggle_ct(query: CallbackQuery, db_manager: DatabaseManager):
    parts = query.data.split(":")
    cat_id, ct_id = int(parts[2]), int(parts[3])
    async with db_manager.session() as session:
        ct_repo = ConfigTypeRepository(session)
        ct = await ct_repo.get_by_id(ct_id)
        if not ct:
            await query.answer("یافت نشد.", show_alert=True)
            return
        new_cat = None if ct.category_id == cat_id else cat_id
        await ct_repo.update(ct_id, category_id=new_cat)
    await _render_cat_detail(query, db_manager, cat_id)
    await query.answer()


@router.callback_query(F.data.startswith("adm:cat_ren:"))
async def cb_cat_rename(query: CallbackQuery, state: FSMContext):
    cat_id = int(query.data.split(":")[2])
    await state.update_data(ren_cat_id=cat_id)
    await state.set_state(AdminPanelsSG.cat_rename)
    await safe_edit_message(
        query,
        text="✏️ نام جدید این پکیج را وارد کنید:",
        reply_markup=_back_kb(f"adm:cat_view:{cat_id}"),
    )
    await query.answer()


@router.message(AdminPanelsSG.cat_rename)
async def msg_cat_rename(message: Message, state: FSMContext, db_manager: DatabaseManager):
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("⚠️ نام معتبر وارد کنید.")
        return
    data = await state.get_data()
    cat_id = int(data["ren_cat_id"])
    await state.clear()
    async with db_manager.session() as session:
        await StoreCategoryRepository(session).update(cat_id, name=name)
    await _render_cat_detail(message, db_manager, cat_id)


@router.callback_query(F.data.startswith("adm:cat_tog:"))
async def cb_cat_toggle(query: CallbackQuery, db_manager: DatabaseManager):
    cat_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        repo = StoreCategoryRepository(session)
        cat = await repo.get_by_id(cat_id)
        if not cat:
            await query.answer("یافت نشد.", show_alert=True)
            return
        await repo.update(cat_id, is_active=not cat.is_active)
    await _render_cat_detail(query, db_manager, cat_id)
    await query.answer("✅ وضعیت تغییر کرد.")


@router.callback_query(F.data.startswith("adm:cat_del:"))
async def cb_cat_delete(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    cat_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await StoreCategoryRepository(session).delete(cat_id)
    await query.answer("🗑 پکیج حذف شد.")
    await cb_categories_list(query, state, db_manager)


_FEATURE_TOGGLES = [
    ("show_region_enabled", "🌍 نمایش ریجن و پرچم سرور"),
    ("extra_traffic_enabled", "➕ خرید ترافیک اضافه (گیگی)"),
    ("auto_renew_enabled", "🔄 تمدید خودکار (بلوکه کیف پول)"),
    ("fair_use_auto_reset_enabled", "♾ ریست خودکار حجم نامحدود (بدون تأیید)"),
    ("expiry_reminders_enabled", "🔔 یادآور اتمام زمان (۳ و ۱ روز مانده)"),
    ("traffic_alerts_enabled", "📊 هشدار کمبود حجم (۱۰٪ / ۱ گیگ / اتمام)"),
    ("link_reset_enabled", "🔐 ریست لینک اشتراک / تغییر UUID توسط کاربر"),
    ("gifts_enabled", "🎁 سیستم کادو و کارت هدیه"),
    ("gift_direct_enabled", "👤 کادو مستقیم با آیدی/یوزرنیم"),
    ("gift_code_enabled", "🎟 کادو با کد هدیه زمان‌دار"),
]


@router.callback_query(F.data == "adm:feature_toggles")
async def cb_feature_toggles(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()

    rows: list[list[InlineKeyboardButton]] = []
    for field, label in _FEATURE_TOGGLES:
        val = bool(getattr(s, field, False))
        icon = "🟢" if val else "🔴"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"\u200f{icon} {label}",
                    callback_data=f"adm:ftog:{field}",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text=f"⏳ اعتبار کد هدیه: {s.gift_code_ttl_hours} ساعت",
                callback_data="adm:set_gift_ttl",
            ),
            InlineKeyboardButton(
                text=f"⏱ کول‌داون ریست لینک: {s.link_reset_cooldown_minutes} دقیقه",
                callback_data="adm:set_lreset_cd",
            ),
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:store_settings"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query,
        text=(
            "🎛 <b>کنترل قابلیت‌های پیشرفتهٔ فروشگاه</b>\n\n"
            "روی هر قابلیت بزنید تا فعال (🟢) یا غیرفعال (🔴) شود:"
        ),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:ftog:"))
async def cb_toggle_feature(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    field = query.data.split(":")[2]
    valid_fields = {f for f, _ in _FEATURE_TOGGLES}
    if field not in valid_fields:
        await query.answer("نامعتبر", show_alert=True)
        return
    async with db_manager.session() as session:
        repo = BotSettingsRepository(session)
        s = await repo.get()
        cur = bool(getattr(s, field, False))
        await repo.update(**{field: not cur})
    await cb_feature_toggles(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:fureset_ok:"))
async def cb_fair_use_reset_approve(
    query: CallbackQuery, store_service: StoreService | None = None
):
    if store_service is None:
        await query.answer("سرویس متصل نیست.", show_alert=True)
        return
    uid = int(query.data.split(":")[2])
    ok, msg = await store_service.approve_fair_use_reset(uid, query.from_user.id)
    await query.answer(msg[:180], show_alert=True)
    if ok and query.message:
        await safe_edit_message(query, text=f"{query.message.text or ''}\n\n{msg}")


@router.callback_query(F.data.startswith("adm:fureset_no:"))
async def cb_fair_use_reset_reject(query: CallbackQuery, store_service: StoreService | None = None):
    if store_service is None:
        await query.answer("سرویس متصل نیست.", show_alert=True)
        return
    uid = int(query.data.split(":")[2])
    ok, msg = await store_service.reject_fair_use_reset(uid, query.from_user.id)
    await query.answer(msg[:180], show_alert=True)
    if ok and query.message:
        await safe_edit_message(query, text=f"{query.message.text or ''}\n\n{msg}")


@router.callback_query(F.data == "adm:set_gift_ttl")
async def cb_set_gift_ttl(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminPanelsSG.set_gift_ttl)
    await safe_edit_message(
        query,
        text="⏳ مدت اعتبار کد هدیه به <b>ساعت</b> را وارد کنید (مثلاً <code>48</code> یا <code>24</code>):",
        reply_markup=_back_kb("adm:feature_toggles"),
    )
    await query.answer()


@router.message(AdminPanelsSG.set_gift_ttl)
async def msg_set_gift_ttl(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (
        (message.text or "")
        .strip()
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if not raw.isdigit() or not (1 <= int(raw) <= 8760):
        await message.answer("⚠️ عدد صحیح بین ۱ تا ۸۷۶۰ ساعت وارد کنید.")
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(gift_code_ttl_hours=int(raw))
    await message.answer(
        f"✅ مدت اعتبار کد هدیه روی <b>{int(raw)} ساعت</b> ذخیره شد.",
        reply_markup=_back_kb("adm:feature_toggles"),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "adm:set_lreset_cd")
async def cb_set_lreset_cd(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminPanelsSG.set_lreset_cd)
    await safe_edit_message(
        query,
        text="⏱ فاصله زمانی مجاز بین دو ریست لینک (به <b>دقیقه</b>) را وارد کنید (<code>0</code> = بدون محدودیت):",
        reply_markup=_back_kb("adm:feature_toggles"),
    )
    await query.answer()


@router.message(AdminPanelsSG.set_lreset_cd)
async def msg_set_lreset_cd(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (
        (message.text or "")
        .strip()
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if not raw.isdigit() or not (0 <= int(raw) <= 43200):
        await message.answer("⚠️ عدد صحیح غیرمنفی وارد کنید.")
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(link_reset_cooldown_minutes=int(raw))
    await message.answer(
        f"✅ کول‌داون ریست لینک روی <b>{int(raw)} دقیقه</b> ذخیره شد.",
        reply_markup=_back_kb("adm:feature_toggles"),
        parse_mode="HTML",
    )
