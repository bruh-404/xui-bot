import html
import logging
import re
from pathlib import Path

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from bot.db.phase4_repository import ClientAppRepository, TutorialRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import BotSettingsRepository
from bot.handlers.middlewares import safe_edit_message
from bot.services.apps_tutorials import AppsTutorialsService, build_one_click_url
from bot.services.store import StoreService
from bot.ui import texts_fa
from bot.ui.formatters import format_jalali_date
from bot.ui.i18n import tr

logger = logging.getLogger(__name__)

router = Router(name="apps_tutorials_router")


class AppsAdminSG(StatesGroup):
    edit_app_url = State()
    attach_app_file = State()
    set_update_hours = State()
    tut_add_slug = State()
    tut_add_title = State()
    tut_add_body = State()
    tut_edit_body = State()
    tut_edit_media = State()


_PLATFORM_LABELS = {
    "android": ("🤖 اندروید (Android)", "🤖 Android", "🤖 Android"),
    "ios": ("🍏 آیفون / آیپد (iOS)", "🍏 iPhone / iPad (iOS)", "🍏 iPhone / iPad (iOS)"),
    "desktop": ("💻 ویندوز / مک / لینوکس", "💻 Windows / Mac / Linux", "💻 Windows / Mac / Linux"),
}


def _plat_label(platform: str, lang: str) -> str:
    pair = _PLATFORM_LABELS.get(platform, (platform, platform, platform))
    return pair[0] if lang == "fa" else (pair[1] if lang == "en" else pair[2])


@router.callback_query(F.data == "cust:apps")
async def cb_customer_apps_hub(query: CallbackQuery, lang: str = "fa"):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=_plat_label("android", lang), callback_data="apps:plat:android"
                )
            ],
            [InlineKeyboardButton(text=_plat_label("ios", lang), callback_data="apps:plat:ios")],
            [
                InlineKeyboardButton(
                    text=_plat_label("desktop", lang), callback_data="apps:plat:desktop"
                )
            ],
            [InlineKeyboardButton(text=tr(lang, "BTN_TUTORIALS_LIST"), callback_data="tut:list")],
            [InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu")],
        ]
    )
    await safe_edit_message(query, text=tr(lang, "APPS_HUB_TITLE"), reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("apps:plat:"))
async def cb_customer_apps_by_platform(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    lang: str = "fa",
):
    platform = query.data.split(":")[2]
    async with db_manager.session() as session:
        apps = await ClientAppRepository(session).list_all(platform=platform, active_only=True)
    if not apps:
        await query.answer(tr(lang, "APPS_NONE_AVAILABLE"), show_alert=True)
        return
    rows: list[list[InlineKeyboardButton]] = []
    for a in apps:
        ver = f" ({a.latest_version})" if a.latest_version else ""
        row = [InlineKeyboardButton(text=f"⬇️ {a.name}{ver}", url=a.download_url)]
        if a.telegram_file_id:
            row.append(
                InlineKeyboardButton(
                    text=tr(lang, "BTN_APP_TG_FILE"), callback_data=f"apps:dlfile:{a.id}"
                )
            )
        rows.append(row)
    rows.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_TUTORIALS_LIST"), callback_data="tut:list"),
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="cust:apps"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query,
        text=tr(lang, "APPS_PLATFORM_LIST", platform=_plat_label(platform, lang)),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data.startswith("apps:dlfile:"))
async def cb_send_app_telegram_file(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    lang: str = "fa",
):
    app_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        app = await ClientAppRepository(session).get_by_id(app_id)
    if not app or not app.telegram_file_id:
        await query.answer(tr(lang, "APP_FILE_NOT_SET"), show_alert=True)
        return
    if query.message:
        await query.message.answer_document(
            document=app.telegram_file_id,
            caption=f"📱 <b>{html.escape(app.name)}</b>"
            + (f" ({app.latest_version})" if app.latest_version else ""),
            parse_mode="HTML",
        )
    await query.answer()


