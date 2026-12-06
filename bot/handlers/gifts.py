import html
import logging
from datetime import timezone

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.db.models import GiftDeliveryMode, GiftStatus, GiftType, utc_now
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    ConfigTypeRepository,
    PackageRepository,
)
from bot.handlers.middlewares import safe_edit_message
from bot.services.gifts import GiftError, GiftService
from bot.ui.formatters import (
    bidi_isolate,
    format_currency_amount,
    format_date_localized,
    format_vol_short,
    parse_user_amount_to_toman,
)
from bot.ui.i18n import tr
from bot.ui.keyboards import back_home_keyboard, cancel_keyboard

logger = logging.getLogger(__name__)

router = Router(name="gifts_router")


class GiftSG(StatesGroup):
    waiting_wallet_amount = State()
    waiting_recipient = State()
    waiting_message = State()
    waiting_redeem_code = State()


def _gift_menu_kb(lang: str, can_buy: bool, can_redeem: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if can_buy:
        rows.append([InlineKeyboardButton(text=tr(lang, "BTN_GIFT_BUY"), callback_data="gift:buy")])
    if can_redeem:
        rows.append(
            [InlineKeyboardButton(text=tr(lang, "BTN_GIFT_REDEEM"), callback_data="gift:redeem")]
        )
    rows.append([InlineKeyboardButton(text=tr(lang, "BTN_GIFT_MINE"), callback_data="gift:mine")])
    rows.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="cust:wallet"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(F.data == "gift:menu")
async def cb_gift_menu(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    lang: str = "fa",
):
    await state.clear()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    if not s.gifts_enabled:
        await query.answer(tr(lang, "GIFT_FEATURE_DISABLED"), show_alert=True)
        return
    can_buy = bool(s.gift_direct_enabled or s.gift_code_enabled)
    can_redeem = bool(s.gift_code_enabled)
    await safe_edit_message(
        query,
        text=tr(lang, "GIFT_MENU_TITLE", ttl=s.gift_code_ttl_hours),
        reply_markup=_gift_menu_kb(lang, can_buy=can_buy, can_redeem=can_redeem),
    )
    await query.answer()


@router.callback_query(F.data == "gift:buy")
async def cb_gift_buy_choose_type(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    lang: str = "fa",
):
    await state.clear()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    if not s.gifts_enabled or not (s.gift_direct_enabled or s.gift_code_enabled):
        await query.answer(tr(lang, "GIFT_FEATURE_DISABLED"), show_alert=True)
        return
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_GIFT_TYPE_WALLET"), callback_data="gift:type:wallet"
                )
            ],
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_GIFT_TYPE_PACKAGE"), callback_data="gift:type:package"
                )
            ],
            [
                InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="gift:menu"),
                InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
            ],
        ]
    )
    await safe_edit_message(query, text=tr(lang, "GIFT_CHOOSE_TYPE"), reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "gift:type:wallet")
