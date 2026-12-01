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
    CampaignRepository,
    ConfigTypeRepository,
    CustomerRepository,
    DiscountRepository,
    PackageRepository,
)
from bot.ui.i18n import tr

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger(__name__)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def format_toman(amount: int) -> str:
    return f"{amount:,}"


def parse_allowed_package_ids(raw: str | None) -> list[int]:
    if not raw:
        return []
    return [int(x.strip()) for x in raw.split(",") if x.strip().isdigit()]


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
    lang: str = "fa",
) -> str:
    if discount_type == DiscountType.FREE_CONFIG.value:
        base = tr(lang, "DC_FREE_LABEL")
    elif discount_type == DiscountType.PERCENT.value:
        base = tr(lang, "DC_PERCENT_LABEL", value=value)
    else:
        base = tr(lang, "DC_FIXED_LABEL", amount=format_toman(value))
    if target_ct_name:
        return tr(lang, "DC_CT_SCOPE_SUFFIX", base=base, ct_name=target_ct_name)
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
        package_id: int | None = None,
        lang: str | None = None,
    ) -> tuple[bool, int, int, str | None, DiscountCode | None]:

        use_lang = lang or getattr(customer, "language", "fa") or "fa"
        disc_repo = DiscountRepository(session)
        dc = await disc_repo.get_by_code(code_str)

        if not dc or not dc.is_active:
            return False, 0, gross_price_toman, tr(use_lang, "DC_ERR_INVALID"), None

        if dc.owner_tg_id is not None and dc.owner_tg_id != customer.telegram_id:
            return False, 0, gross_price_toman, tr(use_lang, "DC_ERR_OWNER_ONLY"), None

        now = utc_now()
        vf = _ensure_utc(dc.valid_from)
        vu = _ensure_utc(dc.valid_until)
        if vf and now < vf:
            return False, 0, gross_price_toman, tr(use_lang, "DC_ERR_NOT_STARTED"), None
        if vu and now > vu:
            return False, 0, gross_price_toman, tr(use_lang, "DC_ERR_EXPIRED"), None

        if dc.used_count >= dc.max_uses:
            return False, 0, gross_price_toman, tr(use_lang, "DC_ERR_MAX_USES"), None

        if dc.is_first_purchase_only and customer.has_purchased:
            return False, 0, gross_price_toman, tr(use_lang, "DC_ERR_FIRST_ONLY"), None

        if await disc_repo.has_customer_used_code(dc.id, customer.telegram_id):
            return False, 0, gross_price_toman, tr(use_lang, "DC_ERR_ALREADY_USED"), None

        if dc.target_config_type_id is not None and config_type_id != dc.target_config_type_id:
            target_ct = await ConfigTypeRepository(session).get_by_id(dc.target_config_type_id)
            ct_name = target_ct.name if target_ct else "Config"
            return (
                False,
                0,
                gross_price_toman,
                tr(use_lang, "DC_ERR_CONFIG_TYPE_ONLY", ct_name=ct_name),
                None,
            )

        allowed_pkg_ids = parse_allowed_package_ids(dc.allowed_package_ids)
        if allowed_pkg_ids and (package_id is None or package_id not in allowed_pkg_ids):
            pkgs = await PackageRepository(session).get_by_ids(allowed_pkg_ids)
            sep = "، " if use_lang == "fa" else ", "
            pkg_list_str = (
                sep.join(p.name for p in pkgs)
                if pkgs
                else sep.join(str(i) for i in allowed_pkg_ids)
            )
            return (
                False,
                0,
                gross_price_toman,
                tr(use_lang, "DC_ERR_PACKAGES_ONLY", packages=pkg_list_str),
                None,
            )

        if gross_price_toman < dc.min_purchase_toman:
            return (
                False,
                0,
                gross_price_toman,
                tr(use_lang, "DC_ERR_MIN_PURCHASE", amount=format_toman(dc.min_purchase_toman)),
                None,
            )

        discount_amt = calculate_discount_amount(
            dc.discount_type, dc.value, gross_price_toman, dc.max_discount_toman
        )
        final_price = max(0, gross_price_toman - discount_amt)
        return True, discount_amt, final_price, None, dc

    async def list_eligible_discounts_in_session(
        self,
        session: AsyncSession,
        customer: Customer,
        gross_price_toman: int,
        config_type_id: int | None = None,
        package_id: int | None = None,
        lang: str | None = None,
    ) -> list[dict]:
        disc_repo = DiscountRepository(session)
        candidates = await disc_repo.list_active_public_and_user_codes(customer.telegram_id)
        eligible: list[dict] = []
        far_future = datetime(9999, 12, 31, tzinfo=timezone.utc)
        for dc in candidates:
            ok, disc_amt, final_price, _, _ = await self.validate_code_in_session(
                session,
                dc.code,
                customer,
                gross_price_toman,
                config_type_id=config_type_id,
                package_id=package_id,
                lang=lang,
            )
            if ok and disc_amt > 0:
                vu = _ensure_utc(dc.valid_until)
                eligible.append(
                    {
                        "discount_id": dc.id,
                        "code": dc.code,
                        "discount_type": dc.discount_type,
                        "value": dc.value,
                        "discount_amount": disc_amt,
                        "final_price": final_price,
                        "is_personal": dc.owner_tg_id is not None,
                        "valid_until": vu,
                    }
                )
        eligible.sort(
            key=lambda item: (
                -int(item["discount_amount"]),
                not bool(item["is_personal"]),
                item["valid_until"] or far_future,
                int(item["discount_id"]),
            )
        )
        return eligible

    async def list_eligible_discounts(
        self,
        customer_tg_id: int,
        gross_price_toman: int,
        config_type_id: int | None = None,
        package_id: int | None = None,
        lang: str | None = None,
    ) -> list[dict]:
        async with self.db_manager.session() as session:
            customer = await CustomerRepository(session).get_by_id(customer_tg_id)
            if not customer:
                return []
            return await self.list_eligible_discounts_in_session(
                session,
                customer,
                gross_price_toman,
                config_type_id=config_type_id,
                package_id=package_id,
                lang=lang or customer.language,
            )

    async def validate_code(
        self,
        code_str: str,
        customer_tg_id: int,
        gross_price_toman: int,
        config_type_id: int | None = None,
        package_id: int | None = None,
        lang: str | None = None,
    ) -> tuple[bool, int, int, str | None]:

        async with self.db_manager.session() as session:
            cust_repo = CustomerRepository(session)
            customer = await cust_repo.get_by_id(customer_tg_id)
            if not customer:
                return False, 0, gross_price_toman, tr(lang or "fa", "DC_ERR_NO_CUSTOMER")
            ok, disc_amt, final_price, err, _ = await self.validate_code_in_session(
                session,
                code_str,
                customer,
                gross_price_toman,
                config_type_id=config_type_id,
                package_id=package_id,
                lang=lang or customer.language,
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
        await CampaignRepository(session).clear_active_discount_for_code(discount_obj.id)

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
        allowed_package_ids: str | None = None,
        campaign_id: int | None = None,
        is_first_purchase_only: bool = False,
    ) -> DiscountCode:
        target_ct_name: str | None = None
        allowed_pkg_names: list[str] = []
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
                allowed_package_ids=allowed_package_ids,
                campaign_id=campaign_id,
                is_first_purchase_only=is_first_purchase_only,
                is_referral_reward=False,
            )
            if target_config_type_id is not None:
                ct = await ConfigTypeRepository(session).get_by_id(target_config_type_id)
                if ct:
                    target_ct_name = ct.name
            p_ids = parse_allowed_package_ids(allowed_package_ids)
            if p_ids:
                pkgs = await PackageRepository(session).get_by_ids(p_ids)
                allowed_pkg_names = [p.name for p in pkgs]

        if dc.owner_tg_id and self.bot:
            await self.notify_user_new_discount(
                dc.owner_tg_id,
                dc,
                is_referral=False,
                target_ct_name=target_ct_name,
                allowed_pkg_names=allowed_pkg_names or None,
            )

        return dc

    async def notify_user_new_discount(
        self,
        telegram_id: int,
        dc: DiscountCode,
        is_referral: bool = False,
        target_ct_name: str | None = None,
        allowed_pkg_names: list[str] | None = None,
        campaign_name: str | None = None,
    ) -> None:
        if not self.bot:
            return
        async with self.db_manager.session() as session:
            cust = await CustomerRepository(session).get_by_id(telegram_id)
        lang = cust.language if cust else "fa"
        val_label = format_discount_label(dc.discount_type, dc.value, target_ct_name, lang=lang)
        if campaign_name:
            reason = tr(lang, "DC_NOTIFY_REASON_CAMPAIGN", name=campaign_name)
        elif is_referral:
            reason = tr(lang, "DC_NOTIFY_REASON_REF")
        else:
            reason = tr(lang, "DC_NOTIFY_REASON_GIFT")
        msg = tr(lang, "DC_NOTIFY_MSG", reason=reason, code=dc.code, label=val_label)
        if allowed_pkg_names:
            sep = "، " if lang == "fa" else ", "
            msg += tr(lang, "DC_ALLOWED_PKGS_LINE", packages=sep.join(allowed_pkg_names))
        if is_referral:
            msg += tr(lang, "DC_NOTIFY_LOCK_NOTE")
        try:
            await self.bot.send_message(telegram_id, msg, parse_mode="HTML")
        except Exception as e:
            logger.warning("Failed sending new discount notification to %s: %s", telegram_id, e)

    async def build_active_promos_summary(self, customer_tg_id: int, lang: str = "fa") -> str:
        lines: list[str] = []
        async with self.db_manager.session() as session:
            settings = await BotSettingsRepository(session).get()
            cust = await CustomerRepository(session).get_by_id(customer_tg_id)
            codes = await DiscountRepository(session).list_active_public_and_user_codes(
                customer_tg_id
            )
            ct_map = {ct.id: ct.name for ct in await ConfigTypeRepository(session).list_all()}
            pkg_repo = PackageRepository(session)

            if settings.first_purchase_discount_enabled and (not cust or not cust.has_purchased):
                val_str = format_discount_label(
                    settings.first_purchase_discount_type,
                    settings.first_purchase_discount_value,
                    lang=lang,
                )
                lines.append(tr(lang, "PROMO_FIRST_PURCHASE", val=val_str))

            for dc in codes[:5]:
                ct_name = ct_map.get(dc.target_config_type_id) if dc.target_config_type_id else None
                val_str = format_discount_label(dc.discount_type, dc.value, ct_name, lang=lang)
                p_ids = parse_allowed_package_ids(dc.allowed_package_ids)
                if p_ids:
                    pkgs = await pkg_repo.get_by_ids(p_ids)
                    if pkgs:
                        sep = "، " if lang == "fa" else ", "
                        val_str += f" [{sep.join(p.name for p in pkgs)}]"
                tag = tr(lang, "PROMO_PERSONAL_TAG") if dc.owner_tg_id == customer_tg_id else ""
                lines.append(tr(lang, "PROMO_CODE_LINE", code=dc.code, val=val_str, tag=tag))

            if settings.referral_enabled:
                r_val = format_discount_label(
                    settings.referral_reward_type, settings.referral_reward_value, lang=lang
                )
                mode_str = (
                    tr(lang, "REFERRAL_MODE_SIGNUP")
                    if settings.referral_mode == ReferralMode.SIGNUP.value
                    else tr(lang, "REFERRAL_MODE_PURCHASE")
                )
                lines.append(
                    tr(
                        lang,
                        "PROMO_REFERRAL_LINE",
                        threshold=settings.referral_threshold,
                        mode=mode_str,
                        reward=r_val,
                    )
                )

        if not lines:
            return ""
        return tr(lang, "PROMOS_HEADER") + "\n".join(lines)
