import logging
import secrets
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import (
    BotSettings,
    Customer,
    DiscountCode,
    DiscountType,
    ReferralMode,
    utc_now,
)
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    ConfigTypeRepository,
    CustomerRepository,
    DiscountRepository,
)

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger(__name__)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def format_toman(amount: int) -> str:
    return f"{amount:,}"


def calculate_discount_amount(
    discount_type: str,
    value: int,
    gross_price: int,
    max_discount: int | None = None,
) -> int:
    if gross_price <= 0:
        return 0
    if discount_type == DiscountType.FREE_CONFIG.value:
        return gross_price
    if value <= 0:
        return 0
    if discount_type == DiscountType.FIXED.value:
        return min(value, gross_price)
    if discount_type == DiscountType.PERCENT.value:
        pct = min(100, max(0, value))
        disc = int(round(gross_price * pct / 100.0))
        if max_discount and max_discount > 0:
            disc = min(disc, max_discount)
        return min(disc, gross_price)
    return 0


def format_discount_label(
    discount_type: str,
    value: int,
    target_ct_name: str | None = None,
) -> str:
    if discount_type == DiscountType.FREE_CONFIG.value:
        base = "یک خرید رایگان"
    elif discount_type == DiscountType.PERCENT.value:
        base = f"{value}٪ تخفیف"
    else:
        base = f"{format_toman(value)} تومان تخفیف"
    if target_ct_name:
        return f"{base} (مخصوص «{target_ct_name}»)"
    return base


