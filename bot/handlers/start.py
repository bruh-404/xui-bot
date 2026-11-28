from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import BotCommandScopeChat, CallbackQuery, Message

from bot.db.models import ReferralMode
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    CustomerRepository,
    RequiredChannelRepository,
)
from bot.handlers.middlewares import safe_edit_message
from bot.services.campaigns import CampaignService, check_user_missing_chats
from bot.services.discounts import DiscountService
from bot.ui.formatters import CURRENCY_LABELS
from bot.ui.i18n import localized_commands, tr
from bot.ui.keyboards import (
    currency_selector_keyboard,
    customer_menu_keyboard,
    force_join_keyboard,
    language_selector_keyboard,
    store_admin_dashboard_keyboard,
)

router = Router(name="start_router")


def _extract_referrer_id(text: str | None) -> int | None:

    if not text:
        return None
    parts = text.strip().split(maxsplit=1)
    if len(parts) < 2:
        return None
    payload = parts[1].strip()
    if payload.startswith("ref_"):
        raw = payload[4:]
        if raw.isdigit():
            return int(raw)
    return None


@router.message(CommandStart())
@router.message(Command("menu"))
async def cmd_start_menu(
    message: Message,
    state: FSMContext,
    db_manager: DatabaseManager,
    discount_service: DiscountService,
    campaign_service: CampaignService | None = None,
    is_super_admin: bool = False,
    is_admin: bool = False,
):

    await state.clear()
    tg_user = message.from_user
    if not tg_user:
        return

    referred_by_id = _extract_referrer_id(message.text)
    raw_lc = getattr(tg_user, "language_code", None)
    init_lc = raw_lc if isinstance(raw_lc, str) else None

    async with db_manager.session() as session:
        cust_repo = CustomerRepository(session)
        customer, is_new = await cust_repo.upsert_on_start(
            telegram_id=tg_user.id,
            username=tg_user.username,
            full_name=tg_user.full_name or str(tg_user.id),
            referred_by_id=referred_by_id,
            language_code=init_lc,
        )
        settings = await BotSettingsRepository(session).get()
        custom_welcome = settings.welcome_message

    lang = customer.language
    if is_new and customer.referred_by_id:
        await discount_service.handle_referral_trigger(tg_user.id, ReferralMode.SIGNUP.value)
        if campaign_service:
            await campaign_service.trigger_bot_referral(tg_user.id)
            await campaign_service.sync_channel_referral_for_invitee(tg_user.id)
    elif campaign_service and customer.referred_by_id:
        await campaign_service.sync_channel_referral_for_invitee(tg_user.id)

    promos_text = await discount_service.build_active_promos_summary(tg_user.id, lang=lang)
    base_welcome = (
        custom_welcome
        if custom_welcome
        else tr(lang, "STORE_WELCOME_DEFAULT", name=customer.full_name)
    )
    full_text = f"{base_welcome}\n\n{promos_text}".strip() if promos_text else base_welcome

    kb = customer_menu_keyboard(is_super_admin=is_admin or is_super_admin, lang=lang)
    await message.answer(text=full_text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "fjoin:check")
