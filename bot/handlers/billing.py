import logging

from aiogram import F, Router
from aiogram.types import BufferedInputFile, CallbackQuery

from bot.db.models import Admin
from bot.handlers.middlewares import safe_edit_message
from bot.services.billing import BillingService
from bot.ui.formatters import format_bytes, format_date_localized, to_persian_digits
from bot.ui.i18n import section_label, tr
from bot.ui.keyboards import billing_menu_keyboard, billing_section_keyboard

logger = logging.getLogger(__name__)

router = Router(name="billing")


@router.callback_query(F.data == "nav:billing")
async def handle_billing_menu(callback: CallbackQuery, lang: str = "fa") -> None:

    await safe_edit_message(
        callback,
        tr(lang, "BILLING_TITLE"),
        reply_markup=billing_menu_keyboard(lang=lang),
    )


@router.callback_query(F.data.startswith("bill_sec:"))
async def handle_billing_section(
    callback: CallbackQuery,
    admin: Admin,
    is_super_admin: bool,
    billing_service: BillingService,
    lang: str = "fa",
) -> None:

    section = callback.data.split(":")[1]
    section_str = section_label(section, lang)

    try:
        summary = await billing_service.get_active_billing_summary(
            section=section,
            admin_id=admin.telegram_id,
            is_super_admin=is_super_admin,
        )

        u_cnt = (
            to_persian_digits(summary["users_count"])
            if lang == "fa"
            else str(summary["users_count"])
        )
        text = tr(
            lang,
            "BILLING_SUMMARY_CHAT",
            section_fa=section_str,
            users_count=u_cnt,
            total_allocated_gb=format_bytes(summary["total_allocated_bytes"], lang=lang),
            total_used_gb=format_bytes(summary["total_used_bytes"], lang=lang),
            started_at=format_date_localized(summary["started_at"], lang=lang),
        )

        await safe_edit_message(
            callback,
            text,
            reply_markup=billing_section_keyboard(section, lang=lang),
        )
    except Exception as e:
        logger.exception("Error loading billing summary: %s", e)
        await callback.answer(tr(lang, "PANEL_COMMUNICATION_ERROR"), show_alert=True)


@router.callback_query(F.data.startswith("bill_excel:"))
async def handle_billing_excel(
    callback: CallbackQuery,
    admin: Admin,
    is_super_admin: bool,
    billing_service: BillingService,
) -> None:

    section = callback.data.split(":")[1]
    section_fa = "تانل" if section == "tunnel" else "عادی"

    await callback.answer("⏳ در حال تولید فایل اکسل...", show_alert=False)

    try:
        excel_bytes, filename = await billing_service.generate_active_billing_excel(
            section=section,
            admin_id=admin.telegram_id,
            is_super_admin=is_super_admin,
        )

        doc = BufferedInputFile(excel_bytes, filename=filename)
        caption = f"📄 فایل اکسل صورتحساب بازهٔ جاری ({section_fa})"

        if callback.message:
            await callback.message.answer_document(doc, caption=caption)
    except Exception as e:
        logger.exception("Error generating billing excel: %s", e)
        await callback.answer("❌ خطا در تولید فایل اکسل.", show_alert=True)