async def cb_gift_wallet_amount(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    lang: str = "fa",
    currency: str = "IRT",
):
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    await state.set_state(GiftSG.waiting_wallet_amount)
    await state.update_data(gift_type=GiftType.WALLET.value, gift_pkg_id=None, gift_pkg_name="")
    presets = [50000, 100000, 200000, 500000]
    rows = [
        [
            InlineKeyboardButton(
                text=format_currency_amount(
                    presets[0], currency, s.eur_rate_toman, s.usd_rate_toman, lang=lang
                ),
                callback_data=f"gift:wamt:{presets[0]}",
            ),
            InlineKeyboardButton(
                text=format_currency_amount(
                    presets[1], currency, s.eur_rate_toman, s.usd_rate_toman, lang=lang
                ),
                callback_data=f"gift:wamt:{presets[1]}",
            ),
        ],
        [
            InlineKeyboardButton(
                text=format_currency_amount(
                    presets[2], currency, s.eur_rate_toman, s.usd_rate_toman, lang=lang
                ),
                callback_data=f"gift:wamt:{presets[2]}",
            ),
            InlineKeyboardButton(
                text=format_currency_amount(
                    presets[3], currency, s.eur_rate_toman, s.usd_rate_toman, lang=lang
                ),
                callback_data=f"gift:wamt:{presets[3]}",
            ),
        ],
        [InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="gift:buy")],
    ]
    await safe_edit_message(
        query,
        text=tr(lang, "GIFT_PROMPT_WALLET_AMT"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(GiftSG.waiting_wallet_amount, F.data.startswith("gift:wamt:"))
async def cb_gift_wallet_preset(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    lang: str = "fa",
):
    amt = int(query.data.split(":")[2])
    await state.update_data(gift_amount=amt)
    await _ask_delivery_mode(query, state, db_manager, lang=lang)
    await query.answer()


@router.message(GiftSG.waiting_wallet_amount)
async def msg_gift_wallet_amount(
    message: Message,
    state: FSMContext,
    db_manager: DatabaseManager,
    lang: str = "fa",
    currency: str = "IRT",
):
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    amt = parse_user_amount_to_toman(
        message.text or "", currency=currency, eur_rate=s.eur_rate_toman, usd_rate=s.usd_rate_toman
    )
    if amt is None or amt <= 0:
        await message.answer(tr(lang, "INVALID_NUMBER_POSITIVE"))
        return
    await state.update_data(gift_amount=amt)
    await _ask_delivery_mode(message, state, db_manager, lang=lang)


@router.callback_query(F.data == "gift:type:package")
async def cb_gift_choose_ct(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    lang: str = "fa",
):
    async with db_manager.session() as session:
        cts = await ConfigTypeRepository(session).list_all(active_only=True)
    rows = [
        [InlineKeyboardButton(text=f"🔹 {bidi_isolate(ct.name)}", callback_data=f"gift:ct:{ct.id}")]
        for ct in cts
    ]
    rows.append([InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="gift:buy")])
    await safe_edit_message(
        query,
        text=tr(lang, "GIFT_CHOOSE_CT"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data.startswith("gift:ct:"))
async def cb_gift_choose_pkg(
    query: CallbackQuery,
    db_manager: DatabaseManager,
    lang: str = "fa",
    currency: str = "IRT",
):
    ct_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        pkgs = await PackageRepository(session).list_for_config_type(ct_id, active_only=True)
        s = await BotSettingsRepository(session).get()
    if not pkgs:
        await query.answer(tr(lang, "NO_CONFIG_TYPES_AVAILABLE"), show_alert=True)
        return
    rows = []
    for p in pkgs:
        p_disp = format_currency_amount(
            p.price_toman, currency, s.eur_rate_toman, s.usd_rate_toman, lang=lang, short=True
        )
        v_disp = format_vol_short(0 if p.is_fair_use_unlimited else p.volume_gb, lang=lang)
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"📦 {bidi_isolate(p.name)} ({v_disp}) — {p_disp}",
                    callback_data=f"gift:pkg:{p.id}",
                )
            ]
        )
    rows.append(
        [InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="gift:type:package")]
    )
    await safe_edit_message(
        query,
        text=tr(lang, "GIFT_CHOOSE_PKG"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data.startswith("gift:pkg:"))
async def cb_gift_select_pkg(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    lang: str = "fa",
):
    pkg_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        pkg = await PackageRepository(session).get_by_id(pkg_id)
    if not pkg or not pkg.is_active:
        await query.answer(tr(lang, "ERR_PACKAGE_NOT_FOUND"), show_alert=True)
        return
    await state.update_data(
        gift_type=GiftType.PACKAGE.value,
        gift_pkg_id=pkg.id,
        gift_pkg_name=pkg.name,
        gift_amount=int(pkg.price_toman),
    )
    await _ask_delivery_mode(query, state, db_manager, lang=lang)
    await query.answer()


async def _ask_delivery_mode(
    target: CallbackQuery | Message,
    state: FSMContext,
    db_manager: DatabaseManager,
    lang: str = "fa",
) -> None:
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    rows: list[list[InlineKeyboardButton]] = []
    if s.gift_direct_enabled:
        rows.append(
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_GIFT_MODE_DIRECT"), callback_data="gift:mode:direct"
                )
            ]
        )
    if s.gift_code_enabled:
        rows.append(
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_GIFT_MODE_CODE", ttl=s.gift_code_ttl_hours),
                    callback_data="gift:mode:code",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data="gift:menu")])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    txt = tr(lang, "GIFT_CHOOSE_DELIVERY_MODE", ttl=s.gift_code_ttl_hours)
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=txt, reply_markup=kb)
    else:
        await target.answer(text=txt, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "gift:mode:direct")
async def cb_gift_mode_direct(query: CallbackQuery, state: FSMContext, lang: str = "fa"):
    await state.update_data(gift_delivery_mode=GiftDeliveryMode.DIRECT.value)
    await state.set_state(GiftSG.waiting_recipient)
    await safe_edit_message(
        query,
        text=tr(lang, "GIFT_PROMPT_RECIPIENT"),
        reply_markup=cancel_keyboard(lang=lang),
    )
    await query.answer()


