import html
import logging
from typing import TYPE_CHECKING

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.db.models import PaymentReceipt, ReceiptStatus, WalletTxType
from bot.db.repository import AdminRepository, AuditLogRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    CustomerRepository,
    ReceiptRepository,
    WalletRepository,
)
from bot.ui.formatters import format_currency_amount
from bot.ui.i18n import tr

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger(__name__)


def receipt_review_keyboard(
    receipt_id: int, customer_tg_id: int | None = None
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="✅ Accept (تأیید)", callback_data=f"rcpt:accept:{receipt_id}"
            ),
            InlineKeyboardButton(text="❌ Reject (رد)", callback_data=f"rcpt:reject:{receipt_id}"),
        ],
        [
            InlineKeyboardButton(text="💬 Reply (پاسخ)", callback_data=f"rcpt:reply:{receipt_id}"),
            InlineKeyboardButton(
                text="✏️ تغییر قیمت", callback_data=f"rcpt:edit_price:{receipt_id}"
            ),
        ],
    ]
    if customer_tg_id is not None:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🚫 بن کاربر (Ban)",
                    callback_data=f"rcpt:ban:{receipt_id}:{customer_tg_id}",
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def receipt_resolved_keyboard(receipt_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💬 Reply (پاسخ به کاربر)", callback_data=f"rcpt:reply:{receipt_id}"
                )
            ]
        ]
    )


RECEIPT_LOG_DIVIDER = "____________"


def build_telegram_message_link(
    chat_id: int, message_id: int | None, chat_username: str | None = None
) -> str | None:
    if not message_id:
        return None
    if chat_username:
        return f"https://t.me/{chat_username.lstrip('@')}/{message_id}"
    raw_id = str(chat_id)
    if raw_id.startswith("-100") and len(raw_id) > 4:
        return f"https://t.me/c/{raw_id[4:]}/{message_id}"
    return None


def receipt_input_mode_keyboard(receipt_id: int, mode: str) -> InlineKeyboardMarkup:
    prompt_lbl = (
        f"💬 پاسخ رسید #{receipt_id} را همینجا در گروه بفرستید..."
        if mode == "reply"
        else f"💰 مبلغ جدید (تومان) رسید #{receipt_id} را همینجا در گروه بفرستید..."
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=prompt_lbl, callback_data="noop")],
            [InlineKeyboardButton(text="❌ انصراف", callback_data=f"rcpt:cancel:{receipt_id}")],
        ]
    )


def append_receipt_action_log(
    base_text: str,
    action_line: str,
    status_replacement: str | None = None,
    max_len: int = 4096,
) -> str:
    updated = base_text or ""
    if status_replacement and "⏳ در انتظار بررسی" in updated:
        updated = updated.replace("⏳ در انتظار بررسی", status_replacement)
    divider = RECEIPT_LOG_DIVIDER
    if divider in updated:
        result = f"{updated}\n{action_line}"
    else:
        result = f"{updated}\n\n{divider}\n{action_line}"
    if len(result) <= max_len:
        return result

    if divider in result:
        head, tail = result.split(divider, 1)
        tail_block = f"\n{divider}{tail}"
        if len(tail_block) < max_len - 16:
            keep_head = max_len - len(tail_block) - 1
            return f"{head.rstrip()[:keep_head]}…{tail_block}"
    return result[: max_len - 1] + "…"


