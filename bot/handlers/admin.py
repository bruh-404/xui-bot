import asyncio
import logging
import os
import time
from datetime import datetime, timezone

import psutil
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, CallbackQuery, FSInputFile, Message

from bot.db.models import Admin, SectionType
from bot.db.repository import (
    AdminRepository,
    AuditLogRepository,
    InboundMapRepository,
)
from bot.db.session import DatabaseManager
from bot.handlers.middlewares import safe_edit_message
from bot.panel.client import PanelClient
from bot.services.billing import BillingService
from bot.ui import texts_fa
from bot.ui.formatters import (
    format_bytes,
    format_date_localized,
    to_persian_digits,
)
from bot.ui.i18n import tr
from bot.ui.keyboards import (
    admins_list_keyboard,
    archived_periods_keyboard,
    confirm_close_period_keyboard,
    inbound_map_keyboard,
    reset_billing_keyboard,
    server_status_keyboard,
    store_admin_dashboard_keyboard,
)

logger = logging.getLogger(__name__)

router = Router(name="admin_panel")


class AdminMgmtStates(StatesGroup):
    waiting_for_admin_input = State()


@router.callback_query(F.data.in_({"nav:admin", "nav:admin_panel"}))
async def handle_admin_panel(
    callback: CallbackQuery,
    is_super_admin: bool,
    state: FSMContext,
    is_admin: bool = False,
    lang: str = "fa",
) -> None:

    if not (is_admin or is_super_admin):
        await callback.answer(tr(lang, "ACCESS_DENIED"), show_alert=True)
        return

    await state.clear()
    await safe_edit_message(
        callback,
        tr(lang, "ADMIN_PANEL_TITLE"),
        reply_markup=store_admin_dashboard_keyboard(is_super_admin=is_super_admin, lang=lang),
    )


@router.callback_query(F.data == "adm:inbounds")
async def handle_inbounds_list(
    callback: CallbackQuery,
    is_super_admin: bool,
    panel_client: PanelClient,
    db_manager: DatabaseManager,
) -> None:

    if not is_super_admin:
        await callback.answer(texts_fa.ACCESS_DENIED, show_alert=True)
        return

    try:
        adapter = await panel_client.get_adapter()
        inbounds = await adapter.list_inbounds()
    except Exception as e:
        logger.warning("Error fetching inbounds from panel: %s", e)
        await callback.answer(texts_fa.PANEL_COMMUNICATION_ERROR, show_alert=True)
        return

    async with db_manager.session() as session:
        map_repo = InboundMapRepository(session)
        mapping = await map_repo.get_all_map()

    await safe_edit_message(
        callback,
        texts_fa.INBOUND_MAP_TITLE,
        reply_markup=inbound_map_keyboard(inbounds, mapping),
    )


@router.callback_query(F.data.startswith("adm:map_toggle:"))
async def handle_map_toggle(
    callback: CallbackQuery,
    is_super_admin: bool,
    panel_client: PanelClient,
    db_manager: DatabaseManager,
    admin: Admin,
) -> None:

    if not is_super_admin:
        await callback.answer(texts_fa.ACCESS_DENIED, show_alert=True)
        return

    inbound_id = int(callback.data.split(":")[2])

    async with db_manager.session() as session:
        map_repo = InboundMapRepository(session)
        audit_repo = AuditLogRepository(session)

        mapping = await map_repo.get_all_map()
        current_sec = mapping.get(inbound_id)

        if current_sec is None:
            next_sec = SectionType.TUNNEL.value
        elif current_sec == SectionType.TUNNEL.value:
            next_sec = SectionType.NORMAL.value
        else:
            next_sec = None

        await map_repo.set_section(inbound_id, next_sec)
        await audit_repo.log(
            admin_id=admin.telegram_id,
            action="CHANGE_INBOUND_MAP",
            target=str(inbound_id),
            details=f"From {current_sec} to {next_sec}",
        )

        mapping = await map_repo.get_all_map()

    adapter = await panel_client.get_adapter()
    inbounds = await adapter.list_inbounds()

    await safe_edit_message(
        callback,
        texts_fa.INBOUND_MAP_TITLE,
        reply_markup=inbound_map_keyboard(inbounds, mapping),
    )


