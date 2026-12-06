import html
import logging
from typing import Any

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from bot.db.models import Customer, ReceiptStatus
from bot.db.session import DatabaseManager
from bot.db.store_repository import BotSettingsRepository, CustomerRepository
from bot.handlers.middlewares import safe_edit_message
from bot.services.store import StoreError, StoreService
from bot.services.wallet import (
    WalletService,
    append_receipt_action_log,
    receipt_input_mode_keyboard,
    receipt_resolved_keyboard,
    receipt_review_keyboard,
)
from bot.ui.formatters import (
    CURRENCY_LABELS,
    bidi_isolate,
    format_currency_amount,
    format_date_localized,
    parse_user_amount_to_toman,
    split_long_message,
)
from bot.ui.i18n import tr
from bot.ui.keyboards import (
    cancel_keyboard,
    customer_menu_keyboard,
    wallet_amounts_keyboard,
    wallet_menu_keyboard,
)
from bot.ui.qr import generate_qr_png_bytes

logger = logging.getLogger(__name__)

router = Router(name="wallet_router")

_PENDING_CHANNEL_ACTIONS: dict[int, dict[str, Any]] = {}


class WalletTopupSG(StatesGroup):
    waiting_amount = State()
    waiting_receipt = State()
    waiting_user_reply = State()


def _amount_example(currency: str, lang: str) -> str:
    c = (currency or "IRT").upper()
    if c == "EUR":
        return "e.g. 5 or 12.50" if lang != "fa" else "مثال: 5 یا 12.5"
    if c == "USD":
        return "e.g. 5 or 10.50" if lang != "fa" else "مثال: 5 یا 10.5"
    return "e.g. 150000" if lang != "fa" else "مثال: 150000"


@router.callback_query(F.data == "cust:wallet")
async def cb_wallet_home(
    query: CallbackQuery,
    customer: Customer,
    state: FSMContext,
    wallet_service: WalletService,
    db_manager: DatabaseManager,
    lang: str = "fa",
    currency: str = "IRT",
):
    await state.clear()
    _, _, _, eur_rate, usd_rate = await wallet_service.get_card_and_rates()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
        gifts_on = bool(s.gifts_enabled)
    bal_disp = format_currency_amount(
        customer.wallet_balance, currency, eur_rate, usd_rate, lang=lang
    )
    text = tr(
        lang,
        "WALLET_CARD_CUSTOM",
        balance_display=bal_disp,
        currency_label=CURRENCY_LABELS.get(currency, currency),
    )
    await safe_edit_message(
        query,
        text=text,
        reply_markup=wallet_menu_keyboard(lang=lang, currency=currency, gifts_enabled=gifts_on),
    )
    await query.answer()


@router.callback_query(F.data == "wallet:topup")
async def cb_wallet_topup_start(
    query: CallbackQuery,
    state: FSMContext,
    wallet_service: WalletService,
    gateway_service=None,
    lang: str = "fa",
    currency: str = "IRT",
):
    card_num, _, channel_id, eur_rate, usd_rate = await wallet_service.get_card_and_rates()
    enabled_gws = await gateway_service.list_enabled_gateways() if gateway_service else []
    if (not card_num or not channel_id) and not enabled_gws:
        await query.answer(tr(lang, "NO_PAYMENT_CONFIG"), show_alert=True)
        return

    await state.set_state(WalletTopupSG.waiting_amount)
    text = tr(
        lang,
        "PROMPT_TOPUP_CUSTOM_CURR",
        currency_label=CURRENCY_LABELS.get(currency, currency),
        example=_amount_example(currency, lang),
    )
    await safe_edit_message(
        query,
        text=text,
        reply_markup=wallet_amounts_keyboard(
            lang=lang, currency=currency, eur_rate=eur_rate, usd_rate=usd_rate
        ),
    )
    await query.answer()