@router.callback_query(F.data == "gift:mode:code")
async def cb_gift_mode_code(query: CallbackQuery, state: FSMContext, lang: str = "fa"):
    await state.update_data(
        gift_delivery_mode=GiftDeliveryMode.CODE.value,
        gift_rec_tg_id=None,
        gift_rec_username=None,
        gift_rec_name="",
    )
    await state.set_state(GiftSG.waiting_message)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_GIFT_SKIP_MSG"), callback_data="gift:skip_msg"
                )
            ],
            [InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data="gift:menu")],
        ]
    )
    await safe_edit_message(query, text=tr(lang, "GIFT_PROMPT_MESSAGE"), reply_markup=kb)
    await query.answer()


@router.message(GiftSG.waiting_recipient)
async def msg_gift_recipient(
    message: Message,
    state: FSMContext,
    gift_service: GiftService,
    lang: str = "fa",
):
    info = await gift_service.resolve_recipient(message.text or "")
    if not info:
        await message.answer(tr(lang, "GIFT_RECIPIENT_INVALID"))
        return
    await state.update_data(
        gift_rec_tg_id=info["telegram_id"],
        gift_rec_username=info["username"],
        gift_rec_name=info["full_name"],
        gift_rec_registered=info["is_registered"],
    )
    reg_lbl = (
        tr(lang, "GIFT_REC_REGISTERED_YES")
        if info["is_registered"]
        else tr(lang, "GIFT_REC_REGISTERED_NO")
    )
    u_tag = f"@{info['username']}" if info["username"] else "—"
    id_tag = str(info["telegram_id"]) if info["telegram_id"] else "—"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_GIFT_CONFIRM_REC"), callback_data="gift:rec_ok"
                )
            ],
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_GIFT_CHANGE_REC"), callback_data="gift:mode:direct"
                )
            ],
            [InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data="gift:menu")],
        ]
    )
    await message.answer(
        tr(
            lang,
            "GIFT_RECIPIENT_PREVIEW",
            name=html.escape(info["full_name"]),
            username=u_tag,
            tg_id=id_tag,
            reg_status=reg_lbl,
        ),
        reply_markup=kb,
        parse_mode="HTML",
    )


@router.callback_query(F.data == "gift:rec_ok")
async def cb_gift_recipient_confirmed(query: CallbackQuery, state: FSMContext, lang: str = "fa"):
    await state.set_state(GiftSG.waiting_message)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_GIFT_SKIP_MSG"), callback_data="gift:skip_msg"
                )
            ],
            [InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data="gift:menu")],
        ]
    )
    await safe_edit_message(query, text=tr(lang, "GIFT_PROMPT_MESSAGE"), reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "gift:skip_msg")
async def cb_gift_skip_message(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    lang: str = "fa",
    currency: str = "IRT",
):
    await state.update_data(gift_message="")
    await _show_gift_final_confirm(query, state, db_manager, lang=lang, currency=currency)
    await query.answer()


@router.message(GiftSG.waiting_message)
async def msg_gift_message(
    message: Message,
    state: FSMContext,
    db_manager: DatabaseManager,
    lang: str = "fa",
    currency: str = "IRT",
):
    await state.update_data(gift_message=(message.text or "").strip()[:400])
    await _show_gift_final_confirm(message, state, db_manager, lang=lang, currency=currency)


async def _show_gift_final_confirm(
    target: CallbackQuery | Message,
    state: FSMContext,
    db_manager: DatabaseManager,
    lang: str = "fa",
    currency: str = "IRT",
) -> None:
    data = await state.get_data()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    amt = int(data.get("gift_amount", 0))
    amt_disp = format_currency_amount(amt, currency, s.eur_rate_toman, s.usd_rate_toman, lang=lang)
    item_lbl = (
        data.get("gift_pkg_name")
        if data.get("gift_type") == GiftType.PACKAGE.value
        else tr(lang, "BTN_GIFT_TYPE_WALLET")
    )
    mode = data.get("gift_delivery_mode")
    target_lbl = (
        f"{data.get('gift_rec_name')} ({data.get('gift_rec_tg_id') or '@' + (data.get('gift_rec_username') or '')})"
        if mode == GiftDeliveryMode.DIRECT.value
        else tr(lang, "BTN_GIFT_MODE_CODE", ttl=s.gift_code_ttl_hours)
    )
    msg_txt = data.get("gift_message") or "—"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_GIFT_PAY_NOW"), callback_data="gift:pay_exec"
                )
            ],
            [InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data="gift:menu")],
        ]
    )
    txt = tr(
        lang,
        "GIFT_FINAL_CONFIRM",
        item=html.escape(str(item_lbl)),
        amount=amt_disp,
        target=html.escape(str(target_lbl)),
        msg=html.escape(str(msg_txt)),
    )
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=txt, reply_markup=kb)
    else:
        await target.answer(text=txt, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "gift:pay_exec")
