import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from bot.db.models import Customer, ReceiptStatus
from bot.db.session import DatabaseManager
from bot.db.store_repository import CustomerRepository
from bot.handlers.middlewares import safe_edit_message
from bot.services.store import StoreError, StoreService
from bot.services.wallet import WalletService, receipt_resolved_keyboard
from bot.ui.formatters import (
    CURRENCY_LABELS,
    format_currency_amount,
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


class WalletTopupSG(StatesGroup):
    waiting_amount = State()
    waiting_receipt = State()
    waiting_user_reply = State()


class AdminReceiptSG(StatesGroup):
    waiting_reply = State()
    waiting_new_price = State()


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
    lang: str = "fa",
    currency: str = "IRT",
):
    await state.clear()
    _, _, _, eur_rate, usd_rate = await wallet_service.get_card_and_rates()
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
        query, text=text, reply_markup=wallet_menu_keyboard(lang=lang, currency=currency)
    )
    await query.answer()


@router.callback_query(F.data == "wallet:topup")
async def cb_wallet_topup_start(
    query: CallbackQuery,
    state: FSMContext,
    wallet_service: WalletService,
    lang: str = "fa",
    currency: str = "IRT",
):
    card_num, _, channel_id, eur_rate, usd_rate = await wallet_service.get_card_and_rates()
    if not card_num or not channel_id:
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


