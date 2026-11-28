import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from bot.db.models import Customer, DiscountType, ReferralMode
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    ConfigTypeRepository,
    CustomerRepository,
    PackageRepository,
)
from bot.handlers.middlewares import safe_edit_message
from bot.services.discounts import DiscountService
from bot.services.store import StoreError, StoreService
from bot.ui import texts_fa
from bot.ui.formatters import (
    format_bytes,
    format_jalali_date,
    format_progress_bar,
    format_remaining_time,
    split_long_message,
)
from bot.ui.keyboards import (
    back_home_keyboard,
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
    confirming_checkout = State()
    waiting_discount_code = State()


async def _deliver_configs_bundle(
    message: Message,
    sub_url: str,
    config_links: list[str],
    header_text: str,
    is_super_admin: bool = False,
) -> None:

    await message.answer(text=header_text, parse_mode="HTML")

    if config_links:
        formatted_links = "\n\n".join(f"<code>{lnk}</code>" for lnk in config_links)
        for chunk in split_long_message(f"📄 <b>کانفیگ‌های مجزا:</b>\n\n{formatted_links}"):
            await message.answer(chunk, parse_mode="HTML")

    qr_bytes = generate_qr_png_bytes(sub_url)
    await message.answer_photo(
        photo=BufferedInputFile(qr_bytes, filename="subscription_qr.png"),
        caption="📷 اسکن سریع QR کد لینک اشتراک",
        reply_markup=customer_menu_keyboard(is_super_admin=is_super_admin),
    )


async def _render_checkout_card(
    target: CallbackQuery | Message,
    state: FSMContext,
    store_service: StoreService,
    customer_tg_id: int,
) -> None:
    data = await state.get_data()
    gross_price = int(data["gross_price"])
    discount_code = data.get("discount_code")
    preview = await store_service.preview_checkout_price(
        customer_tg_id=customer_tg_id,
        gross_price_toman=gross_price,
        discount_code=discount_code,
        config_type_id=int(data["ct_id"]) if data.get("ct_id") is not None else None,
    )

    disc_line = ""
    if preview["discount_amount"] > 0:
        tag = (
            "تخفیف خرید اول"
            if preview["applied_code"] == "FIRST_PURCHASE"
            else f"تخفیف ({preview['applied_code']})"
        )
        disc_line = f"🎟 {tag}: <b>-{preview['discount_amount']:,} تومان</b>\n"

    text = texts_fa.CHECKOUT_SUMMARY.format(
        ct_name=data["ct_name"],
        pkg_label=data["pkg_label"],
        gross_price=preview["gross_price"],
        discount_line=disc_line,
        final_price=preview["final_price"],
        wallet_balance=preview["wallet_balance"],
    )
    if preview["final_price"] == 0:
        text += "\n\n🎁 <i>این سفارش با کد هدیه به‌صورت کاملاً رایگان (۰ تومان) فعال می‌شود.</i>"
    elif not preview["can_afford"]:
        text += "\n\n⚠️ <i>موجودی کیف پول شما کافی نیست. ابتدا کیف پول را شارژ کنید.</i>"

    kb = checkout_confirm_keyboard(
        has_code=bool(discount_code),
        can_afford=preview["can_afford"],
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
):
    await state.clear()
    async with db_manager.session() as session:
        cts = await ConfigTypeRepository(session).list_all(active_only=True)

    if not cts:
        await query.answer(texts_fa.NO_ACTIVE_CONFIG_TYPES, show_alert=True)
        return

    await safe_edit_message(
        query,
        text=texts_fa.BUY_CHOOSE_CONFIG_TYPE,
        reply_markup=buy_config_types_keyboard(cts),
    )
    await query.answer()


@router.callback_query(F.data.startswith("buy_ct:"))
async def cb_buy_choose_package(
    query: CallbackQuery,
    db_manager: DatabaseManager,
):
    ct_id = int(query.data.split(":")[1])
    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
        if not ct or not ct.is_active:
            await query.answer("⚠️ این بخش یافت نشد یا غیرفعال است.", show_alert=True)
            return
        pkgs = await PackageRepository(session).list_for_config_type(ct_id, active_only=True)

    text = texts_fa.BUY_CHOOSE_PACKAGE.format(ct_name=ct.name)
    if ct.description:
        text += f"\n\nℹ️ <i>{ct.description}</i>"

    await safe_edit_message(query, text=text, reply_markup=buy_packages_keyboard(ct, pkgs))
    await query.answer()


@router.callback_query(F.data.startswith("buy_pkg:"))
async def cb_select_fixed_package(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    store_service: StoreService,
):
    pkg_id = int(query.data.split(":")[1])
    async with db_manager.session() as session:
        pkg = await PackageRepository(session).get_by_id(pkg_id)
        if not pkg or not pkg.is_active:
            await query.answer("⚠️ بسته در دسترس نیست.", show_alert=True)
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
        discount_code=None,
    )
    await _render_checkout_card(query, state, store_service, query.from_user.id)
    await query.answer()