async def cb_gift_pay_execute(
    query: CallbackQuery,
    state: FSMContext,
    gift_service: GiftService,
    support_crm_service=None,
    lang: str = "fa",
):
    data = await state.get_data()
    if not data.get("gift_type"):
        await query.answer(tr(lang, "SESSION_EXPIRED"), show_alert=True)
        return
    await state.clear()
    try:
        res = await gift_service.purchase_gift(
            sender_tg_id=query.from_user.id,
            gift_type=data["gift_type"],
            delivery_mode=data["gift_delivery_mode"],
            amount_toman=int(data.get("gift_amount", 0)),
            package_id=data.get("gift_pkg_id"),
            recipient_tg_id=data.get("gift_rec_tg_id"),
            recipient_username=data.get("gift_rec_username"),
            message_text=data.get("gift_message"),
            lang=lang,
        )
    except GiftError as e:
        await safe_edit_message(
            query, text=e.message, reply_markup=back_home_keyboard("gift:menu", lang=lang)
        )
        await query.answer()
        return

    v = res["voucher"]
    if support_crm_service is not None:
        await support_crm_service.on_customer_activity(query.from_user.id)
        if res.get("recipient_tg_id"):
            await support_crm_service.on_customer_activity(res["recipient_tg_id"])

    if v.delivery_mode == GiftDeliveryMode.CODE.value:
        exp_str = format_date_localized(v.code_expires_at, lang=lang) if v.code_expires_at else "—"
        txt = tr(
            lang,
            "GIFT_CODE_ISSUED",
            code=v.code,
            ttl=res.get("ttl_hours", 48),
            expires_at=exp_str,
        )
    elif res.get("delivered_now"):
        txt = tr(lang, "GIFT_DIRECT_SENT_OK", gift_id=v.id)
    else:
        txt = tr(lang, "GIFT_DIRECT_PENDING_OK", gift_id=v.id)

    await safe_edit_message(
        query, text=txt, reply_markup=back_home_keyboard("gift:menu", lang=lang)
    )
    await query.answer()


@router.callback_query(F.data == "gift:redeem")
async def cb_gift_redeem_start(query: CallbackQuery, state: FSMContext, lang: str = "fa"):
    await state.set_state(GiftSG.waiting_redeem_code)
    await safe_edit_message(
        query,
        text=tr(lang, "GIFT_PROMPT_REDEEM_CODE"),
        reply_markup=cancel_keyboard(lang=lang),
    )
    await query.answer()


@router.message(GiftSG.waiting_redeem_code)
async def msg_gift_redeem_code(
    message: Message,
    state: FSMContext,
    gift_service: GiftService,
    support_crm_service=None,
    lang: str = "fa",
):
    raw = (message.text or "").strip()
    await state.clear()
    try:
        res = await gift_service.redeem_gift_code(message.from_user.id, raw, lang=lang)
    except GiftError as e:
        await message.answer(
            e.message, reply_markup=back_home_keyboard("gift:menu", lang=lang), parse_mode="HTML"
        )
        return

    if support_crm_service is not None:
        await support_crm_service.on_customer_activity(message.from_user.id)

    v = res["voucher"]
    if v.gift_type == GiftType.PACKAGE.value:
        txt = tr(
            lang,
            "GIFT_REDEEM_PKG_OK",
            pkg_name=html.escape(res.get("pkg_name") or ""),
            sub_url=res.get("sub_url") or "",
        )
    else:
        txt = tr(lang, "GIFT_REDEEM_WALLET_OK", amount=f"{v.amount_toman:,}")
    await message.answer(
        txt, reply_markup=back_home_keyboard("gift:menu", lang=lang), parse_mode="HTML"
    )