async def _show_topup_methods_or_card(
    target: CallbackQuery | Message,
    state: FSMContext,
    wallet_service: WalletService,
    gateway_service,
    amount: int,
    lang: str,
    currency: str,
) -> None:
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    from bot.ui.gateway_guides import GATEWAY_META

    (
        card_num,
        card_holder,
        channel_id,
        eur_rate,
        usd_rate,
    ) = await wallet_service.get_card_and_rates()
    enabled_gws = await gateway_service.list_enabled_gateways() if gateway_service else []
    amt_disp = format_currency_amount(amount, currency, eur_rate, usd_rate, lang=lang)

    if enabled_gws:
        rows: list[list[InlineKeyboardButton]] = []
        if card_num and channel_id:
            rows.append(
                [
                    InlineKeyboardButton(
                        text=tr(lang, "BTN_PAY_MANUAL_CARD"),
                        callback_data=f"topup_card:{amount}",
                    )
                ]
            )
        title_key = "title_fa" if lang == "fa" else ("title_en" if lang == "en" else "title_de")
        for gw in enabled_gws:
            meta = GATEWAY_META.get(gw)
            lbl = meta[title_key] if meta else gw
            rows.append([InlineKeyboardButton(text=lbl, callback_data=f"gwpay:{gw}:{amount}")])
        rows.append([InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data="nav:cancel")])
        kb = InlineKeyboardMarkup(inline_keyboard=rows)
        txt = tr(lang, "PROMPT_CHOOSE_PAYMENT_METHOD", amount=amt_disp)
        if isinstance(target, CallbackQuery):
            await safe_edit_message(target, text=txt, reply_markup=kb)
        else:
            await target.answer(text=txt, reply_markup=kb, parse_mode="HTML")
        return

    await state.update_data(topup_amount=amount)
    await state.set_state(WalletTopupSG.waiting_receipt)
    toman_equiv = f" ({amount:,} Toman)" if currency != "IRT" else ""
    text = tr(
        lang,
        "PROMPT_SEND_RECEIPT_CURR",
        amount_display=amt_disp,
        toman_equiv=toman_equiv,
        card_number=card_num or "—",
        card_holder=card_holder or tr(lang, "DEFAULT_ADMIN_NAME"),
    )
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=text, reply_markup=cancel_keyboard(lang=lang))
    else:
        await target.answer(text=text, reply_markup=cancel_keyboard(lang=lang), parse_mode="HTML")


@router.callback_query(F.data.startswith("topup_card:"))
async def cb_topup_manual_card_selected(
    query: CallbackQuery,
    state: FSMContext,
    wallet_service: WalletService,
    lang: str = "fa",
    currency: str = "IRT",
):
    amount = int(query.data.split(":")[1])
    await _show_topup_methods_or_card(query, state, wallet_service, None, amount, lang, currency)
    await query.answer()


@router.callback_query(WalletTopupSG.waiting_amount, F.data.startswith("topup_amt:"))
async def cb_topup_quick_amount(
    query: CallbackQuery,
    state: FSMContext,
    wallet_service: WalletService,
    gateway_service=None,
    lang: str = "fa",
    currency: str = "IRT",
):
    amount = int(query.data.split(":")[1])
    await _show_topup_methods_or_card(
        query, state, wallet_service, gateway_service, amount, lang, currency
    )
    await query.answer()


@router.message(WalletTopupSG.waiting_amount)
async def msg_topup_custom_amount(
    message: Message,
    state: FSMContext,
    wallet_service: WalletService,
    gateway_service=None,
    lang: str = "fa",
    currency: str = "IRT",
):
    _, _, _, eur_rate, usd_rate = await wallet_service.get_card_and_rates()
    amount = parse_user_amount_to_toman(
        message.text or "", currency=currency, eur_rate=eur_rate, usd_rate=usd_rate
    )
    if amount is None:
        await message.answer(
            tr(lang, "INVALID_TOPUP_CURR", example=_amount_example(currency, lang))
        )
        return
    await _show_topup_methods_or_card(
        message, state, wallet_service, gateway_service, amount, lang, currency
    )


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
            expected_amount_toman=amount,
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


async def _edit_channel_receipt_by_ref(
    bot,
    chat_id: int,
    message_id: int,
    is_photo: bool,
    base_text: str,
    action_line: str,
    status_replacement: str | None = None,
    reply_markup=None,
    wallet_service: WalletService | None = None,
    receipt_id: int | None = None,
) -> str:
    max_len = 1024 if is_photo else 4096
    updated = append_receipt_action_log(
        base_text=base_text,
        action_line=action_line,
        status_replacement=status_replacement,
        max_len=max_len,
    )
    try:
        if is_photo:
            await bot.edit_message_caption(
                chat_id=chat_id,
                message_id=message_id,
                caption=updated,
                reply_markup=reply_markup,
                parse_mode="HTML",
            )
        else:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=updated,
                reply_markup=reply_markup,
                parse_mode="HTML",
            )
    except Exception as e:
        logger.warning("Failed editing receipt message %s in chat %s: %s", message_id, chat_id, e)
    if wallet_service and receipt_id:
        await wallet_service.save_receipt_message_text(receipt_id, updated)
    return updated


