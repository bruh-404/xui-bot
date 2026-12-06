import html
import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)

from bot.db.session import DatabaseManager
from bot.db.store_repository import BotSettingsRepository
from bot.handlers.middlewares import safe_edit_message
from bot.services.gateways import GatewayError, PaymentGatewayService
from bot.ui import texts_fa
from bot.ui.gateway_guides import GATEWAY_META, render_gateway_guide_png
from bot.ui.i18n import tr
from bot.ui.keyboards import back_home_keyboard

logger = logging.getLogger(__name__)

router = Router(name="gateways_router")


class GatewayAdminSG(StatesGroup):
    edit_field = State()


_GW_SETTINGS_MAP: dict[str, list[tuple[str, str, str]]] = {
    "stars": [
        ("gw_stars_rate_toman", "💱 نرخ هر ۱ استار (تومان)", "int"),
    ],
    "oxapay": [
        ("gw_oxapay_merchant_key", "🔑 Merchant API Key", "str"),
    ],
    "nowpayments": [
        ("gw_nowpayments_api_key", "🔑 API Key", "str"),
        ("gw_nowpayments_ipn_secret", "🔐 IPN Secret Key", "str"),
    ],
    "crypto_direct": [
        ("gw_ton_wallet", "💎 آدرس کیف پول TON", "str"),
        ("gw_usdt_trc20_wallet", "💵 آدرس کیف پول USDT (TRC20)", "str"),
        ("gw_ton_rate_toman", "💱 نرخ هر ۱ TON (تومان)", "int"),
    ],
    "zibal": [
        ("gw_zibal_merchant", "🔑 کد Merchant زیبال", "str"),
    ],
    "zarinpal": [
        ("gw_zarinpal_merchant", "🔑 کد Merchant زرین‌پال", "str"),
    ],
    "sms_card": [
        ("gw_sms_secret", "🔐 توکن امنیتی Webhook پیامک", "str"),
    ],
}

_GW_TOGGLE_FIELD = {
    "stars": "gw_stars_enabled",
    "oxapay": "gw_oxapay_enabled",
    "nowpayments": "gw_nowpayments_enabled",
    "crypto_direct": "gw_crypto_direct_enabled",
    "zibal": "gw_zibal_enabled",
    "zarinpal": "gw_zarinpal_enabled",
    "sms_card": "gw_sms_card_enabled",
}


