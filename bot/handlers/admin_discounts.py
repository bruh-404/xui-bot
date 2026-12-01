import json
import logging
import secrets
from datetime import datetime, timedelta, timezone

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.db.models import CampaignType, DiscountType, ReferralMode
from bot.db.repository import UserRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    CampaignRepository,
    ConfigTypeRepository,
    CustomerRepository,
    DiscountRepository,
    PackageRepository,
)
from bot.handlers.middlewares import safe_edit_message
from bot.services.campaigns import (
    parse_channels_json,
    parse_chat_identifier,
    verify_bot_in_chat,
)
from bot.services.discounts import (
    format_discount_label,
    parse_allowed_package_ids,
)
from bot.ui import texts_fa
from bot.ui.formatters import format_jalali_date, to_persian_digits

logger = logging.getLogger(__name__)

router = Router(name="admin_discounts_router")

CAMPAIGN_TYPE_LABELS = {
    CampaignType.BOT_REFERRAL.value: "🤖 دعوت به ربات تلگرام",
    CampaignType.CHANNEL_JOIN.value: "📢 عضویت در کانال(ها)",
    CampaignType.CHANNEL_REFERRAL.value: "📣 عضو آوردن برای کانال(ها)",
    CampaignType.TIME_EVENT.value: "⏰ ایونت زمان‌دار",
    CampaignType.REPEAT_PURCHASE.value: "🛒 خرید مکرر",
    CampaignType.REFERRAL_FIRST_TOPUP.value: "💳 اولین شارژ تاییدشده زیرمجموعه",
}

CAMPAIGN_DEFAULT_NAMES = {
    CampaignType.BOT_REFERRAL.value: "پاداش دعوت به ربات",
    CampaignType.CHANNEL_JOIN.value: "هدیه عضویت در کانال",
    CampaignType.CHANNEL_REFERRAL.value: "جایزه عضوگیری کانال",
    CampaignType.TIME_EVENT.value: "جشنواره ویژه",
    CampaignType.REPEAT_PURCHASE.value: "پاداش مشتریان وفادار",
    CampaignType.REFERRAL_FIRST_TOPUP.value: "پاداش اولین خرید زیرمجموعه",
}

DISCOUNT_FILTER_LABELS = {
    "all": "همه",
    "active": "فعال",
    "personal": "اختصاصی",
    "free": "رایگان",
}

CODES_PER_PAGE = 8


class AdminDiscountsSG(StatesGroup):
    dc_builder = State()
    dc_input_code = State()
    dc_input_val = State()
    dc_input_target = State()
    dc_input_dur = State()
    dc_input_uses = State()

    dc_edit_exp = State()
    dc_edit_uses = State()

    camp_builder = State()
    camp_input_name = State()
    camp_input_channel = State()
    camp_input_threshold = State()
    camp_input_min_amt = State()
    camp_input_dur = State()
    camp_input_max_total = State()
    camp_input_max_user = State()
    camp_input_rval = State()
    camp_input_rvalid = State()

    fp_val = State()
    ref_threshold = State()
    ref_reward_val = State()


def _normalize_digits(raw: str) -> str:
    return (
        raw.strip()
        .replace(",", "")
        .replace("،", "")
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )


def _parse_duration_hours(raw: str) -> int | None:
    clean = _normalize_digits(raw).lower()
    if clean in ("0", "نامحدود", "unlimited"):
        return 0
    if clean.endswith("h") and clean[:-1].isdigit():
        return int(clean[:-1])
    if clean.endswith("ساعت") and clean[:-4].strip().isdigit():
        return int(clean[:-4].strip())
    if clean.endswith("d") and clean[:-1].isdigit():
        return int(clean[:-1]) * 24
    if clean.endswith("روز") and clean[:-3].strip().isdigit():
        return int(clean[:-3].strip()) * 24
    if clean.isdigit():
        return int(clean) * 24
    return None


def _format_hours_label(hours: int) -> str:
    if hours <= 0:
        return "♾ نامحدود"
    if hours % 24 == 0:
        return f"{hours // 24} روز"
    return f"{hours} ساعت"


def _default_discount_draft() -> dict:
    return {
        "code": f"GIFT_{secrets.token_hex(3).upper()}",
        "discount_type": DiscountType.PERCENT.value,
        "value": 20,
        "config_type_id": None,
        "allowed_pkg_ids": [],
        "owner_tg_id": None,
        "owner_label": None,
        "valid_hours": 0,
        "max_uses": 10,
        "first_only": False,
    }


def _default_campaign_draft(ctype: str) -> dict:
    return {
        "campaign_type": ctype,
        "name": CAMPAIGN_DEFAULT_NAMES.get(ctype, "کمپین جدید"),
        "channels": [],
        "threshold": 3
        if ctype
        in (
            CampaignType.BOT_REFERRAL.value,
            CampaignType.CHANNEL_REFERRAL.value,
            CampaignType.REPEAT_PURCHASE.value,
        )
        else 1,
        "min_amount_toman": 50000 if ctype == CampaignType.REFERRAL_FIRST_TOPUP.value else 0,
        "duration_hours": 168 if ctype == CampaignType.TIME_EVENT.value else 0,
        "max_total_claims": 0,
        "max_claims_per_user": 0,
        "reward_discount_type": DiscountType.PERCENT.value,
        "reward_value": 20,
        "reward_config_type_id": None,
        "reward_allowed_pkg_ids": [],
        "reward_valid_hours": 168,
        "lock_until_used": True,
    }


def _back_kb(back_cb: str = "adm:discounts") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=back_cb),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ]
        ]
    )


def _format_scope_summary(
    ct_id: int | None,
    allowed_pkg_ids: list[int],
    ct_map: dict[int, str],
    pkg_map: dict[int, str],
) -> str:
    if not ct_id:
        return "🌐 همه انواع کانفیگ و بسته‌ها"
    ct_name = ct_map.get(ct_id, f"#{ct_id}")
    if not allowed_pkg_ids:
        return f"🧩 {ct_name} (همه بسته‌ها)"
    names = [pkg_map.get(pid, f"#{pid}") for pid in allowed_pkg_ids]
    joined = "، ".join(names[:4])
    if len(names) > 4:
        joined += f" و {len(names) - 4} بسته دیگر"
    return f"🧩 {ct_name} ← {joined}"


def build_discount_draft_view(
    draft: dict,
    ct_map: dict[int, str],
    pkg_map: dict[int, str],
) -> tuple[str, InlineKeyboardMarkup]:
    dtype = draft.get("discount_type", DiscountType.PERCENT.value)
    val = int(draft.get("value", 20))
    ct_id = draft.get("config_type_id")
    allowed_ids = [int(x) for x in draft.get("allowed_pkg_ids") or []]
    owner_id = draft.get("owner_tg_id")
    owner_lbl = draft.get("owner_label") or (str(owner_id) if owner_id else None)
    valid_hours = int(draft.get("valid_hours", 0))
    max_uses = int(draft.get("max_uses", 10))
    first_only = bool(draft.get("first_only", False))

    if dtype == DiscountType.FREE_CONFIG.value:
        type_desc = "🎁 یک خرید رایگان (۱۰۰٪)"
    elif dtype == DiscountType.FIXED.value:
        type_desc = f"💵 {val:,} تومان تخفیف"
    else:
        type_desc = f"📊 {val}٪ تخفیف"

    scope_desc = _format_scope_summary(ct_id, allowed_ids, ct_map, pkg_map)
    target_desc = f"👤 اختصاصی ({owner_lbl})" if owner_id else "🌐 عمومی (همه کاربران)"
    dur_desc = _format_hours_label(valid_hours)
    fp_desc = "✅ بله (فقط خرید اول)" if first_only else "خیر (همه خریدها)"

    warning_line = ""
    if dtype == DiscountType.FREE_CONFIG.value and not ct_id:
        warning_line = "\n⚠️ <i>برای کد خرید رایگان، انتخاب «نوع کانفیگ» الزامی است.</i>"

    text = (
        "✨ <b>سازنده زنده کد تخفیف</b>\n"
        "<i>هر بخش را خواستید تغییر دهید و در پایان روی «ساخت و فعال‌سازی» بزنید:</i>\n\n"
        f"🎟 کد: <code>{draft['code']}</code>\n"
        f"🏷 نوع و مقدار: <b>{type_desc}</b>\n"
        f"📦 محدوده: <b>{scope_desc}</b>\n"
        f"👤 مخاطب: <b>{target_desc}</b>\n"
        f"⏳ اعتبار: <b>{dur_desc}</b>  |  👥 سقف: <b>{max_uses} نفر</b>\n"
        f"🆕 فقط خرید اول: <b>{fp_desc}</b>"
        f"{warning_line}"
    )

    p_mark = "✅ " if dtype == DiscountType.PERCENT.value else ""
    f_mark = "✅ " if dtype == DiscountType.FIXED.value else ""
    g_mark = "✅ " if dtype == DiscountType.FREE_CONFIG.value else ""

    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(text="✏️ نام کد", callback_data="dc_b:code"),
            InlineKeyboardButton(text="🎲 کد تصادفی", callback_data="dc_b:rand"),
        ],
        [
            InlineKeyboardButton(text=f"{p_mark}📊 درصدی", callback_data="dc_b:type:percent"),
            InlineKeyboardButton(text=f"{f_mark}💵 مبلغی", callback_data="dc_b:type:fixed"),
            InlineKeyboardButton(text=f"{g_mark}🎁 رایگان", callback_data="dc_b:type:free_config"),
        ],
    ]

    if dtype == DiscountType.FREE_CONFIG.value:
        scope_btn_txt = "🧩 انتخاب نوع کانفیگ و بسته‌ها" + (" ⚠️" if not ct_id else "")
        rows.append([InlineKeyboardButton(text=scope_btn_txt, callback_data="dc_b:scope")])
    else:
        val_btn_txt = (
            f"🔢 درصد ({val}٪)" if dtype == DiscountType.PERCENT.value else f"💵 مبلغ ({val:,})"
        )
        rows.append(
            [
                InlineKeyboardButton(text=val_btn_txt, callback_data="dc_b:val"),
                InlineKeyboardButton(text="🧩 کانفیگ و بسته‌ها", callback_data="dc_b:scope"),
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(text="👤 مخاطب (عمومی/خاص)", callback_data="dc_b:target"),
            InlineKeyboardButton(text=f"⏳ مهلت ({dur_desc})", callback_data="dc_b:dur"),
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(text=f"👥 سقف ({max_uses})", callback_data="dc_b:uses"),
            InlineKeyboardButton(
                text=f"🆕 خرید اول: {'بله ✅' if first_only else 'خیر'}",
                callback_data="dc_b:tog_fp",
            ),
        ]
    )
    rows.append([InlineKeyboardButton(text="✅ ساخت و فعال‌سازی کد", callback_data="dc_b:save")])
    rows.append([InlineKeyboardButton(text="❌ انصراف و بازگشت", callback_data="adm:discounts")])
    return text, InlineKeyboardMarkup(inline_keyboard=rows)


