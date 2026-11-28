import re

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

from bot.db.models import Admin
from bot.db.repository import InboundMapRepository
from bot.db.session import DatabaseManager
from bot.handlers.middlewares import safe_edit_message
from bot.panel.exceptions import PanelUnavailable
from bot.services.users import UserService
from bot.ui import texts_fa
from bot.ui.keyboards import (
    cancel_keyboard,
    choose_section_keyboard,
    confirm_keyboard,
    quick_duration_keyboard,
    quick_volume_keyboard,
)
from bot.ui.qr import generate_qr_png_bytes

router = Router(name="create_user_router")

USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9_]{3,32}$")


class CreateUserSG(StatesGroup):
    choose_section = State()
    enter_name = State()
    choose_volume = State()
    waiting_custom_volume = State()
    choose_duration = State()
    waiting_custom_duration = State()
    confirm = State()


@router.callback_query(F.data == "nav:create_user")
async def start_create_user(
    query: CallbackQuery,
    state: FSMContext,
):

    await state.clear()
    await state.set_state(CreateUserSG.choose_section)
    kb = choose_section_keyboard()
    await safe_edit_message(query, text=texts_fa.CREATE_CHOOSE_SECTION, reply_markup=kb)
    await query.answer()


@router.callback_query(CreateUserSG.choose_section, F.data.startswith("create_sec:"))
async def section_chosen(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
    is_super_admin: bool = False,
):

    section = query.data.split(":")[-1]

    async with db_manager.session() as session:
        map_repo = InboundMapRepository(session)
        inbounds = await map_repo.get_inbound_ids_for_section(section)

    section_fa = "تانل" if section == "tunnel" else "عادی"
    if not inbounds:
        msg = (
            texts_fa.SECTION_NOT_CONFIGURED_SUPER.format(section=section_fa)
            if is_super_admin
            else texts_fa.SECTION_NOT_CONFIGURED_ADMIN.format(section=section_fa)
        )
        await query.answer(msg, show_alert=True)
        return

    await state.update_data(section=section, section_fa=section_fa)
    await state.set_state(CreateUserSG.enter_name)

    kb = cancel_keyboard()
    await safe_edit_message(query, text=texts_fa.CREATE_ENTER_NAME, reply_markup=kb)
    await query.answer()


@router.message(CreateUserSG.enter_name)
async def username_entered(
    message: Message,
    state: FSMContext,
    user_service: UserService,
):

    name = (message.text or "").strip()

    if not USERNAME_REGEX.match(name):
        await message.answer(
            text=texts_fa.INVALID_USERNAME_FORMAT,
            reply_markup=cancel_keyboard(),
            parse_mode="HTML",
        )
        return

    async with user_service.db_manager.session() as session:
        from bot.db.models import UserStatus
        from bot.db.repository import UserRepository

        user_repo = UserRepository(session)
        existing = await user_repo.get_by_name(name)
        if existing and existing.status != UserStatus.DELETED.value:
            await message.answer(
                text=texts_fa.USERNAME_ALREADY_EXISTS,
                reply_markup=cancel_keyboard(),
            )
            return

    await state.update_data(name=name)
    await state.set_state(CreateUserSG.choose_volume)

    kb = quick_volume_keyboard()
    await message.answer(text=texts_fa.CREATE_CHOOSE_VOLUME, reply_markup=kb)


@router.callback_query(CreateUserSG.choose_volume, F.data.startswith("vol:"))
async def volume_chosen(query: CallbackQuery, state: FSMContext):

    val = query.data.split(":")[-1]
    if val == "custom":
        await state.set_state(CreateUserSG.waiting_custom_volume)
        await safe_edit_message(
            query,
            text="لطفاً حجم مورد نظر را به گیگابایت وارد کنید (مثال: 15 یا 25.5):",
            reply_markup=cancel_keyboard(),
        )
        await query.answer()
        return

    volume_gb = float(val)
    await state.update_data(volume_gb=volume_gb)
    await state.set_state(CreateUserSG.choose_duration)

    kb = quick_duration_keyboard()
    await safe_edit_message(query, text=texts_fa.CREATE_CHOOSE_DURATION, reply_markup=kb)
    await query.answer()