@router.callback_query(F.data.startswith("mypkg:open_apps:"))
async def cb_mypkg_one_click_platforms(query: CallbackQuery, lang: str = "fa"):
    bot_user_id = int(query.data.split(":")[2])
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=_plat_label("android", lang),
                    callback_data=f"mypkg:1click:{bot_user_id}:android",
                )
            ],
            [
                InlineKeyboardButton(
                    text=_plat_label("ios", lang),
                    callback_data=f"mypkg:1click:{bot_user_id}:ios",
                )
            ],
            [
                InlineKeyboardButton(
                    text=_plat_label("desktop", lang),
                    callback_data=f"mypkg:1click:{bot_user_id}:desktop",
                )
            ],
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_BACK"), callback_data=f"mypkg:view:{bot_user_id}"
                )
            ],
        ]
    )
    await safe_edit_message(query, text=tr(lang, "ONE_CLICK_CHOOSE_PLATFORM"), reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("mypkg:1click:"))
async def cb_mypkg_one_click_buttons(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    store_service: StoreService,
    apps_service: AppsTutorialsService,
    lang: str = "fa",
):
    parts = query.data.split(":")
    bot_user_id, platform = int(parts[2]), parts[3]
    try:
        card = await store_service.get_customer_package_details(query.from_user.id, bot_user_id)
    except Exception:
        await query.answer(tr(lang, "SERVICE_NOT_FOUND"), show_alert=True)
        return
    sub_url = card["sub_url"]
    prof_name = card["user"].name
    base_url = await apps_service.get_effective_webapp_url()

    async with db_manager.session() as session:
        apps = await ClientAppRepository(session).list_all(platform=platform, active_only=True)

    rows: list[list[InlineKeyboardButton]] = []
    for a in apps:
        redir = build_one_click_url(base_url, a.slug, sub_url, prof_name) if base_url else None
        if redir:
            rows.append([InlineKeyboardButton(text=f"⚡ {a.name}", url=redir)])
        else:
            rows.append([InlineKeyboardButton(text=f"⬇️ {a.name}", url=a.download_url)])
    rows.append(
        [
            InlineKeyboardButton(
                text=tr(lang, "BTN_BACK"), callback_data=f"mypkg:open_apps:{bot_user_id}"
            ),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query,
        text=tr(lang, "ONE_CLICK_APP_PROMPT", name=prof_name, sub_url=sub_url),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data == "tut:list")
async def cb_customer_tutorials_list(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    apps_service: AppsTutorialsService,
    lang: str = "fa",
):
    async with db_manager.session() as session:
        items = await TutorialRepository(session).list_all(active_only=True)
    if not items:
        await query.answer(tr(lang, "TUTORIALS_EMPTY"), show_alert=True)
        return
    rows: list[list[InlineKeyboardButton]] = []
    for it in items:
        title, _ = await apps_service.get_tutorial_localized(it, lang=lang)
        rows.append([InlineKeyboardButton(text=title, callback_data=f"tut:view:{it.id}")])
    rows.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="cust:apps"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query,
        text=tr(lang, "TUTORIALS_TITLE"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data.startswith("tut:view:"))
async def cb_customer_tutorial_view(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    apps_service: AppsTutorialsService,
    lang: str = "fa",
):
    tid = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        it = await TutorialRepository(session).get_by_id(tid)
    if not it or not it.is_active:
        await query.answer(tr(lang, "TUTORIALS_EMPTY"), show_alert=True)
        return
    title, body = await apps_service.get_tutorial_localized(it, lang=lang)
    caption = f"<b>{title}</b>\n\n{body}"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="tut:list"),
                InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
            ]
        ]
    )
    if query.message:
        if it.media_file_id:
            if it.media_type == "video":
                await query.message.answer_video(
                    video=it.media_file_id,
                    caption=caption[:1024],
                    reply_markup=kb,
                    parse_mode="HTML",
                )
            elif it.media_type == "photo":
                await query.message.answer_photo(
                    photo=it.media_file_id,
                    caption=caption[:1024],
                    reply_markup=kb,
                    parse_mode="HTML",
                )
            else:
                await query.message.answer_document(
                    document=it.media_file_id,
                    caption=caption[:1024],
                    reply_markup=kb,
                    parse_mode="HTML",
                )
            await query.answer()
            return
        if it.local_media_path and Path(it.local_media_path).exists():
            sent = await query.message.answer_video(
                video=FSInputFile(it.local_media_path),
                caption=caption[:1024],
                reply_markup=kb,
                parse_mode="HTML",
            )
            if sent and getattr(sent, "video", None):
                async with db_manager.session() as session:
                    await TutorialRepository(session).update(
                        it.id, media_file_id=sent.video.file_id, media_type="video"
                    )
            await query.answer()
            return
    await safe_edit_message(query, text=caption, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "adm:apps_menu")