def build_campaign_draft_view(
    draft: dict,
    ct_map: dict[int, str],
    pkg_map: dict[int, str],
) -> tuple[str, InlineKeyboardMarkup]:
    ctype = draft["campaign_type"]
    name = draft["name"]
    channels: list[dict] = list(draft.get("channels") or [])
    threshold = int(draft.get("threshold", 1))
    min_amt = int(draft.get("min_amount_toman", 0))
    dur_hours = int(draft.get("duration_hours", 0))
    max_total = int(draft.get("max_total_claims", 0))
    max_user = int(draft.get("max_claims_per_user", 0))
    rtype = draft.get("reward_discount_type", DiscountType.PERCENT.value)
    rval = int(draft.get("reward_value", 20))
    rct_id = draft.get("reward_config_type_id")
    rpkg_ids = [int(x) for x in draft.get("reward_allowed_pkg_ids") or []]
    rvalid_hours = int(draft.get("reward_valid_hours", 168))
    lock_until = bool(draft.get("lock_until_used", True))

    if rtype == DiscountType.FREE_CONFIG.value:
        reward_desc = "🎁 یک خرید رایگان (۱۰۰٪)"
    elif rtype == DiscountType.FIXED.value:
        reward_desc = f"💵 {rval:,} تومان تخفیف"
    else:
        reward_desc = f"📊 {rval}٪ تخفیف"

    scope_desc = _format_scope_summary(rct_id, rpkg_ids, ct_map, pkg_map)
    rvalid_desc = _format_hours_label(rvalid_hours)

    lines = [
        "🎯 <b>سازنده زنده کمپین و ایونت</b>",
        "<i>تنظیمات دلخواه را ویرایش کنید و در پایان ذخیره نمایید:</i>\n",
        f"📌 مدل: <b>{CAMPAIGN_TYPE_LABELS.get(ctype, ctype)}</b>",
        f"🏷 نام: <b>{name}</b>",
    ]

    warnings: list[str] = []

    if ctype in (CampaignType.CHANNEL_JOIN.value, CampaignType.CHANNEL_REFERRAL.value):
        if channels:
            ch_titles = "، ".join(ch.get("title", str(ch["chat_id"])) for ch in channels[:4])
            if len(channels) > 4:
                ch_titles += f" (+{len(channels) - 4})"
            lines.append(f"📢 کانال‌های هدف ({len(channels)}): <b>{ch_titles}</b>")
        else:
            lines.append("📢 کانال‌های هدف: <b>هیچ کانالی اضافه نشده</b>")
            warnings.append("حداقل یک کانال/گروه تاییدشده اضافه کنید.")

    if ctype == CampaignType.BOT_REFERRAL.value:
        lines.append(f"👥 حد نصاب دعوت به ربات: <b>{threshold} نفر</b>")
    elif ctype == CampaignType.CHANNEL_REFERRAL.value:
        lines.append(f"📣 حد نصاب جذب عضو کانال: <b>{threshold} نفر</b>")
    elif ctype == CampaignType.REPEAT_PURCHASE.value:
        amt_lbl = f"{min_amt:,} تومان" if min_amt > 0 else "بدون کف مبلغ"
        lines.append(f"🛒 شرط: هر <b>{threshold}</b> خرید پولی | کف مبلغ: <b>{amt_lbl}</b>")
    elif ctype == CampaignType.REFERRAL_FIRST_TOPUP.value:
        amt_lbl = f"{min_amt:,} تومان" if min_amt > 0 else "هر مبلغ تاییدشده"
        lines.append(f"💳 شرط: اولین شارژ تاییدشده زیرمجموعه | کف مبلغ: <b>{amt_lbl}</b>")
    elif ctype == CampaignType.TIME_EVENT.value:
        if dur_hours <= 0:
            warnings.append("مدت زمان ایونت باید بیشتر از صفر باشد.")

    max_total_lbl = f"{max_total:,} بار" if max_total > 0 else "♾ نامحدود"
    max_user_lbl = f"{max_user} بار" if max_user > 0 else "♾ نامحدود"
    lines.extend(
        [
            f"⏰ انقضای کمپین: <b>{_format_hours_label(dur_hours)}</b>",
            f"🌍 سقف کل کمپین: <b>{max_total_lbl}</b>  |  👤 سقف هر کاربر: <b>{max_user_lbl}</b>",
            "━━━━━━━━━━━━━━",
            f"🎁 جایزه: <b>{reward_desc}</b>",
            f"📦 محدوده جایزه: <b>{scope_desc}</b>",
            f"⏳ اعتبار کد جایزه: <b>{rvalid_desc}</b>",
            f"🔒 قفل ضدسوءاستفاده: <b>{'فعال (تا مصرف کد قبلی)' if lock_until else 'غیرفعال'}</b>",
        ]
    )

    if rtype == DiscountType.FREE_CONFIG.value and not rct_id:
        warnings.append("برای جایزه خرید رایگان، انتخاب «نوع کانفیگ» الزامی است.")

    if warnings:
        lines.append("\n⚠️ <i>" + " | ".join(warnings) + "</i>")

    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(text="✏️ تغییر نام کمپین", callback_data="camp_b:name"),
            InlineKeyboardButton(text="🔄 تغییر مدل", callback_data="adm:camp_add"),
        ]
    ]

    if ctype in (CampaignType.CHANNEL_JOIN.value, CampaignType.CHANNEL_REFERRAL.value):
        ch_badge = f" ({len(channels)})" if channels else " ⚠️"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"📢 مدیریت کانال‌های هدف{ch_badge}",
                    callback_data="camp_b:channels",
                )
            ]
        )

    if ctype in (CampaignType.BOT_REFERRAL.value, CampaignType.CHANNEL_REFERRAL.value):
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"🔢 حد نصاب دعوت ({threshold} نفر)",
                    callback_data="camp_b:threshold",
                )
            ]
        )
    elif ctype == CampaignType.REPEAT_PURCHASE.value:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"🔢 تعداد خرید ({threshold})",
                    callback_data="camp_b:threshold",
                ),
                InlineKeyboardButton(
                    text=f"💵 کف مبلغ ({min_amt:,})",
                    callback_data="camp_b:min_amt",
                ),
            ]
        )
    elif ctype == CampaignType.REFERRAL_FIRST_TOPUP.value:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"💵 حداقل مبلغ شارژ ({min_amt:,} ت)",
                    callback_data="camp_b:min_amt",
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(
                text=f"⏰ انقضا ({_format_hours_label(dur_hours)})",
                callback_data="camp_b:dur",
            ),
            InlineKeyboardButton(
                text=f"🌍 سقف کل ({max_total if max_total > 0 else '∞'})",
                callback_data="camp_b:max_total",
            ),
            InlineKeyboardButton(
                text=f"👤 سقف کاربر ({max_user if max_user > 0 else '∞'})",
                callback_data="camp_b:max_user",
            ),
        ]
    )

    p_m = "✅ " if rtype == DiscountType.PERCENT.value else ""
    f_m = "✅ " if rtype == DiscountType.FIXED.value else ""
    g_m = "✅ " if rtype == DiscountType.FREE_CONFIG.value else ""
    rows.append(
        [
            InlineKeyboardButton(text=f"{p_m}📊 درصدی", callback_data="camp_b:rtype:percent"),
            InlineKeyboardButton(text=f"{f_m}💵 مبلغی", callback_data="camp_b:rtype:fixed"),
            InlineKeyboardButton(text=f"{g_m}🎁 رایگان", callback_data="camp_b:rtype:free_config"),
        ]
    )

    if rtype == DiscountType.FREE_CONFIG.value:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🧩 انتخاب نوع کانفیگ و بسته‌ها" + (" ⚠️" if not rct_id else ""),
                    callback_data="camp_b:rscope",
                )
            ]
        )
    else:
        val_lbl = (
            f"🔢 درصد ({rval}٪)" if rtype == DiscountType.PERCENT.value else f"💵 مبلغ ({rval:,})"
        )
        rows.append(
            [
                InlineKeyboardButton(text=val_lbl, callback_data="camp_b:rval"),
                InlineKeyboardButton(text="🧩 کانفیگ و بسته‌ها", callback_data="camp_b:rscope"),
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(
                text=f"⏳ اعتبار کد ({rvalid_desc})", callback_data="camp_b:rvalid"
            ),
            InlineKeyboardButton(
                text=f"🔒 قفل مصرف: {'فعال' if lock_until else 'خاموش'}",
                callback_data="camp_b:tog_lock",
            ),
        ]
    )
    rows.append(
        [InlineKeyboardButton(text="✅ ذخیره و فعال‌سازی کمپین", callback_data="camp_b:save")]
    )
    rows.append([InlineKeyboardButton(text="❌ انصراف و بازگشت", callback_data="adm:campaigns")])
    return "\n".join(lines), InlineKeyboardMarkup(inline_keyboard=rows)


async def _load_ct_and_pkg_maps(
    db_manager: DatabaseManager,
) -> tuple[dict[int, str], dict[int, str]]:
    async with db_manager.session() as session:
        cts = await ConfigTypeRepository(session).list_all(active_only=False)
        ct_map = {ct.id: ct.name for ct in cts}
        pkg_map: dict[int, str] = {}
        pkg_repo = PackageRepository(session)
        for ct in cts:
            for p in await pkg_repo.list_for_config_type(ct.id, active_only=False):
                pkg_map[p.id] = p.name
    return ct_map, pkg_map


async def _show_dc_draft(
    target: CallbackQuery | Message,
    state: FSMContext,
    db_manager: DatabaseManager,
) -> None:
    data = await state.get_data()
    draft = data.get("dc_draft") or _default_discount_draft()
    await state.update_data(dc_draft=draft)
    await state.set_state(AdminDiscountsSG.dc_builder)
    ct_map, pkg_map = await _load_ct_and_pkg_maps(db_manager)
    text, kb = build_discount_draft_view(draft, ct_map, pkg_map)
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=text, reply_markup=kb)
    else:
        await target.answer(text, reply_markup=kb, parse_mode="HTML")


async def _show_camp_draft(
    target: CallbackQuery | Message,
    state: FSMContext,
    db_manager: DatabaseManager,
) -> None:
    data = await state.get_data()
    draft = data.get("camp_draft")
    if not draft:
        draft = _default_campaign_draft(CampaignType.BOT_REFERRAL.value)
        await state.update_data(camp_draft=draft)
    await state.set_state(AdminDiscountsSG.camp_builder)
    ct_map, pkg_map = await _load_ct_and_pkg_maps(db_manager)
    text, kb = build_campaign_draft_view(draft, ct_map, pkg_map)
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=text, reply_markup=kb)
    else:
        await target.answer(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "adm:discounts")
