import io
import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.db.extra_repository import BackupRecordRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import BotSettingsRepository, PanelServerRepository
from bot.handlers.middlewares import safe_edit_message
from bot.services.backup import BackupService
from bot.ui import texts_fa
from bot.ui.formatters import format_jalali_date

logger = logging.getLogger(__name__)

router = Router(name="admin_backup_router")


class AdminBackupSG(StatesGroup):
    waiting_interval_val = State()
    waiting_retention = State()
    waiting_chat_id = State()
    waiting_restore_file = State()


_SOURCE_LABELS = {
    "both": "📦 هر دو (ربات + پنل‌های سنایی)",
    "bot": "🤖 فقط دیتابیس ربات",
    "panels": "🖥 فقط پنل‌های سنایی",
}

_UNIT_LABELS = {
    "hours": "ساعتی",
    "days": "روزانه",
    "weeks": "هفتگی",
    "months": "ماهانه",
}


def _back_kb(cb: str = "adm:backups") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=cb),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ]
        ]
    )


async def _render_backup_dashboard(
    target: CallbackQuery | Message, db_manager: DatabaseManager
) -> None:
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
        stored_periods = (
            await BackupRecordRepository(session).count_distinct_periods(s.backup_chat_id)
            if s.backup_chat_id
            else 0
        )
    st_lbl = "🟢 فعال" if s.backup_enabled else "🔴 غیرفعال"
    src_lbl = _SOURCE_LABELS.get(s.backup_source, s.backup_source)
    unit_lbl = _UNIT_LABELS.get(s.backup_interval_unit, s.backup_interval_unit)
    dest_lbl = (
        f"<code>{s.backup_chat_id}</code>"
        + (f" (تاپیک #{s.backup_thread_id})" if s.backup_thread_id else "")
        if s.backup_chat_id
        else "تنظیم نشده"
    )
    last_lbl = (
        format_jalali_date(s.backup_last_run_at) if s.backup_last_run_at else "هنوز اجرا نشده"
    )

    text = (
        "💾 <b>مرکز مدیریت بکاپ خودکار و بازیابی (ربات + 3x-ui)</b>\n\n"
        f"🔹 بکاپ خودکار: <b>{st_lbl}</b>\n"
        f"🔹 منبع بکاپ: <b>{src_lbl}</b>\n"
        f"🔹 دورهٔ اجرا: <b>هر {s.backup_interval_value} {unit_lbl}</b>\n"
        f"🔹 نگهداری در کانال/گروه: <b>{s.backup_retention_periods} دورهٔ اخیر</b> "
        f"(ثبت‌شده: {stored_periods})\n"
        f"🔹 مقصد بکاپ: {dest_lbl}\n"
        f"🔹 آخرین بکاپ خودکار: <b>{last_lbl}</b>\n\n"
        "<i>💡 برای اتصال سریع یک کانال، گروه یا تاپیک فروم، ربات را آنجا ادمین (با دسترسی ارسال و حذف پیام) کنید و دستور <code>/setbackups</code> را بفرستید.</i>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📥 دریافت بکاپ لحظه‌ای (اینجا)", callback_data="adm:bk_now_dm"
                ),
                InlineKeyboardButton(text="📤 ارسال بکاپ به مقصد", callback_data="adm:bk_now_hub"),
            ],
            [
                InlineKeyboardButton(
                    text="🔴 خاموش کردن خودکار" if s.backup_enabled else "🟢 روشن کردن خودکار",
                    callback_data="adm:bk_tog",
                ),
                InlineKeyboardButton(text="🔄 تغییر منبع بکاپ", callback_data="adm:bk_src"),
            ],
            [
                InlineKeyboardButton(text="⏱ تنظیم دورهٔ بکاپ", callback_data="adm:bk_unit"),
                InlineKeyboardButton(text="🗂 تعداد دورهٔ نگهداری", callback_data="adm:bk_ret"),
            ],
            [
                InlineKeyboardButton(text="📢 تنظیم کانال/گروه بکاپ", callback_data="adm:bk_dest"),
                InlineKeyboardButton(text="♻️ بازیابی (Restore)", callback_data="adm:bk_restore"),
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin_panel"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=text, reply_markup=kb)
    else:
        await target.answer(text=text, reply_markup=kb, parse_mode="HTML")


@router.message(F.text.regexp(r"^/setbackups(@\w+)?$"))
async def cmd_set_backups_hub(
    message: Message,
    db_manager: DatabaseManager,
    is_super_admin: bool = False,
    is_admin: bool = False,
):
    if not (is_admin or is_super_admin):
        return
    if not message.chat or message.chat.type not in ("group", "supergroup", "channel"):
        await message.answer(
            "📢 دستور <code>/setbackups</code> را داخل <b>گروه، تاپیک یا کانال بکاپ</b> ارسال کنید.",
            parse_mode="HTML",
        )
        return
    chat_id = int(message.chat.id)
    thread_id = getattr(message, "message_thread_id", None)
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            backup_chat_id=chat_id, backup_thread_id=thread_id
        )
    try:
        await message.delete()
    except Exception:
        pass
    t_note = f" (تاپیک #{thread_id})" if thread_id else ""
    await message.answer(
        f"✅ این چت (<code>{chat_id}</code>{t_note}) به‌عنوان <b>مقصد بکاپ‌ها</b> ثبت شد.",
        parse_mode="HTML",
    )