async def cb_admin_apps_dashboard(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    await state.clear()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
        apps = await ClientAppRepository(session).list_all(active_only=False)
        tuts = await TutorialRepository(session).list_all(active_only=False)

    act_apps = sum(1 for a in apps if a.is_active)
    auto_lbl = "🟢 فعال" if s.apps_auto_update_enabled else "🔴 غیرفعال"
    last_chk = (
        format_jalali_date(s.apps_last_checked_at) if s.apps_last_checked_at else "هنوز چک نشده"
    )
    text = (
        "📱 <b>مدیریت اپلیکیشن‌ها، آپدیت لینک‌ها و آموزش‌ها</b>\n\n"
        f"🔹 اپلیکیشن‌های فعال: <b>{act_apps} / {len(apps)}</b>\n"
        f"🔹 آموزش‌های ثبت‌شده: <b>{len(tuts)}</b>\n"
        f"🔹 آپدیت خودکار لینک‌ها: <b>{auto_lbl}</b> (هر <b>{s.apps_auto_update_hours} ساعت</b>)\n"
        f"🔹 آخرین بررسی خودکار: <b>{last_chk}</b>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🤖 اپ‌های اندروید", callback_data="adm:apps_p:android"),
                InlineKeyboardButton(text="🍏 اپ‌های آیفون", callback_data="adm:apps_p:ios"),
            ],
            [
                InlineKeyboardButton(text="💻 اپ‌های دسکتاپ", callback_data="adm:apps_p:desktop"),
                InlineKeyboardButton(text="📚 مدیریت آموزش‌ها", callback_data="adm:tuts_list"),
            ],
            [
                InlineKeyboardButton(
                    text="🔄 بررسی و آپدیت دستی لینک‌ها (الان)", callback_data="adm:apps_refresh"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔴 خاموش کردن آپدیت خودکار"
                    if s.apps_auto_update_enabled
                    else "🟢 روشن کردن آپدیت خودکار",
                    callback_data="adm:apps_auto_tog",
                ),
                InlineKeyboardButton(
                    text=f"⏱ دوره چک ({s.apps_auto_update_hours}h)",
                    callback_data="adm:apps_auto_hrs",
                ),
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin_panel"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "adm:apps_refresh")
async def cb_admin_apps_refresh_now(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    apps_service: AppsTutorialsService,
):
    await query.answer("⏳ در حال بررسی GitHub و استورها...", show_alert=False)
    res = await apps_service.refresh_links(force=True)
    if query.message:
        fail_txt = f"\n⚠️ ناموفق: {', '.join(res.get('failed', []))}" if res.get("failed") else ""
        await query.message.answer(
            f"✅ بررسی لینک‌ها انجام شد!\n"
            f"🔎 بررسی‌شده: <b>{res['checked']}</b> | 🆕 بروزرسانی‌شده: <b>{res['updated']}</b>{fail_txt}",
            parse_mode="HTML",
        )
    await cb_admin_apps_dashboard(query, state, db_manager)


@router.callback_query(F.data == "adm:apps_auto_tog")
async def cb_admin_apps_auto_toggle(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    async with db_manager.session() as session:
        repo = BotSettingsRepository(session)
        s = await repo.get()
        await repo.update(apps_auto_update_enabled=not s.apps_auto_update_enabled)
    await cb_admin_apps_dashboard(query, state, db_manager)


@router.callback_query(F.data == "adm:apps_auto_hrs")
async def cb_admin_apps_auto_hours(query: CallbackQuery, state: FSMContext):
    await state.set_state(AppsAdminSG.set_update_hours)
    await safe_edit_message(
        query,
        text="⏱ بازه بررسی خودکار لینک اپلیکیشن‌ها به <b>ساعت</b> را وارد کنید (مثلاً <code>24</code>):",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:apps_menu")]
            ]
        ),
    )
    await query.answer()