async def cb_force_join_check(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    campaign_service: CampaignService | None = None,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    await state.clear()
    async with db_manager.session() as session:
        req_rows = await RequiredChannelRepository(session).list_all(active_only=True)
        chats = [
            {
                "chat_id": r.chat_id,
                "title": r.title,
                "username": r.username,
                "invite_link": r.invite_link,
            }
            for r in req_rows
        ]

    if chats and query.bot:
        missing = await check_user_missing_chats(query.bot, query.from_user.id, chats)
        if missing:
            await safe_edit_message(
                query,
                text=tr(lang, "FORCE_JOIN_PROMPT"),
                reply_markup=force_join_keyboard(missing, lang=lang),
            )
            await query.answer(tr(lang, "FORCE_JOIN_STILL_MISSING"), show_alert=True)
            return

    if campaign_service:
        await campaign_service.trigger_bot_referral(query.from_user.id)
        await campaign_service.sync_channel_referral_for_invitee(query.from_user.id)

    kb = customer_menu_keyboard(is_super_admin=is_admin or is_super_admin, lang=lang)
    await safe_edit_message(
        query,
        text=f"{tr(lang, 'FORCE_JOIN_OK')}\n\n{tr(lang, 'CUSTOMER_MENU_TITLE')}",
        reply_markup=kb,
    )
    await query.answer()


@router.message(Command("lang"))
async def cmd_language_menu(
    message: Message,
    state: FSMContext,
    lang: str = "fa",
    currency: str = "IRT",
):
    await state.clear()
    await message.answer(
        text=tr(lang, "CHOOSE_LANG_PROMPT"),
        reply_markup=language_selector_keyboard(
            current_lang=lang, lang=lang, current_currency=currency
        ),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "cust:lang")
async def cb_language_menu(
    query: CallbackQuery,
    state: FSMContext,
    lang: str = "fa",
    currency: str = "IRT",
):
    await state.clear()
    await safe_edit_message(
        query,
        text=tr(lang, "CHOOSE_LANG_PROMPT"),
        reply_markup=language_selector_keyboard(
            current_lang=lang, lang=lang, current_currency=currency
        ),
    )
    await query.answer()


@router.message(Command("currency"))
async def cmd_currency_menu(
    message: Message,
    state: FSMContext,
    lang: str = "fa",
    currency: str = "IRT",
):
    await state.clear()
    await message.answer(
        text=tr(lang, "CHOOSE_CURRENCY_PROMPT"),
        reply_markup=currency_selector_keyboard(current_currency=currency, lang=lang),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "cust:currency")
async def cb_currency_menu(
    query: CallbackQuery,
    state: FSMContext,
    lang: str = "fa",
    currency: str = "IRT",
):
    await state.clear()
    await safe_edit_message(
        query,
        text=tr(lang, "CHOOSE_CURRENCY_PROMPT"),
        reply_markup=currency_selector_keyboard(current_currency=currency, lang=lang),
    )
    await query.answer()


@router.callback_query(F.data.startswith("set_curr:"))
async def cb_set_currency(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):
    await state.clear()
    chosen = query.data.split(":")[1]
    async with db_manager.session() as session:
        new_curr = await CustomerRepository(session).set_currency(query.from_user.id, chosen)

    label = CURRENCY_LABELS.get(new_curr, new_curr)
    kb = customer_menu_keyboard(is_super_admin=is_admin or is_super_admin, lang=lang)
    await safe_edit_message(
        query,
        text=f"{tr(lang, 'CURRENCY_UPDATED', label=label)}\n\n{tr(lang, 'CUSTOMER_MENU_TITLE')}",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("set_lang:"))
async def cb_set_language(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    is_super_admin: bool = False,
    is_admin: bool = False,
):
    await state.clear()
    chosen = query.data.split(":")[1]
    async with db_manager.session() as session:
        cust_repo = CustomerRepository(session)
        new_lang = await cust_repo.set_language(query.from_user.id, chosen)
        if new_lang == "de":
            await cust_repo.set_currency(query.from_user.id, "EUR")
        elif new_lang == "fa":
            await cust_repo.set_currency(query.from_user.id, "IRT")

    if query.bot:
        try:
            await query.bot.set_my_commands(
                localized_commands(new_lang, is_admin=is_admin or is_super_admin),
                scope=BotCommandScopeChat(chat_id=query.from_user.id),
            )
        except Exception:
            pass

    kb = customer_menu_keyboard(is_super_admin=is_admin or is_super_admin, lang=new_lang)
    await safe_edit_message(
        query,
        text=f"{tr(new_lang, 'LANGUAGE_UPDATED')}\n\n{tr(new_lang, 'CUSTOMER_MENU_TITLE')}",
        reply_markup=kb,
    )
    await query.answer()


@router.message(Command("admin"))
async def cmd_admin_panel(
    message: Message,
    state: FSMContext,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):

    if not (is_admin or is_super_admin):
        await message.answer(tr(lang, "ACCESS_DENIED"))
        return
    await state.clear()
    await message.answer(
        text=tr(lang, "ADMIN_PANEL_TITLE"),
        reply_markup=store_admin_dashboard_keyboard(is_super_admin=is_super_admin, lang=lang),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "nav:menu")
async def cb_nav_menu(
    query: CallbackQuery,
    state: FSMContext,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):

    await state.clear()
    kb = customer_menu_keyboard(is_super_admin=is_admin or is_super_admin, lang=lang)
    await safe_edit_message(query, text=tr(lang, "CUSTOMER_MENU_TITLE"), reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "nav:cancel")
async def cb_nav_cancel(
    query: CallbackQuery,
    state: FSMContext,
    is_super_admin: bool = False,
    is_admin: bool = False,
    lang: str = "fa",
):

    await state.clear()
    kb = customer_menu_keyboard(is_super_admin=is_admin or is_super_admin, lang=lang)
    await safe_edit_message(
        query,
        text=f"{tr(lang, 'ACTION_CANCELLED')}\n\n{tr(lang, 'CUSTOMER_MENU_TITLE')}",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data == "noop")
async def cb_noop(query: CallbackQuery):

    await query.answer()