@router.channel_post(F.text.regexp(r"^/setbackups(@\w+)?$"))
async def channel_post_set_backups(message: Message, db_manager: DatabaseManager):
    chat_id = int(message.chat.id)
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(backup_chat_id=chat_id, backup_thread_id=None)
    try:
        await message.delete()
    except Exception:
        pass
    await message.answer(
        f"✅ این کانال (<code>{chat_id}</code>) به‌عنوان <b>کانال بکاپ‌ها</b> ثبت شد.",
        parse_mode="HTML",
    )


@router.callback_query(F.data == "adm:backups")
async def cb_backups_menu(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    await _render_backup_dashboard(query, db_manager)
    await query.answer()


@router.callback_query(F.data == "adm:bk_tog")
async def cb_backup_toggle(query: CallbackQuery, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        repo = BotSettingsRepository(session)
        s = await repo.get()
        if not s.backup_enabled and not s.backup_chat_id:
            await query.answer("⚠️ ابتدا کانال یا گروه بکاپ را تنظیم کنید.", show_alert=True)
            return
        await repo.update(backup_enabled=not s.backup_enabled)
    await _render_backup_dashboard(query, db_manager)
    await query.answer("✅ وضعیت تغییر کرد.")


@router.callback_query(F.data == "adm:bk_src")
async def cb_backup_cycle_source(query: CallbackQuery, db_manager: DatabaseManager):
    order = ["both", "bot", "panels"]
    async with db_manager.session() as session:
        repo = BotSettingsRepository(session)
        s = await repo.get()
        idx = order.index(s.backup_source) if s.backup_source in order else 0
        nxt = order[(idx + 1) % len(order)]
        await repo.update(backup_source=nxt)
    await _render_backup_dashboard(query, db_manager)
    await query.answer(_SOURCE_LABELS[nxt])


@router.callback_query(F.data == "adm:bk_unit")
async def cb_backup_choose_unit(query: CallbackQuery):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⏰ هر ۶ ساعت", callback_data="adm:bk_setu:hours:6"),
                InlineKeyboardButton(text="⏰ هر ۱۲ ساعت", callback_data="adm:bk_setu:hours:12"),
            ],
            [
                InlineKeyboardButton(text="📅 روزانه (۱ روز)", callback_data="adm:bk_setu:days:1"),
                InlineKeyboardButton(text="📆 هفتگی (۱ هفته)", callback_data="adm:bk_setu:weeks:1"),
            ],
            [
                InlineKeyboardButton(text="🗓 ماهانه (۱ ماه)", callback_data="adm:bk_setu:months:1"),
                InlineKeyboardButton(text="✏️ عدد ساعتی دلخواه", callback_data="adm:bk_custom_h"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:backups")],
        ]
    )
    await safe_edit_message(
        query,
        text="⏱ <b>دورهٔ اجرای خودکار بکاپ را انتخاب کنید:</b>",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:bk_setu:"))
async def cb_backup_set_unit(query: CallbackQuery, db_manager: DatabaseManager):
    parts = query.data.split(":")
    unit, val = parts[2], int(parts[3])
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            backup_interval_unit=unit, backup_interval_value=val
        )
    await query.answer("✅ دوره بکاپ ذخیره شد.")
    await _render_backup_dashboard(query, db_manager)


@router.callback_query(F.data == "adm:bk_custom_h")
async def cb_backup_custom_hours(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminBackupSG.waiting_interval_val)
    await safe_edit_message(
        query,
        text="⏰ هر چند <b>ساعت</b> یک‌بار بکاپ گرفته شود؟ (مثلاً <code>4</code> یا <code>48</code>):",
        reply_markup=_back_kb("adm:backups"),
    )
    await query.answer()


@router.message(AdminBackupSG.waiting_interval_val)
async def msg_backup_custom_hours(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (
        (message.text or "")
        .strip()
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if not raw.isdigit() or not (1 <= int(raw) <= 8760):
        await message.answer("⚠️ عدد صحیح بین ۱ تا ۸۷۶۰ وارد کنید.")
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            backup_interval_unit="hours", backup_interval_value=int(raw)
        )
    await _render_backup_dashboard(message, db_manager)


@router.callback_query(F.data == "adm:bk_ret")
async def cb_backup_retention(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminBackupSG.waiting_retention)
    await safe_edit_message(
        query,
        text=(
            "🗂 <b>تعداد دوره‌های نگهداری بکاپ در کانال/گروه چقدر باشد؟</b>\n\n"
            "مثلاً اگر دوره ماهانه باشد و عدد <code>4</code> وارد کنید، همیشه ۴ ماه اخیر باقی می‌ماند و بکاپ‌های قدیمی‌تر خودکار از کانال/گروه پاک می‌شوند:"
        ),
        reply_markup=_back_kb("adm:backups"),
    )
    await query.answer()


@router.message(AdminBackupSG.waiting_retention)
async def msg_backup_retention(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = (
        (message.text or "")
        .strip()
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if not raw.isdigit() or not (1 <= int(raw) <= 365):
        await message.answer("⚠️ عدد صحیح بین ۱ تا ۳۶۵ وارد کنید.")
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(backup_retention_periods=int(raw))
    await _render_backup_dashboard(message, db_manager)


@router.callback_query(F.data == "adm:bk_dest")
async def cb_backup_dest(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminBackupSG.waiting_chat_id)
    await safe_edit_message(
        query,
        text=(
            "📢 <b>تنظیم مقصد بکاپ (کانال، گروه یا تاپیک)</b>\n\n"
            "1️⃣ <b>روش سریع:</b> ربات را در کانال یا گروه بکاپ ادمین کنید (با دسترسی ارسال و حذف پیام) و داخل همان کانال/تاپیک دستور <code>/setbackups</code> را بفرستید.\n"
            "2️⃣ <b>روش دستی:</b> آیدی عددی کانال/گروه (مثلاً <code>-1001234567890</code>) یا پیام فورواردشده از آن را اینجا بفرستید:"
        ),
        reply_markup=_back_kb("adm:backups"),
    )
    await query.answer()


@router.message(AdminBackupSG.waiting_chat_id)
async def msg_backup_dest(message: Message, state: FSMContext, db_manager: DatabaseManager):
    cid: int | None = None
    if message.forward_from_chat:
        cid = int(message.forward_from_chat.id)
    elif message.text:
        raw = message.text.strip()
        if raw.lstrip("-").isdigit():
            cid = int(raw)
    if cid is None:
        await message.answer(
            "⚠️ آیدی عددی معتبر (مثل <code>-100...</code>) بفرستید.", parse_mode="HTML"
        )
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(backup_chat_id=cid, backup_thread_id=None)
    await _render_backup_dashboard(message, db_manager)


@router.callback_query(F.data.in_({"adm:bk_now_dm", "adm:bk_now_hub"}))
async def cb_backup_now(
    query: CallbackQuery,
    backup_service: BackupService | None = None,
):
    if backup_service is None:
        await query.answer("⚠️ سرویس بکاپ متصل نیست.", show_alert=True)
        return
    to_dm = query.data == "adm:bk_now_dm"
    await query.answer("⏳ در حال تهیه و ارسال بکاپ...", show_alert=False)
    try:
        res = await backup_service.run_backup(
            target_chat_id=query.from_user.id if to_dm else None,
            target_thread_id=None,
            record_for_retention=not to_dm,
            update_last_run=False,
        )
    except ValueError:
        await query.answer("⚠️ ابتدا مقصد بکاپ را تنظیم کنید.", show_alert=True)
        return
    except Exception as e:
        await query.answer(f"⚠️ خطا: {str(e)[:150]}", show_alert=True)
        return

    err_note = "\n⚠️ خطاها:\n" + "\n".join(res["errors"]) if res["errors"] else ""
    del_note = f"\n🗑 فایل‌های قدیمی پاک‌شده: {res['deleted_old']}" if res["deleted_old"] else ""
    if query.message:
        await query.message.answer(
            f"✅ بکاپ لحظه‌ای با موفقیت انجام شد!\n"
            f"📦 تعداد فایل ارسال‌شده: <b>{res['sent_files']}</b>"
            f"{del_note}{err_note}",
            parse_mode="HTML",
        )


@router.callback_query(F.data == "adm:bk_restore")
async def cb_backup_restore_menu(query: CallbackQuery, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        panels = await PanelServerRepository(session).list_all(active_only=True)
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="🤖 بازیابی دیتابیس ربات (bot.db)", callback_data="adm:bk_rest_t:bot:0"
            )
        ]
    ]
    for p in panels:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"🖥 بازیابی پنل سنایی: {p.name}",
                    callback_data=f"adm:bk_rest_t:panel:{p.id}",
                )
            ]
        )
    if not panels:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🖥 بازیابی پنل سنایی پیش‌فرض", callback_data="adm:bk_rest_t:panel:0"
                )
            ]
        )
    rows.append([InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:backups")])
    await safe_edit_message(
        query,
        text=(
            "♻️ <b>بازیابی بکاپ (Restore)</b>\n\n"
            "مقصد بازیابی را انتخاب کنید (پیش از بازگردانی ربات، به‌صورت خودکار یک نسخه ایمنی ذخیره می‌شود):"
        ),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:bk_rest_t:"))
async def cb_backup_restore_target(query: CallbackQuery, state: FSMContext):
    parts = query.data.split(":")
    target_kind, panel_id = parts[2], int(parts[3])
    await state.set_state(AdminBackupSG.waiting_restore_file)
    await state.update_data(restore_kind=target_kind, restore_panel_id=panel_id or None)
    lbl = "دیتابیس ربات (bot.db)" if target_kind == "bot" else "پنل سنایی (x-ui.db)"
    await safe_edit_message(
        query,
        text=f"📤 لطفاً فایل بکاپ <code>.db</code> مربوط به <b>{lbl}</b> را به‌صورت فایل (Document) ارسال کنید:",
        reply_markup=_back_kb("adm:bk_restore"),
    )
    await query.answer()


@router.message(AdminBackupSG.waiting_restore_file)
async def msg_backup_restore_file(
    message: Message,
    state: FSMContext,
    backup_service: BackupService | None = None,
):
    if backup_service is None or not message.document or not message.bot:
        await message.answer(
            "⚠️ لطفاً یک فایل دیتابیس معتبر (Document) با پسوند <code>.db</code> ارسال کنید.",
            parse_mode="HTML",
        )
        return
    data = await state.get_data()
    await state.clear()

    buf = io.BytesIO()
    await message.bot.download(message.document, destination=buf)
    raw_bytes = buf.getvalue()

    if data.get("restore_kind") == "bot":
        ok, msg = await backup_service.restore_bot_db(raw_bytes, message.from_user.id)
    else:
        ok, msg = await backup_service.restore_panel_db(
            data.get("restore_panel_id"), raw_bytes, message.from_user.id
        )
    prefix = "" if ok else "❌ "
    await message.answer(
        f"{prefix}{msg}",
        reply_markup=_back_kb("adm:backups"),
        parse_mode="HTML",
    )