@router.message(AppsAdminSG.set_update_hours)
async def msg_admin_apps_auto_hours(
    message: Message, state: FSMContext, db_manager: DatabaseManager
):
    raw = (
        (message.text or "")
        .strip()
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if not raw.isdigit() or not (1 <= int(raw) <= 720):
        await message.answer("⚠️ عدد صحیح بین ۱ تا ۷۲۰ ساعت وارد کنید.")
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(apps_auto_update_hours=int(raw))
    await message.answer(
        f"✅ دوره بررسی خودکار روی <b>{int(raw)} ساعت</b> ذخیره شد.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:apps_menu")]
            ]
        ),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("adm:apps_p:"))
async def cb_admin_apps_platform(query: CallbackQuery, db_manager: DatabaseManager):
    platform = query.data.split(":")[2]
    async with db_manager.session() as session:
        apps = await ClientAppRepository(session).list_all(platform=platform, active_only=False)
    rows: list[list[InlineKeyboardButton]] = []
    for a in apps:
        icon = "🟢" if a.is_active else "🔴"
        ok_mark = "✅" if a.last_status_ok else "⚠️"
        f_mark = " 📎" if a.telegram_file_id else ""
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{icon} {a.name} {ok_mark}{f_mark}", callback_data=f"adm:app_v:{a.id}"
                )
            ]
        )
    rows.append([InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:apps_menu")])
    await safe_edit_message(
        query,
        text=f"📱 <b>مدیریت اپلیکیشن‌های {_plat_label(platform, 'fa')}:</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:app_v:"))
async def cb_admin_app_view(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    app_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        a = await ClientAppRepository(session).get_by_id(app_id)
    if not a:
        await query.answer("یافت نشد.", show_alert=True)
        return
    st = "🟢 فعال" if a.is_active else "🔴 غیرفعال"
    f_st = f"📎 متصل ({a.telegram_file_name or 'فایل'})" if a.telegram_file_id else "ندارد"
    text = (
        f"📱 <b>{html.escape(a.name)}</b> (<code>{a.slug}</code>)\n\n"
        f"🔹 پلتفرم: <b>{a.platform}</b> | وضعیت: <b>{st}</b>\n"
        f"🔹 آخرین نسخه: <b>{a.latest_version or '—'}</b> | سلامت لینک: {'✅' if a.last_status_ok else '⚠️'}\n"
        f"🔹 فایل نصبی تلگرام: <b>{f_st}</b>\n"
        f"🔗 لینک دانلود:\n<code>{html.escape(a.download_url)}</code>\n\n"
        f"<i>💡 برای آپدیت سریع فایل از گروه فایل برنامه‌ها، فایل را با کپشن <code>#{a.slug}</code> در گروه فایل‌ها بفرستید.</i>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔴 غیرفعال" if a.is_active else "🟢 فعال",
                    callback_data=f"adm:app_tog:{a.id}",
                ),
                InlineKeyboardButton(text="✏️ ویرایش لینک", callback_data=f"adm:app_url:{a.id}"),
            ],
            [
                InlineKeyboardButton(
                    text="📎 آپلود/تغییر فایل نصبی", callback_data=f"adm:app_file:{a.id}"
                )
            ],
            [
                InlineKeyboardButton(
                    text=texts_fa.BTN_BACK, callback_data=f"adm:apps_p:{a.platform}"
                )
            ],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("adm:app_tog:"))