def _extract_receipt_base_text(message: Message) -> str:
    html_val = getattr(message, "html_text", None)
    if isinstance(html_val, str) and html_val.strip():
        return html_val
    is_photo = bool(getattr(message, "photo", None))
    raw = (message.caption if is_photo else message.text) or ""
    return raw


async def _edit_channel_receipt_message(
    message: Message | None,
    action_line: str,
    status_replacement: str | None = None,
    reply_markup=None,
    wallet_service: WalletService | None = None,
    receipt_id: int | None = None,
) -> None:
    if not message or not isinstance(message, Message):
        return
    is_photo = bool(message.photo)
    base = _extract_receipt_base_text(message)
    max_len = 1024 if is_photo else 4096
    updated = append_receipt_action_log(
        base_text=base,
        action_line=action_line,
        status_replacement=status_replacement,
        max_len=max_len,
    )
    try:
        if is_photo:
            await message.edit_caption(
                caption=updated, reply_markup=reply_markup, parse_mode="HTML"
            )
        else:
            await message.edit_text(text=updated, reply_markup=reply_markup, parse_mode="HTML")
    except Exception:
        pass
    if wallet_service and receipt_id:
        await wallet_service.save_receipt_message_text(receipt_id, updated)


async def _fulfill_direct_order_after_approval(
    bot,
    db_manager: DatabaseManager,
    store_service: StoreService,
    receipt,
) -> None:
    async with db_manager.session() as session:
        cust = await CustomerRepository(session).get_by_id(receipt.customer_tg_id)
        settings = await BotSettingsRepository(session).get()
    cust_lang = cust.language if cust else "fa"
    active_curr = settings.active_currency or "IRT"
    eur_rate, usd_rate = settings.eur_rate_toman, settings.usd_rate_toman

    try:
        if receipt.order_mode == "extra_traffic" and receipt.order_bot_user_id:
            info = await store_service.purchase_extra_traffic(
                customer_tg_id=receipt.customer_tg_id,
                bot_user_id=receipt.order_bot_user_id,
                extra_gb=float(receipt.order_volume_gb or 1.0),
                lang=cust_lang,
            )
            if bot:
                cost_disp = format_currency_amount(
                    info["cost_toman"], active_curr, eur_rate, usd_rate, lang=cust_lang
                )
                bal_disp = format_currency_amount(
                    info["new_balance"], active_curr, eur_rate, usd_rate, lang=cust_lang
                )
                msg = tr(
                    cust_lang,
                    "EXTRA_TRAFFIC_SUCCESS",
                    name=info["user_name"],
                    gb=info["extra_gb"],
                    cost=cost_disp,
                    balance=bal_disp,
                )
                await bot.send_message(
                    chat_id=receipt.customer_tg_id,
                    text=msg,
                    reply_markup=customer_menu_keyboard(False, lang=cust_lang),
                    parse_mode="HTML",
                )
            return
        if receipt.order_mode == "renew" and receipt.order_bot_user_id:
            _, info = await store_service.renew_service(
                customer_tg_id=receipt.customer_tg_id,
                bot_user_id=receipt.order_bot_user_id,
                discount_code=receipt.order_discount_code,
                lang=cust_lang,
            )
            if bot:
                final_disp = format_currency_amount(
                    info["final_price"], active_curr, eur_rate, usd_rate, lang=cust_lang
                )
                bal_disp = format_currency_amount(
                    info["new_balance"], active_curr, eur_rate, usd_rate, lang=cust_lang
                )
                msg = f"{tr(cust_lang, 'DIRECT_RENEW_AUTO_DONE')}\n\n" + tr(
                    cust_lang,
                    "RENEW_SUCCESS",
                    name=info["user_name"],
                    ct_name=bidi_isolate(info["config_type_name"]),
                    pkg_label=bidi_isolate(info["package_label"]),
                    expiry_date=format_date_localized(info["new_expiry_at"], lang=cust_lang),
                    final_display=final_disp,
                    balance_display=bal_disp,
                )
                await bot.send_message(
                    chat_id=receipt.customer_tg_id,
                    text=msg,
                    reply_markup=customer_menu_keyboard(False, lang=cust_lang),
                    parse_mode="HTML",
                )
            return
        if receipt.order_mode == "package" and receipt.order_package_id:
            _, links, sub_url, info = await store_service.purchase_package(
                customer_tg_id=receipt.customer_tg_id,
                package_id=receipt.order_package_id,
                discount_code=receipt.order_discount_code,
                lang=cust_lang,
            )
        elif receipt.order_mode == "custom_gb" and receipt.order_config_type_id:
            _, links, sub_url, info = await store_service.purchase_custom_gb(
                customer_tg_id=receipt.customer_tg_id,
                config_type_id=receipt.order_config_type_id,
                volume_gb=float(receipt.order_volume_gb or 1.0),
                discount_code=receipt.order_discount_code,
                lang=cust_lang,
            )
        else:
            return
    except StoreError as e:
        if bot:
            await bot.send_message(
                chat_id=receipt.customer_tg_id,
                text=tr(cust_lang, "DIRECT_ORDER_CREDITED_MANUAL", err=e.message),
                reply_markup=customer_menu_keyboard(False, lang=cust_lang),
                parse_mode="HTML",
            )
        return
    except Exception as e:
        logger.exception("Auto-fulfill direct order failed: %s", e)
        if bot:
            await bot.send_message(
                chat_id=receipt.customer_tg_id,
                text=tr(cust_lang, "DIRECT_ORDER_CREDITED_MANUAL", err="Panel error"),
                reply_markup=customer_menu_keyboard(False, lang=cust_lang),
                parse_mode="HTML",
            )
        return

    if not bot:
        return
    header = f"{tr(cust_lang, 'DIRECT_ORDER_AUTO_DELIVERED')}\n\n" + tr(
        cust_lang,
        "PURCHASE_SUCCESS",
        ct_name=info["config_type_name"],
        pkg_label=info["package_label"],
        final_price=info["final_price"],
        new_balance=info["new_balance"],
        sub_url=sub_url,
    )
    await bot.send_message(chat_id=receipt.customer_tg_id, text=header, parse_mode="HTML")
    if links:
        formatted = "\n\n".join(f"<code>{lnk}</code>" for lnk in links)
        for chunk in split_long_message(
            tr(cust_lang, "SEPARATE_CONFIGS_HEADER", formatted=formatted)
        ):
            await bot.send_message(chat_id=receipt.customer_tg_id, text=chunk, parse_mode="HTML")
    qr_bytes = generate_qr_png_bytes(sub_url)
    await bot.send_photo(
        chat_id=receipt.customer_tg_id,
        photo=BufferedInputFile(qr_bytes, filename="subscription_qr.png"),
        caption=tr(cust_lang, "SCAN_QR_CAPTION"),
    )
    await bot.send_message(
        chat_id=receipt.customer_tg_id,
        text=tr(cust_lang, "CUSTOMER_MENU_TITLE"),
        reply_markup=customer_menu_keyboard(False, lang=cust_lang),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("rcpt:accept:"))
