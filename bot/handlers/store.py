import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from bot.db.models import CampaignType, Customer, ReferralMode
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    CampaignRepository,
    ConfigTypeRepository,
    CustomerRepository,
    PackageRepository,
    StoreCategoryRepository,
)
from bot.handlers.middlewares import safe_edit_message
from bot.panel.regions import format_region_label
from bot.services.campaigns import (
    CampaignService,
    is_campaign_within_schedule,
    parse_channels_json,
)
from bot.services.discounts import DiscountService, format_discount_label
from bot.services.store import StoreError, StoreService
from bot.services.wallet import WalletService
from bot.ui.formatters import (
    bidi_isolate,
    format_bytes,
    format_currency_amount,
    format_date_localized,
    format_progress_bar,
    format_remaining_time,
    format_vol_short,
    split_long_message,
)
from bot.ui.i18n import status_label, tr
from bot.ui.keyboards import (
    back_home_keyboard,
    buy_categories_keyboard,
    buy_config_types_keyboard,
    buy_packages_keyboard,
    cancel_keyboard,
    checkout_confirm_keyboard,
    customer_menu_keyboard,
    my_package_details_keyboard,
    my_packages_keyboard,
    test_config_types_keyboard,
)
from bot.ui.qr import generate_qr_png_bytes

logger = logging.getLogger(__name__)

router = Router(name="store_router")


class StoreBuySG(StatesGroup):
    waiting_custom_gb = State()
    waiting_extra_traffic_gb = State()
    confirming_checkout = State()
    waiting_discount_code = State()
    waiting_direct_receipt = State()


async def _deliver_configs_bundle(
    message: Message,
    sub_url: str,
    config_links: list[str],
    header_text: str,
    is_super_admin: bool = False,
    lang: str = "fa",
) -> None:

    await message.answer(text=header_text, parse_mode="HTML")

    if config_links:
        formatted_links = "\n\n".join(f"<code>{lnk}</code>" for lnk in config_links)
        for chunk in split_long_message(
            tr(lang, "SEPARATE_CONFIGS_HEADER", formatted=formatted_links)
        ):
            await message.answer(chunk, parse_mode="HTML")

    qr_bytes = generate_qr_png_bytes(sub_url)
    await message.answer_photo(
        photo=BufferedInputFile(qr_bytes, filename="subscription_qr.png"),
        caption=tr(lang, "SCAN_QR_CAPTION"),
    )
    await message.answer(
        text=tr(lang, "CUSTOMER_MENU_TITLE"),
        reply_markup=customer_menu_keyboard(is_super_admin=is_super_admin, lang=lang),
        parse_mode="HTML",
    )


async def _render_checkout_card(
    target: CallbackQuery | Message,
    state: FSMContext,
    store_service: StoreService,
    customer_tg_id: int,
    lang: str = "fa",
    currency: str = "IRT",
) -> None:
    data = await state.get_data()
    gross_price = int(data["gross_price"])
    discount_mode = str(data.get("discount_mode", "auto"))
    explicit_code = data.get("discount_code")
    is_renewal = data.get("buy_mode") == "renew"
    skip_auto = discount_mode == "none"

    preview = await store_service.preview_checkout_price(
        customer_tg_id=customer_tg_id,
        gross_price_toman=gross_price,
        discount_code=None if skip_auto else explicit_code,
        config_type_id=int(data["ct_id"]) if data.get("ct_id") is not None else None,
        package_id=int(data["package_id"]) if data.get("package_id") is not None else None,
        lang=lang,
        skip_auto_discount=skip_auto,
        is_renewal=is_renewal,
    )

    async with store_service.db_manager.session() as session:
        settings = await BotSettingsRepository(session).get()
        eur_rate, usd_rate = settings.eur_rate_toman, settings.usd_rate_toman
        ct_obj = (
            await ConfigTypeRepository(session).get_by_id(int(data["ct_id"]))
            if data.get("ct_id") is not None
            else None
        )

    gross_disp = format_currency_amount(
        preview["gross_price"], currency, eur_rate, usd_rate, lang=lang
    )
    final_disp = format_currency_amount(
        preview["final_price"], currency, eur_rate, usd_rate, lang=lang
    )
    avail_bal = int(preview.get("available_balance", preview["wallet_balance"]))
    reserved_bal = int(preview.get("reserved_balance", 0))
    reserved_items = preview.get("reserved_items") or []
    wal_disp = format_currency_amount(avail_bal, currency, eur_rate, usd_rate, lang=lang)

    disc_line = ""
    if preview["discount_amount"] > 0:
        tag = (
            tr(lang, "FIRST_PURCHASE_TAG")
            if preview["applied_code"] == "FIRST_PURCHASE"
            else tr(lang, "DISCOUNT_TAG", code=preview["applied_code"])
        )
        d_disp = format_currency_amount(
            preview["discount_amount"], currency, eur_rate, usd_rate, lang=lang
        )
        disc_line = f"🎟 {tag}: <b>-{d_disp}</b>\n"

    shortfall_toman = max(0, preview["final_price"] - avail_bal)
    shortfall_disp: str | None = None
    shortfall_line = ""
    if not preview["can_afford"] and shortfall_toman > 0:
        shortfall_disp = format_currency_amount(
            shortfall_toman, currency, eur_rate, usd_rate, lang=lang
        )
        shortfall_line = tr(lang, "CHECKOUT_SHORTFALL_LINE", shortfall_display=shortfall_disp)

    action_hint = (
        tr(lang, "CHECKOUT_HINT_WALLET")
        if preview["can_afford"]
        else tr(lang, "CHECKOUT_HINT_DIRECT")
    )

    spec_prefix = ""
    if settings.show_region_enabled and ct_obj and ct_obj.panel:
        reg_lbl = format_region_label(
            ct_obj.panel.region_code, ct_obj.panel.region_flag, ct_obj.panel.region_name, lang=lang
        )
        if reg_lbl:
            spec_prefix += tr(lang, "CHECKOUT_REGION_LINE", region=bidi_isolate(reg_lbl))
    if "spec_vol_gb" in data or "spec_dur_days" in data:
        is_fu_u = bool(data.get("spec_fair_use_unlimited", False))
        vol_v = float(data.get("spec_vol_gb", 0))
        vol_disp = format_vol_short(0 if is_fu_u else vol_v, lang=lang)
        dur_v = int(data.get("spec_dur_days", 0))
        dur_disp = (
            tr(lang, "NO_TIME_LIMIT") if dur_v <= 0 else tr(lang, "DURATION_DAYS_FMT", d=dur_v)
        )
        spec_prefix += tr(lang, "CHECKOUT_SPECS_LINE", vol=vol_disp, dur=dur_disp)

    text = tr(
        lang,
        "CHECKOUT_SUMMARY_CURR",
        ct_name=bidi_isolate(data["ct_name"]),
        pkg_label=bidi_isolate(data["pkg_label"]),
        gross_display=gross_disp,
        discount_line=spec_prefix + disc_line,
        final_display=final_disp,
        wallet_display=wal_disp,
        shortfall_line=shortfall_line,
        action_hint=action_hint,
    )
    if reserved_bal > 0 and reserved_items:
        res_disp = format_currency_amount(reserved_bal, currency, eur_rate, usd_rate, lang=lang)
        sep = "، " if lang == "fa" else ", "
        svcs = sep.join(name for name, _ in reserved_items)
        text += tr(lang, "WALLET_RESERVED_NOTICE", reserved=res_disp, services=svcs)
    if preview["final_price"] == 0:
        text += tr(lang, "CHECKOUT_FREE_NOTICE")
    elif skip_auto:
        text += tr(lang, "CHECKOUT_DISCOUNT_DISABLED_NOTE")

    applied_code = preview.get("applied_code")
    effective_code = (
        applied_code
        if (applied_code and applied_code != "FIRST_PURCHASE" and not skip_auto)
        else None
    )
    await state.update_data(
        shortfall_toman=shortfall_toman,
        final_price_toman=preview["final_price"],
        effective_discount_code=effective_code,
        skip_auto_discount=skip_auto,
    )

    eligible_codes = preview.get("eligible_codes") or []
    kb = checkout_confirm_keyboard(
        has_code=bool(effective_code),
        can_afford=preview["can_afford"],
        lang=lang,
        shortfall_display=shortfall_disp,
        has_discount_applied=preview["discount_amount"] > 0,
        eligible_count=len(eligible_codes),
    )
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=text, reply_markup=kb)
    else:
        await target.answer(text=text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "cust:buy")