async def cb_admin_app_toggle(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    app_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        repo = ClientAppRepository(session)
        a = await repo.get_by_id(app_id)
        if a:
            await repo.update(app_id, is_active=not a.is_active)
    query.data = f"adm:app_v:{app_id}"
    await cb_admin_app_view(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:app_url:"))
async def cb_admin_app_edit_url(query: CallbackQuery, state: FSMContext):
    app_id = int(query.data.split(":")[2])
    await state.set_state(AppsAdminSG.edit_app_url)
    await state.update_data(edit_app_id=app_id)
    await safe_edit_message(
        query,
        text="🔗 لینک دانلود جدید این اپلیکیشن (با <code>https://</code>) را ارسال کنید:",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=texts_fa.BTN_CANCEL, callback_data=f"adm:app_v:{app_id}"
                    )
                ]
            ]
        ),
    )
    await query.answer()


@router.message(AppsAdminSG.edit_app_url)
async def msg_admin_app_edit_url(message: Message, state: FSMContext, db_manager: DatabaseManager):
    url = (message.text or "").strip()
    if not url.startswith(("http://", "https://")):
        await message.answer("⚠️ لینک باید با http:// یا https:// شروع شود.")
        return
    data = await state.get_data()
    app_id = int(data["edit_app_id"])
    await state.clear()
    async with db_manager.session() as session:
        await ClientAppRepository(session).update(app_id, download_url=url, last_status_ok=True)
    await message.answer(
        "✅ لینک دانلود بروزرسانی شد.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"adm:app_v:{app_id}")]
            ]
        ),
    )


@router.callback_query(F.data.startswith("adm:app_file:"))
async def cb_admin_app_attach_file(query: CallbackQuery, state: FSMContext):
    app_id = int(query.data.split(":")[2])
    await state.set_state(AppsAdminSG.attach_app_file)
    await state.update_data(edit_app_id=app_id)
    await safe_edit_message(
        query,
        text="📎 فایل نصبی اپلیکیشن (APK / EXE / ZIP / ...) را ارسال کنید:",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=texts_fa.BTN_CANCEL, callback_data=f"adm:app_v:{app_id}"
                    )
                ]
            ]
        ),
    )
    await query.answer()


@router.message(AppsAdminSG.attach_app_file)
async def msg_admin_app_attach_file(
    message: Message, state: FSMContext, db_manager: DatabaseManager
):
    if not message.document:
        await message.answer("⚠️ لطفاً یک فایل (Document) ارسال کنید.")
        return
    data = await state.get_data()
    app_id = int(data["edit_app_id"])
    await state.clear()
    async with db_manager.session() as session:
        await ClientAppRepository(session).update(
            app_id,
            telegram_file_id=message.document.file_id,
            telegram_file_name=message.document.file_name or "app",
        )
    await message.answer(
        "✅ فایل نصبی به این اپلیکیشن متصل شد.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"adm:app_v:{app_id}")]
            ]
        ),
    )