async def cb_discounts_hub(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
):
    await state.clear()
    async with db_manager.session() as session:
        all_codes = await DiscountRepository(session).list_filtered("all", limit=200)
        active_codes = await DiscountRepository(session).list_filtered("active", limit=200)
        all_camps = await CampaignRepository(session).list_all(active_only=False)
        active_camps = [c for c in all_camps if c.is_active]
        s = await BotSettingsRepository(session).get()

    if s.first_purchase_discount_enabled:
        fp_txt = (
            f"فعال ({s.first_purchase_discount_value}٪)"
            if s.first_purchase_discount_type == DiscountType.PERCENT.value
            else f"فعال ({s.first_purchase_discount_value:,} تومان)"
        )
    else:
        fp_txt = "غیرفعال"

    text = (
        "🎟 <b>مرکز کنترل تخفیف‌ها و کمپین‌ها</b>\n\n"
        f"🏷 کدهای تخفیف: <b>{len(active_codes)} فعال</b> (از {len(all_codes)} کد)\n"
        f"🎯 کمپین‌ها و ایونت‌ها: <b>{len(active_camps)} فعال</b> (از {len(all_camps)} کمپین)\n"
        f"🎊 تخفیف خودکار خرید اول: <b>{fp_txt}</b>\n\n"
        "<i>بخش مورد نظر را انتخاب کنید:</i>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="➕ ساخت کد تخفیف", callback_data="adm:dc_add"),
                InlineKeyboardButton(
                    text=f"📋 مدیریت کدها ({len(all_codes)})",
                    callback_data="adm:dc_list:all:1",
                ),
            ],
            [
                InlineKeyboardButton(
                    text=f"🎯 کمپین‌ها و ایونت‌ها ({len(all_camps)})",
                    callback_data="adm:campaigns",
                ),
                InlineKeyboardButton(text="🎊 تخفیف خرید اول", callback_data="adm:first_promo"),
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin_panel"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("adm:dc_list:"))
async def cb_dc_list(
    query: CallbackQuery,
    state: FSMContext,
    db_manager: DatabaseManager,
):
    await state.clear()
    parts = query.data.split(":")
    flt = parts[2] if len(parts) > 2 and parts[2] in DISCOUNT_FILTER_LABELS else "all"
    page = max(1, int(parts[3])) if len(parts) > 3 and parts[3].isdigit() else 1

    async with db_manager.session() as session:
        codes = await DiscountRepository(session).list_filtered(flt, limit=200)
        ct_map = {ct.id: ct.name for ct in await ConfigTypeRepository(session).list_all(False)}

    total = len(codes)
    total_pages = max(1, (total + CODES_PER_PAGE - 1) // CODES_PER_PAGE)
    page = min(page, total_pages)
    start_idx = (page - 1) * CODES_PER_PAGE
    page_items = codes[start_idx : start_idx + CODES_PER_PAGE]

    flt_row = [
        InlineKeyboardButton(
            text=("✅ " if flt == key else "") + label,
            callback_data=f"adm:dc_list:{key}:1",
        )
        for key, label in DISCOUNT_FILTER_LABELS.items()
    ]
    rows: list[list[InlineKeyboardButton]] = [flt_row]

    for dc in page_items:
        st = "🟢" if dc.is_active and dc.used_count < dc.max_uses else "⚫"
        ct_name = ct_map.get(dc.target_config_type_id) if dc.target_config_type_id else None
        lbl = format_discount_label(dc.discount_type, dc.value, ct_name)
        priv = "👤 " if dc.owner_tg_id else ""
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"\u200f{st} {priv}{dc.code} — {lbl} ({dc.used_count}/{dc.max_uses})",
                    callback_data=f"adm:dc_view:{dc.id}",
                )
            ]
        )

    if total_pages > 1:
        nav_row: list[InlineKeyboardButton] = []
        if page > 1:
            nav_row.append(
                InlineKeyboardButton(text="◀️ قبلی", callback_data=f"adm:dc_list:{flt}:{page - 1}")
            )
        nav_row.append(
            InlineKeyboardButton(text=f"صفحه {page} از {total_pages}", callback_data="noop")
        )
        if page < total_pages:
            nav_row.append(
                InlineKeyboardButton(text="بعدی ▶️", callback_data=f"adm:dc_list:{flt}:{page + 1}")
            )
        rows.append(nav_row)

    rows.append([InlineKeyboardButton(text="➕ ساخت کد جدید", callback_data="adm:dc_add")])
    rows.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:discounts"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )

    header = (
        f"📋 <b>لیست کدهای تخفیف — فیلتر: {DISCOUNT_FILTER_LABELS[flt]}</b>\n"
        f"تعداد: <b>{total}</b> مورد\n\n"
        + (
            "<i>برای مشاهده جزئیات، ویرایش یا حذف روی هر کد کلیک کنید:</i>"
            if page_items
            else "<i>کدی با این فیلتر یافت نشد.</i>"
        )
    )
    await safe_edit_message(
        query, text=header, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await query.answer()


async def _render_dc_detail(
    target: CallbackQuery | Message,
    db_manager: DatabaseManager,
    dc_id: int,
) -> None:
    async with db_manager.session() as session:
        dc = await DiscountRepository(session).get_by_id(dc_id)
        if not dc:
            if isinstance(target, CallbackQuery):
                await target.answer("کد یافت نشد.", show_alert=True)
            else:
                await target.answer("❌ کد یافت نشد.", reply_markup=_back_kb("adm:dc_list:all:1"))
            return
        cts = await ConfigTypeRepository(session).list_all(active_only=False)
        ct_map = {ct.id: ct.name for ct in cts}
        pkg_map: dict[int, str] = {}
        pkg_repo = PackageRepository(session)
        for ct in cts:
            for p in await pkg_repo.list_for_config_type(ct.id, active_only=False):
                pkg_map[p.id] = p.name

    allowed_ids = parse_allowed_package_ids(dc.allowed_package_ids)
    ct_name = ct_map.get(dc.target_config_type_id) if dc.target_config_type_id else None
    lbl = format_discount_label(dc.discount_type, dc.value, ct_name)
    scope_desc = _format_scope_summary(dc.target_config_type_id, allowed_ids, ct_map, pkg_map)
    exp_str = (
        format_jalali_date(dc.valid_until, include_time=True) if dc.valid_until else "♾ نامحدود"
    )
    owner_str = f"👤 اختصاصی (<code>{dc.owner_tg_id}</code>)" if dc.owner_tg_id else "🌐 عمومی"
    st_txt = "🟢 فعال" if dc.is_active else "⚫ غیرفعال"

    text = (
        f"🎟 <b>کارت مدیریت کد تخفیف</b>\n\n"
        f"کد: <code>{dc.code}</code>\n"
        f"وضعیت: <b>{st_txt}</b>\n"
        f"نوع و مقدار: <b>{lbl}</b>\n"
        f"محدوده: <b>{scope_desc}</b>\n"
        f"مخاطب: <b>{owner_str}</b>\n"
        f"مصرف: <b>{dc.used_count} / {dc.max_uses}</b>\n"
        f"انقضا: <b>{exp_str}</b>\n"
        f"فقط خرید اول: <b>{'بله ✅' if dc.is_first_purchase_only else 'خیر'}</b>"
    )
    tog_lbl = "🔴 غیرفعال کردن" if dc.is_active else "🟢 فعال کردن"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=tog_lbl, callback_data=f"adm:dc_tog:{dc.id}"),
                InlineKeyboardButton(
                    text=f"🆕 خرید اول: {'بله' if dc.is_first_purchase_only else 'خیر'}",
                    callback_data=f"adm:dc_fp:{dc.id}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⏳ تغییر انقضا", callback_data=f"adm:dc_edit:{dc.id}:exp"
                ),
                InlineKeyboardButton(
                    text="👥 تغییر سقف مصرف", callback_data=f"adm:dc_edit:{dc.id}:uses"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🧩 تغییر کانفیگ و بسته‌های مجاز",
                    callback_data=f"adm:dc_edit:{dc.id}:scope",
                )
            ],
            [InlineKeyboardButton(text="🗑 حذف کامل کد", callback_data=f"adm:dc_del_ask:{dc.id}")],
            [
                InlineKeyboardButton(text="🔙 لیست کدها", callback_data="adm:dc_list:all:1"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text=text, reply_markup=kb)
    else:
        await target.answer(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data.startswith("adm:dc_view:"))
async def cb_dc_view(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    dc_id = int(query.data.split(":")[2])
    await _render_dc_detail(query, db_manager, dc_id)
    await query.answer()


@router.callback_query(F.data.startswith("adm:dc_tog:"))
async def cb_dc_toggle(query: CallbackQuery, db_manager: DatabaseManager):
    dc_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        st = await DiscountRepository(session).toggle_active(dc_id)
    if st is None:
        await query.answer("کد یافت نشد.", show_alert=True)
        return
    await query.answer("🟢 فعال شد" if st else "🔴 غیرفعال شد")
    await _render_dc_detail(query, db_manager, dc_id)


@router.callback_query(F.data.startswith("adm:dc_fp:"))
async def cb_dc_toggle_fp_existing(query: CallbackQuery, db_manager: DatabaseManager):
    dc_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        repo = DiscountRepository(session)
        dc = await repo.get_by_id(dc_id)
        if not dc:
            await query.answer("کد یافت نشد.", show_alert=True)
            return
        await repo.update(dc_id, is_first_purchase_only=not dc.is_first_purchase_only)
    await query.answer("✅ تنظیم خرید اول تغییر کرد.")
    await _render_dc_detail(query, db_manager, dc_id)


@router.callback_query(F.data.startswith("adm:dc_del_ask:"))
async def cb_dc_del_ask(query: CallbackQuery, db_manager: DatabaseManager):
    dc_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        dc = await DiscountRepository(session).get_by_id(dc_id)
    if not dc:
        await query.answer("کد یافت نشد.", show_alert=True)
        return
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ بله، حذف شود", callback_data=f"adm:dc_del_ok:{dc.id}"
                ),
                InlineKeyboardButton(text="❌ خیر، بازگشت", callback_data=f"adm:dc_view:{dc.id}"),
            ]
        ]
    )
    await safe_edit_message(
        query,
        text=f"⚠️ آیا از حذف دائمی کد <code>{dc.code}</code> مطمئن هستید؟",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:dc_del_ok:"))
async def cb_dc_del_ok(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    dc_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await DiscountRepository(session).delete(dc_id)
    await query.answer("🗑 کد تخفیف حذف شد.")
    await cb_dc_list(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:dc_edit:"))
async def cb_dc_edit_existing(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    parts = query.data.split(":")
    dc_id = int(parts[2])
    field = parts[3]
    if field == "exp":
        await state.update_data(edit_dc_id=dc_id)
        await state.set_state(AdminDiscountsSG.dc_edit_exp)
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="⏱ +۶ ساعت", callback_data=f"adm:dc_setexp:{dc_id}:6"
                    ),
                    InlineKeyboardButton(
                        text="📅 +۱ روز", callback_data=f"adm:dc_setexp:{dc_id}:24"
                    ),
                    InlineKeyboardButton(
                        text="📅 +۷ روز", callback_data=f"adm:dc_setexp:{dc_id}:168"
                    ),
                ],
                [
                    InlineKeyboardButton(
                        text="📅 +۳۰ روز", callback_data=f"adm:dc_setexp:{dc_id}:720"
                    ),
                    InlineKeyboardButton(
                        text="♾ نامحدود", callback_data=f"adm:dc_setexp:{dc_id}:0"
                    ),
                ],
                [
                    InlineKeyboardButton(
                        text=texts_fa.BTN_BACK, callback_data=f"adm:dc_view:{dc_id}"
                    )
                ],
            ]
        )
        await safe_edit_message(
            query,
            text="⏳ مهلت جدید از همین لحظه را انتخاب کنید یا عدد بفرستید (مثلاً <code>12h</code> یا <code>5d</code> یا <code>0</code>):",
            reply_markup=kb,
        )
    elif field == "uses":
        await state.update_data(edit_dc_id=dc_id)
        await state.set_state(AdminDiscountsSG.dc_edit_uses)
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="۱ نفر", callback_data=f"adm:dc_setuses:{dc_id}:1"),
                    InlineKeyboardButton(text="۱۰ نفر", callback_data=f"adm:dc_setuses:{dc_id}:10"),
                    InlineKeyboardButton(text="۵۰ نفر", callback_data=f"adm:dc_setuses:{dc_id}:50"),
                    InlineKeyboardButton(
                        text="۱۰۰ نفر", callback_data=f"adm:dc_setuses:{dc_id}:100"
                    ),
                ],
                [
                    InlineKeyboardButton(
                        text=texts_fa.BTN_BACK, callback_data=f"adm:dc_view:{dc_id}"
                    )
                ],
            ]
        )
        await safe_edit_message(
            query,
            text="👥 سقف جدید تعداد مصرف را انتخاب کنید یا عدد وارد نمایید:",
            reply_markup=kb,
        )
    elif field == "scope":
        async with db_manager.session() as session:
            dc = await DiscountRepository(session).get_by_id(dc_id)
            cts = await ConfigTypeRepository(session).list_all(active_only=False)
        if not dc:
            await query.answer("کد یافت نشد.", show_alert=True)
            return
        rows: list[list[InlineKeyboardButton]] = []
        for ct in cts:
            mark = "✅ " if dc.target_config_type_id == ct.id else ""
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"{mark}🧩 {ct.name}",
                        callback_data=f"adm:dc_edct:{dc_id}:{ct.id}",
                    )
                ]
            )
        if dc.discount_type != DiscountType.FREE_CONFIG.value:
            mark_all = "✅ " if dc.target_config_type_id is None else ""
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"{mark_all}🌐 همه انواع کانفیگ",
                        callback_data=f"adm:dc_edct:{dc_id}:0",
                    )
                ]
            )
        rows.append(
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"adm:dc_view:{dc_id}")]
        )
        await safe_edit_message(
            query,
            text="🧩 نوع کانفیگ مجاز برای این کد را انتخاب کنید:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        )
    await query.answer()


@router.callback_query(F.data.startswith("adm:dc_setexp:"))
async def cb_dc_setexp(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    parts = query.data.split(":")
    dc_id, hours = int(parts[2]), int(parts[3])
    valid_until = datetime.now(timezone.utc) + timedelta(hours=hours) if hours > 0 else None
    await state.clear()
    async with db_manager.session() as session:
        await DiscountRepository(session).update(dc_id, valid_until=valid_until)
    await query.answer("✅ تاریخ انقضا به‌روزرسانی شد.")
    await _render_dc_detail(query, db_manager, dc_id)


@router.message(AdminDiscountsSG.dc_edit_exp)
async def msg_dc_edit_exp(message: Message, state: FSMContext, db_manager: DatabaseManager):
    hours = _parse_duration_hours(message.text or "")
    if hours is None:
        await message.answer(
            "⚠️ فرمت نامعتبر! مثلاً <code>6h</code> یا <code>7d</code> یا <code>0</code> بفرستید.",
            parse_mode="HTML",
        )
        return
    data = await state.get_data()
    dc_id = int(data["edit_dc_id"])
    valid_until = datetime.now(timezone.utc) + timedelta(hours=hours) if hours > 0 else None
    await state.clear()
    async with db_manager.session() as session:
        await DiscountRepository(session).update(dc_id, valid_until=valid_until)
    await _render_dc_detail(message, db_manager, dc_id)


@router.callback_query(F.data.startswith("adm:dc_setuses:"))
async def cb_dc_setuses(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    parts = query.data.split(":")
    dc_id, max_uses = int(parts[2]), int(parts[3])
    await state.clear()
    async with db_manager.session() as session:
        await DiscountRepository(session).update(dc_id, max_uses=max(1, max_uses))
    await query.answer("✅ سقف مصرف به‌روزرسانی شد.")
    await _render_dc_detail(query, db_manager, dc_id)


@router.message(AdminDiscountsSG.dc_edit_uses)
async def msg_dc_edit_uses(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = _normalize_digits(message.text or "")
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ عدد صحیح مثبت وارد کنید.")
        return
    data = await state.get_data()
    dc_id = int(data["edit_dc_id"])
    await state.clear()
    async with db_manager.session() as session:
        await DiscountRepository(session).update(dc_id, max_uses=int(raw))
    await _render_dc_detail(message, db_manager, dc_id)


async def _render_existing_dc_pkg_picker(
    query: CallbackQuery, db_manager: DatabaseManager, dc_id: int, ct_id: int
) -> None:
    async with db_manager.session() as session:
        dc = await DiscountRepository(session).get_by_id(dc_id)
        pkgs = await PackageRepository(session).list_for_config_type(ct_id, active_only=False)
    if not dc:
        await query.answer("کد یافت نشد.", show_alert=True)
        return
    selected = parse_allowed_package_ids(dc.allowed_package_ids)
    rows: list[list[InlineKeyboardButton]] = []
    for p in pkgs:
        mark = "✅" if p.id in selected else "⬜"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"\u200f{mark} {p.name} ({to_persian_digits(f'{p.price_toman:,}')} ت)",
                    callback_data=f"adm:dc_edpkg:{dc_id}:{p.id}",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text="🌐 همه بسته‌های این نوع", callback_data=f"adm:dc_edpkg:{dc_id}:0"
            )
        ]
    )
    rows.append(
        [InlineKeyboardButton(text="✅ تأیید و بازگشت", callback_data=f"adm:dc_view:{dc_id}")]
    )
    await safe_edit_message(
        query,
        text="📦 بسته‌های مجاز این کد را انتخاب/حذف کنید (خالی = همه بسته‌های این نوع):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@router.callback_query(F.data.startswith("adm:dc_edct:"))
async def cb_dc_edct(query: CallbackQuery, db_manager: DatabaseManager):
    parts = query.data.split(":")
    dc_id, ct_id = int(parts[2]), int(parts[3])
    async with db_manager.session() as session:
        await DiscountRepository(session).update(
            dc_id,
            target_config_type_id=ct_id if ct_id > 0 else None,
            allowed_package_ids=None,
        )
        pkgs = (
            await PackageRepository(session).list_for_config_type(ct_id, active_only=False)
            if ct_id > 0
            else []
        )
    if ct_id > 0 and pkgs:
        await _render_existing_dc_pkg_picker(query, db_manager, dc_id, ct_id)
        await query.answer()
        return
    await query.answer("✅ محدوده کانفیگ به‌روزرسانی شد.")
    await _render_dc_detail(query, db_manager, dc_id)


@router.callback_query(F.data.startswith("adm:dc_edpkg:"))
async def cb_dc_edpkg(query: CallbackQuery, db_manager: DatabaseManager):
    parts = query.data.split(":")
    dc_id, pkg_id = int(parts[2]), int(parts[3])
    async with db_manager.session() as session:
        repo = DiscountRepository(session)
        dc = await repo.get_by_id(dc_id)
        if not dc or not dc.target_config_type_id:
            await query.answer("کد یافت نشد.", show_alert=True)
            return
        if pkg_id == 0:
            await repo.update(dc_id, allowed_package_ids=None)
            ct_id = dc.target_config_type_id
        else:
            sel = parse_allowed_package_ids(dc.allowed_package_ids)
            if pkg_id in sel:
                sel.remove(pkg_id)
            else:
                sel.append(pkg_id)
            await repo.update(
                dc_id, allowed_package_ids=",".join(str(x) for x in sel) if sel else None
            )
            ct_id = dc.target_config_type_id
    await _render_existing_dc_pkg_picker(query, db_manager, dc_id, ct_id)
    await query.answer()


@router.callback_query(F.data == "adm:dc_add")
async def cb_dc_builder_start(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    await state.update_data(dc_draft=_default_discount_draft())
    await _show_dc_draft(query, state, db_manager)
    await query.answer()


@router.callback_query(F.data == "dc_b:back")
async def cb_dc_builder_back(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await _show_dc_draft(query, state, db_manager)
    await query.answer()


@router.callback_query(F.data == "dc_b:rand")
async def cb_dc_builder_rand(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    draft["code"] = f"GIFT_{secrets.token_hex(3).upper()}"
    await state.update_data(dc_draft=draft)
    await _show_dc_draft(query, state, db_manager)
    await query.answer("🎲 کد تصادفی جدید ساخته شد")


@router.callback_query(F.data == "dc_b:code")
async def cb_dc_builder_code(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminDiscountsSG.dc_input_code)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="dc_b:back")]]
    )
    await safe_edit_message(
        query,
        text="✏️ نام کد تخفیف دلخواه را وارد کنید (مثلاً <code>NOROUZ20</code> یا <code>VIP_FREE</code>):",
        reply_markup=kb,
    )
    await query.answer()


@router.message(AdminDiscountsSG.dc_input_code)
async def msg_dc_builder_code(message: Message, state: FSMContext, db_manager: DatabaseManager):
    code = (message.text or "").strip().upper().replace(" ", "")
    if len(code) < 2 or len(code) > 40:
        await message.answer("⚠️ کد باید بین ۲ تا ۴۰ کاراکتر باشد.")
        return
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    draft["code"] = code
    await state.update_data(dc_draft=draft)
    await _show_dc_draft(message, state, db_manager)


@router.callback_query(F.data.startswith("dc_b:type:"))
async def cb_dc_builder_type(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    new_type = query.data.split(":")[2]
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    draft["discount_type"] = new_type
    if new_type == DiscountType.FREE_CONFIG.value:
        draft["value"] = 100
    elif new_type == DiscountType.PERCENT.value and int(draft.get("value", 20)) > 100:
        draft["value"] = 20
    elif new_type == DiscountType.FIXED.value and int(draft.get("value", 20)) <= 100:
        draft["value"] = 50000
    await state.update_data(dc_draft=draft)
    await _show_dc_draft(query, state, db_manager)
    await query.answer()


@router.callback_query(F.data == "dc_b:val")
async def cb_dc_builder_val(query: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    draft = data.get("dc_draft") or _default_discount_draft()
    dtype = draft.get("discount_type", DiscountType.PERCENT.value)
    await state.set_state(AdminDiscountsSG.dc_input_val)
    if dtype == DiscountType.PERCENT.value:
        presets = [
            [
                InlineKeyboardButton(text="۱۰٪", callback_data="dc_b:setval:10"),
                InlineKeyboardButton(text="۲۰٪", callback_data="dc_b:setval:20"),
                InlineKeyboardButton(text="۳۰٪", callback_data="dc_b:setval:30"),
                InlineKeyboardButton(text="۵۰٪", callback_data="dc_b:setval:50"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="dc_b:back")],
        ]
        prompt = "📊 درصد تخفیف (۱ تا ۱۰۰) را انتخاب یا تایپ کنید:"
    else:
        presets = [
            [
                InlineKeyboardButton(text="۲۰,۰۰۰ ت", callback_data="dc_b:setval:20000"),
                InlineKeyboardButton(text="۵۰,۰۰۰ ت", callback_data="dc_b:setval:50000"),
                InlineKeyboardButton(text="۱۰۰,۰۰۰ ت", callback_data="dc_b:setval:100000"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="dc_b:back")],
        ]
        prompt = "💵 مبلغ تخفیف به تومان را انتخاب یا تایپ کنید:"
    await safe_edit_message(
        query, text=prompt, reply_markup=InlineKeyboardMarkup(inline_keyboard=presets)
    )
    await query.answer()


@router.callback_query(F.data.startswith("dc_b:setval:"))
async def cb_dc_builder_setval(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    val = int(query.data.split(":")[2])
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    draft["value"] = val
    await state.update_data(dc_draft=draft)
    await _show_dc_draft(query, state, db_manager)
    await query.answer()


@router.message(AdminDiscountsSG.dc_input_val)
async def msg_dc_builder_val(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = _normalize_digits(message.text or "")
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ عدد صحیح مثبت وارد کنید.")
        return
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    val = int(raw)
    if draft.get("discount_type") == DiscountType.PERCENT.value and val > 100:
        await message.answer("⚠️ درصد تخفیف باید بین ۱ تا ۱۰۰ باشد.")
        return
    draft["value"] = val
    await state.update_data(dc_draft=draft)
    await _show_dc_draft(message, state, db_manager)


@router.callback_query(F.data == "dc_b:scope")
async def cb_dc_builder_scope(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    data = await state.get_data()
    draft = data.get("dc_draft") or _default_discount_draft()
    async with db_manager.session() as session:
        cts = await ConfigTypeRepository(session).list_all(active_only=False)
    rows: list[list[InlineKeyboardButton]] = []
    for ct in cts:
        mark = "✅ " if draft.get("config_type_id") == ct.id else ""
        rows.append(
            [InlineKeyboardButton(text=f"{mark}🧩 {ct.name}", callback_data=f"dc_b:ct:{ct.id}")]
        )
    if draft.get("discount_type") != DiscountType.FREE_CONFIG.value:
        mark_all = "✅ " if not draft.get("config_type_id") else ""
        rows.append(
            [InlineKeyboardButton(text=f"{mark_all}🌐 همه انواع کانفیگ", callback_data="dc_b:ct:0")]
        )
    rows.append([InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="dc_b:back")])
    await safe_edit_message(
        query,
        text="🧩 نوع کانفیگ مجاز برای این کد را انتخاب کنید (پس از انتخاب می‌توانید بسته‌های دقیق آن را تیک بزنید):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


async def _render_dc_builder_pkgs(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager, ct_id: int
) -> None:
    data = await state.get_data()
    draft = data.get("dc_draft") or _default_discount_draft()
    selected = [int(x) for x in draft.get("allowed_pkg_ids") or []]
    async with db_manager.session() as session:
        pkgs = await PackageRepository(session).list_for_config_type(ct_id, active_only=False)
    rows: list[list[InlineKeyboardButton]] = []
    for p in pkgs:
        mark = "✅" if p.id in selected else "⬜"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"\u200f{mark} {p.name} ({to_persian_digits(f'{p.price_toman:,}')} ت)",
                    callback_data=f"dc_b:pkg:{p.id}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="🌐 همه بسته‌های این نوع", callback_data="dc_b:pkg:0")])
    rows.append(
        [
            InlineKeyboardButton(
                text=f"✅ تأیید ({len(selected)} بسته)" if selected else "✅ تأیید (همه بسته‌ها)",
                callback_data="dc_b:back",
            )
        ]
    )
    await safe_edit_message(
        query,
        text=(
            "📦 <b>انتخاب بسته‌های مجاز:</b>\n"
            "بسته‌های مشمول را تیک بزنید (کاربر صرفاً یک‌بار می‌تواند یکی از همین بسته‌ها را بگیرد):"
        ),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@router.callback_query(F.data.startswith("dc_b:ct:"))
async def cb_dc_builder_ct(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    ct_id = int(query.data.split(":")[2])
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    draft["config_type_id"] = ct_id if ct_id > 0 else None
    draft["allowed_pkg_ids"] = []
    await state.update_data(dc_draft=draft)
    if ct_id > 0:
        async with db_manager.session() as session:
            pkgs = await PackageRepository(session).list_for_config_type(ct_id, active_only=False)
        if pkgs:
            await _render_dc_builder_pkgs(query, state, db_manager, ct_id)
            await query.answer()
            return
    await _show_dc_draft(query, state, db_manager)
    await query.answer()


@router.callback_query(F.data.startswith("dc_b:pkg:"))
async def cb_dc_builder_pkg(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    pkg_id = int(query.data.split(":")[2])
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    ct_id = draft.get("config_type_id")
    if pkg_id == 0:
        draft["allowed_pkg_ids"] = []
        await state.update_data(dc_draft=draft)
        await _show_dc_draft(query, state, db_manager)
        await query.answer()
        return
    sel = [int(x) for x in draft.get("allowed_pkg_ids") or []]
    if pkg_id in sel:
        sel.remove(pkg_id)
    else:
        sel.append(pkg_id)
    draft["allowed_pkg_ids"] = sel
    await state.update_data(dc_draft=draft)
    if ct_id:
        await _render_dc_builder_pkgs(query, state, db_manager, int(ct_id))
    else:
        await _show_dc_draft(query, state, db_manager)
    await query.answer()


@router.callback_query(F.data == "dc_b:target")
async def cb_dc_builder_target(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminDiscountsSG.dc_input_target)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🌐 عمومی (همه کاربران)", callback_data="dc_b:tgt:all")],
            [InlineKeyboardButton(text="📋 انتخاب از مشتریان اخیر", callback_data="dc_b:tgt:pick")],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="dc_b:back")],
        ]
    )
    await safe_edit_message(
        query,
        text=(
            "👤 <b>مخاطب کد تخفیف:</b>\n\n"
            "برای اختصاص به یک کلاینت خاص، <b>آیدی عددی تلگرام</b>، <b>@username</b>، "
            "<b>نام اشتراک</b> را بفرستید یا پیامی از او فوروارد کنید:"
        ),
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data == "dc_b:tgt:all")
async def cb_dc_builder_tgt_all(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    draft["owner_tg_id"] = None
    draft["owner_label"] = None
    await state.update_data(dc_draft=draft)
    await _show_dc_draft(query, state, db_manager)
    await query.answer()


@router.callback_query(F.data == "dc_b:tgt:pick")
async def cb_dc_builder_tgt_pick(query: CallbackQuery, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        customers = await CustomerRepository(session).list_recent(limit=10)
    if not customers:
        await query.answer("کاربری ثبت نشده است.", show_alert=True)
        return
    rows: list[list[InlineKeyboardButton]] = []
    for cu in customers:
        u_tag = f" (@{cu.username})" if cu.username else ""
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"👤 {cu.full_name}{u_tag} [{cu.telegram_id}]",
                    callback_data=f"dc_b:tgtid:{cu.telegram_id}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="🌐 عمومی (همه)", callback_data="dc_b:tgt:all")])
    rows.append([InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="dc_b:back")])
    await safe_edit_message(
        query,
        text="👥 مشتری مورد نظر را انتخاب کنید:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data.startswith("dc_b:tgtid:"))
async def cb_dc_builder_tgt_id(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    tg_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        cu = await CustomerRepository(session).get_by_id(tg_id)
    lbl = f"@{cu.username}" if cu and cu.username else (cu.full_name if cu else str(tg_id))
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    draft["owner_tg_id"] = tg_id
    draft["owner_label"] = f"{lbl} [{tg_id}]"
    await state.update_data(dc_draft=draft)
    await _show_dc_draft(query, state, db_manager)
    await query.answer()


@router.message(AdminDiscountsSG.dc_input_target)
async def msg_dc_builder_target(message: Message, state: FSMContext, db_manager: DatabaseManager):
    owner_id: int | None = None
    owner_lbl: str | None = None
    if message.forward_from:
        owner_id = message.forward_from.id
        owner_lbl = message.forward_from.full_name
    else:
        raw = _normalize_digits(message.text or "")
        if raw == "0":
            data = await state.get_data()
            draft = dict(data.get("dc_draft") or _default_discount_draft())
            draft["owner_tg_id"] = None
            draft["owner_label"] = None
            await state.update_data(dc_draft=draft)
            await _show_dc_draft(message, state, db_manager)
            return
        if raw.isdigit() and int(raw) > 0:
            owner_id = int(raw)
            owner_lbl = raw
        elif raw:
            async with db_manager.session() as session:
                cust = await CustomerRepository(session).get_by_username(raw)
                if cust:
                    owner_id = cust.telegram_id
                    owner_lbl = f"@{cust.username}" if cust.username else cust.full_name
                else:
                    bu = await UserRepository(session).get_by_name(raw)
                    if bu and bu.customer_tg_id:
                        owner_id = bu.customer_tg_id
                        owner_lbl = f"{bu.name} [{owner_id}]"

    if not owner_id:
        await message.answer(
            "❌ کلاینت یافت نشد! آیدی عددی، @username یا نام اشتراک معتبر بفرستید."
        )
        return
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    draft["owner_tg_id"] = owner_id
    draft["owner_label"] = owner_lbl or str(owner_id)
    await state.update_data(dc_draft=draft)
    await _show_dc_draft(message, state, db_manager)


@router.callback_query(F.data == "dc_b:dur")
async def cb_dc_builder_dur(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminDiscountsSG.dc_input_dur)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⏱ ۶ ساعت", callback_data="dc_b:setdur:6"),
                InlineKeyboardButton(text="📅 ۱ روز", callback_data="dc_b:setdur:24"),
                InlineKeyboardButton(text="📅 ۷ روز", callback_data="dc_b:setdur:168"),
            ],
            [
                InlineKeyboardButton(text="📅 ۳۰ روز", callback_data="dc_b:setdur:720"),
                InlineKeyboardButton(text="♾ نامحدود", callback_data="dc_b:setdur:0"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="dc_b:back")],
        ]
    )
    await safe_edit_message(
        query,
        text="⏳ مهلت اعتبار کد را انتخاب کنید یا تایپ نمایید (مثلاً <code>12h</code> یا <code>10d</code> یا <code>0</code>):",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("dc_b:setdur:"))
async def cb_dc_builder_setdur(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    hours = int(query.data.split(":")[2])
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    draft["valid_hours"] = hours
    await state.update_data(dc_draft=draft)
    await _show_dc_draft(query, state, db_manager)
    await query.answer()


@router.message(AdminDiscountsSG.dc_input_dur)
async def msg_dc_builder_dur(message: Message, state: FSMContext, db_manager: DatabaseManager):
    hours = _parse_duration_hours(message.text or "")
    if hours is None:
        await message.answer(
            "⚠️ فرمت نامعتبر! مثلاً <code>6h</code> یا <code>7d</code> یا <code>0</code> بفرستید.",
            parse_mode="HTML",
        )
        return
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    draft["valid_hours"] = hours
    await state.update_data(dc_draft=draft)
    await _show_dc_draft(message, state, db_manager)


@router.callback_query(F.data == "dc_b:uses")
async def cb_dc_builder_uses(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminDiscountsSG.dc_input_uses)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="۱ نفر", callback_data="dc_b:setuses:1"),
                InlineKeyboardButton(text="۱۰ نفر", callback_data="dc_b:setuses:10"),
                InlineKeyboardButton(text="۵۰ نفر", callback_data="dc_b:setuses:50"),
                InlineKeyboardButton(text="۱۰۰ نفر", callback_data="dc_b:setuses:100"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="dc_b:back")],
        ]
    )
    await safe_edit_message(
        query,
        text="👥 حداکثر تعداد کاربر مجاز برای استفاده از این کد را انتخاب یا تایپ کنید:",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("dc_b:setuses:"))
async def cb_dc_builder_setuses(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    uses = int(query.data.split(":")[2])
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    draft["max_uses"] = max(1, uses)
    await state.update_data(dc_draft=draft)
    await _show_dc_draft(query, state, db_manager)
    await query.answer()


@router.message(AdminDiscountsSG.dc_input_uses)
async def msg_dc_builder_uses(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = _normalize_digits(message.text or "")
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ عدد صحیح مثبت وارد کنید.")
        return
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    draft["max_uses"] = int(raw)
    await state.update_data(dc_draft=draft)
    await _show_dc_draft(message, state, db_manager)


@router.callback_query(F.data == "dc_b:tog_fp")
async def cb_dc_builder_tog_fp(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    data = await state.get_data()
    draft = dict(data.get("dc_draft") or _default_discount_draft())
    draft["first_only"] = not bool(draft.get("first_only", False))
    await state.update_data(dc_draft=draft)
    await _show_dc_draft(query, state, db_manager)
    await query.answer()


@router.callback_query(F.data == "dc_b:save")
async def cb_dc_builder_save(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    data = await state.get_data()
    draft = data.get("dc_draft")
    if not draft:
        await query.answer("پیش‌نویس منقضی شده است.", show_alert=True)
        return

    dtype = draft["discount_type"]
    ct_id = draft.get("config_type_id")
    if dtype == DiscountType.FREE_CONFIG.value and not ct_id:
        await query.answer(
            "⚠️ برای کد خرید رایگان ابتدا «نوع کانفیگ» را انتخاب کنید!", show_alert=True
        )
        return

    code_str = str(draft["code"]).strip().upper()
    valid_hours = int(draft.get("valid_hours", 0))
    valid_until = (
        datetime.now(timezone.utc) + timedelta(hours=valid_hours) if valid_hours > 0 else None
    )
    allowed_ids = [int(x) for x in draft.get("allowed_pkg_ids") or []]
    allowed_str = ",".join(str(x) for x in allowed_ids) if allowed_ids else None

    async with db_manager.session() as session:
        repo = DiscountRepository(session)
        existing = await repo.get_by_code(code_str)
        if existing:
            await query.answer(
                f"⚠️ کد «{code_str}» قبلاً وجود دارد! نام دیگری انتخاب کنید یا تصادفی بزنید.",
                show_alert=True,
            )
            return
        dc = await repo.create(
            code=code_str,
            discount_type=dtype,
            value=int(draft["value"]),
            valid_until=valid_until,
            max_uses=max(1, int(draft.get("max_uses", 1))),
            owner_tg_id=draft.get("owner_tg_id"),
            target_config_type_id=ct_id,
            allowed_package_ids=allowed_str,
            is_first_purchase_only=bool(draft.get("first_only", False)),
        )

    await state.clear()
    await query.answer("✅ کد تخفیف ساخته و فعال شد!")
    await _render_dc_detail(query, db_manager, dc.id)


@router.callback_query(F.data == "adm:campaigns")
async def cb_campaigns_menu(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        camps = await CampaignRepository(session).list_all(active_only=False)

    lines = [
        "🎯 <b>مدیریت کمپین‌ها و ایونت‌های پاداش</b>\n",
        "<i>۶ مدل ضدسوءاستفاده: دعوت به ربات، عضویت در کانال، عضوگیری کانال، ایونت زمان‌دار، خرید مکرر و اولین شارژ زیرمجموعه</i>",
    ]
    rows: list[list[InlineKeyboardButton]] = []
    for c in camps:
        st = "🟢" if c.is_active else "⚫"
        t_lbl = CAMPAIGN_TYPE_LABELS.get(c.campaign_type, c.campaign_type)
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"\u200f{st} {c.name} — {t_lbl}",
                    callback_data=f"adm:camp_view:{c.id}",
                )
            ]
        )

    rows.append([InlineKeyboardButton(text="➕ ساخت کمپین جدید", callback_data="adm:camp_add")])
    rows.append(
        [InlineKeyboardButton(text="🤝 تنظیمات سریع دعوت کلاسیک", callback_data="adm:ref_settings")]
    )
    rows.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:discounts"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    await safe_edit_message(
        query, text="\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await query.answer()


async def _render_camp_detail(
    query: CallbackQuery, db_manager: DatabaseManager, camp_id: int
) -> None:
    async with db_manager.session() as session:
        camp = await CampaignRepository(session).get_by_id(camp_id)
        if not camp:
            await query.answer("کمپین یافت نشد.", show_alert=True)
            return
        cts = await ConfigTypeRepository(session).list_all(active_only=False)
        ct_map = {ct.id: ct.name for ct in cts}
        pkg_map: dict[int, str] = {}
        pkg_repo = PackageRepository(session)
        for ct in cts:
            for p in await pkg_repo.list_for_config_type(ct.id, active_only=False):
                pkg_map[p.id] = p.name

    chs = parse_channels_json(camp.channels_json)
    ch_lines = (
        "\n".join(f"  • {c.get('title')} (<code>{c.get('chat_id')}</code>)" for c in chs)
        if chs
        else "  — ندارد"
    )
    r_ct = ct_map.get(camp.reward_config_type_id) if camp.reward_config_type_id else None
    r_lbl = format_discount_label(camp.reward_discount_type, camp.reward_value, r_ct)
    r_scope = _format_scope_summary(
        camp.reward_config_type_id,
        parse_allowed_package_ids(camp.reward_allowed_package_ids),
        ct_map,
        pkg_map,
    )
    ends_str = format_jalali_date(camp.ends_at, include_time=True) if camp.ends_at else "♾ نامحدود"
    st_lbl = "🟢 فعال" if camp.is_active else "⚫ غیرفعال"
    tot_cap = (
        f"{camp.total_claims_count} / {camp.max_total_claims}"
        if camp.max_total_claims > 0
        else f"{camp.total_claims_count} / ∞"
    )
    user_cap = f"{camp.max_claims_per_user} بار" if camp.max_claims_per_user > 0 else "♾ نامحدود"

    text = (
        f"🎯 <b>کارت مدیریت کمپین: {camp.name}</b>\n\n"
        f"📌 مدل: <b>{CAMPAIGN_TYPE_LABELS.get(camp.campaign_type, camp.campaign_type)}</b>\n"
        f"وضعیت: <b>{st_lbl}</b>\n"
        f"🔢 حد نصاب: <b>{camp.threshold}</b>  |  💵 کف مبلغ: <b>{camp.min_amount_toman:,} ت</b>\n"
        f"⏳ پایان کمپین: <b>{ends_str}</b>\n"
        f"🌍 مصرف کل: <b>{tot_cap}</b>  |  👤 سقف هر کاربر: <b>{user_cap}</b>\n"
        f"🎁 جایزه: <b>{r_lbl}</b>\n"
        f"📦 محدوده جایزه: <b>{r_scope}</b>\n"
        f"⏱ اعتبار کد جایزه: <b>{_format_hours_label(camp.reward_valid_hours)}</b>\n"
        f"🔒 قفل ضدسوءاستفاده: <b>{'فعال' if camp.lock_until_used else 'خاموش'}</b>\n"
    )
    if chs:
        text += f"📢 کانال‌های هدف ({len(chs)}):\n{ch_lines}\n"

    tog_lbl = "🔴 غیرفعال کردن" if camp.is_active else "🟢 فعال کردن"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=tog_lbl, callback_data=f"adm:camp_tog:{camp.id}"),
                InlineKeyboardButton(
                    text=f"🔒 قفل: {'فعال' if camp.lock_until_used else 'خاموش'}",
                    callback_data=f"adm:camp_lock:{camp.id}",
                ),
            ],
            [InlineKeyboardButton(text="🗑 حذف کمپین", callback_data=f"adm:camp_del_ask:{camp.id}")],
            [
                InlineKeyboardButton(text="🔙 لیست کمپین‌ها", callback_data="adm:campaigns"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)


@router.callback_query(F.data.startswith("adm:camp_view:"))
async def cb_camp_view(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    camp_id = int(query.data.split(":")[2])
    await _render_camp_detail(query, db_manager, camp_id)
    await query.answer()


@router.callback_query(F.data.startswith("adm:camp_tog:"))
async def cb_camp_tog(query: CallbackQuery, db_manager: DatabaseManager):
    camp_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        st = await CampaignRepository(session).toggle_active(camp_id)
    if st is None:
        await query.answer("کمپین یافت نشد.", show_alert=True)
        return
    await query.answer("🟢 فعال شد" if st else "🔴 غیرفعال شد")
    await _render_camp_detail(query, db_manager, camp_id)


@router.callback_query(F.data.startswith("adm:camp_lock:"))
async def cb_camp_lock_toggle(query: CallbackQuery, db_manager: DatabaseManager):
    camp_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        repo = CampaignRepository(session)
        camp = await repo.get_by_id(camp_id)
        if not camp:
            await query.answer("کمپین یافت نشد.", show_alert=True)
            return
        await repo.update(camp_id, lock_until_used=not camp.lock_until_used)
    await query.answer("✅ تنظیم قفل ضدسوءاستفاده تغییر کرد.")
    await _render_camp_detail(query, db_manager, camp_id)


@router.callback_query(F.data.startswith("adm:camp_del_ask:"))
async def cb_camp_del_ask(query: CallbackQuery, db_manager: DatabaseManager):
    camp_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        camp = await CampaignRepository(session).get_by_id(camp_id)
    if not camp:
        await query.answer("کمپین یافت نشد.", show_alert=True)
        return
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ بله، حذف شود", callback_data=f"adm:camp_del_ok:{camp.id}"
                ),
                InlineKeyboardButton(
                    text="❌ خیر، بازگشت", callback_data=f"adm:camp_view:{camp.id}"
                ),
            ]
        ]
    )
    await safe_edit_message(
        query,
        text=f"⚠️ آیا از حذف کامل کمپین <b>«{camp.name}»</b> مطمئن هستید؟",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("adm:camp_del_ok:"))