class WalletService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        bot: "Bot | None" = None,
        campaign_service=None,
        support_crm_service=None,
    ):
        self.db_manager = db_manager
        self.bot = bot
        self.campaign_service = campaign_service
        self.support_crm_service = support_crm_service

    async def get_card_info(self) -> tuple[str | None, str | None, int | None]:
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            return s.card_number, s.card_holder_name, s.receipt_channel_id

    async def get_card_and_rates(self) -> tuple[str | None, str | None, int | None, int, int]:
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            return (
                s.card_number,
                s.card_holder_name,
                s.receipt_channel_id,
                s.eur_rate_toman,
                s.usd_rate_toman,
            )

    async def get_receipt(self, receipt_id: int) -> PaymentReceipt | None:
        async with self.db_manager.session() as session:
            return await ReceiptRepository(session).get_by_id(receipt_id)

    async def save_receipt_message_text(self, receipt_id: int, message_text: str) -> None:
        async with self.db_manager.session() as session:
            await ReceiptRepository(session).set_channel_message_text(receipt_id, message_text)

    async def submit_receipt(
        self,
        customer_tg_id: int,
        amount_toman: int,
        receipt_type: str,
        receipt_file_id: str | None = None,
        receipt_text: str | None = None,
        *,
        expected_amount_toman: int | None = None,
        order_mode: str | None = None,
        order_bot_user_id: int | None = None,
        order_package_id: int | None = None,
        order_config_type_id: int | None = None,
        order_volume_gb: float | None = None,
        order_discount_code: str | None = None,
        order_label: str | None = None,
    ) -> PaymentReceipt:

        if amount_toman <= 0:
            raise ValueError("invalid_amount")

        exp_amt = expected_amount_toman if expected_amount_toman is not None else amount_toman

        async with self.db_manager.session() as session:
            settings = await BotSettingsRepository(session).get()
            if not settings.receipt_channel_id:
                raise ValueError("no_receipt_channel")

            cust = await CustomerRepository(session).get_by_id(customer_tg_id)
            if not cust:
                raise ValueError("customer_not_found")

            rec_repo = ReceiptRepository(session)
            receipt = await rec_repo.create(
                customer_tg_id=customer_tg_id,
                amount_toman=amount_toman,
                expected_amount_toman=exp_amt,
                receipt_type=receipt_type,
                receipt_file_id=receipt_file_id,
                receipt_text=receipt_text,
                order_mode=order_mode,
                order_bot_user_id=order_bot_user_id,
                order_package_id=order_package_id,
                order_config_type_id=order_config_type_id,
                order_volume_gb=order_volume_gb,
                order_discount_code=order_discount_code,
                order_label=order_label,
            )
            channel_id = settings.receipt_channel_id
            thread_id = settings.receipt_thread_id
            cust_name = cust.full_name
            cust_username = f"@{cust.username}" if cust.username else "بدون یوزرنیم"
            cust_curr = settings.active_currency or "IRT"
            cust_bal = cust.wallet_balance
            eur_rate = settings.eur_rate_toman
            usd_rate = settings.usd_rate_toman

        if order_mode == "renew":
            title_line = f"🔄 <b>رسید تمدید سرویس</b> (#{receipt.id})"
        elif order_mode:
            title_line = f"🛒 <b>رسید خرید مستقیم سرویس</b> (#{receipt.id})"
        else:
            title_line = f"💳 <b>رسید جدید شارژ کیف پول</b> (#{receipt.id})"
        curr_note = ""
        if cust_curr != "IRT":
            disp = format_currency_amount(exp_amt, cust_curr, eur_rate, usd_rate, lang="en")
            curr_note = f" ({disp})"

        order_line = f"\n📦 سفارش: <b>{html.escape(order_label)}</b>" if order_label else ""
        safe_cust_name = html.escape(cust_name)
        caption = (
            f"{title_line}\n\n"
            f"👤 کاربر: <b>{safe_cust_name}</b> ({cust_username})\n"
            f"🆔 آیدی عددی: <code>{customer_tg_id}</code>"
            f"{order_line}\n"
            f"💰 مبلغ مورد انتظار واریز: <b>{exp_amt:,} تومان</b>{curr_note}\n"
            f"👛 موجودی فعلی کیف پول: <b>{cust_bal:,} تومان</b>\n"
            f"📊 وضعیت: ⏳ در انتظار بررسی"
        )
        if receipt_text:
            max_note = 450 if receipt_type == "photo" else 900
            safe_receipt_text = html.escape(receipt_text[:max_note])
            caption += f"\n\n📝 <b>توضیح/متن رسید کاربر:</b>\n<code>{safe_receipt_text}</code>"

        if self.bot and channel_id:
            kb = receipt_review_keyboard(receipt.id, customer_tg_id=customer_tg_id)
            t_kwargs = {"message_thread_id": thread_id} if thread_id else {}
            if receipt_type == "photo" and receipt_file_id:
                sent_body = caption[:1024]
                sent = await self.bot.send_photo(
                    chat_id=channel_id,
                    photo=receipt_file_id,
                    caption=sent_body,
                    reply_markup=kb,
                    parse_mode="HTML",
                    **t_kwargs,
                )
            else:
                sent_body = caption
                sent = await self.bot.send_message(
                    chat_id=channel_id,
                    text=sent_body,
                    reply_markup=kb,
                    parse_mode="HTML",
                    **t_kwargs,
                )

            async with self.db_manager.session() as session:
                await ReceiptRepository(session).set_channel_message(
                    receipt.id, channel_id, sent.message_id, message_text=sent_body
                )

        return receipt

    async def approve_receipt(
        self,
        receipt_id: int,
        reviewer_id: int,
        override_amount_toman: int | None = None,
        notify_customer: bool = True,
    ) -> tuple[bool, int, PaymentReceipt | None]:

        if override_amount_toman is not None and override_amount_toman <= 0:
            return False, 0, None

        async with self.db_manager.session() as session:
            rec_repo = ReceiptRepository(session)
            cust_repo = CustomerRepository(session)
            wal_repo = WalletRepository(session)
            audit_repo = AuditLogRepository(session)
            settings = await BotSettingsRepository(session).get()

            receipt = await rec_repo.resolve_if_pending(
                receipt_id=receipt_id,
                new_status=ReceiptStatus.APPROVED.value,
                reviewed_by=reviewer_id,
                approved_amount_toman=override_amount_toman,
            )
            if not receipt:
                return False, 0, None

            credited = receipt.amount_toman
            new_balance = await cust_repo.credit_wallet(receipt.customer_tg_id, credited)
            desc = (
                f"شارژ با مبلغ اصلاح‌شده (رسید #{receipt.id})"
                if override_amount_toman is not None
                else f"شارژ کارت‌به‌کارت (رسید #{receipt.id})"
            )
            await wal_repo.add_transaction(
                customer_tg_id=receipt.customer_tg_id,
                tx_type=WalletTxType.TOPUP.value,
                amount_toman=credited,
                gross_amount_toman=credited,
                receipt_id=receipt.id,
                description=desc,
            )
            await audit_repo.log(
                admin_id=reviewer_id,
                action="APPROVE_RECEIPT_ADJUSTED"
                if override_amount_toman is not None
                else "APPROVE_RECEIPT",
                target=f"receipt:{receipt.id}",
                details=f"User {receipt.customer_tg_id} credited {credited} Toman",
            )

            cust_target = await cust_repo.get_by_id(receipt.customer_tg_id)
            cust_lang = cust_target.language if cust_target else "fa"
            cust_curr = settings.active_currency or "IRT"
            eur_rate = settings.eur_rate_toman
            usd_rate = settings.usd_rate_toman

        if self.bot and notify_customer:
            try:
                if override_amount_toman is not None:
                    amt_disp = format_currency_amount(
                        credited, cust_curr, eur_rate, usd_rate, lang=cust_lang
                    )
                    bal_disp = format_currency_amount(
                        new_balance, cust_curr, eur_rate, usd_rate, lang=cust_lang
                    )
                    msg_txt = tr(
                        cust_lang,
                        "RECEIPT_PRICE_ADJUSTED_USER",
                        receipt_id=receipt.id,
                        amount_display=amt_disp,
                        balance_display=bal_disp,
                    )
                else:
                    msg_txt = tr(
                        cust_lang,
                        "RECEIPT_APPROVED_USER",
                        receipt_id=receipt.id,
                        amount=credited,
                        balance=new_balance,
                    )
                await self.bot.send_message(
                    chat_id=receipt.customer_tg_id,
                    text=msg_txt,
                    parse_mode="HTML",
                )
            except Exception as e:
                logger.warning(
                    "Failed notifying customer %s on receipt approval: %s",
                    receipt.customer_tg_id,
                    e,
                )

        if self.campaign_service:
            try:
                await self.campaign_service.trigger_referral_first_topup(
                    receipt.customer_tg_id, credited
                )
            except Exception as e:
                logger.warning("Campaign trigger_referral_first_topup failed: %s", e)

        if self.support_crm_service:
            await self.support_crm_service.on_customer_activity(receipt.customer_tg_id)

        return True, new_balance, receipt

    async def reject_receipt(
        self,
        receipt_id: int,
        reviewer_id: int,
        reason: str = "رسید توسط ادمین رد شد.",
    ) -> tuple[bool, PaymentReceipt | None]:

        async with self.db_manager.session() as session:
            rec_repo = ReceiptRepository(session)
            cust_repo = CustomerRepository(session)
            audit_repo = AuditLogRepository(session)

            receipt = await rec_repo.resolve_if_pending(
                receipt_id=receipt_id,
                new_status=ReceiptStatus.REJECTED.value,
                reviewed_by=reviewer_id,
                reject_reason=reason,
            )
            if not receipt:
                return False, None

            cust_target = await cust_repo.get_by_id(receipt.customer_tg_id)
            cust_lang = cust_target.language if cust_target else "fa"

            await audit_repo.log(
                admin_id=reviewer_id,
                action="REJECT_RECEIPT",
                target=f"receipt:{receipt.id}",
                details=f"User {receipt.customer_tg_id} rejected: {reason}",
            )

        if self.bot:
            try:
                await self.bot.send_message(
                    chat_id=receipt.customer_tg_id,
                    text=tr(
                        cust_lang,
                        "RECEIPT_REJECTED_USER",
                        receipt_id=receipt.id,
                        amount=receipt.amount_toman,
                        reason=reason,
                    ),
                    parse_mode="HTML",
                )
            except Exception as e:
                logger.warning(
                    "Failed notifying customer %s on receipt rejection: %s",
                    receipt.customer_tg_id,
                    e,
                )

        return True, receipt

    async def send_admin_reply_to_user(
        self,
        receipt_id: int,
        admin_id: int,
        text: str | None = None,
        photo_file_id: str | None = None,
    ) -> tuple[bool, str]:
        async with self.db_manager.session() as session:
            rec_repo = ReceiptRepository(session)
            receipt = await rec_repo.get_by_id(receipt_id)
            if not receipt:
                return False, "رسید یافت نشد."
            cust = await CustomerRepository(session).get_by_id(receipt.customer_tg_id)
            cust_lang = cust.language if cust else "fa"
            reply_round = await rec_repo.open_user_reply_window(receipt_id)
            target_tg_id = receipt.customer_tg_id

        if not self.bot:
            return True, ""

        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=tr(cust_lang, "BTN_USER_REPLY_RECEIPT"),
                        callback_data=f"rcpt_ureply:{receipt_id}:{reply_round}",
                    )
                ]
            ]
        )
        body = tr(cust_lang, "RECEIPT_ADMIN_MSG_TO_USER", receipt_id=receipt_id, text=text or "")
        try:
            if photo_file_id:
                sent = await self.bot.send_photo(
                    chat_id=target_tg_id,
                    photo=photo_file_id,
                    caption=body[:1024],
                    reply_markup=kb,
                    parse_mode="HTML",
                )
            else:
                sent = await self.bot.send_message(
                    chat_id=target_tg_id,
                    text=body,
                    reply_markup=kb,
                    parse_mode="HTML",
                )
        except Exception as e:
            logger.warning("Failed sending admin reply to %s: %s", target_tg_id, e)
            return False, f"ارسال به کاربر ناموفق بود: {e}"

        async with self.db_manager.session() as session:
            await ReceiptRepository(session).set_reply_prompt_msg_id(receipt_id, sent.message_id)
            await AuditLogRepository(session).log(
                admin_id=admin_id,
                action="RECEIPT_ADMIN_REPLY",
                target=f"receipt:{receipt_id}",
                details=f"Replied to user {target_tg_id} (round {reply_round})",
            )
        return True, ""

    async def submit_user_reply_to_channel(
        self,
        receipt_id: int,
        reply_round: int,
        user_tg_id: int,
        text: str | None = None,
        photo_file_id: str | None = None,
    ) -> tuple[bool, str]:
        async with self.db_manager.session() as session:
            rec_repo = ReceiptRepository(session)
            receipt = await rec_repo.consume_user_reply_window(receipt_id, reply_round)
            if not receipt or receipt.customer_tg_id != user_tg_id:
                return False, "already_used"
            cust = await CustomerRepository(session).get_by_id(user_tg_id)
            settings = await BotSettingsRepository(session).get()
            channel_id = receipt.channel_id or settings.receipt_channel_id
            orig_msg_id = receipt.channel_message_id
            orig_msg_text = receipt.channel_message_text
            orig_is_photo = receipt.receipt_type == "photo" and bool(receipt.receipt_file_id)
            orig_status = receipt.status
            prompt_msg_id = receipt.reply_prompt_msg_id
            cust_name = cust.full_name if cust else str(user_tg_id)
            cust_username = f"@{cust.username}" if (cust and cust.username) else "بدون یوزرنیم"
            exp_amt = receipt.expected_amount_toman or receipt.amount_toman
            cust_bal = cust.wallet_balance if cust else 0
            orig_note = receipt.receipt_text

        if self.bot and prompt_msg_id:
            try:
                await self.bot.edit_message_reply_markup(
                    chat_id=user_tg_id, message_id=prompt_msg_id, reply_markup=None
                )
            except Exception:
                pass

        if self.bot and channel_id:
            clean_txt = (text or "").replace("\n", " ").strip()
            photo_link: str | None = None
            if photo_file_id:
                photo_cap = f"📷 تصویر پیوست کاربر برای رسید #{receipt_id}"
                if clean_txt:
                    photo_cap += f"\n💬 {html.escape(clean_txt[:400])}"
                sent_photo = None
                try:
                    sent_photo = await self.bot.send_photo(
                        chat_id=channel_id,
                        photo=photo_file_id,
                        caption=photo_cap[:1024],
                        reply_to_message_id=orig_msg_id,
                        parse_mode="HTML",
                    )
                except Exception:
                    sent_photo = await self.bot.send_photo(
                        chat_id=channel_id,
                        photo=photo_file_id,
                        caption=photo_cap[:1024],
                        parse_mode="HTML",
                    )
                if sent_photo is not None:
                    sent_mid = getattr(sent_photo, "message_id", None)
                    sent_chat = getattr(sent_photo, "chat", None)
                    sent_uname = getattr(sent_chat, "username", None) if sent_chat else None
                    photo_link = build_telegram_message_link(
                        channel_id,
                        int(sent_mid) if isinstance(sent_mid, int) else None,
                        sent_uname if isinstance(sent_uname, str) else None,
                    )

            if photo_file_id:
                photo_label = (
                    f'<a href="{photo_link}">تصویر پیوست ارسال کرد</a>'
                    if photo_link
                    else "تصویر پیوست ارسال کرد"
                )
                if clean_txt:
                    action_line = f"👤 کاربر: 📷 {photo_label} — «{html.escape(clean_txt[:140])}»"
                else:
                    action_line = f"👤 کاربر: 📷 {photo_label}"
            else:
                action_line = f"👤 کاربر: «{html.escape(clean_txt[:180])}»"

            if orig_msg_id:
                base_text = orig_msg_text
                if not base_text:
                    st_line = (
                        "⏳ در انتظار بررسی"
                        if orig_status == ReceiptStatus.PENDING.value
                        else (
                            "✅ تأیید شده"
                            if orig_status == ReceiptStatus.APPROVED.value
                            else "❌ رد شده"
                        )
                    )
                    base_text = (
                        f"💳 <b>رسید (#{receipt_id})</b>\n\n"
                        f"👤 کاربر: <b>{html.escape(cust_name)}</b> ({cust_username})\n"
                        f"🆔 آیدی عددی: <code>{user_tg_id}</code>\n"
                        f"💰 مبلغ مورد انتظار واریز: <b>{exp_amt:,} تومان</b>\n"
                        f"👛 موجودی فعلی کیف پول: <b>{cust_bal:,} تومان</b>\n"
                        f"📊 وضعیت: {st_line}"
                    )
                    if orig_note:
                        base_text += f"\n\n📝 <b>توضیح/متن رسید کاربر:</b>\n<code>{html.escape(orig_note[:450])}</code>"

                max_len = 1024 if orig_is_photo else 4096
                updated = append_receipt_action_log(
                    base_text=base_text,
                    action_line=action_line,
                    max_len=max_len,
                )
                keep_kb = (
                    receipt_review_keyboard(receipt_id, customer_tg_id=user_tg_id)
                    if orig_status == ReceiptStatus.PENDING.value
                    else receipt_resolved_keyboard(receipt_id)
                )
                edited_ok = False
                try:
                    if orig_is_photo:
                        await self.bot.edit_message_caption(
                            chat_id=channel_id,
                            message_id=orig_msg_id,
                            caption=updated,
                            reply_markup=keep_kb,
                            parse_mode="HTML",
                        )
                    else:
                        await self.bot.edit_message_text(
                            chat_id=channel_id,
                            message_id=orig_msg_id,
                            text=updated,
                            reply_markup=keep_kb,
                            parse_mode="HTML",
                        )
                    edited_ok = True
                except Exception as e:
                    logger.warning(
                        "Failed appending user reply to receipt message %s in chat %s: %s",
                        orig_msg_id,
                        channel_id,
                        e,
                    )

                if edited_ok:
                    async with self.db_manager.session() as session:
                        await ReceiptRepository(session).set_channel_message_text(
                            receipt_id, updated
                        )
        return True, ""

    async def ban_customer_from_receipt(
        self,
        receipt_id: int,
        customer_tg_id: int,
        admin_id: int,
    ) -> tuple[bool, str]:
        async with self.db_manager.session() as session:
            adm = await AdminRepository(session).get_by_id(customer_tg_id)
            if adm and adm.is_active:
                return False, "⛔ امکان بن کردن ادمین وجود ندارد."
            ok = await CustomerRepository(session).set_blocked(customer_tg_id, True)
            if not ok:
                return False, "⚠️ کاربر یافت نشد."
            await ReceiptRepository(session).resolve_if_pending(
                receipt_id=receipt_id,
                new_status=ReceiptStatus.REJECTED.value,
                reviewed_by=admin_id,
                reject_reason="کاربر توسط ادمین بن شد.",
            )
            await AuditLogRepository(session).log(
                admin_id=admin_id,
                action="BAN_CUSTOMER",
                target=f"customer:{customer_tg_id}",
                details=f"Banned from receipt #{receipt_id}",
            )
        return True, ""