@router.callback_query(F.data == "adm:tuts_list")
async def cb_admin_tutorials_list(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    await state.clear()
    async with db_manager.session() as session:
        items = await TutorialRepository(session).list_all(active_only=False)
    rows: list[list[InlineKeyboardButton]] = []
    for it in items:
        icon = "🟢" if it.is_active else "🔴"
        rows.append(
            [InlineKeyboardButton(text=f"{icon} {it.title_fa}", callback_data=f"adm:tut_v:{it.id}")]
        )
    rows.append([InlineKeyboardButton(text="➕ افزودن آموزش جدید", callback_data="adm:tut_add")])
    rows.append([InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:apps_menu")])
    await safe_edit_message(
        query,
        text=(
            "📚 <b>مدیریت آموزش‌های کاستومایز</b>\n\n"
            "می‌توانید آموزش جدید اضافه کنید یا متن/ویدیو/عکس هر آموزش را ویرایش کنید "
            "(در گروه آموزش‌ها نیز با کپشن <code>#slug</code> به‌روزرسانی خودکار انجام می‌شود):"
        ),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data == "adm:tut_add")
async def cb_admin_tut_add_start(query: CallbackQuery, state: FSMContext):
    await state.set_state(AppsAdminSG.tut_add_title)
    await safe_edit_message(
        query,
        text="📝 عنوان آموزش جدید را ارسال کنید (مثلاً <code>📱 آموزش اتصال Karing</code>):",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:tuts_list")]
            ]
        ),
    )
    await query.answer()


@router.message(AppsAdminSG.tut_add_title)
async def msg_admin_tut_add_title(message: Message, state: FSMContext):
    title = (message.text or "").strip()
    if len(title) < 2:
        await message.answer("⚠️ عنوان معتبر وارد کنید.")
        return
    await state.update_data(new_tut_title=title)
    await state.set_state(AppsAdminSG.tut_add_body)
    await message.answer("✍️ متن کامل آموزش (یا ویدیو/عکس همراه کپشن) را ارسال کنید:")


@router.message(AppsAdminSG.tut_add_body)
async def msg_admin_tut_add_body(message: Message, state: FSMContext, db_manager: DatabaseManager):
    data = await state.get_data()
    title = str(data["new_tut_title"])
    media_type = None
    media_fid = None
    if message.video:
        media_type, media_fid = "video", message.video.file_id
        body = (message.caption or title).strip()
    elif message.photo:
        media_type, media_fid = "photo", message.photo[-1].file_id
        body = (message.caption or title).strip()
    elif message.document:
        media_type, media_fid = "document", message.document.file_id
        body = (message.caption or title).strip()
    else:
        body = (message.text or "").strip()
    if not body:
        await message.answer("⚠️ متن یا رسانه معتبر ارسال کنید.")
        return
    await state.clear()
    async with db_manager.session() as session:
        repo = TutorialRepository(session)
        existing = await repo.list_all()
        base_slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_") or "tut"
        slug = f"{base_slug}_{len(existing) + 1}"
        it = await repo.create(
            slug=slug,
            platform="general",
            title_fa=title,
            title_en=title,
            title_de=title,
            body_fa=body,
            body_en=body,
            body_de=body,
            media_type=media_type,
            media_file_id=media_fid,
            sort_order=len(existing) + 1,
        )
    await message.answer(
        f"✅ آموزش <b>{html.escape(it.title_fa)}</b> (کد <code>#{it.slug}</code>) اضافه شد!",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"adm:tut_v:{it.id}")]
            ]
        ),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("adm:tut_v:"))
async def cb_admin_tut_view(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    tid = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        it = await TutorialRepository(session).get_by_id(tid)
    if not it:
        await query.answer("یافت نشد.", show_alert=True)
        return
    st = "🟢 فعال" if it.is_active else "🔴 غیرفعال"
    med = it.media_type or ("ویدیو پیش‌فرض" if it.local_media_path else "فقط متن")
    text = (
        f"📚 <b>{html.escape(it.title_fa)}</b> (<code>#{it.slug}</code>)\n\n"
        f"🔹 وضعیت: <b>{st}</b> | رسانه: <b>{med}</b>\n\n"
        f"{it.body_fa[:700]}"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✏️ ویرایش متن", callback_data=f"adm:tut_eb:{it.id}"),
                InlineKeyboardButton(
                    text="🎬 تغییر ویدیو/عکس", callback_data=f"adm:tut_em:{it.id}"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🔴 غیرفعال" if it.is_active else "🟢 فعال",
                    callback_data=f"adm:tut_tog:{it.id}",
                ),
                InlineKeyboardButton(text="🗑 حذف", callback_data=f"adm:tut_del:{it.id}"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:tuts_list")],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("adm:tut_tog:"))
async def cb_admin_tut_toggle(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    tid = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        repo = TutorialRepository(session)
        it = await repo.get_by_id(tid)
        if it:
            await repo.update(tid, is_active=not it.is_active)
    query.data = f"adm:tut_v:{tid}"
    await cb_admin_tut_view(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:tut_del:"))
async def cb_admin_tut_delete(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    tid = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await TutorialRepository(session).delete(tid)
    await query.answer("🗑 حذف شد.")
    await cb_admin_tutorials_list(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:tut_eb:"))
async def cb_admin_tut_edit_body(query: CallbackQuery, state: FSMContext):
    tid = int(query.data.split(":")[2])
    await state.set_state(AppsAdminSG.tut_edit_body)
    await state.update_data(edit_tut_id=tid)
    await safe_edit_message(
        query,
        text="✍️ متن جدید آموزش را ارسال کنید:",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data=f"adm:tut_v:{tid}")]
            ]
        ),
    )
    await query.answer()


@router.message(AppsAdminSG.tut_edit_body)
async def msg_admin_tut_edit_body(message: Message, state: FSMContext, db_manager: DatabaseManager):
    body = (message.text or "").strip()
    if not body:
        await message.answer("⚠️ متن معتبر وارد کنید.")
        return
    data = await state.get_data()
    tid = int(data["edit_tut_id"])
    await state.clear()
    async with db_manager.session() as session:
        await TutorialRepository(session).update(tid, body_fa=body, body_en=body, body_de=body)
    await message.answer(
        "✅ متن آموزش ذخیره شد.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"adm:tut_v:{tid}")]
            ]
        ),
    )


@router.callback_query(F.data.startswith("adm:tut_em:"))
async def cb_admin_tut_edit_media(query: CallbackQuery, state: FSMContext):
    tid = int(query.data.split(":")[2])
    await state.set_state(AppsAdminSG.tut_edit_media)
    await state.update_data(edit_tut_id=tid)
    await safe_edit_message(
        query,
        text="🎬 ویدیو یا عکس جدید آموزش را ارسال کنید (اختیاری: همراه با کپشن برای بروزرسانی هم‌زمان متن):",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data=f"adm:tut_v:{tid}")]
            ]
        ),
    )
    await query.answer()