async def cb_buy_menu(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    lang: str = "fa",
):
    await state.clear()
    async with db_manager.session() as session:
        settings = await BotSettingsRepository(session).get()
        cats = await StoreCategoryRepository(session).list_all(active_only=True)
        cts = await ConfigTypeRepository(session).list_all(active_only=True)

    if not cts:
        await query.answer(tr(lang, "NO_ACTIVE_CONFIG_TYPES"), show_alert=True)
        return

    if cats:
        has_unassigned = any(ct.category_id is None for ct in cts)
        await safe_edit_message(
            query,
            text=tr(lang, "SELECT_CATEGORY"),
            reply_markup=buy_categories_keyboard(cats, has_unassigned=has_unassigned, lang=lang),
        )
        await query.answer()
        return

    await safe_edit_message(
        query,
        text=tr(lang, "BUY_CHOOSE_CONFIG_TYPE"),
        reply_markup=buy_config_types_keyboard(
            cts, lang=lang, show_region=bool(settings.show_region_enabled)
        ),
    )
    await query.answer()


@router.callback_query(F.data.startswith("buy_cat:"))
async def cb_buy_category(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    lang: str = "fa",
):
    cat_id = int(query.data.split(":")[1])
    async with db_manager.session() as session:
        settings = await BotSettingsRepository(session).get()
        cts = await ConfigTypeRepository(session).list_by_category(
            None if cat_id == 0 else cat_id, active_only=True
        )
    if not cts:
        await query.answer(tr(lang, "NO_ACTIVE_CONFIG_TYPES"), show_alert=True)
        return
    await safe_edit_message(
        query,
        text=tr(lang, "BUY_CHOOSE_CONFIG_TYPE"),
        reply_markup=buy_config_types_keyboard(
            cts,
            lang=lang,
            show_region=bool(settings.show_region_enabled),
            back_cb="cust:buy",
        ),
    )
    await query.answer()


@router.callback_query(F.data.startswith("buy_ct:"))
async def cb_buy_choose_package(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    lang: str = "fa",
    currency: str = "IRT",
):
    ct_id = int(query.data.split(":")[1])
    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
        if not ct or not ct.is_active:
            await query.answer(tr(lang, "SECTION_INACTIVE"), show_alert=True)
            return
        pkgs = await PackageRepository(session).list_for_config_type(ct_id, active_only=True)
        cats = await StoreCategoryRepository(session).list_all(active_only=True)
        settings = await BotSettingsRepository(session).get()
        eur_rate, usd_rate = settings.eur_rate_toman, settings.usd_rate_toman

    text = tr(lang, "BUY_CHOOSE_PACKAGE", ct_name=bidi_isolate(ct.name))
    if settings.show_region_enabled and ct.panel:
        reg_lbl = format_region_label(
            ct.panel.region_code, ct.panel.region_flag, ct.panel.region_name, lang=lang
        )
        if reg_lbl:
            text += f"\n🌍 <b>{bidi_isolate(reg_lbl)}</b>"
    if ct.description:
        text += f"\n\nℹ️ <i>{ct.description}</i>"

    back_cb = f"buy_cat:{ct.category_id or 0}" if cats else "cust:buy"
    await safe_edit_message(
        query,
        text=text,
        reply_markup=buy_packages_keyboard(
            ct,
            pkgs,
            lang=lang,
            currency=currency,
            eur_rate=eur_rate,
            usd_rate=usd_rate,
            back_cb=back_cb,
        ),
    )
    await query.answer()