@router.callback_query(F.data.startswith("gwpay:"))
async def cb_customer_gateway_pay(
    query: CallbackQuery,
    state: FSMContext,
    gateway_service: PaymentGatewayService,
    lang: str = "fa",
):
    parts = query.data.split(":")
    gw, amount = parts[1], int(parts[2])
    await state.clear()
    try:
        res = await gateway_service.create_invoice(query.from_user.id, gw, amount, lang=lang)
    except GatewayError as e:
        await query.answer(e.message[:190], show_alert=True)
        return
    except Exception as e:
        logger.exception("Gateway invoice creation failed (%s): %s", gw, e)
        await query.answer(tr(lang, "INTERNAL_ERROR"), show_alert=True)
        return

    inv = res["invoice"]
    if gw == "stars" and query.message:
        stars_amt = int(res["stars_amount"])
        await query.message.answer_invoice(
            title=tr(lang, "GW_STARS_INV_TITLE"),
            description=tr(lang, "GW_STARS_INV_DESC", amount=f"{amount:,}"),
            payload=inv.invoice_ref,
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label="Wallet Topup", amount=stars_amt)],
        )
        await query.answer()
        return

    if gw == "sms_card":
        txt = tr(
            lang,
            "GW_SMS_CARD_INSTRUCTIONS",
            payable=f"{res['payable_amount_toman']:,}",
            credit=f"{amount:,}",
            card=res["card_number"],
            holder=html.escape(res["card_holder"]),
            ref=inv.invoice_ref,
        )
        await safe_edit_message(
            query, text=txt, reply_markup=back_home_keyboard("cust:wallet", lang=lang)
        )
        await query.answer()
        return

    if gw == "crypto_direct":
        txt = tr(
            lang,
            "GW_CRYPTO_DIRECT_INSTRUCTIONS",
            ref=inv.invoice_ref,
            memo=res["memo_tag"],
            ton_wallet=res["ton_wallet"] or "—",
            ton_amount=res["ton_amount"],
            usdt_wallet=res["usdt_wallet"] or "—",
            usdt_amount=res["usdt_amount"],
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=tr(lang, "BTN_GW_CHECK_TON"),
                        callback_data=f"gwcheck:ton:{inv.invoice_ref}",
                    )
                ],
                [InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="cust:wallet")],
            ]
        )
        await safe_edit_message(query, text=txt, reply_markup=kb)
        await query.answer()
        return

    pay_url = res.get("pay_url")
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=tr(lang, "BTN_GW_OPEN_PAY_LINK"), url=pay_url)],
            [InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="cust:wallet")],
        ]
    )
    await safe_edit_message(
        query,
        text=tr(lang, "GW_PAY_LINK_READY", ref=inv.invoice_ref, amount=f"{amount:,}"),
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("gwcheck:ton:"))
async def cb_customer_check_ton(
    query: CallbackQuery,
    gateway_service: PaymentGatewayService,
    lang: str = "fa",
):
    ref = query.data.split(":")[2]
    ok, _ = await gateway_service.verify_direct_ton_invoice(ref)
    if ok:
        await query.answer("✅", show_alert=False)
        await safe_edit_message(
            query,
            text=tr(lang, "GW_TON_VERIFIED_OK", ref=ref),
            reply_markup=back_home_keyboard("cust:wallet", lang=lang),
        )
    else:
        await query.answer(tr(lang, "GW_TON_NOT_FOUND_YET"), show_alert=True)


@router.pre_checkout_query()
async def on_pre_checkout_query(pre_checkout: PreCheckoutQuery):
    await pre_checkout.answer(ok=True)


@router.message(F.successful_payment)
async def on_successful_stars_payment(
    message: Message,
    gateway_service: PaymentGatewayService,
):
    sp = message.successful_payment
    if not sp:
        return
    await gateway_service.complete_invoice(
        sp.invoice_payload, external_id=sp.telegram_payment_charge_id
    )


@router.callback_query(F.data == "adm:gateways")
async def cb_admin_gateways_dashboard(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    gateway_service: PaymentGatewayService,
):
    await state.clear()
    await gateway_service.ensure_sms_secret()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()

    rows: list[list[InlineKeyboardButton]] = []
    for key, meta in GATEWAY_META.items():
        on = bool(getattr(s, _GW_TOGGLE_FIELD[key], False))
        icon = "🟢" if on else "🔴"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{icon} {meta['title_fa']}", callback_data=f"adm:gw_v:{key}"
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:store_settings"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query,
        text=(
            "💳 <b>مدیریت درگاه‌های پرداخت ایرانی و خارجی</b>\n\n"
            "در کنار کارت‌به‌کارت دستی، می‌توانید هر کدام از درگاه‌های زیر را فعال کنید.\n"
            "روی هر درگاه بزنید تا کلیدها و <b>راهنمای متنی + تصویری فعال‌سازی</b> آن را ببینید:"
        ),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:gw_v:"))
