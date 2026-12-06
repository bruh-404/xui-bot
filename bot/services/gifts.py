import html
import logging
import secrets
from datetime import timedelta, timezone
from typing import TYPE_CHECKING

from bot.db.extra_repository import GiftVoucherRepository
from bot.db.models import (
    GiftDeliveryMode,
    GiftStatus,
    GiftType,
    GiftVoucher,
    WalletTxType,
    utc_now,
)
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    CustomerRepository,
    PackageRepository,
    WalletRepository,
)
from bot.ui.formatters import format_currency_amount
from bot.ui.i18n import tr

if TYPE_CHECKING:
    from aiogram import Bot

    from bot.services.store import StoreService

logger = logging.getLogger(__name__)

_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_long_gift_code() -> str:
    body = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(32))
    return f"GIFT-{body[:8]}-{body[8:16]}-{body[16:24]}-{body[24:32]}"


class GiftError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class GiftService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        store_service: "StoreService",
        bot: "Bot | None" = None,
    ):
        self.db_manager = db_manager
        self.store_service = store_service
        self.bot = bot

    async def resolve_recipient(self, raw_identifier: str) -> dict | None:
        cleaned = (
            (raw_identifier or "")
            .strip()
            .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
        )
        if not cleaned:
            return None

        async with self.db_manager.session() as session:
            cust_repo = CustomerRepository(session)
            if cleaned.isdigit():
                tg_id = int(cleaned)
                cust = await cust_repo.get_by_id(tg_id)
                if cust:
                    return {
                        "telegram_id": cust.telegram_id,
                        "username": cust.username,
                        "full_name": cust.full_name,
                        "is_registered": True,
                    }
            else:
                uname = cleaned.lstrip("@").strip()
                if not uname or " " in uname:
                    return None
                cust = await cust_repo.get_by_username(uname)
                if cust:
                    return {
                        "telegram_id": cust.telegram_id,
                        "username": cust.username,
                        "full_name": cust.full_name,
                        "is_registered": True,
                    }

        if cleaned.isdigit() and self.bot is not None:
            try:
                chat = await self.bot.get_chat(int(cleaned))
                fname = (
                    " ".join(
                        p
                        for p in (
                            getattr(chat, "first_name", None),
                            getattr(chat, "last_name", None),
                        )
                        if p
                    )
                    or getattr(chat, "full_name", None)
                    or str(cleaned)
                )
                return {
                    "telegram_id": int(chat.id),
                    "username": getattr(chat, "username", None),
                    "full_name": fname,
                    "is_registered": False,
                }
            except Exception:
                return {
                    "telegram_id": int(cleaned),
                    "username": None,
                    "full_name": f"User {cleaned}",
                    "is_registered": False,
                }

        if not cleaned.isdigit():
            uname = cleaned.lstrip("@").strip()
            if len(uname) >= 3:
                return {
                    "telegram_id": None,
                    "username": uname,
                    "full_name": f"@{uname}",
                    "is_registered": False,
                }
        return None

    async def purchase_gift(
        self,
        sender_tg_id: int,
        gift_type: str,
        delivery_mode: str,
        *,
        amount_toman: int = 0,
        package_id: int | None = None,
        recipient_tg_id: int | None = None,
        recipient_username: str | None = None,
        message_text: str | None = None,
        lang: str = "fa",
    ) -> dict:
        async with self.db_manager.session() as session:
            settings = await BotSettingsRepository(session).get()
            cust_repo = CustomerRepository(session)
            sender = await cust_repo.get_by_id(sender_tg_id)
            use_lang = (sender.language if sender else lang) or "fa"
            if not sender:
                raise GiftError("customer_not_found", tr(use_lang, "ERR_START_FIRST"))
            if not settings.gifts_enabled:
                raise GiftError("gifts_disabled", tr(use_lang, "GIFT_FEATURE_DISABLED"))
            if delivery_mode == GiftDeliveryMode.DIRECT.value and not settings.gift_direct_enabled:
                raise GiftError("direct_disabled", tr(use_lang, "GIFT_DIRECT_DISABLED"))
            if delivery_mode == GiftDeliveryMode.CODE.value and not settings.gift_code_enabled:
                raise GiftError("code_disabled", tr(use_lang, "GIFT_CODE_DISABLED"))

            pkg_name = ""
            ct_id: int | None = None
            cost_toman = int(amount_toman)
            if gift_type == GiftType.PACKAGE.value:
                if not package_id:
                    raise GiftError("package_not_found", tr(use_lang, "ERR_PACKAGE_NOT_FOUND"))
                pkg = await PackageRepository(session).get_by_id(package_id)
                if not pkg or not pkg.is_active:
                    raise GiftError("package_not_found", tr(use_lang, "ERR_PACKAGE_NOT_FOUND"))
                cost_toman = int(pkg.price_toman)
                pkg_name = pkg.name
                ct_id = pkg.config_type_id
            else:
                if cost_toman <= 0:
                    raise GiftError("invalid_amount", tr(use_lang, "INVALID_NUMBER_POSITIVE"))

            if delivery_mode == GiftDeliveryMode.DIRECT.value:
                if recipient_tg_id is not None and recipient_tg_id == sender_tg_id:
                    raise GiftError("self_gift", tr(use_lang, "GIFT_SELF_NOT_ALLOWED"))
                if (
                    recipient_username
                    and sender.username
                    and recipient_username.lstrip("@").lower() == sender.username.lower()
                ):
                    raise GiftError("self_gift", tr(use_lang, "GIFT_SELF_NOT_ALLOWED"))

            reserved_total, reserved_items = await cust_repo.get_reserved_balance(sender_tg_id)
            available = max(0, sender.wallet_balance - reserved_total)
            if available < cost_toman:
                shortfall = cost_toman - available
                curr = settings.active_currency or "IRT"
                if reserved_total > 0:
                    srv_names = ", ".join(n for n, _ in reserved_items)
                    sf_disp = format_currency_amount(
                        shortfall,
                        curr,
                        settings.eur_rate_toman,
                        settings.usd_rate_toman,
                        lang=use_lang,
                    )
                    res_disp = format_currency_amount(
                        reserved_total,
                        curr,
                        settings.eur_rate_toman,
                        settings.usd_rate_toman,
                        lang=use_lang,
                    )
                    raise GiftError(
                        "insufficient_balance",
                        tr(
                            use_lang,
                            "ERR_INSUFFICIENT_WITH_RESERVED",
                            shortfall=sf_disp,
                            reserved=res_disp,
                            services=srv_names,
                        ),
                    )
                raise GiftError(
                    "insufficient_balance",
                    tr(
                        use_lang,
                        "ERR_INSUFFICIENT_BALANCE",
                        balance=available,
                        final_price=cost_toman,
                    ),
                )

            debited, new_sender_bal = await cust_repo.debit_wallet_if_sufficient(
                sender_tg_id, cost_toman
            )
            if not debited:
                raise GiftError(
                    "insufficient_balance",
                    tr(
                        use_lang,
                        "ERR_INSUFFICIENT_BALANCE",
                        balance=available,
                        final_price=cost_toman,
                    ),
                )

            desc = (
                f"خرید کادو بسته {pkg_name}"
                if gift_type == GiftType.PACKAGE.value
                else f"خرید کادو شارژ کیف پول ({cost_toman:,} تومان)"
            )
            await WalletRepository(session).add_transaction(
                customer_tg_id=sender_tg_id,
                tx_type=WalletTxType.GIFT_PURCHASE.value,
                amount_toman=-cost_toman,
                gross_amount_toman=cost_toman,
                description=desc,
            )

            sender_name = sender.full_name
            sender_username = sender.username
            ttl_hours = max(1, int(settings.gift_code_ttl_hours or 48))
            eur_rate = settings.eur_rate_toman
            usd_rate = settings.usd_rate_toman
            active_curr = settings.active_currency or "IRT"

            recipient_cust = None
            if delivery_mode == GiftDeliveryMode.DIRECT.value:
                if recipient_tg_id is not None:
                    recipient_cust = await cust_repo.get_by_id(recipient_tg_id)
                elif recipient_username:
                    recipient_cust = await cust_repo.get_by_username(recipient_username)

            gift_repo = GiftVoucherRepository(session)
            clean_msg = (message_text or "").strip()[:400] or None

            if delivery_mode == GiftDeliveryMode.CODE.value:
                code = generate_long_gift_code()
                exp_at = utc_now() + timedelta(hours=ttl_hours)
                voucher = await gift_repo.create(
                    sender_tg_id=sender_tg_id,
                    gift_type=gift_type,
                    delivery_mode=delivery_mode,
                    amount_toman=cost_toman,
                    package_id=package_id,
                    config_type_id=ct_id,
                    message_text=clean_msg,
                    code=code,
                    code_expires_at=exp_at,
                    status=GiftStatus.ACTIVE.value,
                )
                return {
                    "voucher": voucher,
                    "delivered_now": False,
                    "sender_balance": new_sender_bal,
                    "pkg_name": pkg_name,
                    "ttl_hours": ttl_hours,
                }

            if recipient_cust is None:
                voucher = await gift_repo.create(
                    sender_tg_id=sender_tg_id,
                    gift_type=gift_type,
                    delivery_mode=delivery_mode,
                    amount_toman=cost_toman,
                    package_id=package_id,
                    config_type_id=ct_id,
                    recipient_tg_id=recipient_tg_id,
                    recipient_username=recipient_username,
                    message_text=clean_msg,
                    status=GiftStatus.PENDING_CLAIM.value,
                )
                return {
                    "voucher": voucher,
                    "delivered_now": False,
                    "pending_registration": True,
                    "sender_balance": new_sender_bal,
                    "pkg_name": pkg_name,
                }

            target_tg_id = recipient_cust.telegram_id
            target_lang = recipient_cust.language or "fa"
            voucher = await gift_repo.create(
                sender_tg_id=sender_tg_id,
                gift_type=gift_type,
                delivery_mode=delivery_mode,
                amount_toman=cost_toman,
                package_id=package_id,
                config_type_id=ct_id,
                recipient_tg_id=target_tg_id,
                recipient_username=recipient_cust.username,
                message_text=clean_msg,
                status=GiftStatus.PENDING_CLAIM.value,
            )
            voucher_id = voucher.id

        delivered = await self._fulfill_voucher_for_recipient(
            voucher_id=voucher_id,
            allowed_statuses=(GiftStatus.PENDING_CLAIM.value,),
            recipient_tg_id=target_tg_id,
            recipient_lang=target_lang,
            sender_name=sender_name,
            sender_username=sender_username,
            gift_type=gift_type,
            amount_toman=cost_toman,
            package_id=package_id,
            message_text=clean_msg,
            active_curr=active_curr,
            eur_rate=eur_rate,
            usd_rate=usd_rate,
        )
        return {
            "voucher": delivered["voucher"],
            "delivered_now": True,
            "sender_balance": new_sender_bal,
            "pkg_name": delivered.get("pkg_name") or pkg_name,
            "recipient_tg_id": target_tg_id,
        }

    async def _fulfill_voucher_for_recipient(
        self,
        *,
        voucher_id: int,
        allowed_statuses: tuple[str, ...],
        recipient_tg_id: int,
        recipient_lang: str,
        sender_name: str,
        sender_username: str | None,
        gift_type: str,
        amount_toman: int,
        package_id: int | None,
        message_text: str | None,
        active_curr: str,
        eur_rate: int,
        usd_rate: int,
    ) -> dict:
        created_bot_user_id: int | None = None
        config_links: list[str] = []
        sub_url = ""
        pkg_name = ""

        if gift_type == GiftType.PACKAGE.value and package_id:
            (
                bot_user,
                config_links,
                sub_url,
                pkg_name,
            ) = await self.store_service.provision_gifted_package(
                recipient_tg_id=recipient_tg_id,
                package_id=package_id,
                lang=recipient_lang,
            )
            created_bot_user_id = bot_user.id

        async with self.db_manager.session() as session:
            gift_repo = GiftVoucherRepository(session)
            ok = await gift_repo.mark_redeemed_atomic(
                voucher_id=voucher_id,
                allowed_statuses=allowed_statuses,
                redeemed_by_tg_id=recipient_tg_id,
                created_bot_user_id=created_bot_user_id,
            )
            if not ok:
                raise GiftError("already_redeemed", tr(recipient_lang, "GIFT_ALREADY_REDEEMED"))

            new_rec_bal = 0
            if gift_type == GiftType.WALLET.value:
                new_rec_bal = await CustomerRepository(session).credit_wallet(
                    recipient_tg_id, amount_toman
                )
                await WalletRepository(session).add_transaction(
                    customer_tg_id=recipient_tg_id,
                    tx_type=WalletTxType.GIFT_RECEIVE.value,
                    amount_toman=amount_toman,
                    gross_amount_toman=amount_toman,
                    description=f"دریافت هدیه شارژ از {sender_name}",
                )
            voucher = await gift_repo.get_by_id(voucher_id)

        sender_tag = (
            f"{html.escape(sender_name)} (@{sender_username})"
            if sender_username
            else html.escape(sender_name)
        )
        msg_block = (
            tr(recipient_lang, "GIFT_CUSTOM_MSG_LINE", msg=html.escape(message_text))
            if message_text
            else ""
        )
        if self.bot:
            try:
                if gift_type == GiftType.WALLET.value:
                    amt_disp = format_currency_amount(
                        amount_toman, active_curr, eur_rate, usd_rate, lang=recipient_lang
                    )
                    bal_disp = format_currency_amount(
                        new_rec_bal, active_curr, eur_rate, usd_rate, lang=recipient_lang
                    )
                    txt = tr(
                        recipient_lang,
                        "GIFT_RECEIVED_WALLET",
                        sender=sender_tag,
                        amount=amt_disp,
                        balance=bal_disp,
                        msg_block=msg_block,
                    )
                else:
                    txt = tr(
                        recipient_lang,
                        "GIFT_RECEIVED_PACKAGE",
                        sender=sender_tag,
                        pkg_name=html.escape(pkg_name),
                        sub_url=sub_url,
                        msg_block=msg_block,
                    )
                await self.bot.send_message(chat_id=recipient_tg_id, text=txt, parse_mode="HTML")
            except Exception as e:
                logger.warning("Failed notifying gift recipient %s: %s", recipient_tg_id, e)

        return {
            "voucher": voucher,
            "pkg_name": pkg_name,
            "sub_url": sub_url,
            "config_links": config_links,
            "created_bot_user_id": created_bot_user_id,
        }

    async def redeem_gift_code(self, customer_tg_id: int, raw_code: str, lang: str = "fa") -> dict:
        async with self.db_manager.session() as session:
            settings = await BotSettingsRepository(session).get()
            cust_repo = CustomerRepository(session)
            cust = await cust_repo.get_by_id(customer_tg_id)
            use_lang = (cust.language if cust else lang) or "fa"
            if not settings.gifts_enabled or not settings.gift_code_enabled:
                raise GiftError("code_disabled", tr(use_lang, "GIFT_CODE_DISABLED"))

            voucher = await GiftVoucherRepository(session).get_by_code(raw_code)
            if not voucher or voucher.delivery_mode != GiftDeliveryMode.CODE.value:
                raise GiftError("invalid_code", tr(use_lang, "GIFT_CODE_INVALID"))
            if voucher.status == GiftStatus.REDEEMED.value:
                raise GiftError("already_redeemed", tr(use_lang, "GIFT_ALREADY_REDEEMED"))
            if voucher.status != GiftStatus.ACTIVE.value:
                raise GiftError("invalid_code", tr(use_lang, "GIFT_CODE_INVALID"))

            if voucher.code_expires_at is not None:
                exp = (
                    voucher.code_expires_at.replace(tzinfo=timezone.utc)
                    if voucher.code_expires_at.tzinfo is None
                    else voucher.code_expires_at
                )
                if utc_now() > exp:
                    raise GiftError("code_expired", tr(use_lang, "GIFT_CODE_EXPIRED_ASK_SENDER"))

            sender = await cust_repo.get_by_id(voucher.sender_tg_id)
            sender_name = sender.full_name if sender else str(voucher.sender_tg_id)
            sender_username = sender.username if sender else None
            sender_lang = (sender.language if sender else "fa") or "fa"
            sender_tg_id = voucher.sender_tg_id
            voucher_id = voucher.id
            gift_type = voucher.gift_type
            amount_toman = voucher.amount_toman
            package_id = voucher.package_id
            msg_text = voucher.message_text
            eur_rate = settings.eur_rate_toman
            usd_rate = settings.usd_rate_toman
            active_curr = settings.active_currency or "IRT"
            rec_name = cust.full_name if cust else str(customer_tg_id)

        result = await self._fulfill_voucher_for_recipient(
            voucher_id=voucher_id,
            allowed_statuses=(GiftStatus.ACTIVE.value,),
            recipient_tg_id=customer_tg_id,
            recipient_lang=use_lang,
            sender_name=sender_name,
            sender_username=sender_username,
            gift_type=gift_type,
            amount_toman=amount_toman,
            package_id=package_id,
            message_text=msg_text,
            active_curr=active_curr,
            eur_rate=eur_rate,
            usd_rate=usd_rate,
        )

        if self.bot and sender_tg_id != customer_tg_id:
            try:
                await self.bot.send_message(
                    chat_id=sender_tg_id,
                    text=tr(
                        sender_lang,
                        "GIFT_CLAIMED_SENDER_NOTIFY",
                        gift_id=voucher_id,
                        recipient=html.escape(rec_name),
                    ),
                    parse_mode="HTML",
                )
            except Exception:
                pass
        return result

    async def regenerate_gift_code(
        self, sender_tg_id: int, voucher_id: int, lang: str = "fa"
    ) -> GiftVoucher:
        async with self.db_manager.session() as session:
            settings = await BotSettingsRepository(session).get()
            cust = await CustomerRepository(session).get_by_id(sender_tg_id)
            use_lang = (cust.language if cust else lang) or "fa"
            gift_repo = GiftVoucherRepository(session)
            voucher = await gift_repo.get_by_id(voucher_id)
            if not voucher or voucher.sender_tg_id != sender_tg_id:
                raise GiftError("not_found", tr(use_lang, "GIFT_NOT_FOUND"))
            if voucher.delivery_mode != GiftDeliveryMode.CODE.value:
                raise GiftError("not_code_gift", tr(use_lang, "GIFT_REGEN_NOT_ALLOWED"))
            if voucher.status == GiftStatus.REDEEMED.value:
                raise GiftError("already_redeemed", tr(use_lang, "GIFT_REGEN_LOCKED_REDEEMED"))
            if voucher.status != GiftStatus.ACTIVE.value:
                raise GiftError("not_active", tr(use_lang, "GIFT_REGEN_NOT_ALLOWED"))

            ttl_hours = max(1, int(settings.gift_code_ttl_hours or 48))
            new_code = generate_long_gift_code()
            new_exp = utc_now() + timedelta(hours=ttl_hours)
            ok = await gift_repo.regenerate_code_atomic(
                voucher_id=voucher_id,
                sender_tg_id=sender_tg_id,
                new_code=new_code,
                new_expires_at=new_exp,
            )
            if not ok:
                raise GiftError("already_redeemed", tr(use_lang, "GIFT_REGEN_LOCKED_REDEEMED"))
            updated = await gift_repo.get_by_id(voucher_id)
            return updated

    async def deliver_pending_gifts_for_customer(
        self, customer_tg_id: int, username: str | None
    ) -> list[dict]:
        async with self.db_manager.session() as session:
            pending = await GiftVoucherRepository(session).list_pending_for_recipient(
                customer_tg_id, username
            )
            if not pending:
                return []
            settings = await BotSettingsRepository(session).get()
            cust_repo = CustomerRepository(session)
            cust = await cust_repo.get_by_id(customer_tg_id)
            rec_lang = (cust.language if cust else "fa") or "fa"
            items = []
            for v in pending:
                sender = await cust_repo.get_by_id(v.sender_tg_id)
                items.append(
                    (
                        v.id,
                        sender.full_name if sender else str(v.sender_tg_id),
                        sender.username if sender else None,
                        v.gift_type,
                        v.amount_toman,
                        v.package_id,
                        v.message_text,
                        settings.active_currency or "IRT",
                        settings.eur_rate_toman,
                        settings.usd_rate_toman,
                    )
                )

        delivered: list[dict] = []
        for (
            vid,
            s_name,
            s_user,
            g_type,
            amt,
            pkg_id,
            msg_txt,
            curr,
            eur_r,
            usd_r,
        ) in items:
            try:
                res = await self._fulfill_voucher_for_recipient(
                    voucher_id=vid,
                    allowed_statuses=(GiftStatus.PENDING_CLAIM.value,),
                    recipient_tg_id=customer_tg_id,
                    recipient_lang=rec_lang,
                    sender_name=s_name,
                    sender_username=s_user,
                    gift_type=g_type,
                    amount_toman=amt,
                    package_id=pkg_id,
                    message_text=msg_txt,
                    active_curr=curr,
                    eur_rate=eur_r,
                    usd_rate=usd_r,
                )
                delivered.append(res)
            except Exception as e:
                logger.warning("Failed delivering pending gift #%s: %s", vid, e)
        return delivered

    async def list_my_sent_gifts(self, sender_tg_id: int) -> list[GiftVoucher]:
        async with self.db_manager.session() as session:
            return await GiftVoucherRepository(session).list_sent_by(sender_tg_id)