@router.callback_query(F.data.startswith("buy_custom:"))
async def cb_select_custom_gb(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
):
    ct_id = int(query.data.split(":")[1])
    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
    if not ct or not ct.allow_custom_gb or ct.price_per_gb <= 0:
        await query.answer("⚠️ خرید حجم دلخواه غیرفعال است.", show_alert=True)
        return

    await state.set_state(StoreBuySG.waiting_custom_gb)
    await state.update_data(ct_id=ct.id, ct_name=ct.name)
    text = texts_fa.PROMPT_CUSTOM_GB.format(
        ct_name=ct.name,
        price_per_gb=ct.price_per_gb,
        days=ct.custom_gb_default_days,
        min_gb=ct.custom_gb_min,
        max_gb=ct.custom_gb_max,
    )
    await safe_edit_message(query, text=text, reply_markup=cancel_keyboard())
    await query.answer()


@router.message(StoreBuySG.waiting_custom_gb)
async def msg_custom_gb_input(
    message: Message,
    state: FSMContext,
    db_manager: DatabaseManager,
    store_service: StoreService,
):
    raw = (message.text or "").strip()
    try:
        vol_gb = float(raw)
    except ValueError:
        await message.answer(texts_fa.INVALID_NUMBER_POSITIVE)
        return

    data = await state.get_data()
    ct_id = int(data["ct_id"])
    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
    if not ct or vol_gb <= 0 or vol_gb < ct.custom_gb_min or vol_gb > ct.custom_gb_max:
        await message.answer(
            f"⚠️ لطفاً عددی بین {ct.custom_gb_min:g} تا {ct.custom_gb_max:g} وارد کنید."
        )
        return

    gross_price = int(round(vol_gb * ct.price_per_gb))
    await state.set_state(StoreBuySG.confirming_checkout)
    await state.update_data(
        buy_mode="custom_gb",
        volume_gb=vol_gb,
        ct_name=ct.name,
        pkg_label=f"حجم دلخواه ({vol_gb:g} GB)",
        gross_price=gross_price,
        discount_code=None,
    )
    await _render_checkout_card(message, state, store_service, message.from_user.id)


@router.callback_query(StoreBuySG.confirming_checkout, F.data == "checkout:discount")
async def cb_enter_discount(query: CallbackQuery, state: FSMContext):
    await state.set_state(StoreBuySG.waiting_discount_code)
    await safe_edit_message(
        query, text=texts_fa.PROMPT_DISCOUNT_CODE, reply_markup=cancel_keyboard()
    )
    await query.answer()


@router.message(StoreBuySG.waiting_discount_code)
async def msg_process_discount_code(
    message: Message,
    state: FSMContext,
    discount_service: DiscountService,
    store_service: StoreService,
):
    code = (message.text or "").strip().upper()
    data = await state.get_data()
    gross_price = int(data["gross_price"])

    ok, _, _, err = await discount_service.validate_code(
        code,
        message.from_user.id,
        gross_price,
        config_type_id=int(data["ct_id"]) if data.get("ct_id") is not None else None,
    )
    if not ok:
        await message.answer(err or "❌ کد تخفیف نامعتبر است.")
        await state.set_state(StoreBuySG.confirming_checkout)
        await _render_checkout_card(message, state, store_service, message.from_user.id)
        return

    await state.update_data(discount_code=code)
    await state.set_state(StoreBuySG.confirming_checkout)
    await message.answer(f"✅ کد تخفیف <code>{code}</code> با موفقیت اعمال شد!", parse_mode="HTML")
    await _render_checkout_card(message, state, store_service, message.from_user.id)


@router.callback_query(StoreBuySG.confirming_checkout, F.data == "checkout:confirm")
async def cb_checkout_confirm(
    query: CallbackQuery,
    state: FSMContext,
    store_service: StoreService,
    is_super_admin: bool = False,
    is_admin: bool = False,
):
    is_admin_view = is_admin or is_super_admin
    data = await state.get_data()
    await safe_edit_message(query, text=texts_fa.PROCESSING_PANEL)
    await query.answer()

    try:
        if data["buy_mode"] == "package":
            _, links, sub_url, info = await store_service.purchase_package(
                customer_tg_id=query.from_user.id,
                package_id=int(data["package_id"]),
                discount_code=data.get("discount_code"),
            )
        else:
            _, links, sub_url, info = await store_service.purchase_custom_gb(
                customer_tg_id=query.from_user.id,
                config_type_id=int(data["ct_id"]),
                volume_gb=float(data["volume_gb"]),
                discount_code=data.get("discount_code"),
            )
    except StoreError as e:
        await state.clear()
        await safe_edit_message(
            query,
            text=e.message,
            reply_markup=back_home_keyboard("cust:buy"),
        )
        return
    except Exception as e:
        logger.exception("Store checkout failed: %s", e)
        await state.clear()
        await safe_edit_message(
            query,
            text=texts_fa.PANEL_COMMUNICATION_ERROR,
            reply_markup=customer_menu_keyboard(is_admin_view),
        )
        return

    await state.clear()
    header = texts_fa.PURCHASE_SUCCESS.format(
        ct_name=info["config_type_name"],
        pkg_label=info["package_label"],
        final_price=info["final_price"],
        new_balance=info["new_balance"],
        sub_url=sub_url,
    )
    if query.message and isinstance(query.message, Message):
        await _deliver_configs_bundle(
            query.message, sub_url, links, header, is_super_admin=is_admin_view
        )