async def cb_camp_del_ok(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    camp_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await CampaignRepository(session).delete(camp_id)
    await query.answer("🗑 کمپین حذف شد.")
    await cb_campaigns_menu(query, state, db_manager)


@router.callback_query(F.data == "adm:camp_add")
async def cb_camp_add_pick_model(query: CallbackQuery, state: FSMContext):
    await state.clear()
    rows = [
        [
            InlineKeyboardButton(
                text="🤖 دعوت به ربات",
                callback_data=f"camp_b:init:{CampaignType.BOT_REFERRAL.value}",
            ),
            InlineKeyboardButton(
                text="📢 عضویت در کانال(ها)",
                callback_data=f"camp_b:init:{CampaignType.CHANNEL_JOIN.value}",
            ),
        ],
        [
            InlineKeyboardButton(
                text="📣 عضو آوردن برای کانال(ها)",
                callback_data=f"camp_b:init:{CampaignType.CHANNEL_REFERRAL.value}",
            ),
            InlineKeyboardButton(
                text="💳 اولین شارژ زیرمجموعه",
                callback_data=f"camp_b:init:{CampaignType.REFERRAL_FIRST_TOPUP.value}",
            ),
        ],
        [
            InlineKeyboardButton(
                text="🛒 خرید مکرر (وفاداری)",
                callback_data=f"camp_b:init:{CampaignType.REPEAT_PURCHASE.value}",
            ),
            InlineKeyboardButton(
                text="⏰ ایونت زمان‌دار",
                callback_data=f"camp_b:init:{CampaignType.TIME_EVENT.value}",
            ),
        ],
        [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:campaigns")],
    ]
    await safe_edit_message(
        query,
        text=(
            "➕ <b>ساخت کمپین جدید — انتخاب مدل کسب تخفیف:</b>\n\n"
            "• <b>دعوت به ربات:</b> با دعوت تعداد مشخص کاربر به ربات\n"
            "• <b>عضویت در کانال(ها):</b> عضویت کاربر در کانال‌های تعیین‌شده\n"
            "• <b>عضو آوردن برای کانال(ها):</b> جذب زیرمجموعه عضو در تمام کانال‌های هدف\n"
            "• <b>اولین شارژ زیرمجموعه:</b> پس از تأیید رسید اولِ کاربر دعوت‌شده\n"
            "• <b>خرید مکرر:</b> مثلاً پس از ۴ خرید پولی، تخفیف برای خرید ۵ام\n"
            "• <b>ایونت زمان‌دار:</b> کمپین عمومی فعال تا زمان مشخص"
        ),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


@router.callback_query(F.data.startswith("camp_b:init:"))
async def cb_camp_builder_init(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    ctype = query.data.split(":")[2]
    await state.update_data(camp_draft=_default_campaign_draft(ctype))
    await _show_camp_draft(query, state, db_manager)
    await query.answer()


@router.callback_query(F.data == "camp_b:back")
async def cb_camp_builder_back(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    await _show_camp_draft(query, state, db_manager)
    await query.answer()


@router.callback_query(F.data == "camp_b:name")
async def cb_camp_builder_name(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminDiscountsSG.camp_input_name)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="camp_b:back")]
        ]
    )
    await safe_edit_message(
        query,
        text="✏️ نام دلخواه برای این کمپین وارد کنید (مثلاً <code>جشنواره بهار</code>):",
        reply_markup=kb,
    )
    await query.answer()


@router.message(AdminDiscountsSG.camp_input_name)
async def msg_camp_builder_name(message: Message, state: FSMContext, db_manager: DatabaseManager):
    name = (message.text or "").strip()
    if len(name) < 2 or len(name) > 80:
        await message.answer("⚠️ نام کمپین باید بین ۲ تا ۸۰ کاراکتر باشد.")
        return
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or _default_campaign_draft(CampaignType.BOT_REFERRAL.value))
    draft["name"] = name
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(message, state, db_manager)