async def cb_channel_accept_receipt(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    wallet_service: WalletService,
    store_service: StoreService | None = None,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    if not (is_admin or is_super_admin):
        await query.answer(tr(lang, "ACCESS_DENIED"), show_alert=True)
        return

    receipt_id = int(query.data.split(":")[2])
    reviewer_id = query.from_user.id if query.from_user else 0
    existing = await wallet_service.get_receipt(receipt_id)
    is_direct_order = bool(existing and existing.order_mode and store_service)

    ok, new_bal, receipt = await wallet_service.approve_receipt(
        receipt_id,
        reviewer_id,
        notify_customer=not is_direct_order,
    )

    if not ok or not receipt:
        await query.answer("⚠️ این رسید قبلاً بررسی شده یا یافت نشد.", show_alert=True)
        return

    if query.message:
        _PENDING_CHANNEL_ACTIONS.pop(query.message.chat.id, None)

    await query.answer(f"✅ تأیید شد! موجودی جدید: {new_bal:,} ت", show_alert=True)
    status_label = (
        "✅ تأیید شده و سفارش فعال شد"
        if is_direct_order
        else f"✅ تأیید شده (موجودی: {new_bal:,} ت)"
    )
    action_line = (
        f"✅ تأیید شد — {receipt.amount_toman:,} تومان اعمال و سرویس فعال شد"
        if is_direct_order
        else f"✅ تأیید شد — {receipt.amount_toman:,} تومان به کیف پول واریز شد (موجودی: {new_bal:,} ت)"
    )
    await _edit_channel_receipt_message(
        query.message,
        action_line=action_line,
        status_replacement=status_label,
        reply_markup=receipt_resolved_keyboard(receipt.id),
        wallet_service=wallet_service,
        receipt_id=receipt.id,
    )

    if is_direct_order and store_service:
        await _fulfill_direct_order_after_approval(query.bot, db_manager, store_service, receipt)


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

    if query.message:
        _PENDING_CHANNEL_ACTIONS.pop(query.message.chat.id, None)

    await query.answer("❌ رسید رد شد و به کاربر اطلاع داده شد.", show_alert=False)
    await _edit_channel_receipt_message(
        query.message,
        action_line="❌ رسید توسط ادمین رد شد",
        status_replacement="❌ رد شده توسط ادمین",
        reply_markup=receipt_resolved_keyboard(receipt.id),
        wallet_service=wallet_service,
        receipt_id=receipt.id,
    )


async def _enter_in_channel_receipt_mode(
    query: CallbackQuery,
    wallet_service: WalletService,
    mode: str,
) -> None:
    receipt_id = int(query.data.split(":")[2])
    receipt = await wallet_service.get_receipt(receipt_id)
    if not receipt:
        await query.answer("⚠️ رسید یافت نشد.", show_alert=True)
        return
    if mode == "edit_price" and receipt.status != ReceiptStatus.PENDING.value:
        await query.answer("⚠️ این رسید قبلاً بررسی شده است.", show_alert=True)
        return
    if not query.message or not isinstance(query.message, Message):
        await query.answer("⚠️ پیام گروه رسید در دسترس نیست.", show_alert=True)
        return

    chat_id = query.message.chat.id
    is_photo = bool(query.message.photo)
    base_text = _extract_receipt_base_text(query.message)
    _PENDING_CHANNEL_ACTIONS[chat_id] = {
        "mode": mode,
        "receipt_id": receipt_id,
        "customer_tg_id": receipt.customer_tg_id,
        "admin_id": query.from_user.id,
        "message_id": query.message.message_id,
        "is_photo": is_photo,
        "base_text": base_text,
        "is_pending_receipt": receipt.status == ReceiptStatus.PENDING.value,
    }
    try:
        await query.message.edit_reply_markup(
            reply_markup=receipt_input_mode_keyboard(receipt_id, mode)
        )
    except Exception:
        pass

    toast = (
        "💬 متن یا عکس پاسخ را همینجا در گروه بفرستید (پیام شما بلافاصله پاک و زیر رسید ثبت می‌شود)."
        if mode == "reply"
        else "💰 مبلغ واقعی واریزشده به تومان را همینجا در گروه بفرستید (مثلاً 150000)."
    )
    await query.answer(toast, show_alert=False)


@router.callback_query(F.data.startswith("rcpt:reply:"))
async def cb_channel_reply_start(
    query: CallbackQuery,
    wallet_service: WalletService,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    if not (is_admin or is_super_admin):
        await query.answer(tr(lang, "ACCESS_DENIED"), show_alert=True)
        return
    await _enter_in_channel_receipt_mode(query, wallet_service, mode="reply")


@router.callback_query(F.data.startswith("rcpt:edit_price:"))
async def cb_channel_edit_price_start(
    query: CallbackQuery,
    wallet_service: WalletService,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    if not (is_admin or is_super_admin):
        await query.answer(tr(lang, "ACCESS_DENIED"), show_alert=True)
        return
    await _enter_in_channel_receipt_mode(query, wallet_service, mode="edit_price")


@router.callback_query(F.data.startswith("rcpt:cancel:"))
async def cb_channel_cancel_mode(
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
    if query.message:
        _PENDING_CHANNEL_ACTIONS.pop(query.message.chat.id, None)
    receipt = await wallet_service.get_receipt(receipt_id)
    if receipt and receipt.status == ReceiptStatus.PENDING.value:
        kb = receipt_review_keyboard(receipt.id, customer_tg_id=receipt.customer_tg_id)
    else:
        kb = receipt_resolved_keyboard(receipt_id)
    if query.message and isinstance(query.message, Message):
        try:
            await query.message.edit_reply_markup(reply_markup=kb)
        except Exception:
            pass
    await query.answer("❌ لغو شد.")


async def _handle_in_channel_pending_input(
    message: Message,
    wallet_service: WalletService,
) -> None:
    chat_id = message.chat.id
    pending = _PENDING_CHANNEL_ACTIONS.get(chat_id)
    if not pending:
        return

    mode = pending["mode"]
    receipt_id = int(pending["receipt_id"])
    admin_id = int(pending["admin_id"])
    target_msg_id = int(pending["message_id"])
    is_photo = bool(pending["is_photo"])
    base_text = str(pending["base_text"])
    cust_tg_id = int(pending["customer_tg_id"])

    if mode == "reply":
        photo_id = message.photo[-1].file_id if message.photo else None
        text = message.caption if message.photo else (message.text or "").strip()
        if not photo_id and not text:
            return
        _PENDING_CHANNEL_ACTIONS.pop(chat_id, None)
        try:
            await message.delete()
        except Exception:
            pass

        ok, err = await wallet_service.send_admin_reply_to_user(
            receipt_id=receipt_id,
            admin_id=admin_id,
            text=text,
            photo_file_id=photo_id,
        )
        receipt = await wallet_service.get_receipt(receipt_id)
        restore_kb = (
            receipt_review_keyboard(receipt_id, customer_tg_id=cust_tg_id)
            if (receipt and receipt.status == ReceiptStatus.PENDING.value)
            else receipt_resolved_keyboard(receipt_id)
        )
        if ok:
            raw_snippet = (text or "📷 تصویر").replace("\n", " ")[:120]
            snippet = html.escape(raw_snippet)
            action_line = f"👨‍💼 ادمین: «{snippet}»"
        else:
            action_line = f"⚠️ خطا در ارسال پاسخ: {html.escape(err[:100])}"
        await _edit_channel_receipt_by_ref(
            bot=message.bot,
            chat_id=chat_id,
            message_id=target_msg_id,
            is_photo=is_photo,
            base_text=base_text,
            action_line=action_line,
            reply_markup=restore_kb,
            wallet_service=wallet_service,
            receipt_id=receipt_id,
        )
        return

    if mode == "edit_price":
        raw = (
            (message.text or "")
            .strip()
            .replace(",", "")
            .replace(" ", "")
            .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
        )
        try:
            await message.delete()
        except Exception:
            pass
        if not raw.isdigit() or int(raw) <= 0:
            return

        new_amount = int(raw)
        _PENDING_CHANNEL_ACTIONS.pop(chat_id, None)
        ok, new_bal, receipt = await wallet_service.approve_receipt(
            receipt_id=receipt_id,
            reviewer_id=admin_id,
            override_amount_toman=new_amount,
            notify_customer=True,
        )
        if not ok or not receipt:
            await _edit_channel_receipt_by_ref(
                bot=message.bot,
                chat_id=chat_id,
                message_id=target_msg_id,
                is_photo=is_photo,
                base_text=base_text,
                action_line="⚠️ این رسید قبلاً بررسی شده بود",
                reply_markup=receipt_resolved_keyboard(receipt_id),
                wallet_service=wallet_service,
                receipt_id=receipt_id,
            )
            return

        await _edit_channel_receipt_by_ref(
            bot=message.bot,
            chat_id=chat_id,
            message_id=target_msg_id,
            is_photo=is_photo,
            base_text=base_text,
            action_line=f"✏️ تغییر قیمت انجام شد: {new_amount:,} تومان به کیف پول واریز شد (موجودی: {new_bal:,} ت)",
            status_replacement=f"✅ تأیید با مبلغ اصلاح‌شده ({new_amount:,} ت)",
            reply_markup=receipt_resolved_keyboard(receipt_id),
            wallet_service=wallet_service,
            receipt_id=receipt_id,
        )


@router.channel_post()
async def on_channel_post_receipt_input(
    message: Message,
    wallet_service: WalletService,
):
    if message.chat.id not in _PENDING_CHANNEL_ACTIONS:
        return
    await _handle_in_channel_pending_input(message, wallet_service)


@router.message(F.chat.id.func(lambda cid: cid in _PENDING_CHANNEL_ACTIONS))
async def on_group_message_receipt_input(
    message: Message,
    wallet_service: WalletService,
    is_super_admin: bool = False,
    is_admin: bool = False,
):
    is_anon_group_admin = bool(
        message.sender_chat and message.chat and message.sender_chat.id == message.chat.id
    )
    if not (is_admin or is_super_admin or is_anon_group_admin):
        return
    await _handle_in_channel_pending_input(message, wallet_service)


@router.callback_query(F.data.startswith("rcpt_ureply:"))
async def cb_user_receipt_reply_start(
    query: CallbackQuery,
    state: FSMContext,
    wallet_service: WalletService,
    lang: str = "fa",
):
    parts = query.data.split(":")
    receipt_id, req_round = int(parts[1]), int(parts[2])
    receipt = await wallet_service.get_receipt(receipt_id)
    if (
        not receipt
        or receipt.customer_tg_id != query.from_user.id
        or not receipt.user_can_reply
        or receipt.reply_round != req_round
    ):
        try:
            if query.message:
                await query.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await query.answer(tr(lang, "USER_RECEIPT_REPLY_USED"), show_alert=True)
        return

    await state.set_state(WalletTopupSG.waiting_user_reply)
    await state.update_data(ureply_receipt_id=receipt_id, ureply_round=req_round)
    await query.message.answer(
        tr(lang, "PROMPT_USER_RECEIPT_REPLY", receipt_id=receipt_id),
        reply_markup=cancel_keyboard(lang=lang),
        parse_mode="HTML",
    )
    await query.answer()


@router.message(WalletTopupSG.waiting_user_reply)
async def msg_user_send_receipt_reply(
    message: Message,
    state: FSMContext,
    wallet_service: WalletService,
    lang: str = "fa",
):
    data = await state.get_data()
    receipt_id = int(data.get("ureply_receipt_id", 0))
    req_round = int(data.get("ureply_round", 0))
    if not receipt_id or not message.from_user:
        await state.clear()
        return

    photo_id = message.photo[-1].file_id if message.photo else None
    text = message.caption if message.photo else (message.text or "").strip()
    if not photo_id and not text:
        await message.answer(tr(lang, "INVALID_RECEIPT_INPUT"))
        return

    await state.clear()
    ok, _ = await wallet_service.submit_user_reply_to_channel(
        receipt_id=receipt_id,
        reply_round=req_round,
        user_tg_id=message.from_user.id,
        text=text,
        photo_file_id=photo_id,
    )
    if not ok:
        await message.answer(tr(lang, "USER_RECEIPT_REPLY_USED"))
        return
    await message.answer(
        tr(lang, "USER_RECEIPT_REPLY_SENT", receipt_id=receipt_id), parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("rcpt:ban:"))
async def cb_channel_ban_user(
    query: CallbackQuery,
    wallet_service: WalletService,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    if not (is_admin or is_super_admin):
        await query.answer(tr(lang, "ACCESS_DENIED"), show_alert=True)
        return

    parts = query.data.split(":")
    receipt_id, target_tg_id = int(parts[2]), int(parts[3])
    ok, err = await wallet_service.ban_customer_from_receipt(
        receipt_id=receipt_id,
        customer_tg_id=target_tg_id,
        admin_id=query.from_user.id,
    )
    if not ok:
        await query.answer(err, show_alert=True)
        return

    if query.message:
        _PENDING_CHANNEL_ACTIONS.pop(query.message.chat.id, None)

    await query.answer("🚫 کاربر بن شد و دسترسی او به ربات قطع گردید.", show_alert=True)
    await _edit_channel_receipt_message(
        query.message,
        action_line=f"🚫 کاربر (<code>{target_tg_id}</code>) توسط ادمین بن شد",
        status_replacement="🚫 کاربر بن شد",
        reply_markup=None,
        wallet_service=wallet_service,
        receipt_id=receipt_id,
    )
