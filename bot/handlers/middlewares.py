import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message, TelegramObject

from bot.db.models import Admin, AdminRole
from bot.db.repository import AdminRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    CustomerRepository,
    RequiredChannelRepository,
)
from bot.services.campaigns import check_user_missing_chats
from bot.ui.i18n import normalize_lang, tr
from bot.ui.keyboards import force_join_keyboard

logger = logging.getLogger(__name__)

ADMIN_ONLY_PREFIXES = (
    "adm:",
    "dc_b:",
    "camp_b:",
    "uact:",
    "user_",
    "create_sec:",
    "vol:",
    "dur:",
    "bill_",
    "rcpt:",
    "nav:admin",
    "nav:create_user",
    "nav:users",
    "nav:billing",
)


class AuthMiddleware(BaseMiddleware):
    def __init__(self, db_manager: DatabaseManager, super_admin_id: int | None = None):
        super().__init__()
        self.db_manager = db_manager
        self.super_admin_id = super_admin_id
        from bot.services.anti_spam import SlidingWindowRateLimiter

        self.rate_limiter = SlidingWindowRateLimiter()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if not user:
            return await handler(event, data)

        telegram_id = user.id
        is_start_command = (
            isinstance(event, Message)
            and event.text is not None
            and event.text.strip().startswith("/start")
        )

        force_join_chats: list[dict] = []

        async with self.db_manager.session() as session:
            admin_repo = AdminRepository(session)
            admin: Admin | None = await admin_repo.get_by_id(telegram_id)

            is_super = (self.super_admin_id is not None and telegram_id == self.super_admin_id) or (
                admin is not None and admin.is_active and admin.role == AdminRole.SUPER_ADMIN.value
            )
            is_admin = is_super or (admin is not None and admin.is_active)
            data["admin"] = admin
            data["is_super_admin"] = is_super
            data["is_admin"] = is_admin

            cust_repo = CustomerRepository(session)
            raw_lc = getattr(user, "language_code", None)
            init_lc = raw_lc if isinstance(raw_lc, str) else None
            if not is_start_command:
                full_name = getattr(user, "full_name", None) or str(telegram_id)
                username = getattr(user, "username", None)
                customer, _ = await cust_repo.upsert_on_start(
                    telegram_id=telegram_id,
                    username=username,
                    full_name=full_name,
                    language_code=init_lc,
                )
            else:
                customer = await cust_repo.get_by_id(telegram_id)

            lang = (
                normalize_lang(customer.language)
                if customer is not None
                else normalize_lang(init_lc)
            )
            settings = await BotSettingsRepository(session).get()
            data["customer"] = customer
            data["lang"] = lang
            data["currency"] = settings.active_currency or "IRT"

            is_group_chat = (
                isinstance(event, Message)
                and getattr(event, "chat", None) is not None
                and getattr(event.chat, "type", None) in ("group", "supergroup")
            )
            if (
                is_group_chat
                and not is_admin
                and getattr(event, "sender_chat", None) is not None
                and event.sender_chat.id == event.chat.id
                and event.chat.id
                in (
                    settings.receipt_channel_id,
                    settings.support_forum_chat_id,
                    settings.backup_chat_id,
                )
            ):
                is_admin = True
                data["is_admin"] = True

            if not is_admin and not is_group_chat:
                from bot.ui.formatters import to_persian_digits

                if settings.anti_spam_enabled:
                    rl = self.rate_limiter.check(
                        user_id=telegram_id,
                        max_requests=settings.anti_spam_max_requests,
                        window_seconds=settings.anti_spam_window_seconds,
                        ban_seconds=settings.anti_spam_ban_seconds,
                    )
                    if not rl.allowed:
                        if rl.notify:
                            sec_val = (
                                to_persian_digits(rl.retry_after)
                                if lang == "fa"
                                else str(rl.retry_after)
                            )
                            notice = tr(lang, "ANTI_SPAM_TRIGGERED", seconds=sec_val)
                            if isinstance(event, CallbackQuery):
                                await event.answer(notice, show_alert=True)
                            elif isinstance(event, Message):
                                await event.answer(notice)
                        return None

                if settings.force_join_enabled:
                    bypass_fjoin = False
                    fjoin_scope = (getattr(settings, "force_join_scope", None) or "all").lower()
                    if fjoin_scope == "test_only":
                        is_test_cb = (
                            isinstance(event, CallbackQuery)
                            and event.data is not None
                            and (event.data == "cust:test" or event.data.startswith("claim_test:"))
                        )
                        if not is_test_cb:
                            bypass_fjoin = True
                    elif isinstance(event, CallbackQuery) and event.data:
                        if event.data in ("fjoin:check", "cust:lang") or event.data.startswith(
                            "set_lang:"
                        ):
                            bypass_fjoin = True
                    if not bypass_fjoin:
                        req_rows = await RequiredChannelRepository(session).list_all(
                            active_only=True
                        )
                        if req_rows:
                            if is_start_command and customer is None:
                                ref_id = None
                                parts = (event.text or "").strip().split(maxsplit=1)
                                if len(parts) == 2 and parts[1].strip().startswith("ref_"):
                                    raw_ref = parts[1].strip()[4:]
                                    if raw_ref.isdigit():
                                        ref_id = int(raw_ref)
                                full_name = getattr(user, "full_name", None) or str(telegram_id)
                                username = getattr(user, "username", None)
                                customer, _ = await cust_repo.upsert_on_start(
                                    telegram_id=telegram_id,
                                    username=username,
                                    full_name=full_name,
                                    referred_by_id=ref_id,
                                    language_code=init_lc,
                                )
                                data["customer"] = customer
                                lang = normalize_lang(customer.language)
                                data["lang"] = lang
                            force_join_chats = [
                                {
                                    "chat_id": r.chat_id,
                                    "title": r.title,
                                    "username": r.username,
                                    "invite_link": r.invite_link,
                                }
                                for r in req_rows
                            ]

            if customer and customer.is_blocked and not is_admin:
                msg_blk = tr(lang, "UNBLOCKED_ONLY_NOTICE")
                if isinstance(event, CallbackQuery):
                    await event.answer(msg_blk, show_alert=True)
                elif isinstance(event, Message):
                    await event.answer(msg_blk)
                return None

            is_admin_action = False
            if isinstance(event, CallbackQuery) and event.data:
                is_admin_action = event.data.startswith(ADMIN_ONLY_PREFIXES)
            elif isinstance(event, Message) and event.text:
                cmd = event.text.strip().split()[0].lower().split("@")[0]
                if cmd in (
                    "/admin",
                    "/broadcast",
                    "/setreceiptgroup",
                    "/setreceipts",
                    "/setbackups",
                    "/settutorials",
                    "/setappfiles",
                    "/setsupportforum",
                ):
                    is_admin_action = True

            if is_admin_action and not is_admin:
                logger.warning("Unauthorized admin action attempt by Telegram user %s", telegram_id)
                msg_den = tr(lang, "ACCESS_DENIED")
                if isinstance(event, CallbackQuery):
                    await event.answer(msg_den, show_alert=True)
                elif isinstance(event, Message):
                    await event.answer(msg_den)
                return None

        if force_join_chats:
            bot_obj = data.get("bot") or getattr(event, "bot", None)
            if bot_obj is not None:
                missing = await check_user_missing_chats(bot_obj, telegram_id, force_join_chats)
                if missing:
                    prompt = tr(lang, "FORCE_JOIN_PROMPT")
                    kb = force_join_keyboard(missing, lang=lang)
                    if isinstance(event, CallbackQuery):
                        if event.message and isinstance(event.message, Message):
                            await event.message.answer(
                                text=prompt, reply_markup=kb, parse_mode="HTML"
                            )
                        await event.answer(tr(lang, "FORCE_JOIN_STILL_MISSING"), show_alert=True)
                    elif isinstance(event, Message):
                        await event.answer(text=prompt, reply_markup=kb, parse_mode="HTML")
                    return None

        return await handler(event, data)


async def safe_edit_message(
    event: Message | CallbackQuery,
    text: str,
    reply_markup: Any = None,
    parse_mode: str = "HTML",
) -> None:

    target_msg = event.message if isinstance(event, CallbackQuery) else event
    if not target_msg or not isinstance(target_msg, Message):
        return

    if getattr(target_msg, "text", None) is None and (
        getattr(target_msg, "photo", None)
        or getattr(target_msg, "document", None)
        or getattr(target_msg, "video", None)
    ):
        await target_msg.answer(
            text=text,
            reply_markup=reply_markup,
            parse_mode=parse_mode,
        )
        return

    try:
        await target_msg.edit_text(
            text=text,
            reply_markup=reply_markup,
            parse_mode=parse_mode,
        )
    except TelegramBadRequest as e:
        err_l = str(e).lower()
        if "message is not modified" in err_l:
            pass
        elif "there is no text in the message to edit" in err_l or "can't be edited" in err_l:
            await target_msg.answer(
                text=text,
                reply_markup=reply_markup,
                parse_mode=parse_mode,
            )
        else:
            raise