async def _render_camp_channels_manager(target: CallbackQuery | Message, state: FSMContext) -> None:
    data = await state.get_data()
    draft = data.get("camp_draft") or {}
    channels: list[dict] = list(draft.get("channels") or [])
    await state.set_state(AdminDiscountsSG.camp_input_channel)

    lines = [
        f"📢 <b>کانال‌ها و گروه‌های هدف کمپین ({len(channels)} مورد)</b>\n",
        "آیدی کانال/گروه (مثل <code>@mychannel</code> یا <code>-100...</code>) را همینجا بفرستید تا پس از بررسی عضویت ربات اضافه شود.",
    ]
    rows: list[list[InlineKeyboardButton]] = []
    for idx, ch in enumerate(channels):
        lines.append(f"• {ch.get('title')} (<code>{ch.get('chat_id')}</code>)")
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"🗑 حذف {ch.get('title', ch['chat_id'])}",
                    callback_data=f"camp_b:ch_rm:{idx}",
                )
            ]
        )
    rows.append(
        [InlineKeyboardButton(text="✅ تأیید و بازگشت به کمپین", callback_data="camp_b:back")]
    )
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    if isinstance(target, CallbackQuery):
        await safe_edit_message(target, text="\n".join(lines), reply_markup=kb)
    else:
        await target.answer("\n".join(lines), reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data == "camp_b:channels")