@router.callback_query(F.data == "cust:mypackages")
async def cb_my_packages(query: CallbackQuery, store_service: StoreService):
    subs = await store_service.list_customer_packages(query.from_user.id)
    if not subs:
        await safe_edit_message(
            query,
            text=texts_fa.MY_PACKAGES_EMPTY,
            reply_markup=back_home_keyboard("cust:buy"),
        )
        await query.answer()
        return

    await safe_edit_message(
        query,
        text=texts_fa.MY_PACKAGES_LIST,
        reply_markup=my_packages_keyboard(subs),
    )
    await query.answer()


@router.callback_query(F.data.startswith("mypkg:view:"))
async def cb_my_package_view(query: CallbackQuery, store_service: StoreService):
    user_id = int(query.data.split(":")[2])
    try:
        card = await store_service.get_customer_package_details(query.from_user.id, user_id)
    except Exception:
        await query.answer("⚠️ سرویس یافت نشد.", show_alert=True)
        return

    user = card["user"]
    ct_name = user.config_type.name if user.config_type else user.section
    used_vol = format_bytes(card["used_bytes"])

    if card["is_unlimited"]:
        remaining_vol = "نامحدود (∞)"
        progress_section = ""
    else:
        remaining_vol = (
            f"{format_bytes(card['remaining_bytes'])} از {format_bytes(user.total_bytes)}"
        )
        progress_section = f"{format_progress_bar(card['used_bytes'], user.total_bytes)}\n\n"

    limit_txt = "نامحدود" if user.limit_ip <= 0 else f"{user.limit_ip} کاربر هم‌زمان"
    text = texts_fa.MY_PACKAGE_DETAIL.format(
        name=user.name,
        status_emoji=card["status_emoji"],
        ct_name=ct_name,
        status_fa=card["status_fa"],
        remaining_vol=remaining_vol,
        used_vol=used_vol,
        progress_section=progress_section,
        remaining_time=format_remaining_time(user.expiry_at),
        expiry_date=format_jalali_date(user.expiry_at),
        limit_ip=limit_txt,
    )
    await safe_edit_message(query, text=text, reply_markup=my_package_details_keyboard(user.id))
    await query.answer()


@router.callback_query(F.data.startswith("mypkg:sub:"))
async def cb_my_package_sub(query: CallbackQuery, store_service: StoreService):
    user_id = int(query.data.split(":")[2])
    card = await store_service.get_customer_package_details(query.from_user.id, user_id)
    if query.message:
        await query.message.answer(
            f"🔗 <b>لینک اشتراک (Subscription):</b>\n<code>{card['sub_url']}</code>",
            parse_mode="HTML",
        )
    await query.answer()


@router.callback_query(F.data.startswith("mypkg:cfg:"))
async def cb_my_package_cfgs(query: CallbackQuery, store_service: StoreService):
    user_id = int(query.data.split(":")[2])
    card = await store_service.get_customer_package_details(query.from_user.id, user_id)
    links = card["config_links"]
    if not links:
        await query.answer("⚠️ کانفیگی یافت نشد.", show_alert=True)
        return
    formatted = "\n\n".join(f"<code>{lnk}</code>" for lnk in links)
    if query.message:
        for chunk in split_long_message(f"📄 <b>کانفیگ‌ها:</b>\n\n{formatted}"):
            await query.message.answer(chunk, parse_mode="HTML")
    await query.answer()


@router.callback_query(F.data.startswith("mypkg:qr:"))
async def cb_my_package_qr(query: CallbackQuery, store_service: StoreService):
    user_id = int(query.data.split(":")[2])
    card = await store_service.get_customer_package_details(query.from_user.id, user_id)
    qr_bytes = generate_qr_png_bytes(card["sub_url"])
    if query.message:
        await query.message.answer_photo(
            photo=BufferedInputFile(qr_bytes, filename=f"{card['user'].name}_qr.png"),
            caption=f"📷 QR کد سرویس <code>{card['user'].name}</code>",
            parse_mode="HTML",
        )
    await query.answer()