@router.callback_query(F.data.startswith("buy_pkg:"))
async def cb_select_fixed_package(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    pkg_id = int(query.data.split(":")[1])
    async with db_manager.session() as session:
        pkg = await PackageRepository(session).get_by_id(pkg_id)
        if not pkg or not pkg.is_active:
            await query.answer(tr(lang, "PKG_UNAVAILABLE"), show_alert=True)
            return
        ct = await ConfigTypeRepository(session).get_by_id(pkg.config_type_id)

    await state.set_state(StoreBuySG.confirming_checkout)
    await state.update_data(
        buy_mode="package",
        package_id=pkg.id,
        ct_id=ct.id,
        ct_name=ct.name,
        pkg_label=pkg.name,
        gross_price=pkg.price_toman,
        spec_vol_gb=pkg.volume_gb,
        spec_dur_days=pkg.duration_days,
        spec_fair_use_unlimited=bool(pkg.is_fair_use_unlimited),
        discount_code=None,
        discount_mode="auto",
        effective_discount_code=None,
        skip_auto_discount=False,
    )
    await _render_checkout_card(
        query, state, store_service, query.from_user.id, lang=lang, currency=currency
    )
    await query.answer()


@router.callback_query(F.data.startswith("buy_custom:"))
async def cb_select_custom_gb(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    lang: str = "fa",
    currency: str = "IRT",
):
    ct_id = int(query.data.split(":")[1])
    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
        settings = await BotSettingsRepository(session).get()
        eur_rate, usd_rate = settings.eur_rate_toman, settings.usd_rate_toman
    if not ct or not ct.allow_custom_gb or ct.price_per_gb <= 0:
        await query.answer(tr(lang, "CUSTOM_GB_DISABLED"), show_alert=True)
        return

    await state.set_state(StoreBuySG.waiting_custom_gb)
    await state.update_data(ct_id=ct.id, ct_name=ct.name)
    gb_price_disp = format_currency_amount(ct.price_per_gb, currency, eur_rate, usd_rate, lang=lang)
    text = tr(
        lang,
        "PROMPT_CUSTOM_GB",
        ct_name=bidi_isolate(ct.name),
        price_per_gb=gb_price_disp,
        days=ct.custom_gb_default_days,
        min_gb=ct.custom_gb_min,
        max_gb=ct.custom_gb_max,
    )
    await safe_edit_message(query, text=text, reply_markup=cancel_keyboard(lang=lang))
    await query.answer()


@router.message(StoreBuySG.waiting_custom_gb)
async def msg_custom_gb_input(
    message: Message,
    state: FSMContext,
    db_manager: DatabaseManager,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    raw = (
        (message.text or "")
        .strip()
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    try:
        vol_gb = float(raw)
    except ValueError:
        await message.answer(tr(lang, "INVALID_NUMBER_POSITIVE"))
        return

    data = await state.get_data()
    ct_id = int(data["ct_id"])
    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
    if not ct or vol_gb <= 0 or vol_gb < ct.custom_gb_min or vol_gb > ct.custom_gb_max:
        await message.answer(
            tr(lang, "VOLUME_RANGE_ERR", min_gb=ct.custom_gb_min, max_gb=ct.custom_gb_max)
        )
        return

    gross_price = int(round(vol_gb * ct.price_per_gb))
    pkg_lbl = f"Custom ({vol_gb:g} GB)" if lang != "fa" else f"حجم دلخواه ({vol_gb:g} گیگ)"
    await state.set_state(StoreBuySG.confirming_checkout)
    await state.update_data(
        buy_mode="custom_gb",
        volume_gb=vol_gb,
        ct_name=ct.name,
        pkg_label=pkg_lbl,
        gross_price=gross_price,
        spec_vol_gb=vol_gb,
        spec_dur_days=ct.custom_gb_default_days,
        spec_fair_use_unlimited=False,
        discount_code=None,
        discount_mode="auto",
        effective_discount_code=None,
        skip_auto_discount=False,
    )
    await _render_checkout_card(
        message, state, store_service, message.from_user.id, lang=lang, currency=currency
    )


@router.callback_query(StoreBuySG.confirming_checkout, F.data == "checkout:discount")
async def cb_enter_discount(
    query: CallbackQuery,
    state: FSMContext,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    data = await state.get_data()
    gross_price = int(data["gross_price"])
    discount_mode = str(data.get("discount_mode", "auto"))
    skip_auto = discount_mode == "none"
    is_renewal = data.get("buy_mode") == "renew"
    preview = await store_service.preview_checkout_price(
        customer_tg_id=query.from_user.id,
        gross_price_toman=gross_price,
        discount_code=None if skip_auto else data.get("discount_code"),
        config_type_id=int(data["ct_id"]) if data.get("ct_id") is not None else None,
        package_id=int(data["package_id"]) if data.get("package_id") is not None else None,
        lang=lang,
        skip_auto_discount=skip_auto,
        is_renewal=is_renewal,
    )
    async with store_service.db_manager.session() as session:
        settings = await BotSettingsRepository(session).get()
        eur_rate, usd_rate = settings.eur_rate_toman, settings.usd_rate_toman

    eligible = preview.get("eligible_codes") or []
    first_amt = int(preview.get("first_purchase_amount", 0))
    current_applied = None if skip_auto else preview.get("applied_code")

    rows: list[list[InlineKeyboardButton]] = []
    for item in eligible:
        code_str = str(item["code"])
        d_disp = format_currency_amount(
            int(item["discount_amount"]), currency, eur_rate, usd_rate, lang=lang
        )
        mark = "✅ " if current_applied == code_str else ""
        tag = "🎁 " if item["final_price"] == 0 else ("👤 " if item["is_personal"] else "🎟 ")
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{mark}{tag}{code_str} (-{d_disp})",
                    callback_data=f"checkout:pick_dc:{code_str}",
                )
            ]
        )

    if first_amt > 0:
        fp_disp = format_currency_amount(first_amt, currency, eur_rate, usd_rate, lang=lang)
        fp_mark = "✅ " if current_applied == "FIRST_PURCHASE" else ""
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{fp_mark}🎊 {tr(lang, 'FIRST_PURCHASE_TAG')} (-{fp_disp})",
                    callback_data="checkout:pick_first",
                )
            ]
        )

    none_mark = "✅ " if skip_auto else ""
    rows.append(
        [
            InlineKeyboardButton(
                text=f"{none_mark}{tr(lang, 'BTN_DISCOUNT_NONE_KEEP')}",
                callback_data="checkout:disc_off",
            )
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(
                text=tr(lang, "BTN_DISCOUNT_MANUAL_ENTRY"), callback_data="checkout:disc_manual"
            )
        ]
    )
    rows.append(
        [InlineKeyboardButton(text=tr(lang, "BTN_BACK_TO_CHECKOUT"), callback_data="checkout:back")]
    )

    title = (
        tr(lang, "CHECKOUT_DISCOUNT_PICKER_TITLE")
        if (eligible or first_amt > 0)
        else tr(lang, "CHECKOUT_DISCOUNT_PICKER_EMPTY")
    )
    await safe_edit_message(
        query, text=title, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await query.answer()


@router.callback_query(StoreBuySG.confirming_checkout, F.data.startswith("checkout:pick_dc:"))
async def cb_pick_discount_code(
    query: CallbackQuery,
    state: FSMContext,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    code = query.data.split(":", 2)[2].strip().upper()
    await state.update_data(discount_mode="code", discount_code=code)
    await _render_checkout_card(
        query, state, store_service, query.from_user.id, lang=lang, currency=currency
    )
    await query.answer()


@router.callback_query(StoreBuySG.confirming_checkout, F.data == "checkout:pick_first")
async def cb_pick_first_purchase_discount(
    query: CallbackQuery,
    state: FSMContext,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    await state.update_data(discount_mode="first", discount_code="FIRST_PURCHASE")
    await _render_checkout_card(
        query, state, store_service, query.from_user.id, lang=lang, currency=currency
    )
    await query.answer()


@router.callback_query(StoreBuySG.confirming_checkout, F.data == "checkout:disc_off")
async def cb_disable_checkout_discount(
    query: CallbackQuery,
    state: FSMContext,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    await state.update_data(discount_mode="none", discount_code=None)
    await _render_checkout_card(
        query, state, store_service, query.from_user.id, lang=lang, currency=currency
    )
    await query.answer()


@router.callback_query(StoreBuySG.confirming_checkout, F.data == "checkout:disc_manual")
async def cb_manual_discount_input(query: CallbackQuery, state: FSMContext, lang: str = "fa"):
    await state.set_state(StoreBuySG.waiting_discount_code)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_BACK_TO_CHECKOUT"), callback_data="checkout:back"
                )
            ]
        ]
    )
    await safe_edit_message(query, text=tr(lang, "PROMPT_DISCOUNT_CODE"), reply_markup=kb)
    await query.answer()