async def cb_camp_builder_channels(query: CallbackQuery, state: FSMContext):
    await _render_camp_channels_manager(query, state)
    await query.answer()


@router.callback_query(F.data.startswith("camp_b:ch_rm:"))
async def cb_camp_builder_ch_rm(query: CallbackQuery, state: FSMContext):
    idx = int(query.data.split(":")[2])
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    channels = list(draft.get("channels") or [])
    if 0 <= idx < len(channels):
        channels.pop(idx)
    draft["channels"] = channels
    await state.update_data(camp_draft=draft)
    await _render_camp_channels_manager(query, state)
    await query.answer("🗑 کانال از لیست حذف شد.")


@router.message(AdminDiscountsSG.camp_input_channel)
async def msg_camp_builder_channel(message: Message, state: FSMContext):
    ident = parse_chat_identifier(message.text or "")
    if ident is None:
        await message.answer(
            "⚠️ آیدی نامعتبر است! مانند <code>@channel</code> یا <code>-100...</code> بفرستید.",
            parse_mode="HTML",
        )
        return
    ok, info, err = await verify_bot_in_chat(message.bot, ident)
    if not ok or not info:
        await message.answer(err, parse_mode="HTML")
        return
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    channels = list(draft.get("channels") or [])
    if not any(int(c["chat_id"]) == int(info["chat_id"]) for c in channels):
        channels.append(info)
    draft["channels"] = channels
    await state.update_data(camp_draft=draft)
    await message.answer(
        f"✅ کانال/گروه <b>{info['title']}</b> بررسی و اضافه شد!", parse_mode="HTML"
    )
    await _render_camp_channels_manager(message, state)


@router.callback_query(F.data == "camp_b:threshold")
async def cb_camp_builder_threshold(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminDiscountsSG.camp_input_threshold)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="۲", callback_data="camp_b:setthr:2"),
                InlineKeyboardButton(text="۳", callback_data="camp_b:setthr:3"),
                InlineKeyboardButton(text="۴", callback_data="camp_b:setthr:4"),
                InlineKeyboardButton(text="۵", callback_data="camp_b:setthr:5"),
                InlineKeyboardButton(text="۱۰", callback_data="camp_b:setthr:10"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="camp_b:back")],
        ]
    )
    await safe_edit_message(
        query,
        text="🔢 عدد حد نصاب (تعداد دعوت یا تعداد خرید پولی) را انتخاب یا تایپ کنید:",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("camp_b:setthr:"))
async def cb_camp_builder_setthr(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    val = max(1, int(query.data.split(":")[2]))
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["threshold"] = val
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(query, state, db_manager)
    await query.answer()


@router.message(AdminDiscountsSG.camp_input_threshold)
async def msg_camp_builder_threshold(
    message: Message, state: FSMContext, db_manager: DatabaseManager
):
    raw = _normalize_digits(message.text or "")
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ عدد صحیح مثبت وارد کنید.")
        return
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["threshold"] = int(raw)
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(message, state, db_manager)


@router.callback_query(F.data == "camp_b:min_amt")
async def cb_camp_builder_min_amt(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminDiscountsSG.camp_input_min_amt)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="بدون کف (۰)", callback_data="camp_b:setmin:0"),
                InlineKeyboardButton(text="۵۰,۰۰۰ ت", callback_data="camp_b:setmin:50000"),
                InlineKeyboardButton(text="۱۰۰,۰۰۰ ت", callback_data="camp_b:setmin:100000"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="camp_b:back")],
        ]
    )
    await safe_edit_message(
        query,
        text="💵 حداقل مبلغ معتبر (به تومان) را انتخاب یا تایپ کنید (۰ = بدون حداقل):",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("camp_b:setmin:"))
async def cb_camp_builder_setmin(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    amt = max(0, int(query.data.split(":")[2]))
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["min_amount_toman"] = amt
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(query, state, db_manager)
    await query.answer()


@router.message(AdminDiscountsSG.camp_input_min_amt)
async def msg_camp_builder_min_amt(
    message: Message, state: FSMContext, db_manager: DatabaseManager
):
    raw = _normalize_digits(message.text or "")
    if not raw.isdigit():
        await message.answer("⚠️ مبلغ صحیح (یا 0) وارد کنید.")
        return
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["min_amount_toman"] = int(raw)
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(message, state, db_manager)


@router.callback_query(F.data == "camp_b:dur")
async def cb_camp_builder_dur(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminDiscountsSG.camp_input_dur)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⏱ ۱۲ ساعت", callback_data="camp_b:setdur:12"),
                InlineKeyboardButton(text="📅 ۱ روز", callback_data="camp_b:setdur:24"),
                InlineKeyboardButton(text="📅 ۷ روز", callback_data="camp_b:setdur:168"),
                InlineKeyboardButton(text="📅 ۳۰ روز", callback_data="camp_b:setdur:720"),
            ],
            [InlineKeyboardButton(text="♾ نامحدود (بدون انقضا)", callback_data="camp_b:setdur:0")],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="camp_b:back")],
        ]
    )
    await safe_edit_message(
        query,
        text="⏰ تاریخ انقضای کمپین را انتخاب یا تایپ کنید (مثلاً <code>48h</code> یا <code>7d</code> یا <code>0</code> برای نامحدود):",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("camp_b:setdur:"))
