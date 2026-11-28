from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from bot.db.models import Admin
from bot.db.repository import UserRepository
from bot.handlers.middlewares import safe_edit_message
from bot.services.users import UserService
from bot.ui import texts_fa
from bot.ui.formatters import (
    format_bytes,
    format_jalali_date,
    format_progress_bar,
    format_remaining_time,
)
from bot.ui.keyboards import (
    back_home_keyboard,
    cancel_keyboard,
    confirm_keyboard,
    user_card_keyboard,
    users_list_keyboard,
)
from bot.ui.qr import generate_qr_png_bytes

router = Router(name="users_router")


class UserMgmtSG(StatesGroup):
    waiting_search = State()
    waiting_change_vol = State()
    waiting_change_time = State()
    waiting_add_vol = State()
    waiting_add_time = State()


@router.callback_query(F.data.startswith("nav:users_flt:"))
async def list_users_filtered(
    query: CallbackQuery,
    state: FSMContext,
    user_service: UserService,
    admin: Admin,
    is_super_admin: bool = False,
):

    await state.clear()
    parts = query.data.split(":")
    flt = parts[2]
    page = int(parts[3])

    owner_id = None if is_super_admin else admin.telegram_id
    ct_id = None
    is_test_flt = None
    if flt == "test":
        is_test_flt = True
    elif flt.startswith("ct_") and flt[3:].isdigit():
        ct_id = int(flt[3:])

    async with user_service.db_manager.session() as session:
        users, total_count = await UserRepository(session).list_users(
            owner_admin_id=owner_id,
            page=page,
            page_size=8,
            include_deleted=False,
            config_type_id=ct_id,
            is_test_filter=is_test_flt,
        )

    if total_count == 0:
        await safe_edit_message(
            query,
            text=f"{texts_fa.USERS_EMPTY}\n\n{texts_fa.MAIN_MENU_TITLE}",
            reply_markup=back_home_keyboard("adm:users_filter"),
        )
        await query.answer()
        return

    kb = users_list_keyboard(users=users, page=page, total_count=total_count, page_size=8)
    title = texts_fa.USERS_LIST_TITLE.format(page=page, total_pages=max(1, (total_count + 7) // 8))
    await safe_edit_message(query, text=title, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("nav:users:"))
async def list_users(
    query: CallbackQuery,
    state: FSMContext,
    user_service: UserService,
    admin: Admin,
    is_super_admin: bool = False,
):

    await state.clear()
    page = int(query.data.split(":")[-1])

    owner_id = None if is_super_admin else admin.telegram_id
    async with user_service.db_manager.session() as session:
        user_repo = UserRepository(session)
        users, total_count = await user_repo.list_users(
            owner_admin_id=owner_id,
            page=page,
            page_size=8,
            include_deleted=False,
        )

    if total_count == 0:
        await safe_edit_message(
            query,
            text=f"{texts_fa.USERS_EMPTY}\n\n{texts_fa.MAIN_MENU_TITLE}",
            reply_markup=back_home_keyboard(),
        )
        await query.answer()
        return

    kb = users_list_keyboard(users=users, page=page, total_count=total_count, page_size=8)
    title = texts_fa.USERS_LIST_TITLE.format(page=page, total_pages=max(1, (total_count + 7) // 8))
    await safe_edit_message(query, text=title, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "user_search:start")
async def start_user_search(query: CallbackQuery, state: FSMContext):

    await state.set_state(UserMgmtSG.waiting_search)
    await safe_edit_message(
        query,
        text=texts_fa.PROMPT_SEARCH_USER,
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(UserMgmtSG.waiting_search)
async def process_user_search(
    message: Message,
    state: FSMContext,
    user_service: UserService,
    admin: Admin,
    is_super_admin: bool = False,
):

    await state.clear()
    keyword = (message.text or "").strip()

    owner_id = None if is_super_admin else admin.telegram_id
    async with user_service.db_manager.session() as session:
        user_repo = UserRepository(session)
        users, total_count = await user_repo.list_users(
            owner_admin_id=owner_id,
            search=keyword,
            page=1,
            page_size=8,
            include_deleted=False,
        )

    if total_count == 0:
        await message.answer(
            text=f"🔍 هیچ کاربری با عبارت «{keyword}» یافت نشد.",
            reply_markup=back_home_keyboard("nav:users:1"),
        )
        return

    kb = users_list_keyboard(
        users=users, page=1, total_count=total_count, page_size=8, is_search=True
    )
    title = f"🔍 نتایج جستجو برای «{keyword}» ({total_count} مورد):"
    await message.answer(text=title, reply_markup=kb)


@router.callback_query(F.data.startswith("user_view:"))
async def view_user_card(
    query: CallbackQuery,
    user_service: UserService,
    admin: Admin,
    is_super_admin: bool = False,
):

    user_id = int(query.data.split(":")[-1])

    try:
        data = await user_service.get_user_card_data(
            user_id=user_id,
            admin_id=admin.telegram_id,
            is_super_admin=is_super_admin,
        )
    except (ValueError, PermissionError):
        await query.answer(texts_fa.USER_NOT_FOUND, show_alert=True)
        return

    user = data["user"]
    creator_info = (
        texts_fa.CREATOR_LABEL.format(creator=data["creator_name"]) if is_super_admin else ""
    )
    sec_label = (
        user.config_type.name
        if getattr(user, "config_type", None)
        else ("تانل" if user.section == "tunnel" else "عادی")
    )
    if data.get("is_unlimited"):
        total_gb_str = "نامحدود (∞)"
        rem_gb_str = "نامحدود (∞)"
        prog_bar = "♾ نامحدود"
    else:
        total_gb_str = format_bytes(user.total_bytes)
        rem_gb_str = format_bytes(data["remaining_bytes"])
        prog_bar = format_progress_bar(data["used_bytes"], user.total_bytes)

    card_text = texts_fa.USER_CARD_TITLE.format(
        name=user.name,
        status_emoji=data["status_emoji"],
        section_fa=sec_label,
        status_fa=data["status_fa"],
        total_gb=total_gb_str,
        used_gb=format_bytes(data["used_bytes"]),
        remaining_gb=rem_gb_str,
        progress_bar=prog_bar,
        remaining_time=format_remaining_time(user.expiry_at),
        expiry_date=format_jalali_date(user.expiry_at),
        reset_count=user.reset_count,
        created_date=format_jalali_date(user.created_at, include_time=False),
        creator_info=creator_info,
        sub_url=data["sub_url"],
    )

    kb = user_card_keyboard(user)
    await safe_edit_message(query, text=card_text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("uact:delete:"))
async def confirm_delete_user(
    query: CallbackQuery, user_service: UserService, admin: Admin, is_super_admin: bool = False
):
    user_id = int(query.data.split(":")[-1])
    async with user_service.db_manager.session() as session:
        user_repo = UserRepository(session)
        user = await user_repo.get_by_id(user_id)
        if not user:
            await query.answer(texts_fa.USER_NOT_FOUND, show_alert=True)
            return

    card = texts_fa.CONFIRM_DELETE_TITLE.format(name=user.name)
    kb = confirm_keyboard(
        confirm_data=f"uact_do:delete:{user_id}", cancel_data=f"user_view:{user_id}"
    )
    await safe_edit_message(query, text=card, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("uact_do:delete:"))
async def execute_delete_user(
    query: CallbackQuery, user_service: UserService, admin: Admin, is_super_admin: bool = False
):
    user_id = int(query.data.split(":")[-1])
    await safe_edit_message(query, text=texts_fa.PROCESSING_PANEL)

    async with user_service.db_manager.session() as session:
        user = await UserRepository(session).get_by_id(user_id)
        name = user.name if user else "کاربر"

    ok = await user_service.delete_user(user_id, admin.telegram_id, is_super_admin)
    if ok:
        await safe_edit_message(
            query,
            text=texts_fa.USER_DELETED_SUCCESS.format(name=name),
            reply_markup=back_home_keyboard("nav:users:1"),
        )
    else:
        await safe_edit_message(
            query, text=texts_fa.INTERNAL_ERROR, reply_markup=back_home_keyboard("nav:users:1")
        )
    await query.answer()


@router.callback_query(F.data.startswith("uact:reset_vol:"))
async def confirm_reset_vol(query: CallbackQuery, user_service: UserService):
    user_id = int(query.data.split(":")[-1])
    async with user_service.db_manager.session() as session:
        user = await UserRepository(session).get_by_id(user_id)
    if not user:
        await query.answer(texts_fa.USER_NOT_FOUND, show_alert=True)
        return

    text = texts_fa.CONFIRM_RESET_VOL.format(name=user.name)
    kb = confirm_keyboard(
        confirm_data=f"uact_do:reset_vol:{user_id}", cancel_data=f"user_view:{user_id}"
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("uact_do:reset_vol:"))
async def execute_reset_vol(
    query: CallbackQuery, user_service: UserService, admin: Admin, is_super_admin: bool = False
):
    user_id = int(query.data.split(":")[-1])
    await safe_edit_message(query, text=texts_fa.PROCESSING_PANEL)

    ok = await user_service.reset_volume(user_id, admin.telegram_id, is_super_admin)
    if ok:
        query.data = f"user_view:{user_id}"
        await view_user_card(query, user_service, admin, is_super_admin)
        await query.answer(texts_fa.VOL_RESET_SUCCESS.format(name=""), show_alert=True)
    else:
        await query.answer(texts_fa.INTERNAL_ERROR, show_alert=True)


@router.callback_query(F.data.startswith("uact:reset_time:"))
async def confirm_reset_time(query: CallbackQuery, user_service: UserService):
    user_id = int(query.data.split(":")[-1])
    async with user_service.db_manager.session() as session:
        user = await UserRepository(session).get_by_id(user_id)
    if not user:
        await query.answer(texts_fa.USER_NOT_FOUND, show_alert=True)
        return

    text = texts_fa.CONFIRM_RESET_TIME.format(name=user.name, duration_days=user.duration_days)
    kb = confirm_keyboard(
        confirm_data=f"uact_do:reset_time:{user_id}", cancel_data=f"user_view:{user_id}"
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("uact_do:reset_time:"))
async def execute_reset_time(
    query: CallbackQuery, user_service: UserService, admin: Admin, is_super_admin: bool = False
):
    user_id = int(query.data.split(":")[-1])
    await safe_edit_message(query, text=texts_fa.PROCESSING_PANEL)

    ok = await user_service.reset_time(user_id, admin.telegram_id, is_super_admin)
    if ok:
        query.data = f"user_view:{user_id}"
        await view_user_card(query, user_service, admin, is_super_admin)
        await query.answer(texts_fa.TIME_RESET_SUCCESS.format(name=""), show_alert=True)
    else:
        await query.answer(texts_fa.INTERNAL_ERROR, show_alert=True)


@router.callback_query(F.data.startswith("uact:change_vol:"))
async def prompt_change_vol(query: CallbackQuery, state: FSMContext, user_service: UserService):
    user_id = int(query.data.split(":")[-1])
    async with user_service.db_manager.session() as session:
        user = await UserRepository(session).get_by_id(user_id)
    if not user:
        await query.answer(texts_fa.USER_NOT_FOUND, show_alert=True)
        return

    await state.set_state(UserMgmtSG.waiting_change_vol)
    await state.update_data(target_user_id=user_id)
    await safe_edit_message(
        query,
        text=texts_fa.ENTER_NEW_VOLUME.format(name=user.name),
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(UserMgmtSG.waiting_change_vol)
async def execute_change_vol(
    message: Message,
    state: FSMContext,
    user_service: UserService,
    admin: Admin,
    is_super_admin: bool = False,
):
    raw = (message.text or "").strip()
    try:
        val = float(raw)
    except ValueError:
        await message.answer(texts_fa.INVALID_NUMBER_POSITIVE, reply_markup=cancel_keyboard())
        return

    if val <= 0:
        await message.answer(texts_fa.INVALID_VOLUME_ZERO, reply_markup=cancel_keyboard())
        return

    data = await state.get_data()
    await state.clear()
    user_id = data["target_user_id"]

    ok = await user_service.change_volume(user_id, val, admin.telegram_id, is_super_admin)
    if ok:
        await message.answer(
            text=texts_fa.VOL_CHANGE_SUCCESS.format(name="", new_gb=val),
            reply_markup=back_home_keyboard(f"user_view:{user_id}"),
        )
    else:
        await message.answer(texts_fa.INTERNAL_ERROR, reply_markup=back_home_keyboard())


@router.callback_query(F.data.startswith("uact:change_time:"))
async def prompt_change_time(query: CallbackQuery, state: FSMContext, user_service: UserService):
    user_id = int(query.data.split(":")[-1])
    async with user_service.db_manager.session() as session:
        user = await UserRepository(session).get_by_id(user_id)
    if not user:
        await query.answer(texts_fa.USER_NOT_FOUND, show_alert=True)
        return

    await state.set_state(UserMgmtSG.waiting_change_time)
    await state.update_data(target_user_id=user_id)
    await safe_edit_message(
        query,
        text=texts_fa.ENTER_NEW_DURATION.format(name=user.name),
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(UserMgmtSG.waiting_change_time)
async def execute_change_time(
    message: Message,
    state: FSMContext,
    user_service: UserService,
    admin: Admin,
    is_super_admin: bool = False,
):
    raw = (message.text or "").strip()
    try:
        val = int(raw)
    except ValueError:
        await message.answer(texts_fa.INVALID_INTEGER_POSITIVE, reply_markup=cancel_keyboard())
        return

    if val <= 0:
        await message.answer(texts_fa.INVALID_DURATION_ZERO, reply_markup=cancel_keyboard())
        return

    data = await state.get_data()
    await state.clear()
    user_id = data["target_user_id"]

    ok = await user_service.change_time(user_id, val, admin.telegram_id, is_super_admin)
    if ok:
        await message.answer(
            text=texts_fa.TIME_CHANGE_SUCCESS.format(name="", new_days=val),
            reply_markup=back_home_keyboard(f"user_view:{user_id}"),
        )
    else:
        await message.answer(texts_fa.INTERNAL_ERROR, reply_markup=back_home_keyboard())


@router.callback_query(F.data.startswith("uact:disable:"))
@router.callback_query(F.data.startswith("uact:enable:"))
async def execute_toggle_enable(
    query: CallbackQuery, user_service: UserService, admin: Admin, is_super_admin: bool = False
):
    action, user_id_str = query.data.split(":")[1], query.data.split(":")[2]
    user_id = int(user_id_str)
    enable = action == "enable"

    await safe_edit_message(query, text=texts_fa.PROCESSING_PANEL)
    ok = await user_service.toggle_enable(user_id, enable, admin.telegram_id, is_super_admin)
    if ok:
        query.data = f"user_view:{user_id}"
        await view_user_card(query, user_service, admin, is_super_admin)
        msg = (
            texts_fa.USER_ENABLED_SUCCESS.format(name="")
            if enable
            else texts_fa.USER_DISABLED_SUCCESS.format(name="")
        )
        await query.answer(msg, show_alert=True)
    else:
        await query.answer(texts_fa.INTERNAL_ERROR, show_alert=True)


@router.callback_query(F.data.startswith("uact:resend:"))
async def execute_resend_configs(
    query: CallbackQuery, user_service: UserService, admin: Admin, is_super_admin: bool = False
):
    user_id = int(query.data.split(":")[-1])
    try:
        configs, sub_url = await user_service.get_user_configs(
            user_id, admin.telegram_id, is_super_admin
        )
    except (ValueError, PermissionError):
        await query.answer(texts_fa.USER_NOT_FOUND, show_alert=True)
        return

    await query.message.answer(
        text=f"🔗 <b>لینک اشتراک:</b>\n<code>{sub_url}</code>",
        parse_mode="HTML",
    )

    for idx, link in enumerate(configs, start=1):
        proto = link.split("://")[0].upper() if "://" in link else "PROXY"
        msg = f"<b>{texts_fa.CONFIG_ITEM_TITLE.format(index=idx, protocol=proto)}</b>\n<code>{link}</code>"
        await query.message.answer(msg, parse_mode="HTML")

    try:
        qr_bytes = generate_qr_png_bytes(sub_url)
        photo = BufferedInputFile(qr_bytes, filename="sub_qr.png")
        await query.message.answer_photo(photo=photo, caption="📱 بارکد (QR Code) اشتراک")
    except Exception:
        pass

    await query.answer("کانفیگ‌ها ارسال شدند.")


@router.callback_query(F.data.startswith("uact:add_vol:"))
async def prompt_add_vol(query: CallbackQuery, state: FSMContext, user_service: UserService):
    user_id = int(query.data.split(":")[-1])
    async with user_service.db_manager.session() as session:
        user = await UserRepository(session).get_by_id(user_id)
    if not user:
        await query.answer(texts_fa.USER_NOT_FOUND, show_alert=True)
        return
    if user.total_bytes == 0:
        await query.answer("⚠️ این کاربر حجم نامحدود دارد.", show_alert=True)
        return

    await state.set_state(UserMgmtSG.waiting_add_vol)
    await state.update_data(target_user_id=user_id)
    await safe_edit_message(
        query,
        text=f"➕ لطفاً مقدار حجمی که می‌خواهید به کاربر <code>{user.name}</code> اضافه شود (به GB) وارد کنید:",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(UserMgmtSG.waiting_add_vol)
async def execute_add_vol(
    message: Message,
    state: FSMContext,
    user_service: UserService,
    admin: Admin,
    is_super_admin: bool = False,
):
    raw = (message.text or "").strip()
    try:
        val = float(raw)
    except ValueError:
        await message.answer(texts_fa.INVALID_NUMBER_POSITIVE, reply_markup=cancel_keyboard())
        return
    if val <= 0:
        await message.answer(texts_fa.INVALID_VOLUME_ZERO, reply_markup=cancel_keyboard())
        return

    data = await state.get_data()
    await state.clear()
    user_id = data["target_user_id"]
    ok = await user_service.add_volume(user_id, val, admin.telegram_id, is_super_admin)
    if ok:
        await message.answer(
            text=f"✅ مقدار <b>{val:g} GB</b> با موفقیت به حجم کاربر اضافه شد.",
            reply_markup=back_home_keyboard(f"user_view:{user_id}"),
        )
    else:
        await message.answer(texts_fa.INTERNAL_ERROR, reply_markup=back_home_keyboard())


@router.callback_query(F.data.startswith("uact:add_time:"))
async def prompt_add_time(query: CallbackQuery, state: FSMContext, user_service: UserService):
    user_id = int(query.data.split(":")[-1])
    async with user_service.db_manager.session() as session:
        user = await UserRepository(session).get_by_id(user_id)
    if not user:
        await query.answer(texts_fa.USER_NOT_FOUND, show_alert=True)
        return

    await state.set_state(UserMgmtSG.waiting_add_time)
    await state.update_data(target_user_id=user_id)
    await safe_edit_message(
        query,
        text=f"➕ لطفاً تعداد روزی که می‌خواهید به زمان کاربر <code>{user.name}</code> اضافه شود وارد کنید:",
        reply_markup=cancel_keyboard(),
    )
    await query.answer()


@router.message(UserMgmtSG.waiting_add_time)
async def execute_add_time(
    message: Message,
    state: FSMContext,
    user_service: UserService,
    admin: Admin,
    is_super_admin: bool = False,
):
    raw = (message.text or "").strip()
    try:
        val = int(raw)
    except ValueError:
        await message.answer(texts_fa.INVALID_INTEGER_POSITIVE, reply_markup=cancel_keyboard())
        return
    if val <= 0:
        await message.answer(texts_fa.INVALID_DURATION_ZERO, reply_markup=cancel_keyboard())
        return

    data = await state.get_data()
    await state.clear()
    user_id = data["target_user_id"]
    ok = await user_service.add_time(user_id, val, admin.telegram_id, is_super_admin)
    if ok:
        await message.answer(
            text=f"✅ مقدار <b>{val} روز</b> به زمان اعتبار کاربر اضافه شد.",
            reply_markup=back_home_keyboard(f"user_view:{user_id}"),
        )
    else:
        await message.answer(texts_fa.INTERNAL_ERROR, reply_markup=back_home_keyboard())
