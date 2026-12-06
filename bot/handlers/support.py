import html
import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.db.extra_repository import SupportTicketRepository
from bot.db.models import TicketStatus
from bot.db.session import DatabaseManager
from bot.db.store_repository import BotSettingsRepository
from bot.handlers.apps_tutorials import sync_hub_group_post
from bot.handlers.middlewares import safe_edit_message
from bot.services.support_crm import SupportCRMService
from bot.ui import texts_fa
from bot.ui.i18n import tr
from bot.ui.keyboards import back_home_keyboard, cancel_keyboard

logger = logging.getLogger(__name__)

router = Router(name="support_router")


class SupportTicketSG(StatesGroup):
    waiting_message = State()


def _extract_media(message: Message) -> tuple[str | None, str | None, str]:
    if message.photo:
        return "photo", message.photo[-1].file_id, (message.caption or "").strip()
    if message.video:
        return "video", message.video.file_id, (message.caption or "").strip()
    if message.document:
        return "document", message.document.file_id, (message.caption or "").strip()
    if message.voice:
        return "voice", message.voice.file_id, (message.caption or "").strip()
    return None, None, (message.text or "").strip()


@router.message(F.text.regexp(r"^/setsupportforum(@\w+)?$"))
async def cmd_set_support_forum(
    message: Message,
    db_manager: DatabaseManager,
    support_crm_service: SupportCRMService | None = None,
    is_super_admin: bool = False,
    is_admin: bool = False,
):
    if not (is_admin or is_super_admin):
        return
    if (
        not message.chat
        or message.chat.type != "supergroup"
        or not getattr(message.chat, "is_forum", False)
    ):
        await message.answer(
            "⚠️ این دستور باید داخل یک <b>سوپرگروه با قابلیت Topics (فروم) فعال</b> ارسال شود که ربات در آن ادمین (با دسترسی مدیریت تاپیک، پین و حذف پیام) باشد.",
            parse_mode="HTML",
        )
        return
    chat_id = int(message.chat.id)
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            support_forum_chat_id=chat_id, support_directory_msg_ids=None
        )
    try:
        await message.delete()
    except Exception:
        pass
    await message.answer(
        f"✅ این گروه فروم (<code>{chat_id}</code>) به‌عنوان <b>مرکز پشتیبانی و CRM کاربران</b> ثبت شد!\n"
        "فهرست کاربران در General پین و برای هر تیکت، تاپیک اختصاصی کاربر ایجاد می‌شود.",
        parse_mode="HTML",
    )
    if support_crm_service is not None:
        await support_crm_service.sync_master_directory()


@router.message(F.text.regexp(r"^/settutorials(@\w+)?$"))
async def cmd_set_tutorials_hub(
    message: Message,
    db_manager: DatabaseManager,
    is_super_admin: bool = False,
    is_admin: bool = False,
):
    if not (is_admin or is_super_admin):
        return
    if not message.chat or message.chat.type not in ("group", "supergroup"):
        await message.answer("📚 این دستور را داخل گروه یا تاپیک آموزش‌ها ارسال کنید.")
        return
    cid = int(message.chat.id)
    tid = getattr(message, "message_thread_id", None)
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(tutorials_chat_id=cid, tutorials_thread_id=tid)
    try:
        await message.delete()
    except Exception:
        pass
    t_note = f" (تاپیک #{tid})" if tid else ""
    await message.answer(
        f"✅ گروه آموزش‌های برنامه (<code>{cid}</code>{t_note}) ثبت شد.", parse_mode="HTML"
    )


@router.message(F.text.regexp(r"^/setappfiles(@\w+)?$"))
async def cmd_set_app_files_hub(
    message: Message,
    db_manager: DatabaseManager,
    is_super_admin: bool = False,
    is_admin: bool = False,
):
    if not (is_admin or is_super_admin):
        return
    if not message.chat or message.chat.type not in ("group", "supergroup"):
        await message.answer("📱 این دستور را داخل گروه یا تاپیک فایل برنامه‌ها ارسال کنید.")
        return
    cid = int(message.chat.id)
    tid = getattr(message, "message_thread_id", None)
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(app_files_chat_id=cid, app_files_thread_id=tid)
    try:
        await message.delete()
    except Exception:
        pass
    t_note = f" (تاپیک #{tid})" if tid else ""
    await message.answer(
        f"✅ گروه فایل برنامه‌ها (<code>{cid}</code>{t_note}) ثبت شد.", parse_mode="HTML"
    )


