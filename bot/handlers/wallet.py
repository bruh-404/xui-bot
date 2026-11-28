import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.db.models import Customer
from bot.handlers.middlewares import safe_edit_message
from bot.services.wallet import WalletService
from bot.ui.i18n import tr
from bot.ui.keyboards import (
    cancel_keyboard,
    customer_menu_keyboard,
    wallet_amounts_keyboard,
    wallet_menu_keyboard,
)

logger = logging.getLogger(__name__)

router = Router(name="wallet_router")


class WalletTopupSG(StatesGroup):
    waiting_amount = State()
    waiting_receipt = State()


@router.callback_query(F.data == "cust:wallet")
async def cb_wallet_home(
    query: CallbackQuery, customer: Customer, state: FSMContext, lang: str = "fa"
):
    await state.clear()
    text = tr(lang, "WALLET_CARD_TEXT", balance=customer.wallet_balance)
    await safe_edit_message(query, text=text, reply_markup=wallet_menu_keyboard(lang=lang))
    await query.answer()


@router.callback_query(F.data == "wallet:topup")
async def cb_wallet_topup_start(
    query: CallbackQuery,
    state: FSMContext,
    wallet_service: WalletService,
    lang: str = "fa",
):
    card_num, _, channel_id = await wallet_service.get_card_info()
    if not card_num or not channel_id:
        await query.answer(tr(lang, "NO_PAYMENT_CONFIG"), show_alert=True)
        return

    await state.set_state(WalletTopupSG.waiting_amount)
    await safe_edit_message(
        query,
        text=tr(lang, "PROMPT_TOPUP_AMOUNT"),
        reply_markup=wallet_amounts_keyboard(lang=lang),
    )
    await query.answer()


@router.callback_query(WalletTopupSG.waiting_amount, F.data.startswith("topup_amt:"))
async def cb_topup_quick_amount(
    query: CallbackQuery,
    state: FSMContext,
    wallet_service: WalletService,
    lang: str = "fa",
):
    amount = int(query.data.split(":")[1])
    card_num, card_holder, _ = await wallet_service.get_card_info()
    await state.update_data(topup_amount=amount)
    await state.set_state(WalletTopupSG.waiting_receipt)

    text = tr(
        lang,
        "PROMPT_SEND_RECEIPT",
        amount=amount,
        card_number=card_num or "—",
        card_holder=card_holder or tr(lang, "DEFAULT_ADMIN_NAME"),
    )
    await safe_edit_message(query, text=text, reply_markup=cancel_keyboard(lang=lang))
    await query.answer()


@router.message(WalletTopupSG.waiting_amount)
async def msg_topup_custom_amount(
    message: Message,
    state: FSMContext,
    wallet_service: WalletService,
    lang: str = "fa",
):
    raw = (
        (message.text or "")
        .strip()
        .replace(",", "")
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if not raw.isdigit() or int(raw) < 1000:
        await message.answer(tr(lang, "INVALID_TOPUP_AMOUNT"))
        return

    amount = int(raw)
    card_num, card_holder, _ = await wallet_service.get_card_info()
    await state.update_data(topup_amount=amount)
    await state.set_state(WalletTopupSG.waiting_receipt)

    text = tr(
        lang,
        "PROMPT_SEND_RECEIPT",
        amount=amount,
        card_number=card_num or "—",
        card_holder=card_holder or tr(lang, "DEFAULT_ADMIN_NAME"),
    )
    await message.answer(text=text, reply_markup=cancel_keyboard(lang=lang), parse_mode="HTML")


@router.message(WalletTopupSG.waiting_receipt)
async def msg_receive_topup_receipt(
    message: Message,
    state: FSMContext,
    wallet_service: WalletService,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    data = await state.get_data()
    amount = int(data.get("topup_amount", 0))
    if amount <= 0 or not message.from_user:
        await state.clear()
        return

    if message.photo:
        receipt_type = "photo"
        file_id = message.photo[-1].file_id
        receipt_text = message.caption
    elif message.text:
        receipt_type = "text"
        file_id = None
        receipt_text = message.text.strip()
    else:
        await message.answer(tr(lang, "INVALID_RECEIPT_INPUT"))
        return

    try:
        receipt = await wallet_service.submit_receipt(
            customer_tg_id=message.from_user.id,
            amount_toman=amount,
            receipt_type=receipt_type,
            receipt_file_id=file_id,
            receipt_text=receipt_text,
        )
    except ValueError as e:
        await state.clear()
        msg = (
            tr(lang, "NO_PAYMENT_CONFIG")
            if str(e) == "no_receipt_channel"
            else tr(lang, "INTERNAL_ERROR")
        )
        await message.answer(
            msg, reply_markup=customer_menu_keyboard(is_admin or is_super_admin, lang=lang)
        )
        return

    await state.clear()
    await message.answer(
        tr(lang, "RECEIPT_SUBMITTED_OK", receipt_id=receipt.id),
        reply_markup=customer_menu_keyboard(is_admin or is_super_admin, lang=lang),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("rcpt:accept:"))
async def cb_channel_accept_receipt(
    query: CallbackQuery,
    wallet_service: WalletService,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    if not (is_admin or is_super_admin):
        await query.answer(tr(lang, "ACCESS_DENIED"), show_alert=True)
        return

    receipt_id = int(query.data.split(":")[2])
    reviewer_id = query.from_user.id if query.from_user else 0
    ok, new_bal, receipt = await wallet_service.approve_receipt(receipt_id, reviewer_id)

    if not ok or not receipt:
        await query.answer("⚠️ این رسید قبلاً بررسی شده یا یافت نشد.", show_alert=True)
        return

    await query.answer(f"✅ تأیید شد! موجودی جدید: {new_bal:,} ت", show_alert=True)
    if query.message and isinstance(query.message, Message):
        base = query.message.caption or query.message.text or ""
        updated = base.replace("⏳ در انتظار بررسی", f"✅ تأیید شده (موجودی: {new_bal:,} ت)")
        try:
            if query.message.photo:
                await query.message.edit_caption(
                    caption=updated, reply_markup=None, parse_mode="HTML"
                )
            else:
                await query.message.edit_text(text=updated, reply_markup=None, parse_mode="HTML")
        except Exception:
            pass


@router.callback_query(F.data.startswith("rcpt:reject:"))
async def cb_channel_reject_receipt(
    query: CallbackQuery,
    wallet_service: WalletService,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    if not (is_admin or is_super_admin):
        await query.answer(tr(lang, "ACCESS_DENIED"), show_alert=True)
        return

    receipt_id = int(query.data.split(":")[2])
    reviewer_id = query.from_user.id if query.from_user else 0
    ok, receipt = await wallet_service.reject_receipt(receipt_id, reviewer_id)

    if not ok or not receipt:
        await query.answer("⚠️ این رسید قبلاً بررسی شده یا یافت نشد.", show_alert=True)
        return

    await query.answer("❌ رسید رد شد و به کاربر اطلاع داده شد.", show_alert=False)
    if query.message and isinstance(query.message, Message):
        base = query.message.caption or query.message.text or ""
        updated = base.replace("⏳ در انتظار بررسی", "❌ رد شده توسط ادمین")
        try:
            if query.message.photo:
                await query.message.edit_caption(
                    caption=updated, reply_markup=None, parse_mode="HTML"
                )
            else:
                await query.message.edit_text(text=updated, reply_markup=None, parse_mode="HTML")
        except Exception:
            pass
