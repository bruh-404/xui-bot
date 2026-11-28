from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.db.models import ReferralMode
from bot.db.session import DatabaseManager
from bot.db.store_repository import BotSettingsRepository, CustomerRepository
from bot.handlers.middlewares import safe_edit_message
from bot.services.discounts import DiscountService
from bot.ui import texts_fa
from bot.ui.keyboards import customer_menu_keyboard, store_admin_dashboard_keyboard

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
    is_super_admin: bool = False,
    is_admin: bool = False,
):

    await state.clear()
    tg_user = message.from_user
    if not tg_user:
        return

    referred_by_id = _extract_referrer_id(message.text)

    async with db_manager.session() as session:
        cust_repo = CustomerRepository(session)
        customer, is_new = await cust_repo.upsert_on_start(
            telegram_id=tg_user.id,
            username=tg_user.username,
            full_name=tg_user.full_name or str(tg_user.id),
            referred_by_id=referred_by_id,
        )
        settings = await BotSettingsRepository(session).get()
        custom_welcome = settings.welcome_message

    if is_new and customer.referred_by_id:
        await discount_service.handle_referral_trigger(tg_user.id, ReferralMode.SIGNUP.value)

    promos_text = await discount_service.build_active_promos_summary(tg_user.id)
    base_welcome = (
        custom_welcome
        if custom_welcome
        else texts_fa.STORE_WELCOME_DEFAULT.format(name=customer.full_name)
    )
    full_text = f"{base_welcome}\n\n{promos_text}".strip() if promos_text else base_welcome

    kb = customer_menu_keyboard(is_super_admin=is_admin or is_super_admin)
    await message.answer(text=full_text, reply_markup=kb, parse_mode="HTML")


@router.message(Command("admin"))
async def cmd_admin_panel(
    message: Message,
    state: FSMContext,
    is_super_admin: bool = False,
    is_admin: bool = False,
):

    if not (is_admin or is_super_admin):
        await message.answer(texts_fa.ACCESS_DENIED)
        return
    await state.clear()
    await message.answer(
        text=texts_fa.ADMIN_PANEL_TITLE,
        reply_markup=store_admin_dashboard_keyboard(is_super_admin=is_super_admin),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "nav:menu")
async def cb_nav_menu(
    query: CallbackQuery,
    state: FSMContext,
    is_super_admin: bool = False,
    is_admin: bool = False,
):

    await state.clear()
    kb = customer_menu_keyboard(is_super_admin=is_admin or is_super_admin)
    await safe_edit_message(query, text=texts_fa.CUSTOMER_MENU_TITLE, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "nav:cancel")
async def cb_nav_cancel(
    query: CallbackQuery,
    state: FSMContext,
    is_super_admin: bool = False,
    is_admin: bool = False,
):

    await state.clear()
    kb = customer_menu_keyboard(is_super_admin=is_admin or is_super_admin)
    await safe_edit_message(
        query,
        text=f"{texts_fa.ACTION_CANCELLED}\n\n{texts_fa.CUSTOMER_MENU_TITLE}",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data == "noop")
async def cb_noop(query: CallbackQuery):

    await query.answer()