@router.message(CreateUserSG.waiting_custom_volume)
async def custom_volume_entered(message: Message, state: FSMContext):

    raw = (message.text or "").strip()
    try:
        val = float(raw)
    except ValueError:
        await message.answer(texts_fa.INVALID_NUMBER_POSITIVE, reply_markup=cancel_keyboard())
        return

    if val == 0:
        await message.answer(texts_fa.INVALID_VOLUME_ZERO, reply_markup=cancel_keyboard())
        return
    if val < 0:
        await message.answer(texts_fa.INVALID_NUMBER_POSITIVE, reply_markup=cancel_keyboard())
        return

    await state.update_data(volume_gb=val)
    await state.set_state(CreateUserSG.choose_duration)

    kb = quick_duration_keyboard()
    await message.answer(text=texts_fa.CREATE_CHOOSE_DURATION, reply_markup=kb)


@router.callback_query(CreateUserSG.choose_duration, F.data.startswith("dur:"))
async def duration_chosen(query: CallbackQuery, state: FSMContext):

    val = query.data.split(":")[-1]
    if val == "custom":
        await state.set_state(CreateUserSG.waiting_custom_duration)
        await safe_edit_message(
            query,
            text="لطفاً مدت زمان اعتبار را به روز وارد کنید (مثال: 45 یا 120):",
            reply_markup=cancel_keyboard(),
        )
        await query.answer()
        return

    duration_days = int(val)
    await state.update_data(duration_days=duration_days)
    await show_create_summary(query, state)
    await query.answer()


@router.message(CreateUserSG.waiting_custom_duration)
async def custom_duration_entered(message: Message, state: FSMContext):

    raw = (message.text or "").strip()
    try:
        val = int(raw)
    except ValueError:
        await message.answer(texts_fa.INVALID_INTEGER_POSITIVE, reply_markup=cancel_keyboard())
        return

    if val == 0:
        await message.answer(texts_fa.INVALID_DURATION_ZERO, reply_markup=cancel_keyboard())
        return
    if val < 0:
        await message.answer(texts_fa.INVALID_INTEGER_POSITIVE, reply_markup=cancel_keyboard())
        return

    await state.update_data(duration_days=val)
    await show_create_summary(message, state)


async def show_create_summary(event: Message | CallbackQuery, state: FSMContext):

    data = await state.get_data()
    await state.set_state(CreateUserSG.confirm)

    card_text = texts_fa.CREATE_SUMMARY_CARD.format(
        section_fa=data["section_fa"],
        name=data["name"],
        volume_gb=data["volume_gb"],
        duration_days=data["duration_days"],
    )
    kb = confirm_keyboard(confirm_data="create_confirm:yes")
    await safe_edit_message(event, text=card_text, reply_markup=kb)


@router.callback_query(CreateUserSG.confirm, F.data == "create_confirm:yes")
async def execute_create_user(
    query: CallbackQuery,
    state: FSMContext,
    user_service: UserService,
    admin: Admin,
):

    data = await state.get_data()
    await state.clear()

    await safe_edit_message(query, text=texts_fa.PROCESSING_PANEL)

    try:
        user, config_links, sub_url = await user_service.create_user(
            name=data["name"],
            section=data["section"],
            volume_gb=data["volume_gb"],
            duration_days=data["duration_days"],
            owner_admin_id=admin.telegram_id,
        )
    except PanelUnavailable:
        await safe_edit_message(
            query,
            text=texts_fa.PANEL_COMMUNICATION_ERROR,
            reply_markup=cancel_keyboard(),
        )
        return
    except Exception as e:
        await safe_edit_message(
            query,
            text=f"❌ خطا در ساخت کاربر: {e}",
            reply_markup=cancel_keyboard(),
        )
        return

    result_text = texts_fa.USER_CREATED_SUCCESS.format(
        name=user.name,
        volume_gb=data["volume_gb"],
        duration_days=data["duration_days"],
        sub_link=sub_url,
    )
    action_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=texts_fa.BTN_MANAGE_THIS_USER, callback_data=f"user_view:{user.id}"
                )
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu")],
        ]
    )
    await safe_edit_message(query, text=result_text, reply_markup=action_kb)

    for idx, link in enumerate(config_links, start=1):
        proto = link.split("://")[0].upper() if "://" in link else "PROXY"
        msg = f"<b>{texts_fa.CONFIG_ITEM_TITLE.format(index=idx, protocol=proto)}</b>\n<code>{link}</code>"
        await query.message.answer(msg, parse_mode="HTML")

    try:
        qr_bytes = generate_qr_png_bytes(sub_url)
        photo = BufferedInputFile(qr_bytes, filename=f"{user.name}_qr.png")
        await query.message.answer_photo(
            photo=photo,
            caption=f"📱 بارکد (QR Code) اشتراک کاربر <code>{user.name}</code>",
            parse_mode="HTML",
        )
    except Exception:
        pass