async def cb_camp_builder_setdur(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    hours = max(0, int(query.data.split(":")[2]))
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["duration_hours"] = hours
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(query, state, db_manager)
    await query.answer()


@router.message(AdminDiscountsSG.camp_input_dur)
async def msg_camp_builder_dur(message: Message, state: FSMContext, db_manager: DatabaseManager):
    hours = _parse_duration_hours(message.text or "")
    if hours is None or hours < 0:
        await message.answer(
            "⚠️ مدت معتبر وارد کنید (مثلاً <code>24h</code> یا <code>7d</code> یا <code>0</code>).",
            parse_mode="HTML",
        )
        return
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["duration_hours"] = hours
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(message, state, db_manager)


@router.callback_query(F.data == "camp_b:max_total")
async def cb_camp_builder_max_total(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminDiscountsSG.camp_input_max_total)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="♾ نامحدود", callback_data="camp_b:setmt:0"),
                InlineKeyboardButton(text="۲۰ بار", callback_data="camp_b:setmt:20"),
                InlineKeyboardButton(text="۵۰ بار", callback_data="camp_b:setmt:50"),
                InlineKeyboardButton(text="۱۰۰ بار", callback_data="camp_b:setmt:100"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="camp_b:back")],
        ]
    )
    await safe_edit_message(
        query,
        text="🌍 حداکثر تعداد استفادهٔ کل این کمپین در میان همهٔ کاربران (پس از رسیدن به این عدد کمپین خودکار تمام می‌شود؛ <code>0</code> = نامحدود):",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("camp_b:setmt:"))
async def cb_camp_builder_set_max_total(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    val = max(0, int(query.data.split(":")[2]))
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["max_total_claims"] = val
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(query, state, db_manager)
    await query.answer()


@router.message(AdminDiscountsSG.camp_input_max_total)
async def msg_camp_builder_max_total(
    message: Message, state: FSMContext, db_manager: DatabaseManager
):
    raw = _normalize_digits(message.text or "")
    if not raw.isdigit():
        await message.answer("⚠️ عدد صحیح غیرمنفی (یا 0 برای نامحدود) وارد کنید.")
        return
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["max_total_claims"] = int(raw)
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(message, state, db_manager)


@router.callback_query(F.data == "camp_b:max_user")
async def cb_camp_builder_max_user(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminDiscountsSG.camp_input_max_user)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="♾ نامحدود", callback_data="camp_b:setmu:0"),
                InlineKeyboardButton(text="۱ بار", callback_data="camp_b:setmu:1"),
                InlineKeyboardButton(text="۳ بار", callback_data="camp_b:setmu:3"),
                InlineKeyboardButton(text="۵ بار", callback_data="camp_b:setmu:5"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="camp_b:back")],
        ]
    )
    await safe_edit_message(
        query,
        text="👤 هر کاربر حداکثر چند بار می‌تواند از این کمپین کد تخفیف بگیرد؟ (<code>0</code> = نامحدود):",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("camp_b:setmu:"))