@router.callback_query(F.data.startswith("adm:admins:"))
async def handle_admins_list(
    callback: CallbackQuery,
    is_super_admin: bool,
    db_manager: DatabaseManager,
    admin: Admin,
    lang: str = "fa",
) -> None:

    if not is_super_admin:
        await callback.answer(tr(lang, "ACCESS_DENIED"), show_alert=True)
        return

    page = int(callback.data.split(":")[2])
    page_size = 6

    async with db_manager.session() as session:
        admin_repo = AdminRepository(session)
        all_admins = await admin_repo.list_all()

    total_pages = max(1, (len(all_admins) + page_size - 1) // page_size)
    page = max(1, min(page, total_pages))

    start = (page - 1) * page_size
    page_admins = all_admins[start : start + page_size]

    await safe_edit_message(
        callback,
        tr(lang, "ADMINS_LIST_TITLE"),
        reply_markup=admins_list_keyboard(
            page_admins,
            super_admin_id=admin.telegram_id,
            page=page,
            total_pages=total_pages,
            lang=lang,
        ),
    )


@router.callback_query(F.data.startswith("adm:adm_toggle:"))
async def handle_admin_toggle(
    callback: CallbackQuery,
    is_super_admin: bool,
    db_manager: DatabaseManager,
    admin: Admin,
    lang: str = "fa",
) -> None:

    if not is_super_admin:
        await callback.answer(tr(lang, "ACCESS_DENIED"), show_alert=True)
        return

    parts = callback.data.split(":")
    target_id = int(parts[2])
    page = int(parts[3])

    if target_id == admin.telegram_id:
        await callback.answer(tr(lang, "CANNOT_REMOVE_SUPER"), show_alert=True)
        return

    async with db_manager.session() as session:
        admin_repo = AdminRepository(session)
        audit_repo = AuditLogRepository(session)

        target = await admin_repo.get_by_id(target_id)
        if target:
            new_active = not target.is_active
            await admin_repo.set_active(target_id, new_active)
            await audit_repo.log(
                admin_id=admin.telegram_id,
                action="TOGGLE_ADMIN_ACTIVE",
                target=str(target_id),
                details=f"Active set to {new_active}",
            )
            await callback.answer(tr(lang, "ADMIN_STATUS_CHANGED"), show_alert=False)

    async with db_manager.session() as session:
        admin_repo = AdminRepository(session)
        all_admins = await admin_repo.list_all()

    page_size = 6
    total_pages = max(1, (len(all_admins) + page_size - 1) // page_size)
    page = max(1, min(page, total_pages))
    start = (page - 1) * page_size
    page_admins = all_admins[start : start + page_size]

    await safe_edit_message(
        callback,
        tr(lang, "ADMINS_LIST_TITLE"),
        reply_markup=admins_list_keyboard(
            page_admins,
            super_admin_id=admin.telegram_id,
            page=page,
            total_pages=total_pages,
            lang=lang,
        ),
    )


@router.callback_query(F.data.startswith("adm:adm_del:"))
async def handle_admin_delete(
    callback: CallbackQuery,
    is_super_admin: bool,
    db_manager: DatabaseManager,
    admin: Admin,
    lang: str = "fa",
) -> None:

    if not is_super_admin:
        await callback.answer(tr(lang, "ACCESS_DENIED"), show_alert=True)
        return

    parts = callback.data.split(":")
    target_id = int(parts[2])
    page = int(parts[3]) if len(parts) > 3 else 1

    if target_id == admin.telegram_id:
        await callback.answer(tr(lang, "CANNOT_REMOVE_SUPER"), show_alert=True)
        return

    async with db_manager.session() as session:
        admin_repo = AdminRepository(session)
        audit_repo = AuditLogRepository(session)

        await admin_repo.delete_admin(target_id, transfer_to_id=admin.telegram_id)
        await audit_repo.log(
            admin_id=admin.telegram_id,
            action="DELETE_ADMIN",
            target=str(target_id),
            details="Transferred all users to super admin",
        )

    await callback.answer(tr(lang, "ADMIN_DELETED_SUCCESS"), show_alert=True)

    async with db_manager.session() as session:
        admin_repo = AdminRepository(session)
        all_admins = await admin_repo.list_all()

    page_size = 6
    total_pages = max(1, (len(all_admins) + page_size - 1) // page_size)
    page = max(1, min(page, total_pages))
    start = (page - 1) * page_size
    page_admins = all_admins[start : start + page_size]

    await safe_edit_message(
        callback,
        tr(lang, "ADMINS_LIST_TITLE"),
        reply_markup=admins_list_keyboard(
            page_admins,
            super_admin_id=admin.telegram_id,
            page=page,
            total_pages=total_pages,
            lang=lang,
        ),
    )


@router.callback_query(F.data == "adm:add_admin")
async def handle_add_admin_prompt(
    callback: CallbackQuery,
    is_super_admin: bool,
    state: FSMContext,
) -> None:

    if not is_super_admin:
        await callback.answer(texts_fa.ACCESS_DENIED, show_alert=True)
        return

    await state.set_state(AdminMgmtStates.waiting_for_admin_input)
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    cancel_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:admins:1")]
        ]
    )
    await safe_edit_message(
        callback,
        "👤 <b>افزودن ادمین جدید</b>\n\n"
        "یکی از موارد زیر را ارسال کنید:\n"
        "• آیدی عددی تلگرام کاربر (مثلاً <code>123456789</code>)\n"
        "• نام کاربری تلگرام کاربر (مثلاً <code>@username</code>، در صورت استارت ربات)\n"
        "• یا یک پیام از آن کاربر به ربات فوروارد کنید:",
        reply_markup=cancel_kb,
    )


@router.message(AdminMgmtStates.waiting_for_admin_input)
async def process_add_admin_input(
    message: Message,
    is_super_admin: bool,
    state: FSMContext,
    db_manager: DatabaseManager,
    admin: Admin,
) -> None:

    if not is_super_admin:
        await message.answer(texts_fa.ACCESS_DENIED)
        await state.clear()
        return

    from bot.db.store_repository import CustomerRepository

    target_id: int | None = None
    target_name: str | None = None

    if message.forward_from:
        target_id = message.forward_from.id
        target_name = message.forward_from.full_name or message.forward_from.username
    elif message.text:
        text_clean = message.text.strip().translate(
            str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
        )
        if text_clean.isdigit():
            target_id = int(text_clean)
            async with db_manager.session() as session:
                cust = await CustomerRepository(session).get_by_id(target_id)
            target_name = cust.full_name if cust else f"Admin_{target_id}"
        elif text_clean.startswith("@") or text_clean.replace("_", "").isalnum():
            async with db_manager.session() as session:
                cust = await CustomerRepository(session).get_by_username(text_clean)
            if cust:
                target_id = cust.telegram_id
                target_name = cust.full_name or cust.username

    if not target_id or target_id <= 0:
        await message.answer(
            "❌ کاربر یافت نشد یا شناسه نامعتبر است. آیدی عددی تلگرام یا @username کاربر را ارسال کنید (کاربر در صورت جستجو با نام کاربری باید قبلاً ربات را استارت کرده باشد):"
        )
        return

    if target_id == admin.telegram_id:
        await message.answer("⚠️ شما هم‌اکنون مدیر اصلی ربات هستید.")
        return

    async with db_manager.session() as session:
        admin_repo = AdminRepository(session)
        audit_repo = AuditLogRepository(session)

        await admin_repo.add_admin(
            telegram_id=target_id,
            display_name=target_name,
            created_by=admin.telegram_id,
        )
        await audit_repo.log(
            admin_id=admin.telegram_id,
            action="ADD_ADMIN",
            target=str(target_id),
            details=f"Added by super admin {admin.telegram_id}",
        )
        all_admins = await admin_repo.list_all()

    await state.clear()
    await message.answer(
        texts_fa.ADMIN_ADDED_SUCCESS.format(id=target_id),
        reply_markup=admins_list_keyboard(
            all_admins[:6],
            super_admin_id=admin.telegram_id,
            page=1,
            total_pages=max(1, (len(all_admins) + 5) // 6),
        ),
    )


@router.callback_query(F.data == "adm:reset_billing")
async def handle_reset_billing_menu(
    callback: CallbackQuery,
    is_super_admin: bool,
) -> None:

    if not is_super_admin:
        await callback.answer(texts_fa.ACCESS_DENIED, show_alert=True)
        return

    await safe_edit_message(
        callback,
        texts_fa.RESET_BILLING_CHOOSE_SECTION,
        reply_markup=reset_billing_keyboard(),
    )


@router.callback_query(F.data.startswith("adm:close_sec:"))
async def handle_close_sec_confirm_prompt(
    callback: CallbackQuery,
    is_super_admin: bool,
    billing_service: BillingService,
    admin: Admin,
) -> None:

    if not is_super_admin:
        await callback.answer(texts_fa.ACCESS_DENIED, show_alert=True)
        return

    section = callback.data.split(":")[2]

    if section == "both":
        s_tun = await billing_service.get_active_billing_summary(
            SectionType.TUNNEL.value, admin.telegram_id, True
        )
        s_nor = await billing_service.get_active_billing_summary(
            SectionType.NORMAL.value, admin.telegram_id, True
        )
        users_count = s_tun["users_count"] + s_nor["users_count"]
        allocated_bytes = s_tun["total_allocated_bytes"] + s_nor["total_allocated_bytes"]
        used_bytes = s_tun["total_used_bytes"] + s_nor["total_used_bytes"]
        section_fa = "تانل و عادی"
    else:
        s = await billing_service.get_active_billing_summary(section, admin.telegram_id, True)
        users_count = s["users_count"]
        allocated_bytes = s["total_allocated_bytes"]
        used_bytes = s["total_used_bytes"]
        section_fa = "تانل" if section == "tunnel" else "عادی"

    text = texts_fa.CONFIRM_CLOSE_PERIOD.format(
        section_fa=section_fa,
        users_count=to_persian_digits(users_count),
        allocated_gb=format_bytes(allocated_bytes),
        used_gb=format_bytes(used_bytes),
    )

    await safe_edit_message(
        callback,
        text,
        reply_markup=confirm_close_period_keyboard(section),
    )


@router.callback_query(F.data.startswith("adm:close_confirm:"))
async def handle_close_confirm_action(
    callback: CallbackQuery,
    is_super_admin: bool,
    billing_service: BillingService,
    admin: Admin,
) -> None:

    if not is_super_admin:
        await callback.answer(texts_fa.ACCESS_DENIED, show_alert=True)
        return

    section = callback.data.split(":")[2]
    sections_to_close = (
        [SectionType.TUNNEL.value, SectionType.NORMAL.value] if section == "both" else [section]
    )

    await callback.answer("⏳ در حال بستن دوره و تولید فایل‌های آرشیو...", show_alert=False)

    for sec in sections_to_close:
        try:
            _, excel_bytes, filename, _ = await billing_service.close_and_archive_period(
                section=sec,
                closed_by=admin.telegram_id,
            )
            doc = BufferedInputFile(excel_bytes, filename=filename)
            sec_fa = "تانل" if sec == SectionType.TUNNEL.value else "عادی"
            caption = f"📁 فایل اکسل نهایی بازهٔ بسته‌شده ({sec_fa})"
            if callback.message:
                await callback.message.answer_document(doc, caption=caption)
        except Exception as e:
            logger.exception("Error closing period for %s: %s", sec, e)

    await safe_edit_message(
        callback,
        texts_fa.PERIOD_CLOSED_SUCCESS,
        reply_markup=store_admin_dashboard_keyboard(),
    )


@router.callback_query(F.data.startswith("adm:archived:"))
async def handle_archived_periods(
    callback: CallbackQuery,
    is_super_admin: bool,
    billing_service: BillingService,
) -> None:

    if not is_super_admin:
        await callback.answer(texts_fa.ACCESS_DENIED, show_alert=True)
        return

    periods = await billing_service.get_archived_periods(limit=12)

    if not periods:
        await callback.answer("📂 هنوز هیچ دورهٔ آرشیو‌شده‌ای وجود ندارد.", show_alert=True)
        return

    await safe_edit_message(
        callback,
        "🗄 <b>آرشیو دوره‌های گذشته (تا ۱۲ دوره قبل):</b>\nبرای دانلود فایل اکسل هر دوره روی آن کلیک کنید:",
        reply_markup=archived_periods_keyboard(periods),
    )


@router.callback_query(F.data.startswith("adm:dl_arch:"))
async def handle_download_archive(
    callback: CallbackQuery,
    is_super_admin: bool,
    db_manager: DatabaseManager,
) -> None:

    if not is_super_admin:
        await callback.answer(texts_fa.ACCESS_DENIED, show_alert=True)
        return

    period_id = int(callback.data.split(":")[2])

    async with db_manager.session() as session:
        from sqlalchemy import select

        from bot.db.models import BillingPeriod

        stmt = select(BillingPeriod).where(BillingPeriod.id == period_id)
        res = await session.execute(stmt)
        period = res.scalar_one_or_none()

    if not period or not period.excel_path or not os.path.exists(period.excel_path):
        await callback.answer("⚠️ فایل آرشیو این دوره در سرور یافت نشد.", show_alert=True)
        return

    doc = FSInputFile(period.excel_path)
    sec_fa = "تانل" if period.section == "tunnel" else "عادی"
    date_str = format_date_localized(period.closed_at, include_time=False)
    caption = f"📁 آرشیو صورتحساب {sec_fa} - {date_str}"

    if callback.message:
        await callback.message.answer_document(doc, caption=caption)
    await callback.answer()


def _format_uptime(seconds: int, lang: str = "fa") -> str:
    days, rem = divmod(max(0, seconds), 86400)
    hours, rem = divmod(rem, 3600)
    minutes = max(1, rem // 60)
    if lang == "en":
        if days > 0:
            return f"{days}d {hours}h"
        if hours > 0:
            return f"{hours}h {minutes}m"
        return f"{minutes}m"
    if lang == "de":
        if days > 0:
            return f"{days}T {hours}Std"
        if hours > 0:
            return f"{hours}Std {minutes}Min"
        return f"{minutes}Min"
    if days > 0:
        return to_persian_digits(f"{days} روز و {hours} ساعت")
    if hours > 0:
        return to_persian_digits(f"{hours} ساعت و {minutes} دقیقه")
    return to_persian_digits(f"{minutes} دقیقه")


async def get_host_resource_stats(lang: str = "fa") -> dict[str, str]:
    cpu_pct = await asyncio.to_thread(psutil.cpu_percent, 0.15)
    cpu_cores = psutil.cpu_count(logical=True) or 1
    vm = psutil.virtual_memory()
    disk = psutil.disk_usage(os.path.abspath(os.sep))
    proc_rss = psutil.Process(os.getpid()).memory_info().rss
    uptime_sec = max(0, int(time.time() - psutil.boot_time()))
    num = to_persian_digits if lang == "fa" else str
    return {
        "host_cpu_percent": num(f"{cpu_pct:.1f}"),
        "host_cpu_cores": num(cpu_cores),
        "host_ram_used": format_bytes(vm.used, lang=lang),
        "host_ram_total": format_bytes(vm.total, lang=lang),
        "host_ram_percent": num(f"{vm.percent:.1f}"),
        "host_disk_used": format_bytes(disk.used, lang=lang),
        "host_disk_total": format_bytes(disk.total, lang=lang),
        "host_disk_percent": num(f"{disk.percent:.1f}"),
        "bot_ram_mb": num(f"{proc_rss / (1024 * 1024):.1f}"),
        "host_uptime": _format_uptime(uptime_sec, lang=lang),
    }


@router.callback_query(F.data == "adm:status")
async def handle_server_status(
    callback: CallbackQuery,
    is_super_admin: bool,
    panel_client: PanelClient,
    is_admin: bool = False,
    lang: str = "fa",
) -> None:

    if not (is_admin or is_super_admin):
        await callback.answer(tr(lang, "ACCESS_DENIED"), show_alert=True)
        return

    conn_status = tr(lang, "PANEL_ONLINE")
    panel_version = "—"
    xray_version = "—"
    cpu_percent = "—"
    mem_used_str = "—"
    mem_total_str = "—"
    inbounds_count = "—"

    try:
        adapter = await panel_client.get_adapter()
        status = await adapter.get_server_status()
        inbounds = await adapter.list_inbounds()

        num = to_persian_digits if lang == "fa" else str
        panel_version = status.panel_version
        xray_version = status.xray_version
        cpu_percent = num(f"{status.cpu:.1f}")
        mem_used_str = format_bytes(status.mem_current, lang=lang)
        mem_total_str = format_bytes(status.mem_total, lang=lang)
        inbounds_count = num(len(inbounds))
    except Exception as e:
        logger.warning("Error fetching server status: %s", e)
        conn_status = tr(lang, "PANEL_OFFLINE")

    host_stats = await get_host_resource_stats(lang=lang)
    last_sync = format_date_localized(datetime.now(timezone.utc), lang=lang)

    text = tr(
        lang,
        "SERVER_STATUS_CARD",
        **host_stats,
        panel_version=panel_version,
        xray_version=xray_version,
        conn_status=conn_status,
        cpu_percent=cpu_percent,
        mem_used=mem_used_str,
        mem_total=mem_total_str,
        inbounds_count=inbounds_count,
        last_sync=last_sync,
    )

    await safe_edit_message(
        callback,
        text,
        reply_markup=server_status_keyboard(lang=lang),
    )