@router.message(AppsAdminSG.tut_edit_media)
async def msg_admin_tut_edit_media(
    message: Message, state: FSMContext, db_manager: DatabaseManager
):
    kwargs: dict = {}
    if message.video:
        kwargs["media_type"] = "video"
        kwargs["media_file_id"] = message.video.file_id
    elif message.photo:
        kwargs["media_type"] = "photo"
        kwargs["media_file_id"] = message.photo[-1].file_id
    elif message.document:
        kwargs["media_type"] = "document"
        kwargs["media_file_id"] = message.document.file_id
    else:
        await message.answer("⚠️ لطفاً یک ویدیو، عکس یا فایل ارسال کنید.")
        return
    if message.caption and message.caption.strip():
        cap = message.caption.strip()
        kwargs["body_fa"] = cap
        kwargs["body_en"] = cap
        kwargs["body_de"] = cap
    data = await state.get_data()
    tid = int(data["edit_tut_id"])
    await state.clear()
    async with db_manager.session() as session:
        await TutorialRepository(session).update(tid, **kwargs)
    await message.answer(
        "✅ رسانهٔ آموزش بروزرسانی شد.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"adm:tut_v:{tid}")]
            ]
        ),
    )


async def sync_hub_group_post(message: Message, db_manager: DatabaseManager) -> bool:
    if not message.chat or message.chat.type not in ("group", "supergroup"):
        return False
    raw = (message.caption or message.text or "").strip()
    m = re.search(r"#([a-zA-Z0-9_]+)", raw)
    if not m:
        return False
    slug = m.group(1).lower()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
        cid = int(message.chat.id)
        if s.app_files_chat_id and cid == int(s.app_files_chat_id) and message.document:
            app = await ClientAppRepository(session).get_by_slug(slug)
            if app:
                await ClientAppRepository(session).update(
                    app.id,
                    telegram_file_id=message.document.file_id,
                    telegram_file_name=message.document.file_name or app.name,
                )
                return True
        if s.tutorials_chat_id and cid == int(s.tutorials_chat_id):
            tut = await TutorialRepository(session).get_by_slug(slug)
            if tut:
                clean_body = re.sub(r"#([a-zA-Z0-9_]+)", "", raw).strip()
                upd: dict = {
                    "source_chat_id": cid,
                    "source_message_id": int(message.message_id),
                }
                if clean_body:
                    upd["body_fa"] = clean_body
                if message.video:
                    upd["media_type"] = "video"
                    upd["media_file_id"] = message.video.file_id
                elif message.photo:
                    upd["media_type"] = "photo"
                    upd["media_file_id"] = message.photo[-1].file_id
                await TutorialRepository(session).update(tut.id, **upd)
                return True
    return False