@router.callback_query(F.data == "cust:test")
async def cb_test_menu(query: CallbackQuery, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        cts = await ConfigTypeRepository(session).list_all(active_only=True)
    test_cts = [ct for ct in cts if ct.test_enabled]
    if not test_cts:
        await query.answer(texts_fa.NO_TEST_TYPES_AVAILABLE, show_alert=True)
        return

    await safe_edit_message(
        query,
        text=texts_fa.TEST_CHOOSE_TYPE,
        reply_markup=test_config_types_keyboard(test_cts),
    )
    await query.answer()


@router.callback_query(F.data.startswith("claim_test:"))
async def cb_claim_test(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    store_service: StoreService,
    is_super_admin: bool = False,
    is_admin: bool = False,
):
    is_admin_view = is_admin or is_super_admin
    ct_id = int(query.data.split(":")[1])
    await safe_edit_message(query, text=texts_fa.PROCESSING_PANEL)
    await query.answer()

    try:
        bot_user, links, sub_url = await store_service.claim_test_account(
            customer_tg_id=query.from_user.id,
            config_type_id=ct_id,
        )
    except StoreError as e:
        msg = e.message
        if e.next_available_at:
            msg += f"\n\n📅 زمان مجاز بعدی: <b>{format_jalali_date(e.next_available_at)}</b>"
        await safe_edit_message(query, text=msg, reply_markup=back_home_keyboard("cust:test"))
        return
    except Exception as e:
        logger.exception("Error creating test account: %s", e)
        await safe_edit_message(
            query,
            text=texts_fa.PANEL_COMMUNICATION_ERROR,
            reply_markup=customer_menu_keyboard(is_admin_view),
        )
        return

    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).get_by_id(ct_id)
    header = texts_fa.TEST_CREATED_SUCCESS.format(
        ct_name=ct.name if ct else bot_user.section,
        vol_gb=ct.test_volume_gb if ct else 0.5,
        hours=ct.test_duration_hours if ct else 24,
        sub_url=sub_url,
    )
    if query.message and isinstance(query.message, Message):
        await _deliver_configs_bundle(
            query.message, sub_url, links, header, is_super_admin=is_admin_view
        )


@router.callback_query(F.data == "cust:referral")
async def cb_referral_info(
    query: CallbackQuery,
    customer: Customer,
    db_manager: DatabaseManager,
):
    me = await query.bot.get_me()
    ref_link = f"https://t.me/{me.username}?start={customer.referral_code}"

    async with db_manager.session() as session:
        cust_repo = CustomerRepository(session)
        settings = await BotSettingsRepository(session).get()
        total_invited = await cust_repo.count_referrals(customer.telegram_id)
        purchased_invited = await cust_repo.count_purchased_referrals(customer.telegram_id)

    if settings.referral_enabled:
        reward_str = (
            f"{settings.referral_reward_value}٪"
            if settings.referral_reward_type == DiscountType.PERCENT.value
            else f"{settings.referral_reward_value:,} تومان"
        )
        mode_str = "عضویت" if settings.referral_mode == ReferralMode.SIGNUP.value else "اولین خرید"
        milestone = (
            f"🎁 جایزه هر <b>{settings.referral_threshold} {mode_str}</b>: "
            f"<b>{reward_str}</b> کد تخفیف اختصاصی\n"
            f"📊 پیشرفت فعلی: <b>{customer.referral_progress_count} / {settings.referral_threshold}</b>"
        )
        if settings.referral_lock_until_used and customer.active_referral_discount_id:
            milestone += "\n🔒 <i>شما هم‌اکنون یک کد تخفیف جایزهٔ مصرف‌نشده دارید؛ پس از استفاده از آن، شمارنده جایزهٔ بعدی باز می‌شود.</i>"
    else:
        milestone = "ℹ️ طرح جایزه دعوت در حال حاضر غیرفعال است."

    text = texts_fa.REFERRAL_INFO.format(
        total_invited=total_invited,
        purchased_invited=purchased_invited,
        milestone_section=milestone,
        ref_link=ref_link,
    )
    await safe_edit_message(query, text=text, reply_markup=back_home_keyboard())
    await query.answer()


@router.callback_query(F.data == "cust:support")
async def cb_support_info(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    super_admin_id: int,
):
    async with db_manager.session() as session:
        settings = await BotSettingsRepository(session).get()
        contacts = settings.support_contacts.strip()

    if not contacts:
        contacts = f"👤 شناسه ادمین: <code>{super_admin_id}</code>"

    text = texts_fa.SUPPORT_INFO.format(contacts=contacts)
    await safe_edit_message(query, text=text, reply_markup=back_home_keyboard())
    await query.answer()