@router.callback_query(F.data == "adm:hubs")
async def cb_admin_hubs_overview(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    await state.clear()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()

    def _fmt(cid: int | None, tid: int | None) -> str:
        if not cid:
            return "تنظیم نشده"
        return f"<code>{cid}</code>" + (f" (تاپیک #{tid})" if tid else "")

    text = (
        "🗂 <b>مدیریت گروه‌ها و تاپیک‌های تلگرام (Hubs & CRM)</b>\n\n"
        f"💳 واریزی‌ها / رسیدها: {_fmt(s.receipt_channel_id, s.receipt_thread_id)}\n"
        f"   <i>دستور داخل گروه/تاپیک:</i> <code>/setreceipts</code>\n\n"
        f"📚 آموزش برنامه‌ها: {_fmt(s.tutorials_chat_id, s.tutorials_thread_id)}\n"
        f"   <i>دستور داخل گروه/تاپیک:</i> <code>/settutorials</code>\n\n"
        f"📱 فایل برنامه‌ها: {_fmt(s.app_files_chat_id, s.app_files_thread_id)}\n"
        f"   <i>دستور داخل گروه/تاپیک:</i> <code>/setappfiles</code>\n\n"
        f"💾 بکاپ‌ها: {_fmt(s.backup_chat_id, s.backup_thread_id)}\n"
        f"   <i>دستور داخل کانال/گروه/تاپیک:</i> <code>/setbackups</code>\n\n"
        f"🎫 گروه فروم پشتیبانی و CRM: {_fmt(s.support_forum_chat_id, None)}\n"
        f"   <i>دستور داخل سوپرگروه فروم:</i> <code>/setsupportforum</code>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔄 بروزرسانی فهرست کاربران در General", callback_data="adm:crm_sync_dir"
                )
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:store_settings"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "adm:crm_sync_dir")
async def cb_admin_crm_sync_dir(
    query: CallbackQuery,
    support_crm_service: SupportCRMService | None = None,
):
    if support_crm_service is None:
        await query.answer("⚠️ سرویس CRM فعال نیست.", show_alert=True)
        return
    ok = await support_crm_service.sync_master_directory()
    await query.answer(
        "✅ فهرست پین‌شده کاربران در General بروزرسانی شد."
        if ok
        else "⚠️ ابتدا گروه فروم پشتیبانی را با /setsupportforum ثبت کنید.",
        show_alert=True,
    )


@router.callback_query(F.data == "ticket:new")
async def cb_ticket_new_start(query: CallbackQuery, state: FSMContext, lang: str = "fa"):
    await state.set_state(SupportTicketSG.waiting_message)
    await state.update_data(reply_ticket_id=None)
    await safe_edit_message(
        query,
        text=tr(lang, "TICKET_PROMPT_MESSAGE"),
        reply_markup=cancel_keyboard(lang=lang),
    )
    await query.answer()


@router.callback_query(F.data.startswith("ticket:reply:"))
async def cb_ticket_reply_start(query: CallbackQuery, state: FSMContext, lang: str = "fa"):
    tid = int(query.data.split(":")[2])
    await state.set_state(SupportTicketSG.waiting_message)
    await state.update_data(reply_ticket_id=tid)
    await safe_edit_message(
        query,
        text=tr(lang, "TICKET_PROMPT_REPLY", ticket_id=tid),
        reply_markup=cancel_keyboard(lang=lang),
    )
    await query.answer()


@router.message(SupportTicketSG.waiting_message)
async def msg_customer_submit_ticket(
    message: Message,
    state: FSMContext,
    support_crm_service: SupportCRMService | None = None,
    lang: str = "fa",
):
    if not message.from_user or support_crm_service is None:
        await state.clear()
        return
    media_type, media_fid, text = _extract_media(message)
    if not text and not media_fid:
        await message.answer(tr(lang, "INVALID_RECEIPT_INPUT"))
        return
    data = await state.get_data()
    reply_tid = data.get("reply_ticket_id")
    await state.clear()

    ticket = await support_crm_service.submit_customer_ticket_message(
        customer_tg_id=message.from_user.id,
        text=text,
        media_type=media_type,
        media_file_id=media_fid,
        ticket_id=int(reply_tid) if reply_tid else None,
    )
    await message.answer(
        tr(lang, "TICKET_SUBMITTED_OK", ticket_id=ticket.id),
        reply_markup=back_home_keyboard("cust:support", lang=lang),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "ticket:list")
async def cb_customer_tickets_list(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    lang: str = "fa",
):
    async with db_manager.session() as session:
        tickets = await SupportTicketRepository(session).list_for_customer(query.from_user.id)
    if not tickets:
        await query.answer(tr(lang, "TICKET_LIST_EMPTY"), show_alert=True)
        return
    lines = [tr(lang, "TICKET_LIST_HEADER")]
    rows: list[list[InlineKeyboardButton]] = []
    for t in tickets[:10]:
        icon = (
            "🟡"
            if t.status == TicketStatus.OPEN.value
            else ("🟢" if t.status == TicketStatus.ANSWERED.value else "⚫")
        )
        prev = html.escape((t.subject or "—")[:45])
        lines.append(f"{icon} <b>#T-{t.id}</b> — {prev}")
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{icon} #T-{t.id} — {tr(lang, 'BTN_TICKET_REPLY')}",
                    callback_data=f"ticket:reply:{t.id}",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="cust:support"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query, text="\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await query.answer()


@router.message(F.chat.type == "supergroup")
async def on_support_forum_admin_message(
    message: Message,
    db_manager: DatabaseManager,
    support_crm_service: SupportCRMService | None = None,
    is_super_admin: bool = False,
    is_admin: bool = False,
):
    if support_crm_service is None or not message.from_user:
        return
    if message.from_user.is_bot:
        return
    if message.text and message.text.strip().startswith("/"):
        return
    is_anon_adm = bool(
        message.sender_chat and message.chat and message.sender_chat.id == message.chat.id
    )
    if not (is_admin or is_super_admin or is_anon_adm):
        return

    if await sync_hub_group_post(message, db_manager):
        try:
            await message.reply("✅ فایل/آموزش با موفقیت در ربات بروزرسانی شد.")
        except Exception:
            pass
        return

    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
        forum_id = s.support_forum_chat_id
    if not forum_id or int(message.chat.id) != int(forum_id):
        return

    media_type, media_fid, text = _extract_media(message)
    reply_mid = int(message.reply_to_message.message_id) if message.reply_to_message else None
    await support_crm_service.handle_admin_forum_reply(
        forum_chat_id=int(forum_id),
        admin_tg_id=int(message.from_user.id),
        message_thread_id=getattr(message, "message_thread_id", None),
        reply_to_message_id=reply_mid,
        admin_message_id=int(message.message_id),
        text=text,
        media_type=media_type,
        media_file_id=media_fid,
    )