async def cb_admin_gateway_view(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    gateway_service: PaymentGatewayService,
):
    await state.clear()
    key = query.data.split(":")[2]
    meta = GATEWAY_META.get(key)
    if not meta:
        await query.answer("نامعتبر", show_alert=True)
        return
    if key == "sms_card":
        await gateway_service.ensure_sms_secret()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    on = bool(getattr(s, _GW_TOGGLE_FIELD[key], False))
    st_lbl = "🟢 فعال" if on else "🔴 غیرفعال"
    lines = [f"<b>{meta['title_fa']}</b>\n", f"📊 وضعیت: <b>{st_lbl}</b>"]
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="🔴 غیرفعال کردن" if on else "🟢 فعال کردن درگاه",
                callback_data=f"adm:gw_tog:{key}",
            )
        ]
    ]
    for field, lbl, kind in _GW_SETTINGS_MAP.get(key, []):
        val = getattr(s, field, None)
        if kind == "str" and val:
            masked = val[:6] + "…" + val[-4:] if len(str(val)) > 14 else str(val)
        else:
            masked = f"{val:,}" if isinstance(val, int) else (str(val) if val else "تنظیم نشده")
        lines.append(f"🔹 {lbl}: <code>{html.escape(masked)}</code>")
        rows.append(
            [InlineKeyboardButton(text=f"✏️ تنظیم {lbl}", callback_data=f"adm:gw_ed:{key}:{field}")]
        )

    rows.append(
        [
            InlineKeyboardButton(
                text="📖 راهنمای متنی + تصویری فعال‌سازی", callback_data=f"adm:gw_guide:{key}"
            )
        ]
    )
    rows.append([InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:gateways")])
    await safe_edit_message(
        query, text="\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:gw_tog:"))
async def cb_admin_gateway_toggle(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    gateway_service: PaymentGatewayService,
):
    key = query.data.split(":")[2]
    field = _GW_TOGGLE_FIELD.get(key)
    if not field:
        return
    async with db_manager.session() as session:
        repo = BotSettingsRepository(session)
        s = await repo.get()
        await repo.update(**{field: not bool(getattr(s, field, False))})
    query.data = f"adm:gw_v:{key}"
    await cb_admin_gateway_view(query, state, db_manager, gateway_service)


@router.callback_query(F.data.startswith("adm:gw_ed:"))
async def cb_admin_gateway_edit_start(query: CallbackQuery, state: FSMContext):
    parts = query.data.split(":")
    key, field = parts[2], parts[3]
    await state.set_state(GatewayAdminSG.edit_field)
    await state.update_data(gw_key=key, gw_field=field)
    await safe_edit_message(
        query,
        text=f"✏️ مقدار جدید برای <code>{field}</code> را ارسال کنید:",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data=f"adm:gw_v:{key}")]
            ]
        ),
    )
    await query.answer()


@router.message(GatewayAdminSG.edit_field)
async def msg_admin_gateway_edit_save(
    message: Message, state: FSMContext, db_manager: DatabaseManager
):
    data = await state.get_data()
    key = str(data["gw_key"])
    field = str(data["gw_field"])
    raw = (message.text or "").strip()
    kind = next((k for f, _, k in _GW_SETTINGS_MAP.get(key, []) if f == field), "str")
    val: int | str = raw
    if kind == "int":
        clean = raw.replace(",", "").translate(
            str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
        )
        if not clean.isdigit() or int(clean) <= 0:
            await message.answer("⚠️ لطفاً عدد صحیح مثبت وارد کنید.")
            return
        val = int(clean)
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(**{field: val})
    await message.answer(
        "✅ تنظیم درگاه با موفقیت ذخیره شد.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"adm:gw_v:{key}")]
            ]
        ),
    )


@router.callback_query(F.data.startswith("adm:gw_guide:"))
async def cb_admin_gateway_guide(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    gateway_service: PaymentGatewayService,
):
    key = query.data.split(":")[2]
    meta = GATEWAY_META.get(key)
    if not meta:
        await query.answer("نامعتبر", show_alert=True)
        return
    base = await gateway_service.get_webapp_base() or "https://your-domain.com"
    secret = await gateway_service.ensure_sms_secret()
    png_bytes = render_gateway_guide_png(key, webapp_base=base, sms_secret=secret)
    guide_text = meta["guide_fa"].format(base=base, secret=secret)
    if query.message:
        await query.message.answer_photo(
            photo=BufferedInputFile(png_bytes, filename=f"guide_{key}.png"),
            caption=guide_text[:1024],
            parse_mode="HTML",
        )
    await query.answer()