class DiscountService:
    def __init__(self, db_manager: DatabaseManager, bot: "Bot | None" = None):
        self.db_manager = db_manager
        self.bot = bot

    async def validate_code_in_session(
        self,
        session: AsyncSession,
        code_str: str,
        customer: Customer,
        gross_price_toman: int,
        config_type_id: int | None = None,
    ) -> tuple[bool, int, int, str | None, DiscountCode | None]:

        disc_repo = DiscountRepository(session)
        dc = await disc_repo.get_by_code(code_str)

        if not dc or not dc.is_active:
            return (
                False,
                0,
                gross_price_toman,
                "❌ کد تخفیف واردشده معتبر نیست یا غیرفعال شده است.",
                None,
            )

        if dc.owner_tg_id is not None and dc.owner_tg_id != customer.telegram_id:
            return (
                False,
                0,
                gross_price_toman,
                "⛔ این کد تخفیف اختصاصی بوده و فقط روی حساب کاربری صاحب آن قابل استفاده است.",
                None,
            )

        now = utc_now()
        vf = _ensure_utc(dc.valid_from)
        vu = _ensure_utc(dc.valid_until)
        if vf and now < vf:
            return (
                False,
                0,
                gross_price_toman,
                "⏳ زمان استفاده از این کد تخفیف هنوز شروع نشده است.",
                None,
            )
        if vu and now > vu:
            return (
                False,
                0,
                gross_price_toman,
                "⌛ مهلت استفاده از این کد تخفیف به پایان رسیده است.",
                None,
            )

        if dc.used_count >= dc.max_uses:
            return (
                False,
                0,
                gross_price_toman,
                "⚠️ ظرفیت استفاده از این کد تخفیف تکمیل شده است.",
                None,
            )

        if dc.is_first_purchase_only and customer.has_purchased:
            return (
                False,
                0,
                gross_price_toman,
                "⚠️ این کد تخفیف فقط مخصوص اولین خرید کاربران جدید است.",
                None,
            )

        if await disc_repo.has_customer_used_code(dc.id, customer.telegram_id):
            return False, 0, gross_price_toman, "⚠️ شما قبلاً از این کد تخفیف استفاده کرده‌اید.", None

        if dc.target_config_type_id is not None and config_type_id != dc.target_config_type_id:
            target_ct = await ConfigTypeRepository(session).get_by_id(dc.target_config_type_id)
            ct_name = target_ct.name if target_ct else "نوع کانفیگ مشخص‌شده"
            return (
                False,
                0,
                gross_price_toman,
                f"⚠️ این کد تخفیف فقط برای خرید از نوع «{ct_name}» معتبر است.",
                None,
            )

        if gross_price_toman < dc.min_purchase_toman:
            return (
                False,
                0,
                gross_price_toman,
                f"⚠️ حداقل مبلغ خرید برای این کد {format_toman(dc.min_purchase_toman)} تومان است.",
                None,
            )

        discount_amt = calculate_discount_amount(
            dc.discount_type, dc.value, gross_price_toman, dc.max_discount_toman
        )
        final_price = max(0, gross_price_toman - discount_amt)
        return True, discount_amt, final_price, None, dc

    async def validate_code(
        self,
        code_str: str,
        customer_tg_id: int,
        gross_price_toman: int,
        config_type_id: int | None = None,
    ) -> tuple[bool, int, int, str | None]:

        async with self.db_manager.session() as session:
            cust_repo = CustomerRepository(session)
            customer = await cust_repo.get_by_id(customer_tg_id)
            if not customer:
                return False, 0, gross_price_toman, "❌ حساب کاربری یافت نشد."
            ok, disc_amt, final_price, err, _ = await self.validate_code_in_session(
                session,
                code_str,
                customer,
                gross_price_toman,
                config_type_id=config_type_id,
            )
            return ok, disc_amt, final_price, err

    def compute_first_purchase_auto_discount(
        self,
        customer: Customer,
        settings: BotSettings,
        gross_price_toman: int,
    ) -> int:

        if not settings.first_purchase_discount_enabled or customer.has_purchased:
            return 0
        return calculate_discount_amount(
            settings.first_purchase_discount_type,
            settings.first_purchase_discount_value,
            gross_price_toman,
        )

    async def consume_discount_in_session(
        self,
        session: AsyncSession,
        customer: Customer,
        discount_obj: DiscountCode,
        discount_amount_toman: int,
    ) -> None:

        disc_repo = DiscountRepository(session)
        await disc_repo.record_usage(discount_obj.id, customer.telegram_id, discount_amount_toman)

        if (
            discount_obj.is_referral_reward
            or customer.active_referral_discount_id == discount_obj.id
        ):
            customer.active_referral_discount_id = None
            await session.flush()

    async def handle_referral_trigger(
        self,
        customer_tg_id: int,
        trigger: str,
    ) -> DiscountCode | None:

        created_reward: DiscountCode | None = None
        referrer_id: int | None = None

        async with self.db_manager.session() as session:
            settings = await BotSettingsRepository(session).get()
            if not settings.referral_enabled or settings.referral_mode != trigger:
                return None

            cust_repo = CustomerRepository(session)
            disc_repo = DiscountRepository(session)

            customer = await cust_repo.get_by_id(customer_tg_id)
            if not customer or not customer.referred_by_id:
                return None

            referrer = await cust_repo.get_by_id(customer.referred_by_id)
            if not referrer:
                return None

            if settings.referral_lock_until_used and referrer.active_referral_discount_id:
                held_code = await disc_repo.get_by_id(referrer.active_referral_discount_id)
                now = utc_now()
                vu = _ensure_utc(held_code.valid_until) if held_code else None
                still_usable = (
                    held_code is not None
                    and held_code.is_active
                    and held_code.used_count < held_code.max_uses
                    and (vu is None or now <= vu)
                )
                if still_usable:
                    logger.debug(
                        "Referrer %s still holds unused reward code %s; skipping milestone credit.",
                        referrer.telegram_id,
                        held_code.code,
                    )
                    return None

                referrer.active_referral_discount_id = None

            referrer.referral_progress_count += 1
            threshold = max(1, settings.referral_threshold)

            if referrer.referral_progress_count >= threshold:
                referrer.referral_progress_count = 0
                code_str = f"REF{referrer.telegram_id % 10000}_{secrets.token_hex(3).upper()}"
                created_reward = await disc_repo.create(
                    code=code_str,
                    discount_type=settings.referral_reward_type,
                    value=settings.referral_reward_value,
                    max_uses=1,
                    owner_tg_id=referrer.telegram_id,
                    is_referral_reward=True,
                )
                referrer.active_referral_discount_id = created_reward.id
                referrer_id = referrer.telegram_id

            await session.flush()

        if created_reward and referrer_id and self.bot:
            await self.notify_user_new_discount(referrer_id, created_reward, is_referral=True)

        return created_reward

    async def create_and_notify_discount(
        self,
        code: str,
        discount_type: str,
        value: int,
        *,
        max_discount_toman: int | None = None,
        min_purchase_toman: int = 0,
        valid_from: datetime | None = None,
        valid_until: datetime | None = None,
        max_uses: int = 1,
        owner_tg_id: int | None = None,
        target_config_type_id: int | None = None,
        is_first_purchase_only: bool = False,
    ) -> DiscountCode:
        target_ct_name: str | None = None
        async with self.db_manager.session() as session:
            disc_repo = DiscountRepository(session)
            dc = await disc_repo.create(
                code=code,
                discount_type=discount_type,
                value=value,
                max_discount_toman=max_discount_toman,
                min_purchase_toman=min_purchase_toman,
                valid_from=valid_from,
                valid_until=valid_until,
                max_uses=max_uses,
                owner_tg_id=owner_tg_id,
                target_config_type_id=target_config_type_id,
                is_first_purchase_only=is_first_purchase_only,
                is_referral_reward=False,
            )
            if target_config_type_id is not None:
                ct = await ConfigTypeRepository(session).get_by_id(target_config_type_id)
                if ct:
                    target_ct_name = ct.name

        if dc.owner_tg_id and self.bot:
            await self.notify_user_new_discount(
                dc.owner_tg_id, dc, is_referral=False, target_ct_name=target_ct_name
            )

        return dc

    async def notify_user_new_discount(
        self,
        telegram_id: int,
        dc: DiscountCode,
        is_referral: bool = False,
        target_ct_name: str | None = None,
    ) -> None:
        if not self.bot:
            return
        val_label = format_discount_label(dc.discount_type, dc.value, target_ct_name)
        reason = (
            "🎉 تبریک! به‌خاطر تکمیل حد نصاب دعوت دوستان"
            if is_referral
            else "🎁 یک کد هدیه/تخفیف جدید"
        )
        msg = (
            f"{reason} اختصاصی برای شما ایجاد شد:\n\n"
            f"🎟 کد تخفیف: <code>{dc.code}</code>\n"
            f"💰 اعتبار: <b>{val_label}</b>\n\n"
            "این کد فقط روی حساب کاربری شما قابل استفاده است."
        )
        if is_referral:
            msg += "\n💡 توجه: جایزهٔ دعوت بعدی پس از استفاده از همین کد برای شما فعال می‌شود."
        try:
            await self.bot.send_message(telegram_id, msg, parse_mode="HTML")
        except Exception as e:
            logger.warning("Failed sending new discount notification to %s: %s", telegram_id, e)

    async def build_active_promos_summary(self, customer_tg_id: int) -> str:
        lines: list[str] = []
        async with self.db_manager.session() as session:
            settings = await BotSettingsRepository(session).get()
            cust = await CustomerRepository(session).get_by_id(customer_tg_id)
            codes = await DiscountRepository(session).list_active_public_and_user_codes(
                customer_tg_id
            )
            ct_map = {ct.id: ct.name for ct in await ConfigTypeRepository(session).list_all()}

            if settings.first_purchase_discount_enabled and (not cust or not cust.has_purchased):
                val_str = format_discount_label(
                    settings.first_purchase_discount_type, settings.first_purchase_discount_value
                )
                lines.append(f"🎊 تخفیف خودکار خرید اول: <b>{val_str}</b>")

            for dc in codes[:5]:
                ct_name = ct_map.get(dc.target_config_type_id) if dc.target_config_type_id else None
                val_str = format_discount_label(dc.discount_type, dc.value, ct_name)
                tag = " (اختصاصی شما)" if dc.owner_tg_id == customer_tg_id else ""
                lines.append(f"🎟 کد <code>{dc.code}</code> — <b>{val_str}</b>{tag}")

            if settings.referral_enabled:
                r_val = (
                    f"{settings.referral_reward_value}٪"
                    if settings.referral_reward_type == DiscountType.PERCENT.value
                    else f"{format_toman(settings.referral_reward_value)} تومان"
                )
                mode_fa = "عضویت" if settings.referral_mode == ReferralMode.SIGNUP.value else "خرید"
                lines.append(
                    f"🤝 طرح دعوت: با هر <b>{settings.referral_threshold} {mode_fa}</b> موفق، کد تخفیف <b>{r_val}</b> بگیرید!"
                )

        if not lines:
            return ""
        return "🎁 <b>تخفیف‌ها و جشنواره‌های فعال:</b>\n" + "\n".join(lines)
