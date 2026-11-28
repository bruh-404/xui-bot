import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message, TelegramObject

from bot.db.models import Admin, AdminRole
from bot.db.repository import AdminRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import CustomerRepository
from bot.ui.i18n import normalize_lang, tr

logger = logging.getLogger(__name__)

ADMIN_ONLY_PREFIXES = (
    "adm:",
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
            data["customer"] = customer
            data["lang"] = lang

            if not is_admin:
                from bot.db.store_repository import BotSettingsRepository
                from bot.ui.formatters import to_persian_digits

                settings = await BotSettingsRepository(session).get()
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
                cmd = event.text.strip().split()[0].lower()
                if cmd in ("/admin", "/broadcast"):
                    is_admin_action = True

            if is_admin_action and not is_admin:
                logger.warning("Unauthorized admin action attempt by Telegram user %s", telegram_id)
                msg_den = tr(lang, "ACCESS_DENIED")
                if isinstance(event, CallbackQuery):
                    await event.answer(msg_den, show_alert=True)
                elif isinstance(event, Message):
                    await event.answer(msg_den)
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

    try:
        await target_msg.edit_text(
            text=text,
            reply_markup=reply_markup,
            parse_mode=parse_mode,
        )
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            pass
        else:
            raise
