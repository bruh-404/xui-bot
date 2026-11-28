import logging
from typing import TYPE_CHECKING

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.db.models import PaymentReceipt, ReceiptStatus, WalletTxType
from bot.db.repository import AuditLogRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    CustomerRepository,
    ReceiptRepository,
    WalletRepository,
)

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger(__name__)


def receipt_review_keyboard(receipt_id: int) -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Accept (تأیید)", callback_data=f"rcpt:accept:{receipt_id}"
                ),
                InlineKeyboardButton(
                    text="❌ Reject (رد)", callback_data=f"rcpt:reject:{receipt_id}"
                ),
            ]
        ]
    )


class WalletService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        bot: "Bot | None" = None,
        campaign_service=None,
    ):
        self.db_manager = db_manager
        self.bot = bot
        self.campaign_service = campaign_service

    async def get_card_info(self) -> tuple[str | None, str | None, int | None]:

        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            return s.card_number, s.card_holder_name, s.receipt_channel_id

    async def submit_receipt(
        self,
        customer_tg_id: int,
        amount_toman: int,
        receipt_type: str,
        receipt_file_id: str | None = None,
        receipt_text: str | None = None,
    ) -> PaymentReceipt:

        if amount_toman <= 0:
            raise ValueError("invalid_amount")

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
                receipt_type=receipt_type,
                receipt_file_id=receipt_file_id,
                receipt_text=receipt_text,
            )
            channel_id = settings.receipt_channel_id
            cust_name = cust.full_name
            cust_username = f"@{cust.username}" if cust.username else "بدون یوزرنیم"

        caption = (
            f"💳 <b>رسید جدید شارژ کیف پول</b> (#{receipt.id})\n\n"
            f"👤 کاربر: <b>{cust_name}</b> ({cust_username})\n"
            f"🆔 آیدی عددی: <code>{customer_tg_id}</code>\n"
            f"💰 مبلغ درخواستی: <b>{amount_toman:,} تومان</b>\n"
            f"📊 وضعیت: ⏳ در انتظار بررسی"
        )
        if receipt_type == "text" and receipt_text:
            caption += f"\n\n📝 <b>متن رسید:</b>\n<code>{receipt_text}</code>"

        if self.bot and channel_id:
            kb = receipt_review_keyboard(receipt.id)
            if receipt_type == "photo" and receipt_file_id:
                sent = await self.bot.send_photo(
                    chat_id=channel_id,
                    photo=receipt_file_id,
                    caption=caption,
                    reply_markup=kb,
                    parse_mode="HTML",
                )
            else:
                sent = await self.bot.send_message(
                    chat_id=channel_id,
                    text=caption,
                    reply_markup=kb,
                    parse_mode="HTML",
                )

            async with self.db_manager.session() as session:
                await ReceiptRepository(session).set_channel_message(
                    receipt.id, channel_id, sent.message_id
                )

        return receipt

    async def approve_receipt(
        self,
        receipt_id: int,
        reviewer_id: int,
    ) -> tuple[bool, int, PaymentReceipt | None]:

        async with self.db_manager.session() as session:
            rec_repo = ReceiptRepository(session)
            cust_repo = CustomerRepository(session)
            wal_repo = WalletRepository(session)
            audit_repo = AuditLogRepository(session)

            receipt = await rec_repo.resolve_if_pending(
                receipt_id=receipt_id,
                new_status=ReceiptStatus.APPROVED.value,
                reviewed_by=reviewer_id,
            )
            if not receipt:
                return False, 0, None

            new_balance = await cust_repo.credit_wallet(
                receipt.customer_tg_id, receipt.amount_toman
            )
            await wal_repo.add_transaction(
                customer_tg_id=receipt.customer_tg_id,
                tx_type=WalletTxType.TOPUP.value,
                amount_toman=receipt.amount_toman,
                gross_amount_toman=receipt.amount_toman,
                receipt_id=receipt.id,
                description=f"شارژ کارت‌به‌کارت (رسید #{receipt.id})",
            )
            await audit_repo.log(
                admin_id=reviewer_id,
                action="APPROVE_RECEIPT",
                target=f"receipt:{receipt.id}",
                details=f"User {receipt.customer_tg_id} credited {receipt.amount_toman} Toman",
            )

            cust_target = await cust_repo.get_by_id(receipt.customer_tg_id)
            cust_lang = cust_target.language if cust_target else "fa"

        if self.bot:
            from bot.ui.i18n import tr

            try:
                await self.bot.send_message(
                    chat_id=receipt.customer_tg_id,
                    text=tr(
                        cust_lang,
                        "RECEIPT_APPROVED_USER",
                        receipt_id=receipt.id,
                        amount=receipt.amount_toman,
                        balance=new_balance,
                    ),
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
                    receipt.customer_tg_id, receipt.amount_toman
                )
            except Exception as e:
                logger.warning("Campaign trigger_referral_first_topup failed: %s", e)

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
            from bot.ui.i18n import tr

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