@router.callback_query(WalletTopupSG.waiting_amount, F.data.startswith("topup_amt:"))
async def cb_topup_quick_amount(
    query: CallbackQuery,
    state: FSMContext,
    wallet_service: WalletService,
    lang: str = "fa",
    currency: str = "IRT",
):
    amount = int(query.data.split(":")[1])
    card_num, card_holder, _, eur_rate, usd_rate = await wallet_service.get_card_and_rates()
    await state.update_data(topup_amount=amount)
    await state.set_state(WalletTopupSG.waiting_receipt)

    amt_disp = format_currency_amount(amount, currency, eur_rate, usd_rate, lang=lang)
    toman_equiv = f" ({amount:,} Toman)" if currency != "IRT" else ""
    text = tr(
        lang,
        "PROMPT_SEND_RECEIPT_CURR",
        amount_display=amt_disp,
        toman_equiv=toman_equiv,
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
    currency: str = "IRT",
):
    card_num, card_holder, _, eur_rate, usd_rate = await wallet_service.get_card_and_rates()
    amount = parse_user_amount_to_toman(
        message.text or "", currency=currency, eur_rate=eur_rate, usd_rate=usd_rate
    )
    if amount is None:
        await message.answer(
            tr(lang, "INVALID_TOPUP_CURR", example=_amount_example(currency, lang))
        )
        return

    await state.update_data(topup_amount=amount)
    await state.set_state(WalletTopupSG.waiting_receipt)

    amt_disp = format_currency_amount(amount, currency, eur_rate, usd_rate, lang=lang)
    toman_equiv = f" ({amount:,} Toman)" if currency != "IRT" else ""
    text = tr(
        lang,
        "PROMPT_SEND_RECEIPT_CURR",
        amount_display=amt_disp,
        toman_equiv=toman_equiv,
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


async def _edit_channel_receipt_status(
    message: Message | None,
    new_status_text: str,
    reply_markup=None,
) -> None:
    if not message or not isinstance(message, Message):
        return
    base = message.caption or message.text or ""
    if "⏳ در انتظار بررسی" in base:
        updated = base.replace("⏳ در انتظار بررسی", new_status_text)
    else:
        updated = f"{base}\n{new_status_text}"
    try:
        if message.photo:
            await message.edit_caption(
                caption=updated[:1024], reply_markup=reply_markup, parse_mode="HTML"
            )
        else:
            await message.edit_text(text=updated, reply_markup=reply_markup, parse_mode="HTML")
    except Exception:
        pass


async def _fulfill_direct_order_after_approval(
    bot,
    db_manager: DatabaseManager,
    store_service: StoreService,
    receipt,
) -> None:
    async with db_manager.session() as session:
        cust = await CustomerRepository(session).get_by_id(receipt.customer_tg_id)
    cust_lang = cust.language if cust else "fa"

    try:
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

    await query.answer(f"✅ تأیید شد! موجودی جدید: {new_bal:,} ت", show_alert=True)
    status_label = (
        "✅ تأیید شده و سفارش فعال شد"
        if is_direct_order
        else f"✅ تأیید شده (موجودی: {new_bal:,} ت)"
    )
    await _edit_channel_receipt_status(
        query.message, status_label, reply_markup=receipt_resolved_keyboard(receipt.id)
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

    await query.answer("❌ رسید رد شد و به کاربر اطلاع داده شد.", show_alert=False)
    await _edit_channel_receipt_status(
        query.message, "❌ رد شده توسط ادمین", reply_markup=receipt_resolved_keyboard(receipt.id)
    )


@router.callback_query(F.data.startswith("rcpt:reply:"))
async def cb_channel_reply_start(
    query: CallbackQuery,
    state: FSMContext,
    wallet_service: WalletService,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    if not (is_admin or is_super_admin):
        await query.answer(tr(lang, "ACCESS_DENIED"), show_alert=True)
        return

    receipt_id = int(query.data.split(":")[2])
    receipt = await wallet_service.get_receipt(receipt_id)
    if not receipt:
        await query.answer("⚠️ رسید یافت نشد.", show_alert=True)
        return

    admin_id = query.from_user.id
    dm_state = FSMContext(
        storage=state.storage,
        key=StorageKey(bot_id=query.bot.id, chat_id=admin_id, user_id=admin_id),
    )
    await dm_state.set_state(AdminReceiptSG.waiting_reply)
    await dm_state.update_data(reply_receipt_id=receipt_id)
    try:
        await query.bot.send_message(
            chat_id=admin_id,
            text=(
                f"💬 <b>ارسال پیام به کاربر بابت رسید #{receipt_id}</b> "
                f"(آیدی: <code>{receipt.customer_tg_id}</code>)\n\n"
                "متن یا عکس پاسخ خود را همینجا ارسال کنید (کاربر می‌تواند فقط یک‌بار به این پیام شما پاسخ دهد):"
            ),
            reply_markup=cancel_keyboard(lang="fa"),
            parse_mode="HTML",
        )
        await query.answer("📩 در پیوی ربات پیام خود را ارسال کنید.", show_alert=True)
    except Exception:
        await query.answer("⚠️ ابتدا در پیوی ربات /start بزنید.", show_alert=True)


@router.message(AdminReceiptSG.waiting_reply)
async def msg_admin_send_receipt_reply(
    message: Message,
    state: FSMContext,
    wallet_service: WalletService,
):
    data = await state.get_data()
    receipt_id = int(data.get("reply_receipt_id", 0))
    if not receipt_id or not message.from_user:
        await state.clear()
        return

    photo_id = message.photo[-1].file_id if message.photo else None
    text = message.caption if message.photo else (message.text or "").strip()
    if not photo_id and not text:
        await message.answer("⚠️ لطفاً متن یا عکس ارسال کنید.")
        return

    await state.clear()
    ok, err = await wallet_service.send_admin_reply_to_user(
        receipt_id=receipt_id,
        admin_id=message.from_user.id,
        text=text,
        photo_file_id=photo_id,
    )
    if ok:
        await message.answer(
            f"✅ پیام شما بابت رسید <b>#{receipt_id}</b> برای کاربر ارسال شد (کاربر یک‌بار اجازهٔ پاسخ دارد).",
            parse_mode="HTML",
        )
    else:
        await message.answer(f"❌ {err}")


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


@router.callback_query(F.data.startswith("rcpt:edit_price:"))
async def cb_channel_edit_price_start(
    query: CallbackQuery,
    state: FSMContext,
    wallet_service: WalletService,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    if not (is_admin or is_super_admin):
        await query.answer(tr(lang, "ACCESS_DENIED"), show_alert=True)
        return

    receipt_id = int(query.data.split(":")[2])
    receipt = await wallet_service.get_receipt(receipt_id)
    if not receipt or receipt.status != ReceiptStatus.PENDING.value:
        await query.answer("⚠️ این رسید قبلاً بررسی شده یا یافت نشد.", show_alert=True)
        return

    admin_id = query.from_user.id
    dm_state = FSMContext(
        storage=state.storage,
        key=StorageKey(bot_id=query.bot.id, chat_id=admin_id, user_id=admin_id),
    )
    await dm_state.set_state(AdminReceiptSG.waiting_new_price)
    await dm_state.update_data(
        edit_receipt_id=receipt_id,
        edit_channel_id=receipt.channel_id,
        edit_channel_msg_id=receipt.channel_message_id,
        edit_is_photo=receipt.receipt_type == "photo",
    )
    try:
        await query.bot.send_message(
            chat_id=admin_id,
            text=(
                f"✏️ <b>تغییر مبلغ و واریز به کیف پول (رسید #{receipt_id})</b>\n\n"
                f"💰 مبلغ مورد انتظار قبلی: <b>{receipt.expected_amount_toman:,} تومان</b>\n\n"
                "مبلغ <b>واقعی واریزشده</b> را به <b>تومان</b> وارد کنید تا دقیقاً همین مبلغ به کیف پول کاربر واریز شود (مثلاً <code>150000</code>):"
            ),
            reply_markup=cancel_keyboard(lang="fa"),
            parse_mode="HTML",
        )
        await query.answer("📩 مبلغ واقعی را در پیوی ربات ارسال کنید.", show_alert=True)
    except Exception:
        await query.answer("⚠️ ابتدا در پیوی ربات /start بزنید.", show_alert=True)


@router.message(AdminReceiptSG.waiting_new_price)
async def msg_admin_edit_receipt_price(
    message: Message,
    state: FSMContext,
    wallet_service: WalletService,
):
    raw = (
        (message.text or "")
        .strip()
        .replace(",", "")
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ لطفاً یک مبلغ صحیح مثبت به تومان وارد کنید.")
        return

    new_amount = int(raw)
    data = await state.get_data()
    receipt_id = int(data.get("edit_receipt_id", 0))
    await state.clear()

    ok, new_bal, receipt = await wallet_service.approve_receipt(
        receipt_id=receipt_id,
        reviewer_id=message.from_user.id,
        override_amount_toman=new_amount,
        notify_customer=True,
    )
    if not ok or not receipt:
        await message.answer("⚠️ این رسید قبلاً بررسی شده یا یافت نشد.")
        return

    await message.answer(
        f"✅ رسید <b>#{receipt_id}</b> با مبلغ اصلاح‌شده <b>{new_amount:,} تومان</b> تأیید و به کیف پول کاربر واریز شد.\n"
        f"👛 موجودی جدید کاربر: <b>{new_bal:,} تومان</b>",
        parse_mode="HTML",
    )
    ch_id = data.get("edit_channel_id")
    ch_msg_id = data.get("edit_channel_msg_id")
    if ch_id and ch_msg_id and message.bot:
        status_note = (
            f"✅ تأیید با مبلغ اصلاح‌شده: <b>{new_amount:,} تومان</b> "
            f"(واریز به کیف پول — موجودی: {new_bal:,} ت)"
        )
        try:
            await message.bot.send_message(
                chat_id=ch_id,
                text=f"✏️ رسید <b>#{receipt_id}</b>: {status_note}",
                reply_to_message_id=ch_msg_id,
                reply_markup=receipt_resolved_keyboard(receipt_id),
                parse_mode="HTML",
            )
            await message.bot.edit_message_reply_markup(
                chat_id=ch_id,
                message_id=ch_msg_id,
                reply_markup=receipt_resolved_keyboard(receipt_id),
            )
        except Exception:
            pass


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

    await query.answer("🚫 کاربر بن شد و دسترسی او به ربات قطع گردید.", show_alert=True)
    await _edit_channel_receipt_status(
        query.message, "🚫 کاربر توسط ادمین بن شد", reply_markup=None
    )