@router.callback_query(StoreBuySG.confirming_checkout, F.data == "checkout:back")
@router.callback_query(StoreBuySG.waiting_discount_code, F.data == "checkout:back")
async def cb_back_to_checkout(
    query: CallbackQuery,
    state: FSMContext,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    await state.set_state(StoreBuySG.confirming_checkout)
    await _render_checkout_card(
        query, state, store_service, query.from_user.id, lang=lang, currency=currency
    )
    await query.answer()


@router.message(StoreBuySG.waiting_discount_code)
async def msg_process_discount_code(
    message: Message,
    state: FSMContext,
    discount_service: DiscountService,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    code = (message.text or "").strip().upper()
    data = await state.get_data()
    gross_price = int(data["gross_price"])

    ok, _, _, err = await discount_service.validate_code(
        code,
        message.from_user.id,
        gross_price,
        config_type_id=int(data["ct_id"]) if data.get("ct_id") is not None else None,
        package_id=int(data["package_id"]) if data.get("package_id") is not None else None,
        lang=lang,
    )
    if not ok:
        await message.answer(err or tr(lang, "INVALID_DISCOUNT_FALLBACK"))
        await state.set_state(StoreBuySG.confirming_checkout)
        await _render_checkout_card(
            message, state, store_service, message.from_user.id, lang=lang, currency=currency
        )
        return

    await state.update_data(discount_mode="code", discount_code=code)
    await state.set_state(StoreBuySG.confirming_checkout)
    await message.answer(tr(lang, "DISCOUNT_APPLIED", code=code), parse_mode="HTML")
    await _render_checkout_card(
        message, state, store_service, message.from_user.id, lang=lang, currency=currency
    )


@router.callback_query(StoreBuySG.confirming_checkout, F.data == "checkout:direct_pay")
async def cb_checkout_direct_pay(
    query: CallbackQuery,
    state: FSMContext,
    wallet_service: WalletService,
    lang: str = "fa",
    currency: str = "IRT",
):
    (
        card_num,
        card_holder,
        channel_id,
        eur_rate,
        usd_rate,
    ) = await wallet_service.get_card_and_rates()
    if not card_num or not channel_id:
        await query.answer(tr(lang, "NO_PAYMENT_CONFIG"), show_alert=True)
        return

    data = await state.get_data()
    shortfall = int(data.get("shortfall_toman", 0))
    if shortfall <= 0:
        await query.answer(tr(lang, "INTERNAL_ERROR"), show_alert=True)
        return

    amt_disp = format_currency_amount(shortfall, currency, eur_rate, usd_rate, lang=lang)
    toman_equiv = f" ({shortfall:,} Toman)" if currency != "IRT" else ""
    order_label = f"{bidi_isolate(data['ct_name'])} — {bidi_isolate(data['pkg_label'])}"
    await state.set_state(StoreBuySG.waiting_direct_receipt)
    text = tr(
        lang,
        "PROMPT_DIRECT_PAY_RECEIPT",
        order_label=order_label,
        amount_display=amt_disp,
        toman_equiv=toman_equiv,
        card_number=card_num,
        card_holder=card_holder or tr(lang, "DEFAULT_ADMIN_NAME"),
    )
    await safe_edit_message(query, text=text, reply_markup=cancel_keyboard(lang=lang))
    await query.answer()


@router.message(StoreBuySG.waiting_direct_receipt)
async def msg_direct_pay_receipt(
    message: Message,
    state: FSMContext,
    wallet_service: WalletService,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    data = await state.get_data()
    shortfall = int(data.get("shortfall_toman", 0))
    if shortfall <= 0 or not message.from_user:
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

    order_label = f"{data.get('ct_name', '')} — {data.get('pkg_label', '')}".strip(" —")
    try:
        receipt = await wallet_service.submit_receipt(
            customer_tg_id=message.from_user.id,
            amount_toman=shortfall,
            expected_amount_toman=shortfall,
            receipt_type=receipt_type,
            receipt_file_id=file_id,
            receipt_text=receipt_text,
            order_mode=data.get("buy_mode"),
            order_bot_user_id=data.get("renew_bot_user_id"),
            order_package_id=data.get("package_id"),
            order_config_type_id=data.get("ct_id"),
            order_volume_gb=data.get("volume_gb"),
            order_discount_code=data.get("effective_discount_code"),
            order_label=order_label,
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


@router.callback_query(StoreBuySG.confirming_checkout, F.data == "checkout:confirm")
async def cb_checkout_confirm(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    store_service: StoreService,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
    currency: str = "IRT",
):
    is_admin_view = is_admin or is_super_admin
    data = await state.get_data()
    await safe_edit_message(query, text=tr(lang, "PROCESSING_PANEL"))
    await query.answer()

    effective_dc = data.get("effective_discount_code")
    skip_auto_dc = bool(data.get("skip_auto_discount", False))

    try:
        if data["buy_mode"] == "extra_traffic":
            info = await store_service.purchase_extra_traffic(
                customer_tg_id=query.from_user.id,
                bot_user_id=int(data["renew_bot_user_id"]),
                extra_gb=float(data["volume_gb"]),
                lang=lang,
            )
            await state.clear()
            async with db_manager.session() as session:
                settings = await BotSettingsRepository(session).get()
            cost_disp = format_currency_amount(
                info["cost_toman"],
                currency,
                settings.eur_rate_toman,
                settings.usd_rate_toman,
                lang=lang,
            )
            bal_disp = format_currency_amount(
                info["new_balance"],
                currency,
                settings.eur_rate_toman,
                settings.usd_rate_toman,
                lang=lang,
            )
            text = tr(
                lang,
                "EXTRA_TRAFFIC_SUCCESS",
                name=info["user_name"],
                gb=info["extra_gb"],
                cost=cost_disp,
                balance=bal_disp,
            )
            await safe_edit_message(
                query,
                text=text,
                reply_markup=customer_menu_keyboard(is_super_admin=is_admin_view, lang=lang),
            )
            return
        if data["buy_mode"] == "renew":
            _, info = await store_service.renew_service(
                customer_tg_id=query.from_user.id,
                bot_user_id=int(data["renew_bot_user_id"]),
                discount_code=effective_dc,
                lang=lang,
            )
            await state.clear()
            async with db_manager.session() as session:
                settings = await BotSettingsRepository(session).get()
            final_disp = format_currency_amount(
                info["final_price"],
                currency,
                settings.eur_rate_toman,
                settings.usd_rate_toman,
                lang=lang,
            )
            bal_disp = format_currency_amount(
                info["new_balance"],
                currency,
                settings.eur_rate_toman,
                settings.usd_rate_toman,
                lang=lang,
            )
            text = tr(
                lang,
                "RENEW_SUCCESS",
                name=info["user_name"],
                ct_name=bidi_isolate(info["config_type_name"]),
                pkg_label=bidi_isolate(info["package_label"]),
                expiry_date=format_date_localized(info["new_expiry_at"], lang=lang),
                final_display=final_disp,
                balance_display=bal_disp,
            )
            await safe_edit_message(
                query,
                text=text,
                reply_markup=customer_menu_keyboard(is_super_admin=is_admin_view, lang=lang),
            )
            return
        if data["buy_mode"] == "package":
            _, links, sub_url, info = await store_service.purchase_package(
                customer_tg_id=query.from_user.id,
                package_id=int(data["package_id"]),
                discount_code=effective_dc,
                lang=lang,
                skip_auto_discount=skip_auto_dc,
            )
        else:
            _, links, sub_url, info = await store_service.purchase_custom_gb(
                customer_tg_id=query.from_user.id,
                config_type_id=int(data["ct_id"]),
                volume_gb=float(data["volume_gb"]),
                discount_code=effective_dc,
                lang=lang,
                skip_auto_discount=skip_auto_dc,
            )
    except StoreError as e:
        await state.clear()
        await safe_edit_message(
            query,
            text=e.message,
            reply_markup=back_home_keyboard("cust:buy", lang=lang),
        )
        return
    except Exception as e:
        logger.exception("Store checkout failed: %s", e)
        await state.clear()
        await safe_edit_message(
            query,
            text=tr(lang, "PANEL_COMMUNICATION_ERROR"),
            reply_markup=customer_menu_keyboard(is_admin_view, lang=lang),
        )
        return

    await state.clear()
    header = tr(
        lang,
        "PURCHASE_SUCCESS",
        ct_name=info["config_type_name"],
        pkg_label=info["package_label"],
        final_price=info["final_price"],
        new_balance=info["new_balance"],
        sub_url=sub_url,
    )
    if query.message and isinstance(query.message, Message):
        await _deliver_configs_bundle(
            query.message, sub_url, links, header, is_super_admin=is_admin_view, lang=lang
        )


@router.callback_query(F.data == "cust:mypackages")
async def cb_my_packages(query: CallbackQuery, store_service: StoreService, lang: str = "fa"):
    subs = await store_service.list_customer_packages(query.from_user.id)
    if not subs:
        await safe_edit_message(
            query,
            text=tr(lang, "MY_PACKAGES_EMPTY"),
            reply_markup=back_home_keyboard("cust:buy", lang=lang),
        )
        await query.answer()
        return

    await safe_edit_message(
        query,
        text=tr(lang, "MY_PACKAGES_LIST"),
        reply_markup=my_packages_keyboard(subs, lang=lang),
    )
    await query.answer()


@router.callback_query(F.data.startswith("mypkg:view:"))
async def cb_my_package_view(
    query: CallbackQuery,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    user_id = int(query.data.split(":")[2])
    await _render_my_package_detail(query, store_service, user_id, lang=lang, currency=currency)
    await query.answer()


async def _render_my_package_detail(
    target: CallbackQuery | Message,
    store_service: StoreService,
    user_id: int,
    lang: str = "fa",
    currency: str = "IRT",
) -> None:
    customer_tg_id = target.from_user.id
    try:
        card = await store_service.get_customer_package_details(customer_tg_id, user_id)
    except Exception:
        if isinstance(target, CallbackQuery):
            await target.answer(tr(lang, "SERVICE_NOT_FOUND"), show_alert=True)
        else:
            await target.answer(tr(lang, "SERVICE_NOT_FOUND"))
        return

    user = card["user"]
    ct_name = user.config_type.name if user.config_type else user.section
    used_vol = format_bytes(card["used_bytes"], lang=lang)

    if card["is_unlimited"]:
        remaining_vol = tr(lang, "UNLIMITED_INF")
        progress_section = ""
    else:
        of_word = "از" if lang == "fa" else ("of" if lang == "en" else "von")
        remaining_vol = (
            f"{format_bytes(card['remaining_bytes'], lang=lang)} {of_word} "
            f"{format_bytes(user.total_bytes, lang=lang)}"
        )
        progress_section = (
            f"{format_progress_bar(card['used_bytes'], user.total_bytes, lang=lang)}\n\n"
        )

    limit_txt = (
        tr(lang, "UNLIMITED_LABEL")
        if user.limit_ip <= 0
        else tr(lang, "LIMIT_IP_USERS", n=user.limit_ip)
    )
    status_display = card["status_fa"] if lang == "fa" else status_label(user.status, lang=lang)
    rem_time_txt = (
        tr(lang, "NO_TIME_LIMIT")
        if user.no_expiry
        else format_remaining_time(user.expiry_at, lang=lang)
    )
    exp_date_txt = (
        tr(lang, "NO_TIME_LIMIT")
        if user.no_expiry
        else format_date_localized(user.expiry_at, lang=lang)
    )
    text = tr(
        lang,
        "MY_PACKAGE_DETAIL",
        name=user.name,
        status_emoji=card["status_emoji"],
        ct_name=ct_name,
        status_fa=status_display,
        remaining_vol=remaining_vol,
        used_vol=used_vol,
        progress_section=progress_section,
        remaining_time=rem_time_txt,
        expiry_date=exp_date_txt,
        limit_ip=limit_txt,
    )
    if card.get("show_region_enabled") and user.panel:
        reg_lbl = format_region_label(
            user.panel.region_code, user.panel.region_flag, user.panel.region_name, lang=lang
        )
        if reg_lbl:
            text += tr(lang, "MY_PACKAGE_REGION_LINE", region=bidi_isolate(reg_lbl))
    if card.get("auto_renew_feature_enabled"):
        async with store_service.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
        if user.auto_renew_enabled:
            res_disp = format_currency_amount(
                user.auto_renew_reserved_toman,
                currency,
                s.eur_rate_toman,
                s.usd_rate_toman,
                lang=lang,
            )
            st_lbl = f"🟢 ({res_disp})"
        else:
            st_lbl = "⚪"
        text += tr(lang, "MY_PACKAGE_AUTO_RENEW_LINE", state=st_lbl)

    kb = my_package_details_keyboard(
        user.id,
        lang=lang,
        can_renew=bool(card.get("can_renew", False)),
        can_extra_traffic=bool(card.get("can_extra_traffic", False)),
        auto_renew_feature_enabled=bool(card.get("auto_renew_feature_enabled", False)),
        auto_renew_on=bool(user.auto_renew_enabled),
        can_reset_link=bool(card.get("can_reset_link", False)),
    )
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=text, reply_markup=kb)
    else:
        await target.answer(text=text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data.startswith("mypkg:ar_on:"))
async def cb_my_package_auto_renew_on(
    query: CallbackQuery,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    user_id = int(query.data.split(":")[2])
    try:
        info = await store_service.enable_auto_renew(query.from_user.id, user_id, lang=lang)
    except StoreError as e:
        await query.answer(e.message[:200], show_alert=True)
        if query.message:
            await query.message.answer(e.message, parse_mode="HTML")
        return
    async with store_service.db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    amt_disp = format_currency_amount(
        info["reserved_toman"], currency, s.eur_rate_toman, s.usd_rate_toman, lang=lang
    )
    await query.answer("✅", show_alert=False)
    if query.message:
        await query.message.answer(
            tr(lang, "AUTO_RENEW_ENABLED_OK", name=info["user_name"], amount=amt_disp),
            parse_mode="HTML",
        )
    await _render_my_package_detail(query, store_service, user_id, lang=lang, currency=currency)


@router.callback_query(F.data.startswith("mypkg:ar_off:"))
async def cb_my_package_auto_renew_off(
    query: CallbackQuery,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    user_id = int(query.data.split(":")[2])
    try:
        info = await store_service.disable_auto_renew(query.from_user.id, user_id, lang=lang)
    except StoreError as e:
        await query.answer(e.message[:200], show_alert=True)
        return
    async with store_service.db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    amt_disp = format_currency_amount(
        info["released_toman"], currency, s.eur_rate_toman, s.usd_rate_toman, lang=lang
    )
    await query.answer("✅", show_alert=False)
    if query.message:
        await query.message.answer(
            tr(lang, "AUTO_RENEW_DISABLED_OK", name=info["user_name"], amount=amt_disp),
            parse_mode="HTML",
        )
    await _render_my_package_detail(query, store_service, user_id, lang=lang, currency=currency)


@router.callback_query(F.data.startswith("mypkg:xtraf:"))
async def cb_my_package_extra_traffic_start(
    query: CallbackQuery,
    state: FSMContext,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    user_id = int(query.data.split(":")[2])
    try:
        quote = await store_service.get_extra_traffic_quote(query.from_user.id, user_id, lang=lang)
    except StoreError as e:
        await query.answer(e.message, show_alert=True)
        return
    async with store_service.db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    p_disp = format_currency_amount(
        quote["price_per_gb"], currency, s.eur_rate_toman, s.usd_rate_toman, lang=lang
    )
    av_disp = format_currency_amount(
        quote["available_balance"], currency, s.eur_rate_toman, s.usd_rate_toman, lang=lang
    )
    await state.set_state(StoreBuySG.waiting_extra_traffic_gb)
    await state.update_data(
        xtraf_bot_user_id=user_id,
        xtraf_user_name=quote["user_name"],
        xtraf_ct_id=quote["ct_id"],
        xtraf_ct_name=quote["ct_name"],
        xtraf_price_per_gb=quote["price_per_gb"],
    )
    await safe_edit_message(
        query,
        text=tr(
            lang,
            "PROMPT_EXTRA_TRAFFIC",
            name=quote["user_name"],
            price_per_gb=p_disp,
            avail_balance=av_disp,
        ),
        reply_markup=cancel_keyboard(lang=lang),
    )
    await query.answer()


@router.message(StoreBuySG.waiting_extra_traffic_gb)
async def msg_extra_traffic_gb_input(
    message: Message,
    state: FSMContext,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    raw = (
        (message.text or "")
        .strip()
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    try:
        vol_gb = float(raw)
        if vol_gb <= 0 or vol_gb > 5000:
            raise ValueError
    except ValueError:
        await message.answer(tr(lang, "INVALID_NUMBER_POSITIVE"))
        return

    data = await state.get_data()
    gross_price = int(round(vol_gb * int(data["xtraf_price_per_gb"])))
    pkg_lbl = (
        f"➕ Extra Traffic +{vol_gb:g} GB ({data['xtraf_user_name']})"
        if lang != "fa"
        else f"➕ ترافیک اضافه +{vol_gb:g} گیگ ({data['xtraf_user_name']})"
    )
    await state.set_state(StoreBuySG.confirming_checkout)
    await state.update_data(
        buy_mode="extra_traffic",
        renew_bot_user_id=int(data["xtraf_bot_user_id"]),
        ct_id=data["xtraf_ct_id"],
        ct_name=data["xtraf_ct_name"],
        pkg_label=pkg_lbl,
        volume_gb=vol_gb,
        gross_price=gross_price,
        spec_vol_gb=vol_gb,
        discount_code=None,
        discount_mode="none",
        effective_discount_code=None,
        skip_auto_discount=True,
    )
    await _render_checkout_card(
        message, state, store_service, message.from_user.id, lang=lang, currency=currency
    )


@router.callback_query(F.data.startswith("mypkg:renew:"))
async def cb_my_package_renew(
    query: CallbackQuery,
    state: FSMContext,
    store_service: StoreService,
    lang: str = "fa",
    currency: str = "IRT",
):
    user_id = int(query.data.split(":")[2])
    try:
        quote = await store_service.get_renewal_quote(query.from_user.id, user_id, lang=lang)
    except StoreError as e:
        await query.answer(e.message, show_alert=True)
        return

    await state.set_state(StoreBuySG.confirming_checkout)
    await state.update_data(
        buy_mode="renew",
        renew_bot_user_id=quote["bot_user_id"],
        package_id=quote["package_id"],
        ct_id=quote["ct_id"],
        ct_name=quote["ct_name"],
        pkg_label=f"🔄 {quote['pkg_label']} ({quote['user_name']})",
        gross_price=quote["gross_price"],
        spec_vol_gb=quote.get("volume_gb"),
        spec_dur_days=quote.get("duration_days"),
        discount_code=None,
        discount_mode="auto",
        effective_discount_code=None,
        skip_auto_discount=False,
    )
    await _render_checkout_card(
        query, state, store_service, query.from_user.id, lang=lang, currency=currency
    )
    await query.answer()


@router.callback_query(F.data.startswith("mypkg:sub:"))
async def cb_my_package_sub(query: CallbackQuery, store_service: StoreService, lang: str = "fa"):
    user_id = int(query.data.split(":")[2])
    card = await store_service.get_customer_package_details(query.from_user.id, user_id)
    if query.message:
        await query.message.answer(
            tr(lang, "SUB_LINK_HEADER", sub_url=card["sub_url"]),
            parse_mode="HTML",
        )
    await query.answer()


@router.callback_query(F.data.startswith("mypkg:cfg:"))
async def cb_my_package_cfgs(query: CallbackQuery, store_service: StoreService, lang: str = "fa"):
    user_id = int(query.data.split(":")[2])
    card = await store_service.get_customer_package_details(query.from_user.id, user_id)
    links = card["config_links"]
    if not links:
        await query.answer(tr(lang, "NO_CONFIGS_FOUND"), show_alert=True)
        return
    formatted = "\n\n".join(f"<code>{lnk}</code>" for lnk in links)
    if query.message:
        for chunk in split_long_message(tr(lang, "CONFIGS_LIST_HEADER", formatted=formatted)):
            await query.message.answer(chunk, parse_mode="HTML")
    await query.answer()


@router.callback_query(F.data.startswith("mypkg:qr:"))
async def cb_my_package_qr(query: CallbackQuery, store_service: StoreService, lang: str = "fa"):
    user_id = int(query.data.split(":")[2])
    card = await store_service.get_customer_package_details(query.from_user.id, user_id)
    qr_bytes = generate_qr_png_bytes(card["sub_url"])
    if query.message:
        await query.message.answer_photo(
            photo=BufferedInputFile(qr_bytes, filename=f"{card['user'].name}_qr.png"),
            caption=tr(lang, "QR_SERVICE_CAPTION", name=card["user"].name),
            parse_mode="HTML",
        )
    await query.answer()


@router.callback_query(F.data.startswith("mypkg:reset_link:"))
async def cb_my_package_reset_link_ask(
    query: CallbackQuery,
    lang: str = "fa",
):
    user_id = int(query.data.split(":")[2])
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_CONFIRM_LINK_RESET"),
                    callback_data=f"mypkg:reset_link_ok:{user_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_CANCEL"), callback_data=f"mypkg:view:{user_id}"
                )
            ],
        ]
    )
    await safe_edit_message(query, text=tr(lang, "LINK_RESET_CONFIRM_WARN"), reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("mypkg:reset_link_ok:"))
async def cb_my_package_reset_link_exec(
    query: CallbackQuery,
    store_service: StoreService,
    support_crm_service=None,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    user_id = int(query.data.split(":")[2])
    await safe_edit_message(query, text=tr(lang, "PROCESSING_PANEL"))
    await query.answer()
    try:
        bot_user, links, sub_url = await store_service.reset_customer_subscription_link(
            customer_tg_id=query.from_user.id,
            bot_user_id=user_id,
            lang=lang,
        )
    except StoreError as e:
        await safe_edit_message(
            query,
            text=e.message,
            reply_markup=back_home_keyboard(f"mypkg:view:{user_id}", lang=lang),
        )
        return
    except Exception as e:
        logger.exception("Error resetting link for user %s: %s", user_id, e)
        await safe_edit_message(
            query,
            text=tr(lang, "PANEL_COMMUNICATION_ERROR"),
            reply_markup=back_home_keyboard(f"mypkg:view:{user_id}", lang=lang),
        )
        return

    if support_crm_service is not None:
        await support_crm_service.on_customer_activity(query.from_user.id)

    header = tr(lang, "LINK_RESET_SUCCESS", name=bot_user.name, sub_url=sub_url)
    if query.message and isinstance(query.message, Message):
        await _deliver_configs_bundle(
            query.message,
            sub_url,
            links,
            header,
            is_super_admin=is_admin or is_super_admin,
            lang=lang,
        )


@router.callback_query(F.data == "cust:test")
async def cb_test_menu(query: CallbackQuery, db_manager: DatabaseManager, lang: str = "fa"):
    async with db_manager.session() as session:
        all_cts = await ConfigTypeRepository(session).list_all(active_only=True)
        test_cts = [c for c in all_cts if c.test_enabled]

    if not test_cts:
        await query.answer(tr(lang, "NO_TEST_TYPES_AVAILABLE"), show_alert=True)
        return

    await safe_edit_message(
        query,
        text=tr(lang, "TEST_CHOOSE_TYPE"),
        reply_markup=test_config_types_keyboard(test_cts, lang=lang),
    )
    await query.answer()


@router.callback_query(F.data.startswith("claim_test:"))
async def cb_claim_test(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    store_service: StoreService,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    is_admin_view = is_admin or is_super_admin
    ct_id = int(query.data.split(":")[1])
    await safe_edit_message(query, text=tr(lang, "PROCESSING_PANEL"))
    await query.answer()

    try:
        bot_user, links, sub_url = await store_service.claim_test_account(
            customer_tg_id=query.from_user.id,
            config_type_id=ct_id,
            lang=lang,
        )
    except StoreError as e:
        msg = e.message
        if e.next_available_at:
            msg += tr(
                lang,
                "NEXT_TEST_AVAILABLE",
                date=format_date_localized(e.next_available_at, lang=lang),
            )
        await safe_edit_message(
            query, text=msg, reply_markup=back_home_keyboard("cust:test", lang=lang)
        )
        return
    except Exception as e:
        logger.exception("Error creating test account: %s", e)
        await safe_edit_message(
            query,
            text=tr(lang, "PANEL_COMMUNICATION_ERROR"),
            reply_markup=customer_menu_keyboard(is_admin_view, lang=lang),
        )
        return

    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
    header = tr(
        lang,
        "TEST_CREATED_SUCCESS",
        ct_name=ct.name if ct else bot_user.section,
        vol_gb=ct.test_volume_gb if ct else 0.5,
        hours=ct.test_duration_hours if ct else 24,
        sub_url=sub_url,
    )
    if query.message and isinstance(query.message, Message):
        await _deliver_configs_bundle(
            query.message, sub_url, links, header, is_super_admin=is_admin_view, lang=lang
        )


@router.callback_query(F.data == "cust:referral")
async def cb_referral_info(
    query: CallbackQuery,
    customer: Customer,
    db_manager: DatabaseManager,
    lang: str = "fa",
):
    me = await query.bot.get_me()
    ref_link = f"https://t.me/{me.username}?start={customer.referral_code}"

    async with db_manager.session() as session:
        cust_repo = CustomerRepository(session)
        settings = await BotSettingsRepository(session).get()
        total_invited = await cust_repo.count_referrals(customer.telegram_id)
        purchased_invited = await cust_repo.count_purchased_referrals(customer.telegram_id)
        all_camps = await CampaignRepository(session).list_all(active_only=True)
        active_camps = [c for c in all_camps if is_campaign_within_schedule(c)]
        ct_map = {ct.id: ct.name for ct in await ConfigTypeRepository(session).list_all()}

    if settings.referral_enabled:
        reward_str = format_discount_label(
            settings.referral_reward_type, settings.referral_reward_value, lang=lang
        )
        mode_str = (
            tr(lang, "REFERRAL_MODE_SIGNUP")
            if settings.referral_mode == ReferralMode.SIGNUP.value
            else tr(lang, "REFERRAL_MODE_PURCHASE")
        )
        milestone = tr(
            lang,
            "REFERRAL_REWARD_ROW",
            threshold=settings.referral_threshold,
            mode=mode_str,
            reward=reward_str,
            progress=customer.referral_progress_count,
        )
        if settings.referral_lock_until_used and customer.active_referral_discount_id:
            milestone += tr(lang, "REFERRAL_LOCK_NOTE")
    else:
        milestone = tr(lang, "REFERRAL_DISABLED")

    camp_lines: list[str] = []
    camp_buttons: list[list[InlineKeyboardButton]] = []
    for c in active_camps:
        ct_name = ct_map.get(c.reward_config_type_id) if c.reward_config_type_id else None
        r_lbl = format_discount_label(c.reward_discount_type, c.reward_value, ct_name, lang=lang)
        camp_lines.append(f"• <b>{c.name}</b> — {r_lbl}")
        if c.campaign_type in (CampaignType.CHANNEL_JOIN.value, CampaignType.TIME_EVENT.value):
            camp_buttons.append(
                [
                    InlineKeyboardButton(
                        text=tr(lang, "CAMP_CLAIM_BTN", name=c.name),
                        callback_data=f"camp:claim:{c.id}",
                    )
                ]
            )
        elif c.campaign_type == CampaignType.CHANNEL_REFERRAL.value:
            camp_buttons.append(
                [
                    InlineKeyboardButton(
                        text=tr(lang, "CAMP_CHECK_REF_BTN", name=c.name),
                        callback_data=f"camp:check_ref:{c.id}",
                    )
                ]
            )

    text = tr(
        lang,
        "REFERRAL_INFO",
        total_invited=total_invited,
        purchased_invited=purchased_invited,
        milestone_section=milestone,
        ref_link=ref_link,
    )
    if camp_lines:
        text += tr(lang, "CAMP_SECTION_HEADER") + "\n" + "\n".join(camp_lines)

    camp_buttons.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="nav:menu"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query, text=text, reply_markup=InlineKeyboardMarkup(inline_keyboard=camp_buttons)
    )
    await query.answer()


@router.callback_query(F.data.startswith("camp:claim:"))
async def cb_campaign_claim(
    query: CallbackQuery,
    campaign_service: CampaignService | None = None,
    lang: str = "fa",
):
    if not campaign_service:
        await query.answer("⚠️ سرویس کمپین در دسترس نیست.", show_alert=True)
        return
    camp_id = int(query.data.split(":")[2])
    ok, msg, _, missing = await campaign_service.claim_channel_join_or_event(
        camp_id, query.from_user.id
    )
    if missing:
        rows: list[list[InlineKeyboardButton]] = []
        for ch in missing:
            title = ch.get("title") or ch.get("username") or str(ch.get("chat_id"))
            url = ch.get("invite_link") or (
                f"https://t.me/{str(ch['username']).lstrip('@')}" if ch.get("username") else None
            )
            if url:
                rows.append([InlineKeyboardButton(text=f"📢 {title}", url=url)])
        rows.append(
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_FORCE_JOIN_CHECK"), callback_data=f"camp:claim:{camp_id}"
                )
            ]
        )
        rows.append(
            [InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="cust:referral")]
        )
        await safe_edit_message(
            query, text=msg, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
        )
        await query.answer()
        return

    if ok:
        await safe_edit_message(
            query, text=msg, reply_markup=back_home_keyboard("cust:referral", lang=lang)
        )
        await query.answer()
    else:
        await query.answer(msg, show_alert=True)


@router.callback_query(F.data.startswith("camp:check_ref:"))
async def cb_campaign_check_channel_ref(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    campaign_service: CampaignService | None = None,
    lang: str = "fa",
):
    if not campaign_service:
        await query.answer("⚠️ سرویس کمپین در دسترس نیست.", show_alert=True)
        return
    camp_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        camp = await CampaignRepository(session).get_by_id(camp_id)
    if not camp:
        await query.answer("⚠️ کمپین یافت نشد.", show_alert=True)
        return

    progress, threshold, reward = await campaign_service.check_referrer_channel_invites(
        query.from_user.id, camp_id
    )
    if reward:
        await safe_edit_message(
            query,
            text=f"🎉 تبریک! حد نصاب کمپین «<b>{camp.name}</b>» تکمیل شد!\n\n🎟 کد تخفیف اختصاصی شما: <code>{reward.code}</code>",
            reply_markup=back_home_keyboard("cust:referral", lang=lang),
        )
        await query.answer()
        return

    chats = parse_channels_json(camp.channels_json)
    rows: list[list[InlineKeyboardButton]] = []
    for ch in chats:
        title = ch.get("title") or ch.get("username") or str(ch.get("chat_id"))
        url = ch.get("invite_link") or (
            f"https://t.me/{str(ch['username']).lstrip('@')}" if ch.get("username") else None
        )
        if url:
            rows.append([InlineKeyboardButton(text=f"📢 {title}", url=url)])
    rows.append(
        [
            InlineKeyboardButton(
                text=tr(lang, "BTN_REFRESH"), callback_data=f"camp:check_ref:{camp_id}"
            )
        ]
    )
    rows.append([InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="cust:referral")])

    info_msg = (
        f"📣 <b>{camp.name}</b>\n\n"
        f"{tr(lang, 'CAMP_REF_PROGRESS_ALERT', name=camp.name, progress=progress, threshold=threshold)}\n\n"
        "دوستانی که با لینک دعوت شما وارد ربات شده‌اند باید عضو تمام کانال‌های زیر شوند:"
    )
    await safe_edit_message(
        query, text=info_msg, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await query.answer()


@router.callback_query(F.data == "cust:support")
async def cb_support_info(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    lang: str = "fa",
):
    async with db_manager.session() as session:
        settings = await BotSettingsRepository(session).get()
        contacts = (settings.support_contacts or "").strip()
        has_forum = bool(settings.support_forum_chat_id)

    if not contacts:
        contacts = tr(lang, "SUPPORT_NOT_CONFIGURED")

    text = tr(lang, "SUPPORT_INFO", contacts=contacts)
    rows: list[list[InlineKeyboardButton]] = []
    if has_forum:
        rows.append(
            [InlineKeyboardButton(text=tr(lang, "BTN_TICKET_NEW"), callback_data="ticket:new")]
        )
        rows.append(
            [InlineKeyboardButton(text=tr(lang, "BTN_TICKET_LIST"), callback_data="ticket:list")]
        )
    rows.append([InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu")])
    await safe_edit_message(
        query, text=text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await query.answer()