@router.callback_query(F.data == "gift:mine")
async def cb_gift_mine(
    query: CallbackQuery,
    gift_service: GiftService,
    db_manager: DatabaseManager,
    lang: str = "fa",
    currency: str = "IRT",
):
    gifts = await gift_service.list_my_sent_gifts(query.from_user.id)
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    if not gifts:
        await safe_edit_message(
            query,
            text=tr(lang, "GIFT_MINE_EMPTY"),
            reply_markup=back_home_keyboard("gift:menu", lang=lang),
        )
        await query.answer()
        return

    now = utc_now()
    rows: list[list[InlineKeyboardButton]] = []
    for g in gifts[:20]:
        amt_d = format_currency_amount(
            g.amount_toman, currency, s.eur_rate_toman, s.usd_rate_toman, lang=lang, short=True
        )
        if g.status == GiftStatus.REDEEMED.value:
            st_icon = "✅"
        elif g.status == GiftStatus.PENDING_CLAIM.value:
            st_icon = "⏳"
        elif g.code_expires_at is not None:
            exp = (
                g.code_expires_at.replace(tzinfo=timezone.utc)
                if g.code_expires_at.tzinfo is None
                else g.code_expires_at
            )
            st_icon = "⌛" if now > exp else "🎟"
        else:
            st_icon = "🎁"
        label = f"{st_icon} #{g.id} — {amt_d}"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"gift:view:{g.id}")])
    rows.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="gift:menu"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query,
        text=tr(lang, "GIFT_MINE_LIST"),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data.startswith("gift:view:"))
async def cb_gift_view_detail(
    query: CallbackQuery,
    gift_service: GiftService,
    db_manager: DatabaseManager,
    lang: str = "fa",
    currency: str = "IRT",
):
    gid = int(query.data.split(":")[2])
    gifts = await gift_service.list_my_sent_gifts(query.from_user.id)
    g = next((x for x in gifts if x.id == gid), None)
    if not g:
        await query.answer(tr(lang, "GIFT_NOT_FOUND"), show_alert=True)
        return
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    amt_d = format_currency_amount(
        g.amount_toman, currency, s.eur_rate_toman, s.usd_rate_toman, lang=lang
    )
    now = utc_now()
    is_expired = False
    if g.code_expires_at is not None:
        exp = (
            g.code_expires_at.replace(tzinfo=timezone.utc)
            if g.code_expires_at.tzinfo is None
            else g.code_expires_at
        )
        is_expired = now > exp

    if g.status == GiftStatus.REDEEMED.value:
        st_lbl = tr(lang, "GIFT_ST_REDEEMED")
    elif g.status == GiftStatus.PENDING_CLAIM.value:
        st_lbl = tr(lang, "GIFT_ST_PENDING")
    elif is_expired:
        st_lbl = tr(lang, "GIFT_ST_EXPIRED")
    else:
        st_lbl = tr(lang, "GIFT_ST_ACTIVE")

    code_block = (
        f"\n🔑 <code>{g.code}</code>\n⏳ {format_date_localized(g.code_expires_at, lang=lang)}"
        if (g.delivery_mode == GiftDeliveryMode.CODE.value and g.code)
        else ""
    )
    txt = tr(
        lang,
        "GIFT_DETAIL_CARD",
        gift_id=g.id,
        amount=amt_d,
        status=st_lbl,
        code_block=code_block,
    )
    rows: list[list[InlineKeyboardButton]] = []
    if g.delivery_mode == GiftDeliveryMode.CODE.value and g.status == GiftStatus.ACTIVE.value:
        rows.append(
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_GIFT_REGEN_CODE"), callback_data=f"gift:regen:{g.id}"
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="gift:mine"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query, text=txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await query.answer()


@router.callback_query(F.data.startswith("gift:regen:"))
async def cb_gift_regen_code(
    query: CallbackQuery,
    gift_service: GiftService,
    db_manager: DatabaseManager,
    lang: str = "fa",
    currency: str = "IRT",
):
    gid = int(query.data.split(":")[2])
    try:
        updated = await gift_service.regenerate_gift_code(query.from_user.id, gid, lang=lang)
    except GiftError as e:
        await query.answer(e.message[:190], show_alert=True)
        return
    exp_str = format_date_localized(updated.code_expires_at, lang=lang)
    await query.answer("✅", show_alert=False)
    await safe_edit_message(
        query,
        text=tr(lang, "GIFT_REGEN_SUCCESS", code=updated.code, expires_at=exp_str),
        reply_markup=back_home_keyboard("gift:mine", lang=lang),
    )