async def cb_camp_builder_set_max_user(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    val = max(0, int(query.data.split(":")[2]))
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["max_claims_per_user"] = val
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(query, state, db_manager)
    await query.answer()


@router.message(AdminDiscountsSG.camp_input_max_user)
async def msg_camp_builder_max_user(
    message: Message, state: FSMContext, db_manager: DatabaseManager
):
    raw = _normalize_digits(message.text or "")
    if not raw.isdigit():
        await message.answer("⚠️ عدد صحیح غیرمنفی (یا 0 برای نامحدود) وارد کنید.")
        return
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["max_claims_per_user"] = int(raw)
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(message, state, db_manager)


@router.callback_query(F.data.startswith("camp_b:rtype:"))
async def cb_camp_builder_rtype(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    rtype = query.data.split(":")[2]
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["reward_discount_type"] = rtype
    if rtype == DiscountType.FREE_CONFIG.value:
        draft["reward_value"] = 100
    elif rtype == DiscountType.PERCENT.value and int(draft.get("reward_value", 20)) > 100:
        draft["reward_value"] = 20
    elif rtype == DiscountType.FIXED.value and int(draft.get("reward_value", 20)) <= 100:
        draft["reward_value"] = 50000
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(query, state, db_manager)
    await query.answer()


@router.callback_query(F.data == "camp_b:rval")
async def cb_camp_builder_rval(query: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    draft = data.get("camp_draft") or {}
    rtype = draft.get("reward_discount_type", DiscountType.PERCENT.value)
    await state.set_state(AdminDiscountsSG.camp_input_rval)
    if rtype == DiscountType.PERCENT.value:
        rows = [
            [
                InlineKeyboardButton(text="۱۰٪", callback_data="camp_b:setrval:10"),
                InlineKeyboardButton(text="۲۰٪", callback_data="camp_b:setrval:20"),
                InlineKeyboardButton(text="۳۰٪", callback_data="camp_b:setrval:30"),
                InlineKeyboardButton(text="۵۰٪", callback_data="camp_b:setrval:50"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="camp_b:back")],
        ]
        txt = "📊 درصد تخفیف جایزه (۱ تا ۱۰۰) را انتخاب یا تایپ کنید:"
    else:
        rows = [
            [
                InlineKeyboardButton(text="۲۰,۰۰۰ ت", callback_data="camp_b:setrval:20000"),
                InlineKeyboardButton(text="۵۰,۰۰۰ ت", callback_data="camp_b:setrval:50000"),
                InlineKeyboardButton(text="۱۰۰,۰۰۰ ت", callback_data="camp_b:setrval:100000"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="camp_b:back")],
        ]
        txt = "💵 مبلغ تخفیف جایزه (به تومان) را انتخاب یا تایپ کنید:"
    await safe_edit_message(
        query, text=txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await query.answer()


@router.callback_query(F.data.startswith("camp_b:setrval:"))
async def cb_camp_builder_setrval(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    val = int(query.data.split(":")[2])
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["reward_value"] = val
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(query, state, db_manager)
    await query.answer()


@router.message(AdminDiscountsSG.camp_input_rval)
async def msg_camp_builder_rval(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = _normalize_digits(message.text or "")
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ عدد صحیح مثبت وارد کنید.")
        return
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    val = int(raw)
    if draft.get("reward_discount_type") == DiscountType.PERCENT.value and val > 100:
        await message.answer("⚠️ درصد تخفیف باید بین ۱ تا ۱۰۰ باشد.")
        return
    draft["reward_value"] = val
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(message, state, db_manager)


@router.callback_query(F.data == "camp_b:rscope")
async def cb_camp_builder_rscope(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    data = await state.get_data()
    draft = data.get("camp_draft") or {}
    async with db_manager.session() as session:
        cts = await ConfigTypeRepository(session).list_all(active_only=False)
    rows: list[list[InlineKeyboardButton]] = []
    for ct in cts:
        mark = "✅ " if draft.get("reward_config_type_id") == ct.id else ""
        rows.append(
            [InlineKeyboardButton(text=f"{mark}🧩 {ct.name}", callback_data=f"camp_b:rct:{ct.id}")]
        )
    if draft.get("reward_discount_type") != DiscountType.FREE_CONFIG.value:
        mark_all = "✅ " if not draft.get("reward_config_type_id") else ""
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{mark_all}🌐 همه انواع کانفیگ", callback_data="camp_b:rct:0"
                )
            ]
        )
    rows.append([InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="camp_b:back")])
    await safe_edit_message(
        query,
        text="🧩 نوع کانفیگ مجاز برای کد جایزه این کمپین را انتخاب کنید:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await query.answer()


async def _render_camp_builder_rpkgs(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager, ct_id: int
) -> None:
    data = await state.get_data()
    draft = data.get("camp_draft") or {}
    selected = [int(x) for x in draft.get("reward_allowed_pkg_ids") or []]
    async with db_manager.session() as session:
        pkgs = await PackageRepository(session).list_for_config_type(ct_id, active_only=False)
    rows: list[list[InlineKeyboardButton]] = []
    for p in pkgs:
        mark = "✅" if p.id in selected else "⬜"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"\u200f{mark} {p.name} ({to_persian_digits(f'{p.price_toman:,}')} ت)",
                    callback_data=f"camp_b:rpkg:{p.id}",
                )
            ]
        )
    rows.append(
        [InlineKeyboardButton(text="🌐 همه بسته‌های این نوع", callback_data="camp_b:rpkg:0")]
    )
    rows.append(
        [
            InlineKeyboardButton(
                text=f"✅ تأیید ({len(selected)} بسته)" if selected else "✅ تأیید (همه بسته‌ها)",
                callback_data="camp_b:back",
            )
        ]
    )
    await safe_edit_message(
        query,
        text="📦 بسته‌های مجاز برای کد جایزه را تیک بزنید (کاربر صرفاً یک‌بار می‌تواند یکی از همین بسته‌ها را بگیرد):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@router.callback_query(F.data.startswith("camp_b:rct:"))
async def cb_camp_builder_rct(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    ct_id = int(query.data.split(":")[2])
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["reward_config_type_id"] = ct_id if ct_id > 0 else None
    draft["reward_allowed_pkg_ids"] = []
    await state.update_data(camp_draft=draft)
    if ct_id > 0:
        async with db_manager.session() as session:
            pkgs = await PackageRepository(session).list_for_config_type(ct_id, active_only=False)
        if pkgs:
            await _render_camp_builder_rpkgs(query, state, db_manager, ct_id)
            await query.answer()
            return
    await _show_camp_draft(query, state, db_manager)
    await query.answer()


@router.callback_query(F.data.startswith("camp_b:rpkg:"))
async def cb_camp_builder_rpkg(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    pkg_id = int(query.data.split(":")[2])
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    ct_id = draft.get("reward_config_type_id")
    if pkg_id == 0:
        draft["reward_allowed_pkg_ids"] = []
        await state.update_data(camp_draft=draft)
        await _show_camp_draft(query, state, db_manager)
        await query.answer()
        return
    sel = [int(x) for x in draft.get("reward_allowed_pkg_ids") or []]
    if pkg_id in sel:
        sel.remove(pkg_id)
    else:
        sel.append(pkg_id)
    draft["reward_allowed_pkg_ids"] = sel
    await state.update_data(camp_draft=draft)
    if ct_id:
        await _render_camp_builder_rpkgs(query, state, db_manager, int(ct_id))
    else:
        await _show_camp_draft(query, state, db_manager)
    await query.answer()


@router.callback_query(F.data == "camp_b:rvalid")
async def cb_camp_builder_rvalid(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminDiscountsSG.camp_input_rvalid)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📅 ۳ روز", callback_data="camp_b:setrv:72"),
                InlineKeyboardButton(text="📅 ۷ روز", callback_data="camp_b:setrv:168"),
                InlineKeyboardButton(text="📅 ۳۰ روز", callback_data="camp_b:setrv:720"),
                InlineKeyboardButton(text="♾ نامحدود", callback_data="camp_b:setrv:0"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="camp_b:back")],
        ]
    )
    await safe_edit_message(
        query,
        text="⏳ اعتبار کد تخفیفی که به کاربر جایزه داده می‌شود چقدر باشد؟ (مثلاً <code>48h</code> یا <code>7d</code> یا <code>0</code>):",
        reply_markup=kb,
    )
    await query.answer()


@router.callback_query(F.data.startswith("camp_b:setrv:"))
async def cb_camp_builder_setrv(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    hours = max(0, int(query.data.split(":")[2]))
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["reward_valid_hours"] = hours
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(query, state, db_manager)
    await query.answer()


@router.message(AdminDiscountsSG.camp_input_rvalid)
async def msg_camp_builder_rvalid(message: Message, state: FSMContext, db_manager: DatabaseManager):
    hours = _parse_duration_hours(message.text or "")
    if hours is None:
        await message.answer(
            "⚠️ فرمت نامعتبر! مثلاً <code>7d</code> یا <code>0</code> بفرستید.", parse_mode="HTML"
        )
        return
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["reward_valid_hours"] = hours
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(message, state, db_manager)


@router.callback_query(F.data == "camp_b:tog_lock")
async def cb_camp_builder_tog_lock(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    data = await state.get_data()
    draft = dict(data.get("camp_draft") or {})
    draft["lock_until_used"] = not bool(draft.get("lock_until_used", True))
    await state.update_data(camp_draft=draft)
    await _show_camp_draft(query, state, db_manager)
    await query.answer()


@router.callback_query(F.data == "camp_b:save")
async def cb_camp_builder_save(
    query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager
):
    data = await state.get_data()
    draft = data.get("camp_draft")
    if not draft:
        await query.answer("پیش‌نویس منقضی شده است.", show_alert=True)
        return

    ctype = draft["campaign_type"]
    channels = list(draft.get("channels") or [])
    if (
        ctype in (CampaignType.CHANNEL_JOIN.value, CampaignType.CHANNEL_REFERRAL.value)
        and not channels
    ):
        await query.answer("⚠️ ابتدا حداقل یک کانال/گروه هدف اضافه کنید!", show_alert=True)
        return
    if draft["reward_discount_type"] == DiscountType.FREE_CONFIG.value and not draft.get(
        "reward_config_type_id"
    ):
        await query.answer(
            "⚠️ برای جایزه خرید رایگان، «نوع کانفیگ» را انتخاب کنید!", show_alert=True
        )
        return
    dur_hours = int(draft.get("duration_hours", 0))
    if ctype == CampaignType.TIME_EVENT.value and dur_hours <= 0:
        await query.answer("⚠️ مدت زمان ایونت باید بیشتر از صفر باشد!", show_alert=True)
        return

    ends_at = datetime.now(timezone.utc) + timedelta(hours=dur_hours) if dur_hours > 0 else None
    rpkg_ids = [int(x) for x in draft.get("reward_allowed_pkg_ids") or []]
    rpkg_str = ",".join(str(x) for x in rpkg_ids) if rpkg_ids else None

    async with db_manager.session() as session:
        camp = await CampaignRepository(session).create(
            name=str(draft["name"]).strip(),
            campaign_type=ctype,
            threshold=max(1, int(draft.get("threshold", 1))),
            min_amount_toman=max(0, int(draft.get("min_amount_toman", 0))),
            channels_json=json.dumps(channels, ensure_ascii=False) if channels else None,
            ends_at=ends_at,
            max_total_claims=max(0, int(draft.get("max_total_claims", 0))),
            max_claims_per_user=max(0, int(draft.get("max_claims_per_user", 0))),
            reward_discount_type=draft["reward_discount_type"],
            reward_value=int(draft["reward_value"]),
            reward_config_type_id=draft.get("reward_config_type_id"),
            reward_allowed_package_ids=rpkg_str,
            reward_valid_hours=max(0, int(draft.get("reward_valid_hours", 0))),
            lock_until_used=bool(draft.get("lock_until_used", True)),
        )

    await state.clear()
    await query.answer("✅ کمپین ساخته و فعال شد!")
    await _render_camp_detail(query, db_manager, camp.id)


@router.callback_query(F.data == "adm:first_promo")
async def cb_first_promo_menu(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
    st = "🟢 فعال" if s.first_purchase_discount_enabled else "⚫ غیرفعال"
    val_lbl = (
        f"{s.first_purchase_discount_value}٪"
        if s.first_purchase_discount_type == DiscountType.PERCENT.value
        else f"{s.first_purchase_discount_value:,} تومان"
    )
    text = (
        "🎊 <b>تخفیف خودکار اولین خرید</b>\n\n"
        f"وضعیت: <b>{st}</b>\n"
        f"مقدار فعلی: <b>{val_lbl}</b>\n\n"
        "<i>کاربران جدید در اولین خرید خود به‌صورت خودکار این تخفیف را دریافت می‌کنند.</i>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔴 غیرفعال" if s.first_purchase_discount_enabled else "🟢 فعال کردن",
                    callback_data="adm:fp_tog",
                ),
                InlineKeyboardButton(text="✏️ تغییر درصد", callback_data="adm:fp_val"),
            ],
            [
                InlineKeyboardButton(text="۱۰٪", callback_data="adm:fp_q:10"),
                InlineKeyboardButton(text="۲۰٪", callback_data="adm:fp_q:20"),
                InlineKeyboardButton(text="۳۰٪", callback_data="adm:fp_q:30"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:discounts")],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "adm:fp_tog")
async def cb_fp_tog(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
        await BotSettingsRepository(session).update(
            first_purchase_discount_enabled=not s.first_purchase_discount_enabled
        )
    await cb_first_promo_menu(query, state, db_manager)


@router.callback_query(F.data.startswith("adm:fp_q:"))
async def cb_fp_quick(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    pct = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            first_purchase_discount_enabled=True,
            first_purchase_discount_type=DiscountType.PERCENT.value,
            first_purchase_discount_value=pct,
        )
    await query.answer(f"✅ تخفیف خرید اول روی {pct}٪ فعال شد.")
    await cb_first_promo_menu(query, state, db_manager)


@router.callback_query(F.data == "adm:fp_val")
async def cb_fp_val_start(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminDiscountsSG.fp_val)
    await safe_edit_message(
        query,
        text="درصد تخفیف خودکار برای اولین خرید کاربر جدید را وارد کنید (۱ تا ۱۰۰، مثلاً <code>20</code>):",
        reply_markup=_back_kb("adm:first_promo"),
    )
    await query.answer()


@router.message(AdminDiscountsSG.fp_val)
async def msg_fp_val(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = _normalize_digits(message.text or "")
    if not raw.isdigit() or int(raw) <= 0 or int(raw) > 100:
        await message.answer("⚠️ عددی بین ۱ تا ۱۰۰ وارد کنید.")
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            first_purchase_discount_enabled=True,
            first_purchase_discount_type=DiscountType.PERCENT.value,
            first_purchase_discount_value=int(raw),
        )
    await message.answer(
        "✅ تخفیف اولین خرید تنظیم و فعال شد.", reply_markup=_back_kb("adm:first_promo")
    )


@router.callback_query(F.data == "adm:ref_settings")
async def cb_ref_settings(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    await state.clear()
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
        ct_map = {ct.id: ct.name for ct in await ConfigTypeRepository(session).list_all(False)}

    mode_txt = (
        "دعوت + اولین خرید موفق"
        if s.referral_mode == ReferralMode.ON_FIRST_PURCHASE.value
        else "فقط استارت ربات"
    )
    ct_name = (
        ct_map.get(s.referral_reward_config_type_id) if s.referral_reward_config_type_id else None
    )
    rew_txt = format_discount_label(s.referral_reward_type, s.referral_reward_value, ct_name)
    text = (
        "🤝 <b>تنظیمات سریع طرح دعوت کلاسیک</b>\n\n"
        f"وضعیت: <b>{'🟢 فعال' if s.referral_enabled else '⚫ غیرفعال'}</b>\n"
        f"شرط شمارش: <b>{mode_txt}</b>\n"
        f"حد نصاب: <b>هر {s.referral_threshold} دعوت</b>\n"
        f"جایزه: <b>{rew_txt}</b>\n\n"
        "<i>نکته: برای سناریوهای پیشرفته (کانال، شارژ اول، خرید مکرر، بسته‌های خاص) از «ساخت کمپین جدید» استفاده کنید.</i>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔴 غیرفعال" if s.referral_enabled else "🟢 فعال کردن",
                    callback_data="adm:ref_tog",
                ),
                InlineKeyboardButton(text="🔄 تغییر شرط شمارش", callback_data="adm:ref_mode"),
            ],
            [
                InlineKeyboardButton(text="🔢 تغییر حد نصاب", callback_data="adm:ref_thr"),
                InlineKeyboardButton(text="🎁 نوع/مقدار جایزه", callback_data="adm:ref_rew"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:campaigns")],
        ]
    )
    await safe_edit_message(query, text=text, reply_markup=kb)
    await query.answer()


@router.callback_query(F.data == "adm:ref_tog")
async def cb_ref_tog(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
        await BotSettingsRepository(session).update(referral_enabled=not s.referral_enabled)
    await cb_ref_settings(query, state, db_manager)


@router.callback_query(F.data == "adm:ref_mode")
async def cb_ref_mode(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    async with db_manager.session() as session:
        s = await BotSettingsRepository(session).get()
        nxt = (
            ReferralMode.ON_JOIN.value
            if s.referral_mode == ReferralMode.ON_FIRST_PURCHASE.value
            else ReferralMode.ON_FIRST_PURCHASE.value
        )
        await BotSettingsRepository(session).update(referral_mode=nxt)
    await cb_ref_settings(query, state, db_manager)


@router.callback_query(F.data == "adm:ref_thr")
async def cb_ref_thr(query: CallbackQuery, state: FSMContext):
    await state.set_state(AdminDiscountsSG.ref_threshold)
    await safe_edit_message(
        query,
        text="🔢 هر چند دعوت موفق یک کد تخفیف جایزه بدهد؟ (مثلاً <code>3</code>):",
        reply_markup=_back_kb("adm:ref_settings"),
    )
    await query.answer()


@router.message(AdminDiscountsSG.ref_threshold)
async def msg_ref_thr(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = _normalize_digits(message.text or "")
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ عدد صحیح مثبت وارد کنید.")
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(referral_threshold=int(raw))
    await message.answer("✅ حد نصاب دعوت ذخیره شد.", reply_markup=_back_kb("adm:ref_settings"))


@router.callback_query(F.data == "adm:ref_rew")
async def cb_ref_rew(query: CallbackQuery):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📊 درصدی", callback_data="adm:ref_rt:percent"),
                InlineKeyboardButton(text="💵 مبلغی", callback_data="adm:ref_rt:fixed"),
                InlineKeyboardButton(text="🎁 خرید رایگان", callback_data="adm:ref_rt:free_config"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:ref_settings")],
        ]
    )
    await safe_edit_message(query, text="🎁 نوع جایزه دعوت کلاسیک را انتخاب کنید:", reply_markup=kb)
    await query.answer()


@router.callback_query(F.data.startswith("adm:ref_rt:"))
async def cb_ref_rt(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    rt = query.data.split(":")[2]
    if rt == DiscountType.FREE_CONFIG.value:
        async with db_manager.session() as session:
            cts = await ConfigTypeRepository(session).list_all(active_only=False)
        rows = [
            [
                InlineKeyboardButton(
                    text=f"🧩 رایگان برای «{ct.name}»", callback_data=f"adm:ref_rct:{ct.id}"
                )
            ]
            for ct in cts
        ]
        rows.append(
            [InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:ref_settings")]
        )
        await safe_edit_message(
            query,
            text="کدام نوع کانفیگ به‌عنوان جایزه خرید رایگان اهدا شود؟",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        )
        await query.answer()
        return

    await state.update_data(ref_rt=rt)
    await state.set_state(AdminDiscountsSG.ref_reward_val)
    msg = (
        "📊 درصد تخفیف جایزه (مثلاً <code>20</code>):"
        if rt == DiscountType.PERCENT.value
        else "💵 مبلغ تخفیف جایزه به تومان (مثلاً <code>50000</code>):"
    )
    await safe_edit_message(query, text=msg, reply_markup=_back_kb("adm:ref_settings"))
    await query.answer()


@router.callback_query(F.data.startswith("adm:ref_rct:"))
async def cb_ref_rct(query: CallbackQuery, state: FSMContext, db_manager: DatabaseManager):
    ct_id = int(query.data.split(":")[2])
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            referral_reward_type=DiscountType.FREE_CONFIG.value,
            referral_reward_value=100,
            referral_reward_config_type_id=ct_id,
        )
    await query.answer("✅ جایزه خرید رایگان ذخیره شد.")
    await cb_ref_settings(query, state, db_manager)


@router.message(AdminDiscountsSG.ref_reward_val)
async def msg_ref_rval(message: Message, state: FSMContext, db_manager: DatabaseManager):
    raw = _normalize_digits(message.text or "")
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("⚠️ عدد صحیح مثبت وارد کنید.")
        return
    data = await state.get_data()
    rt = data.get("ref_rt", DiscountType.PERCENT.value)
    val = int(raw)
    if rt == DiscountType.PERCENT.value and val > 100:
        await message.answer("⚠️ درصد تخفیف باید بین ۱ تا ۱۰۰ باشد.")
        return
    await state.clear()
    async with db_manager.session() as session:
        await BotSettingsRepository(session).update(
            referral_reward_type=rt,
            referral_reward_value=val,
            referral_reward_config_type_id=None,
        )
    await message.answer("✅ جایزه طرح دعوت ذخیره شد.", reply_markup=_back_kb("adm:ref_settings"))
