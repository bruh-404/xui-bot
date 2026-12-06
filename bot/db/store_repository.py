from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import (
    BotSettings,
    BotUser,
    CampaignCredit,
    CampaignProgress,
    ConfigType,
    ConfigTypeInbound,
    ConfigTypeTestInbound,
    Customer,
    DiscountCode,
    DiscountType,
    DiscountUsage,
    IranServer,
    Package,
    PanelServer,
    PaymentReceipt,
    ReceiptStatus,
    RequiredChannel,
    RewardCampaign,
    StoreCategory,
    TestClaim,
    TestScope,
    UserStatus,
    WalletTransaction,
    utc_now,
)


class BotSettingsRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self) -> BotSettings:
        stmt = select(BotSettings).where(BotSettings.id == 1)
        res = await self.session.execute(stmt)
        settings = res.scalar_one_or_none()
        if not settings:
            settings = BotSettings(id=1)
            self.session.add(settings)
            await self.session.flush()
        return settings

    async def update(self, **kwargs) -> BotSettings:
        settings = await self.get()
        for key, value in kwargs.items():
            if hasattr(settings, key):
                setattr(settings, key, value)
        settings.updated_at = utc_now()
        await self.session.flush()
        return settings


class CustomerRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, telegram_id: int) -> Customer | None:
        stmt = select(Customer).where(Customer.telegram_id == telegram_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_referral_code(self, code: str) -> Customer | None:
        stmt = select(Customer).where(Customer.referral_code == code)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_username(self, username: str) -> Customer | None:
        clean = username.strip().lstrip("@").lower()
        if not clean:
            return None
        stmt = select(Customer).where(func.lower(Customer.username) == clean)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_recent(self, limit: int = 12) -> list[Customer]:
        stmt = select(Customer).order_by(Customer.last_seen_at.desc()).limit(limit)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def upsert_on_start(
        self,
        telegram_id: int,
        username: str | None,
        full_name: str,
        referred_by_id: int | None = None,
        language_code: str | None = None,
    ) -> tuple[Customer, bool]:

        existing = await self.get_by_id(telegram_id)
        if existing:
            existing.username = username
            existing.full_name = full_name or existing.full_name
            existing.last_seen_at = utc_now()
            await self.session.flush()
            return existing, False

        valid_referrer = None
        if referred_by_id and referred_by_id != telegram_id:
            ref_user = await self.get_by_id(referred_by_id)
            if ref_user:
                valid_referrer = ref_user.telegram_id

        from bot.ui.i18n import normalize_lang

        init_lang = normalize_lang(language_code)
        init_curr = "EUR" if init_lang == "de" else "IRT"
        customer = Customer(
            telegram_id=telegram_id,
            username=username,
            full_name=full_name or str(telegram_id),
            wallet_balance=0,
            referral_code=f"ref_{telegram_id}",
            referred_by_id=valid_referrer,
            language=init_lang,
            currency=init_curr,
        )
        self.session.add(customer)
        await self.session.flush()
        return customer, True

    async def set_language(self, telegram_id: int, lang: str) -> str:
        from bot.ui.i18n import normalize_lang

        norm = normalize_lang(lang)
        stmt = update(Customer).where(Customer.telegram_id == telegram_id).values(language=norm)
        await self.session.execute(stmt)
        return norm

    async def set_currency(self, telegram_id: int, currency: str) -> str:
        clean = currency.strip().upper()
        if clean not in ("IRT", "EUR", "USD"):
            clean = "IRT"
        stmt = update(Customer).where(Customer.telegram_id == telegram_id).values(currency=clean)
        await self.session.execute(stmt)
        return clean

    async def set_blocked(self, telegram_id: int, blocked: bool) -> bool:
        stmt = (
            update(Customer).where(Customer.telegram_id == telegram_id).values(is_blocked=blocked)
        )
        res = await self.session.execute(stmt)
        return res.rowcount > 0

    async def list_blocked(self, limit: int = 50) -> list[Customer]:
        stmt = (
            select(Customer)
            .where(Customer.is_blocked.is_(True))
            .order_by(Customer.last_seen_at.desc())
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def count_referrals(self, referrer_id: int) -> int:
        stmt = select(func.count(Customer.telegram_id)).where(
            Customer.referred_by_id == referrer_id
        )
        res = await self.session.execute(stmt)
        return int(res.scalar_one() or 0)

    async def count_purchased_referrals(self, referrer_id: int) -> int:
        stmt = select(func.count(Customer.telegram_id)).where(
            Customer.referred_by_id == referrer_id,
            Customer.has_purchased.is_(True),
        )
        res = await self.session.execute(stmt)
        return int(res.scalar_one() or 0)

    async def list_referrals_of(self, referrer_id: int) -> list[Customer]:
        stmt = (
            select(Customer)
            .where(Customer.referred_by_id == referrer_id)
            .order_by(Customer.joined_at.asc())
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def list_all_ids(self, include_blocked: bool = False) -> list[int]:
        stmt = select(Customer.telegram_id)
        if not include_blocked:
            stmt = stmt.where(Customer.is_blocked.is_(False))
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def credit_wallet(self, telegram_id: int, amount: int) -> int:

        stmt = (
            update(Customer)
            .where(Customer.telegram_id == telegram_id)
            .values(wallet_balance=Customer.wallet_balance + amount)
            .returning(Customer.wallet_balance)
        )
        res = await self.session.execute(stmt)
        new_bal = res.scalar_one_or_none()
        if new_bal is None:
            raise ValueError("customer_not_found")
        return int(new_bal)

    async def debit_wallet_if_sufficient(self, telegram_id: int, amount: int) -> tuple[bool, int]:

        if amount < 0:
            raise ValueError("negative_debit_not_allowed")
        if amount == 0:
            cust = await self.get_by_id(telegram_id)
            return (cust is not None), (cust.wallet_balance if cust else 0)

        stmt = (
            update(Customer)
            .where(Customer.telegram_id == telegram_id, Customer.wallet_balance >= amount)
            .values(wallet_balance=Customer.wallet_balance - amount)
            .returning(Customer.wallet_balance)
        )
        res = await self.session.execute(stmt)
        new_bal = res.scalar_one_or_none()
        if new_bal is None:
            cust = await self.get_by_id(telegram_id)
            return False, (cust.wallet_balance if cust else 0)
        return True, int(new_bal)

    async def get_reserved_balance(
        self, telegram_id: int, exclude_bot_user_id: int | None = None
    ) -> tuple[int, list[tuple[str, int]]]:
        stmt = select(BotUser.id, BotUser.name, BotUser.auto_renew_reserved_toman).where(
            BotUser.customer_tg_id == telegram_id,
            BotUser.auto_renew_enabled.is_(True),
            BotUser.auto_renew_reserved_toman > 0,
            BotUser.status != UserStatus.DELETED.value,
        )
        if exclude_bot_user_id is not None:
            stmt = stmt.where(BotUser.id != exclude_bot_user_id)
        res = await self.session.execute(stmt)
        rows = [(str(name), int(amt)) for _, name, amt in res.all()]
        return sum(amt for _, amt in rows), rows

    async def get_by_support_topic(self, topic_id: int) -> Customer | None:
        stmt = select(Customer).where(Customer.support_topic_id == topic_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def set_support_topic(
        self, telegram_id: int, topic_id: int | None, pin_msg_id: int | None = None
    ) -> None:
        values: dict = {"support_topic_id": topic_id}
        if pin_msg_id is not None:
            values["support_pin_msg_id"] = pin_msg_id
        await self.session.execute(
            update(Customer).where(Customer.telegram_id == telegram_id).values(**values)
        )

    async def set_support_pin_msg(self, telegram_id: int, pin_msg_id: int | None) -> None:
        await self.session.execute(
            update(Customer)
            .where(Customer.telegram_id == telegram_id)
            .values(support_pin_msg_id=pin_msg_id)
        )

    async def list_all_customers(self) -> list[Customer]:
        stmt = select(Customer).order_by(Customer.joined_at.asc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())


class PanelServerRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        name: str,
        base_url: str,
        username: str,
        password: str,
        *,
        two_factor_code: str = "",
        api_token: str = "",
        verify_ssl: bool = False,
        timeout: float = 15.0,
        region_code: str = "",
        region_flag: str = "",
        region_name: str = "",
        custom_sub_url: str = "",
        is_default: bool = False,
    ) -> PanelServer:
        if is_default:
            await self.session.execute(update(PanelServer).values(is_default=False))
        p = PanelServer(
            name=name.strip(),
            base_url=base_url.strip().rstrip("/"),
            username=username.strip(),
            password=password,
            two_factor_code=two_factor_code.strip(),
            api_token=api_token.strip(),
            verify_ssl=verify_ssl,
            timeout=timeout,
            region_code=region_code.strip().upper(),
            region_flag=region_flag.strip(),
            region_name=region_name.strip(),
            custom_sub_url=custom_sub_url.strip(),
            is_default=is_default,
            is_active=True,
        )
        self.session.add(p)
        await self.session.flush()
        return p

    async def get_by_id(self, panel_id: int) -> PanelServer | None:
        stmt = select(PanelServer).where(PanelServer.id == panel_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_default(self) -> PanelServer | None:
        stmt = select(PanelServer).where(PanelServer.is_default.is_(True))
        res = await self.session.execute(stmt)
        p = res.scalar_one_or_none()
        if p:
            return p
        all_p = await self.list_all(active_only=True)
        return all_p[0] if all_p else None

    async def list_all(self, active_only: bool = False) -> list[PanelServer]:
        stmt = select(PanelServer)
        if active_only:
            stmt = stmt.where(PanelServer.is_active.is_(True))
        stmt = stmt.order_by(PanelServer.is_default.desc(), PanelServer.id.asc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def update(self, panel_id: int, **kwargs) -> PanelServer | None:
        p = await self.get_by_id(panel_id)
        if not p:
            return None
        if kwargs.get("is_default"):
            await self.session.execute(update(PanelServer).values(is_default=False))
        for k, v in kwargs.items():
            if hasattr(p, k):
                setattr(p, k, v)
        await self.session.flush()
        return p

    async def delete(self, panel_id: int) -> bool:
        p = await self.get_by_id(panel_id)
        if not p:
            return False
        await self.session.delete(p)
        await self.session.flush()
        return True


class StoreCategoryRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self, name: str, description: str | None = None, sort_order: int = 0
    ) -> StoreCategory:
        cat = StoreCategory(
            name=name.strip(),
            description=description,
            sort_order=sort_order,
            is_active=True,
        )
        self.session.add(cat)
        await self.session.flush()
        return cat

    async def get_by_id(self, cat_id: int) -> StoreCategory | None:
        stmt = select(StoreCategory).where(StoreCategory.id == cat_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_all(self, active_only: bool = False) -> list[StoreCategory]:
        stmt = select(StoreCategory)
        if active_only:
            stmt = stmt.where(StoreCategory.is_active.is_(True))
        stmt = stmt.order_by(StoreCategory.sort_order.asc(), StoreCategory.id.asc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def update(self, cat_id: int, **kwargs) -> StoreCategory | None:
        cat = await self.get_by_id(cat_id)
        if not cat:
            return None
        for k, v in kwargs.items():
            if hasattr(cat, k):
                setattr(cat, k, v)
        await self.session.flush()
        return cat

    async def delete(self, cat_id: int) -> bool:
        cat = await self.get_by_id(cat_id)
        if not cat:
            return False
        await self.session.delete(cat)
        await self.session.flush()
        return True


class ConfigTypeRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        name: str,
        slug: str,
        *,
        description: str | None = None,
        panel_id: int | None = None,
        category_id: int | None = None,
        allow_custom_gb: bool = True,
        price_per_gb: int = 0,
        cost_per_gb: int = 0,
        auto_delete_days: int = 3,
        allow_extra_traffic: bool = False,
        extra_traffic_price_per_gb: int = 0,
    ) -> ConfigType:
        ct = ConfigType(
            name=name,
            slug=slug,
            description=description,
            panel_id=panel_id,
            category_id=category_id,
            allow_custom_gb=allow_custom_gb,
            price_per_gb=price_per_gb,
            cost_per_gb=cost_per_gb,
            auto_delete_days=auto_delete_days,
            allow_extra_traffic=allow_extra_traffic,
            extra_traffic_price_per_gb=extra_traffic_price_per_gb,
        )
        self.session.add(ct)
        await self.session.flush()
        await self.session.refresh(ct, ["inbounds", "test_inbounds", "packages"])
        return ct

    async def get_by_id(self, config_type_id: int) -> ConfigType | None:
        stmt = select(ConfigType).where(ConfigType.id == config_type_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> ConfigType | None:
        stmt = select(ConfigType).where(ConfigType.slug == slug)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_all(self, active_only: bool = False) -> list[ConfigType]:
        stmt = select(ConfigType)
        if active_only:
            stmt = stmt.where(ConfigType.is_active.is_(True))
        stmt = stmt.order_by(ConfigType.sort_order.asc(), ConfigType.id.asc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def list_by_category(
        self, category_id: int | None, active_only: bool = True
    ) -> list[ConfigType]:
        stmt = select(ConfigType)
        if category_id is None:
            stmt = stmt.where(ConfigType.category_id.is_(None))
        else:
            stmt = stmt.where(ConfigType.category_id == category_id)
        if active_only:
            stmt = stmt.where(ConfigType.is_active.is_(True))
        stmt = stmt.order_by(ConfigType.sort_order.asc(), ConfigType.id.asc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def update(self, config_type_id: int, **kwargs) -> ConfigType | None:
        ct = await self.get_by_id(config_type_id)
        if not ct:
            return None
        for key, value in kwargs.items():
            if hasattr(ct, key):
                setattr(ct, key, value)
        await self.session.flush()
        return ct

    async def delete(self, config_type_id: int) -> bool:
        ct = await self.get_by_id(config_type_id)
        if not ct:
            return False
        await self.session.delete(ct)
        await self.session.flush()
        return True

    async def toggle_inbound(self, config_type_id: int, inbound_id: int) -> bool:

        ct = await self.get_by_id(config_type_id)
        if not ct:
            return False

        existing = next((i for i in ct.inbounds if i.inbound_id == inbound_id), None)
        if existing:
            await self.session.delete(existing)

            test_link = next((t for t in ct.test_inbounds if t.inbound_id == inbound_id), None)
            if test_link:
                await self.session.delete(test_link)
            added = False
        else:
            self.session.add(
                ConfigTypeInbound(config_type_id=config_type_id, inbound_id=inbound_id)
            )
            added = True

        await self.session.flush()
        await self.session.refresh(ct, ["inbounds", "test_inbounds"])
        return added

    async def toggle_test_inbound(self, config_type_id: int, inbound_id: int) -> tuple[bool, str]:

        ct = await self.get_by_id(config_type_id)
        if not ct:
            return False, "not_found"

        parent_ids = {i.inbound_id for i in ct.inbounds}
        if inbound_id not in parent_ids:
            return False, "not_in_parent_inbounds"

        existing = next((t for t in ct.test_inbounds if t.inbound_id == inbound_id), None)
        if existing:
            await self.session.delete(existing)
            added = False
        else:
            self.session.add(
                ConfigTypeTestInbound(config_type_id=config_type_id, inbound_id=inbound_id)
            )
            added = True

        await self.session.flush()
        await self.session.refresh(ct, ["test_inbounds"])
        return added, "ok"

    def get_effective_inbound_ids(self, ct: ConfigType) -> list[int]:
        return [i.inbound_id for i in ct.inbounds]

    def get_effective_test_inbound_ids(self, ct: ConfigType) -> list[int]:

        parent_ids = [i.inbound_id for i in ct.inbounds]
        test_ids = [t.inbound_id for t in ct.test_inbounds if t.inbound_id in parent_ids]
        return test_ids if test_ids else parent_ids


class PackageRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        config_type_id: int,
        name: str,
        volume_gb: float,
        duration_days: int,
        limit_ip: int,
        price_toman: int,
        limit_hwid: int = 0,
        inbound_ids_override: str | None = None,
        allow_extra_traffic: bool = False,
        extra_traffic_price_per_gb: int = 0,
        is_fair_use_unlimited: bool = False,
        fair_use_reset_days: int = 14,
    ) -> Package:
        pkg = Package(
            config_type_id=config_type_id,
            name=name,
            volume_gb=volume_gb,
            duration_days=duration_days,
            limit_ip=limit_ip,
            limit_hwid=limit_hwid,
            price_toman=price_toman,
            inbound_ids_override=inbound_ids_override,
            allow_extra_traffic=allow_extra_traffic,
            extra_traffic_price_per_gb=extra_traffic_price_per_gb,
            is_fair_use_unlimited=is_fair_use_unlimited,
            fair_use_reset_days=max(1, fair_use_reset_days),
        )
        self.session.add(pkg)
        await self.session.flush()
        return pkg

    async def get_by_id(self, package_id: int) -> Package | None:
        stmt = select(Package).where(Package.id == package_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_ids(self, package_ids: list[int]) -> list[Package]:
        if not package_ids:
            return []
        stmt = select(Package).where(Package.id.in_(package_ids)).order_by(Package.id.asc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def update(self, package_id: int, **kwargs) -> Package | None:
        pkg = await self.get_by_id(package_id)
        if not pkg:
            return None
        for key, value in kwargs.items():
            if hasattr(pkg, key):
                setattr(pkg, key, value)
        await self.session.flush()
        return pkg

    async def list_for_config_type(
        self, config_type_id: int, active_only: bool = True
    ) -> list[Package]:
        stmt = select(Package).where(Package.config_type_id == config_type_id)
        if active_only:
            stmt = stmt.where(Package.is_active.is_(True))
        stmt = stmt.order_by(Package.sort_order.asc(), Package.price_toman.asc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def toggle_active(self, package_id: int) -> bool | None:
        pkg = await self.get_by_id(package_id)
        if not pkg:
            return None
        pkg.is_active = not pkg.is_active
        await self.session.flush()
        return pkg.is_active

    async def delete(self, package_id: int) -> bool:
        pkg = await self.get_by_id(package_id)
        if not pkg:
            return False
        await self.session.delete(pkg)
        await self.session.flush()
        return True


class TestClaimRepository:
    __test__ = False

    def __init__(self, session: AsyncSession):
        self.session = session

    async def check_eligibility(
        self,
        customer_tg_id: int,
        config_type_id: int,
        scope: str,
        cooldown_days: int,
    ) -> tuple[bool, datetime | None]:

        stmt = select(TestClaim).where(TestClaim.customer_tg_id == customer_tg_id)
        if scope == TestScope.PER_TYPE.value:
            stmt = stmt.where(TestClaim.config_type_id == config_type_id)
        stmt = stmt.order_by(TestClaim.claimed_at.desc()).limit(1)

        res = await self.session.execute(stmt)
        last_claim = res.scalar_one_or_none()
        if not last_claim:
            return True, None

        if cooldown_days <= 0:
            return False, None

        claimed_at = (
            last_claim.claimed_at.replace(tzinfo=timezone.utc)
            if last_claim.claimed_at.tzinfo is None
            else last_claim.claimed_at
        )
        next_at = claimed_at + timedelta(days=cooldown_days)
        now = utc_now()
        if now >= next_at:
            return True, None
        return False, next_at

    async def record_claim(
        self,
        customer_tg_id: int,
        config_type_id: int,
        bot_user_id: int | None,
    ) -> TestClaim:
        claim = TestClaim(
            customer_tg_id=customer_tg_id,
            config_type_id=config_type_id,
            bot_user_id=bot_user_id,
        )
        self.session.add(claim)
        await self.session.flush()
        return claim


class ReceiptRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        customer_tg_id: int,
        amount_toman: int,
        receipt_type: str,
        receipt_file_id: str | None = None,
        receipt_text: str | None = None,
        *,
        expected_amount_toman: int | None = None,
        order_mode: str | None = None,
        order_bot_user_id: int | None = None,
        order_package_id: int | None = None,
        order_config_type_id: int | None = None,
        order_volume_gb: float | None = None,
        order_discount_code: str | None = None,
        order_label: str | None = None,
    ) -> PaymentReceipt:
        receipt = PaymentReceipt(
            customer_tg_id=customer_tg_id,
            amount_toman=amount_toman,
            expected_amount_toman=expected_amount_toman
            if expected_amount_toman is not None
            else amount_toman,
            receipt_type=receipt_type,
            receipt_file_id=receipt_file_id,
            receipt_text=receipt_text,
            order_mode=order_mode,
            order_bot_user_id=order_bot_user_id,
            order_package_id=order_package_id,
            order_config_type_id=order_config_type_id,
            order_volume_gb=order_volume_gb,
            order_discount_code=order_discount_code,
            order_label=order_label,
            status=ReceiptStatus.PENDING.value,
        )
        self.session.add(receipt)
        await self.session.flush()
        return receipt

    async def get_by_id(self, receipt_id: int) -> PaymentReceipt | None:
        stmt = select(PaymentReceipt).where(PaymentReceipt.id == receipt_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def set_channel_message(
        self,
        receipt_id: int,
        channel_id: int,
        message_id: int,
        message_text: str | None = None,
    ) -> None:
        values: dict = {"channel_id": channel_id, "channel_message_id": message_id}
        if message_text is not None:
            values["channel_message_text"] = message_text
        stmt = update(PaymentReceipt).where(PaymentReceipt.id == receipt_id).values(**values)
        await self.session.execute(stmt)

    async def set_channel_message_text(self, receipt_id: int, message_text: str) -> None:
        stmt = (
            update(PaymentReceipt)
            .where(PaymentReceipt.id == receipt_id)
            .values(channel_message_text=message_text)
        )
        await self.session.execute(stmt)

    async def resolve_if_pending(
        self,
        receipt_id: int,
        new_status: str,
        reviewed_by: int,
        reject_reason: str | None = None,
        approved_amount_toman: int | None = None,
    ) -> PaymentReceipt | None:

        values: dict = {
            "status": new_status,
            "reviewed_by": reviewed_by,
            "reviewed_at": utc_now(),
            "reject_reason": reject_reason,
        }
        if approved_amount_toman is not None:
            values["amount_toman"] = approved_amount_toman

        stmt = (
            update(PaymentReceipt)
            .where(
                PaymentReceipt.id == receipt_id,
                PaymentReceipt.status == ReceiptStatus.PENDING.value,
            )
            .values(**values)
        )
        res = await self.session.execute(stmt)
        if res.rowcount == 0:
            return None
        return await self.get_by_id(receipt_id)

    async def open_user_reply_window(
        self, receipt_id: int, prompt_msg_id: int | None = None
    ) -> int:
        receipt = await self.get_by_id(receipt_id)
        if not receipt:
            raise ValueError("receipt_not_found")
        receipt.user_can_reply = True
        receipt.reply_round += 1
        if prompt_msg_id is not None:
            receipt.reply_prompt_msg_id = prompt_msg_id
        await self.session.flush()
        return receipt.reply_round

    async def set_reply_prompt_msg_id(self, receipt_id: int, msg_id: int) -> None:
        stmt = (
            update(PaymentReceipt)
            .where(PaymentReceipt.id == receipt_id)
            .values(reply_prompt_msg_id=msg_id)
        )
        await self.session.execute(stmt)

    async def consume_user_reply_window(
        self, receipt_id: int, expected_round: int
    ) -> PaymentReceipt | None:
        stmt = (
            update(PaymentReceipt)
            .where(
                PaymentReceipt.id == receipt_id,
                PaymentReceipt.user_can_reply.is_(True),
                PaymentReceipt.reply_round == expected_round,
            )
            .values(user_can_reply=False)
        )
        res = await self.session.execute(stmt)
        if res.rowcount == 0:
            return None
        return await self.get_by_id(receipt_id)


class WalletRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def add_transaction(
        self,
        customer_tg_id: int,
        tx_type: str,
        amount_toman: int,
        *,
        gross_amount_toman: int = 0,
        discount_toman: int = 0,
        discount_code_id: int | None = None,
        receipt_id: int | None = None,
        bot_user_id: int | None = None,
        config_type_id: int | None = None,
        description: str | None = None,
    ) -> WalletTransaction:
        tx = WalletTransaction(
            customer_tg_id=customer_tg_id,
            tx_type=tx_type,
            amount_toman=amount_toman,
            gross_amount_toman=gross_amount_toman,
            discount_toman=discount_toman,
            discount_code_id=discount_code_id,
            receipt_id=receipt_id,
            bot_user_id=bot_user_id,
            config_type_id=config_type_id,
            description=description,
        )
        self.session.add(tx)
        await self.session.flush()
        return tx

    async def list_transactions(
        self,
        start_dt: datetime | None = None,
        end_dt: datetime | None = None,
        tx_types: list[str] | None = None,
    ) -> list[WalletTransaction]:
        stmt = select(WalletTransaction)
        if start_dt is not None:
            stmt = stmt.where(WalletTransaction.created_at >= start_dt)
        if end_dt is not None:
            stmt = stmt.where(WalletTransaction.created_at <= end_dt)
        if tx_types:
            stmt = stmt.where(WalletTransaction.tx_type.in_(tx_types))
        stmt = stmt.order_by(WalletTransaction.created_at.asc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())


class DiscountRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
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
        is_referral_reward: bool = False,
    ) -> DiscountCode:
        dc = DiscountCode(
            code=code.strip().upper(),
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
            is_referral_reward=is_referral_reward,
        )
        self.session.add(dc)
        await self.session.flush()
        return dc

    async def update(self, discount_id: int, **kwargs) -> DiscountCode | None:
        dc = await self.get_by_id(discount_id)
        if not dc:
            return None
        for k, v in kwargs.items():
            if hasattr(dc, k):
                setattr(dc, k, v)
        await self.session.flush()
        return dc

    async def toggle_active(self, discount_id: int) -> bool | None:
        dc = await self.get_by_id(discount_id)
        if not dc:
            return None
        dc.is_active = not dc.is_active
        await self.session.flush()
        return dc.is_active

    async def delete(self, discount_id: int) -> bool:
        dc = await self.get_by_id(discount_id)
        if not dc:
            return False
        await self.session.delete(dc)
        await self.session.flush()
        return True

    async def get_by_code(self, code: str) -> DiscountCode | None:
        stmt = select(DiscountCode).where(DiscountCode.code == code.strip().upper())
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_id(self, discount_id: int) -> DiscountCode | None:
        stmt = select(DiscountCode).where(DiscountCode.id == discount_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_active_public_and_user_codes(
        self, customer_tg_id: int | None = None
    ) -> list[DiscountCode]:

        now = utc_now()
        stmt = select(DiscountCode).where(
            DiscountCode.is_active.is_(True),
            DiscountCode.used_count < DiscountCode.max_uses,
        )
        if customer_tg_id is not None:
            stmt = stmt.where(
                (DiscountCode.owner_tg_id.is_(None)) | (DiscountCode.owner_tg_id == customer_tg_id)
            )
        else:
            stmt = stmt.where(DiscountCode.owner_tg_id.is_(None))

        res = await self.session.execute(stmt.order_by(DiscountCode.created_at.desc()))
        codes = []
        for dc in res.scalars().all():
            vf = (
                dc.valid_from.replace(tzinfo=timezone.utc)
                if dc.valid_from and dc.valid_from.tzinfo is None
                else dc.valid_from
            )
            vu = (
                dc.valid_until.replace(tzinfo=timezone.utc)
                if dc.valid_until and dc.valid_until.tzinfo is None
                else dc.valid_until
            )
            if vf and now < vf:
                continue
            if vu and now > vu:
                continue
            codes.append(dc)
        return codes

    async def list_all(self, limit: int = 30) -> list[DiscountCode]:
        stmt = select(DiscountCode).order_by(DiscountCode.created_at.desc()).limit(limit)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def list_filtered(self, filter_mode: str = "all", limit: int = 100) -> list[DiscountCode]:
        stmt = select(DiscountCode)
        if filter_mode == "active":
            stmt = stmt.where(
                DiscountCode.is_active.is_(True),
                DiscountCode.used_count < DiscountCode.max_uses,
            )
        elif filter_mode == "personal":
            stmt = stmt.where(DiscountCode.owner_tg_id.is_not(None))
        elif filter_mode == "free":
            stmt = stmt.where(DiscountCode.discount_type == DiscountType.FREE_CONFIG.value)
        stmt = stmt.order_by(DiscountCode.created_at.desc()).limit(limit)
        res = await self.session.execute(stmt)
        items = list(res.scalars().all())
        if filter_mode == "active":
            now = utc_now()
            out: list[DiscountCode] = []
            for dc in items:
                vu = (
                    dc.valid_until.replace(tzinfo=timezone.utc)
                    if dc.valid_until and dc.valid_until.tzinfo is None
                    else dc.valid_until
                )
                if vu and now > vu:
                    continue
                out.append(dc)
            return out
        return items

    async def has_customer_used_code(self, discount_code_id: int, customer_tg_id: int) -> bool:
        stmt = select(func.count(DiscountUsage.id)).where(
            DiscountUsage.discount_code_id == discount_code_id,
            DiscountUsage.customer_tg_id == customer_tg_id,
        )
        res = await self.session.execute(stmt)
        return int(res.scalar_one() or 0) > 0

    async def record_usage(
        self, discount_code_id: int, customer_tg_id: int, discount_amount_toman: int
    ) -> None:
        stmt = (
            update(DiscountCode)
            .where(
                DiscountCode.id == discount_code_id,
                DiscountCode.used_count < DiscountCode.max_uses,
            )
            .values(used_count=DiscountCode.used_count + 1)
        )
        res = await self.session.execute(stmt)
        if res.rowcount == 0:
            raise ValueError("discount_exhausted")
        self.session.add(
            DiscountUsage(
                discount_code_id=discount_code_id,
                customer_tg_id=customer_tg_id,
                discount_amount_toman=discount_amount_toman,
            )
        )
        await self.session.flush()


class RequiredChannelRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_all(self, active_only: bool = True) -> list[RequiredChannel]:
        stmt = select(RequiredChannel)
        if active_only:
            stmt = stmt.where(RequiredChannel.is_active.is_(True))
        stmt = stmt.order_by(RequiredChannel.id.asc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def upsert(
        self,
        chat_id: int,
        title: str,
        username: str | None = None,
        invite_link: str | None = None,
    ) -> RequiredChannel:
        stmt = select(RequiredChannel).where(RequiredChannel.chat_id == chat_id)
        res = await self.session.execute(stmt)
        existing = res.scalar_one_or_none()
        if existing:
            existing.title = title
            existing.username = username
            existing.invite_link = invite_link or existing.invite_link
            existing.is_active = True
            await self.session.flush()
            return existing
        ch = RequiredChannel(
            chat_id=chat_id,
            title=title,
            username=username,
            invite_link=invite_link,
            is_active=True,
        )
        self.session.add(ch)
        await self.session.flush()
        return ch

    async def delete(self, channel_id: int) -> bool:
        stmt = select(RequiredChannel).where(RequiredChannel.id == channel_id)
        res = await self.session.execute(stmt)
        ch = res.scalar_one_or_none()
        if not ch:
            return False
        await self.session.delete(ch)
        await self.session.flush()
        return True


class CampaignRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        name: str,
        campaign_type: str,
        reward_discount_type: str,
        reward_value: int,
        *,
        reward_config_type_id: int | None = None,
        reward_allowed_package_ids: str | None = None,
        reward_valid_hours: int = 0,
        threshold: int = 1,
        min_amount_toman: int = 0,
        channels_json: str | None = None,
        starts_at: datetime | None = None,
        ends_at: datetime | None = None,
        max_total_claims: int = 0,
        max_claims_per_user: int = 0,
        lock_until_used: bool = True,
    ) -> RewardCampaign:
        camp = RewardCampaign(
            name=name,
            campaign_type=campaign_type,
            reward_discount_type=reward_discount_type,
            reward_value=reward_value,
            reward_config_type_id=reward_config_type_id,
            reward_allowed_package_ids=reward_allowed_package_ids,
            reward_valid_hours=reward_valid_hours,
            threshold=max(1, threshold),
            min_amount_toman=max(0, min_amount_toman),
            channels_json=channels_json,
            starts_at=starts_at,
            ends_at=ends_at,
            max_total_claims=max(0, max_total_claims),
            total_claims_count=0,
            max_claims_per_user=max(0, max_claims_per_user),
            lock_until_used=lock_until_used,
            is_active=True,
        )
        self.session.add(camp)
        await self.session.flush()
        return camp

    async def get_by_id(self, campaign_id: int) -> RewardCampaign | None:
        stmt = select(RewardCampaign).where(RewardCampaign.id == campaign_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_all(
        self, active_only: bool = False, campaign_type: str | None = None
    ) -> list[RewardCampaign]:
        stmt = select(RewardCampaign)
        if active_only:
            stmt = stmt.where(RewardCampaign.is_active.is_(True))
        if campaign_type:
            stmt = stmt.where(RewardCampaign.campaign_type == campaign_type)
        stmt = stmt.order_by(RewardCampaign.created_at.desc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def update(self, campaign_id: int, **kwargs) -> RewardCampaign | None:
        camp = await self.get_by_id(campaign_id)
        if not camp:
            return None
        for k, v in kwargs.items():
            if hasattr(camp, k):
                setattr(camp, k, v)
        await self.session.flush()
        return camp

    async def toggle_active(self, campaign_id: int) -> bool | None:
        camp = await self.get_by_id(campaign_id)
        if not camp:
            return None
        camp.is_active = not camp.is_active
        await self.session.flush()
        return camp.is_active

    async def delete(self, campaign_id: int) -> bool:
        camp = await self.get_by_id(campaign_id)
        if not camp:
            return False
        await self.session.delete(camp)
        await self.session.flush()
        return True

    async def get_or_create_progress(
        self, campaign_id: int, customer_tg_id: int
    ) -> CampaignProgress:
        stmt = select(CampaignProgress).where(
            CampaignProgress.campaign_id == campaign_id,
            CampaignProgress.customer_tg_id == customer_tg_id,
        )
        res = await self.session.execute(stmt)
        prog = res.scalar_one_or_none()
        if prog:
            return prog
        prog = CampaignProgress(
            campaign_id=campaign_id,
            customer_tg_id=customer_tg_id,
            progress_count=0,
            claims_count=0,
        )
        self.session.add(prog)
        await self.session.flush()
        return prog

    async def clear_active_discount_for_code(self, discount_code_id: int) -> None:
        stmt = (
            update(CampaignProgress)
            .where(CampaignProgress.active_discount_id == discount_code_id)
            .values(active_discount_id=None, unlocked_at=utc_now())
        )
        await self.session.execute(stmt)

    async def try_increment_total_claims(self, campaign_id: int) -> bool:
        stmt = (
            update(RewardCampaign)
            .where(
                RewardCampaign.id == campaign_id,
                (RewardCampaign.max_total_claims <= 0)
                | (RewardCampaign.total_claims_count < RewardCampaign.max_total_claims),
            )
            .values(total_claims_count=RewardCampaign.total_claims_count + 1)
        )
        res = await self.session.execute(stmt)
        return res.rowcount > 0

    async def list_credit_keys(self, campaign_id: int) -> set[str]:
        stmt = select(CampaignCredit.source_key).where(CampaignCredit.campaign_id == campaign_id)
        res = await self.session.execute(stmt)
        return set(res.scalars().all())

    async def try_record_credit(
        self, campaign_id: int, beneficiary_tg_id: int, source_key: str
    ) -> bool:
        try:
            async with self.session.begin_nested():
                self.session.add(
                    CampaignCredit(
                        campaign_id=campaign_id,
                        beneficiary_tg_id=beneficiary_tg_id,
                        source_key=source_key,
                    )
                )
                await self.session.flush()
            return True
        except IntegrityError:
            return False


class IranServerRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def add_server(
        self,
        name: str,
        monthly_price_toman: int,
        purchase_date: datetime,
        next_renewal_date: datetime | None = None,
    ) -> IranServer:
        if next_renewal_date is None:
            next_renewal_date = purchase_date + timedelta(days=30)
        srv = IranServer(
            name=name,
            monthly_price_toman=monthly_price_toman,
            purchase_date=purchase_date,
            next_renewal_date=next_renewal_date,
        )
        self.session.add(srv)
        await self.session.flush()
        return srv

    async def list_active(self) -> list[IranServer]:
        stmt = (
            select(IranServer)
            .where(IranServer.is_active.is_(True))
            .order_by(IranServer.next_renewal_date.asc())
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def delete_server(self, server_id: int) -> bool:
        stmt = select(IranServer).where(IranServer.id == server_id)
        res = await self.session.execute(stmt)
        srv = res.scalar_one_or_none()
        if not srv:
            return False
        await self.session.delete(srv)
        await self.session.flush()
        return True

    async def mark_reminded_and_advance(self, server_id: int) -> None:
        stmt = select(IranServer).where(IranServer.id == server_id)
        res = await self.session.execute(stmt)
        srv = res.scalar_one_or_none()
        if not srv:
            return
        srv.last_reminded_for_date = srv.next_renewal_date
        srv.next_renewal_date = srv.next_renewal_date + timedelta(days=30)
        await self.session.flush()
