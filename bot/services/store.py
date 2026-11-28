import asyncio
import logging
import secrets
from collections import defaultdict
from datetime import datetime, timedelta

from bot.db.models import (
    BillingEventType,
    BotUser,
    ReferralMode,
    WalletTxType,
    utc_now,
)
from bot.db.repository import BillingRepository, UserRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    ConfigTypeRepository,
    CustomerRepository,
    PackageRepository,
    TestClaimRepository,
    WalletRepository,
)
from bot.services.discounts import DiscountService
from bot.services.users import UserService
from bot.ui.formatters import gb_to_bytes
from bot.ui.i18n import tr

logger = logging.getLogger(__name__)


class StoreError(Exception):
    def __init__(self, code: str, message: str = "", next_available_at: datetime | None = None):
        super().__init__(message or code)
        self.code = code
        self.message = message or code
        self.next_available_at = next_available_at


class StoreService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        user_service: UserService,
        discount_service: DiscountService,
        super_admin_id: int,
        campaign_service=None,
    ):
        self.db_manager = db_manager
        self.user_service = user_service
        self.discount_service = discount_service
        self.super_admin_id = super_admin_id
        self.campaign_service = campaign_service
        self._customer_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def preview_checkout_price(
        self,
        customer_tg_id: int,
        gross_price_toman: int,
        discount_code: str | None = None,
        config_type_id: int | None = None,
        package_id: int | None = None,
        lang: str | None = None,
    ) -> dict:

        async with self.db_manager.session() as session:
            cust = await CustomerRepository(session).get_by_id(customer_tg_id)
            if not cust:
                raise StoreError("customer_not_found", tr(lang or "fa", "ERR_START_FIRST"))
            use_lang = lang or cust.language or "fa"
            settings = await BotSettingsRepository(session).get()

            discount_amt = 0
            applied_code: str | None = None
            discount_err: str | None = None

            if discount_code:
                (
                    ok,
                    disc_amt,
                    final_price,
                    err,
                    dc,
                ) = await self.discount_service.validate_code_in_session(
                    session,
                    discount_code,
                    cust,
                    gross_price_toman,
                    config_type_id=config_type_id,
                    package_id=package_id,
                    lang=use_lang,
                )
                if not ok:
                    discount_err = err
                    final_price = gross_price_toman
                else:
                    discount_amt = disc_amt
                    applied_code = dc.code if dc else discount_code.upper()
            else:
                discount_amt = self.discount_service.compute_first_purchase_auto_discount(
                    cust, settings, gross_price_toman
                )
                final_price = max(0, gross_price_toman - discount_amt)
                if discount_amt > 0:
                    applied_code = "FIRST_PURCHASE"

            return {
                "gross_price": gross_price_toman,
                "discount_amount": discount_amt,
                "final_price": final_price,
                "applied_code": applied_code,
                "discount_error": discount_err,
                "wallet_balance": cust.wallet_balance,
                "can_afford": cust.wallet_balance >= final_price,
            }

    async def purchase_package(
        self,
        customer_tg_id: int,
        package_id: int,
        discount_code: str | None = None,
        lang: str = "fa",
    ) -> tuple[BotUser, list[str], str, dict]:

        async with self.db_manager.session() as session:
            cust = await CustomerRepository(session).get_by_id(customer_tg_id)
            use_lang = (cust.language if cust else lang) or "fa"
            pkg = await PackageRepository(session).get_by_id(package_id)
            if not pkg or not pkg.is_active:
                raise StoreError("package_not_found", tr(use_lang, "ERR_PACKAGE_NOT_FOUND"))
            ct = await ConfigTypeRepository(session).get_by_id(pkg.config_type_id)
            if not ct or not ct.is_active:
                raise StoreError("config_type_inactive", tr(use_lang, "ERR_CONFIG_TYPE_INACTIVE"))

            parent_ids = [i.inbound_id for i in ct.inbounds]
            if pkg.inbound_ids_override:
                override_set = {
                    int(x.strip())
                    for x in pkg.inbound_ids_override.split(",")
                    if x.strip().isdigit()
                }
                target_inbounds = [i for i in parent_ids if i in override_set]
            else:
                target_inbounds = parent_ids

            return await self._execute_purchase(
                customer_tg_id=customer_tg_id,
                config_type_id=ct.id,
                config_type_slug=ct.slug,
                config_type_name=ct.name,
                package_id=pkg.id,
                package_label=pkg.name,
                inbound_ids=target_inbounds,
                volume_gb=pkg.volume_gb,
                duration_days=pkg.duration_days,
                limit_ip=pkg.limit_ip,
                limit_hwid=pkg.limit_hwid,
                gross_price_toman=pkg.price_toman,
                discount_code=discount_code,
                lang=use_lang,
            )

    async def purchase_custom_gb(
        self,
        customer_tg_id: int,
        config_type_id: int,
        volume_gb: float,
        discount_code: str | None = None,
        lang: str = "fa",
    ) -> tuple[BotUser, list[str], str, dict]:

        async with self.db_manager.session() as session:
            cust = await CustomerRepository(session).get_by_id(customer_tg_id)
            use_lang = (cust.language if cust else lang) or "fa"
            ct = await ConfigTypeRepository(session).get_by_id(config_type_id)
            if not ct or not ct.is_active:
                raise StoreError("config_type_inactive", tr(use_lang, "ERR_CONFIG_TYPE_INACTIVE"))
            if not ct.allow_custom_gb or ct.price_per_gb <= 0:
                raise StoreError("custom_gb_disabled", tr(use_lang, "ERR_CUSTOM_GB_DISABLED"))
            if volume_gb <= 0 or volume_gb < ct.custom_gb_min or volume_gb > ct.custom_gb_max:
                raise StoreError(
                    "invalid_volume_range",
                    tr(
                        use_lang,
                        "ERR_INVALID_VOLUME_RANGE",
                        min_gb=ct.custom_gb_min,
                        max_gb=ct.custom_gb_max,
                    ),
                )

            gross_price = int(round(volume_gb * ct.price_per_gb))
            target_inbounds = [i.inbound_id for i in ct.inbounds]

            return await self._execute_purchase(
                customer_tg_id=customer_tg_id,
                config_type_id=ct.id,
                config_type_slug=ct.slug,
                config_type_name=ct.name,
                package_id=None,
                package_label=f"Custom ({volume_gb:g} GB)"
                if use_lang != "fa"
                else f"حجم دلخواه ({volume_gb:g} GB)",
                inbound_ids=target_inbounds,
                volume_gb=volume_gb,
                duration_days=ct.custom_gb_default_days,
                limit_ip=ct.custom_gb_limit_ip,
                limit_hwid=0,
                gross_price_toman=gross_price,
                discount_code=discount_code,
                lang=use_lang,
            )

    async def _execute_purchase(
        self,
        *,
        customer_tg_id: int,
        config_type_id: int,
        config_type_slug: str,
        config_type_name: str,
        package_id: int | None,
        package_label: str,
        inbound_ids: list[int],
        volume_gb: float,
        duration_days: int,
        limit_ip: int,
        limit_hwid: int,
        gross_price_toman: int,
        discount_code: str | None,
        lang: str = "fa",
    ) -> tuple[BotUser, list[str], str, dict]:

        if not inbound_ids:
            raise StoreError("no_inbounds", tr(lang, "ERR_NO_INBOUNDS"))

        async with self._customer_locks[customer_tg_id]:
            adapter = await self.user_service.get_adapter()
            all_inbounds = await adapter.list_inbounds()
            inbound_dict = {ib.id: ib for ib in all_inbounds}
            valid_inbound_ids = [i for i in inbound_ids if i in inbound_dict]
            if not valid_inbound_ids:
                raise StoreError("no_valid_inbounds", tr(lang, "ERR_NO_VALID_INBOUNDS"))

            async with self.db_manager.session() as session:
                cust_repo = CustomerRepository(session)
                cust = await cust_repo.get_by_id(customer_tg_id)
                if not cust:
                    raise StoreError("customer_not_found", tr(lang, "ERR_START_FIRST"))
                use_lang = cust.language or lang or "fa"
                settings = await BotSettingsRepository(session).get()

                discount_obj = None
                discount_amt = 0
                if discount_code:
                    (
                        ok,
                        disc_amt,
                        final_price,
                        err,
                        dc,
                    ) = await self.discount_service.validate_code_in_session(
                        session,
                        discount_code,
                        cust,
                        gross_price_toman,
                        config_type_id=config_type_id,
                        package_id=package_id,
                        lang=use_lang,
                    )
                    if not ok:
                        raise StoreError(
                            "invalid_discount", err or tr(use_lang, "ERR_INVALID_DISCOUNT")
                        )
                    discount_amt = disc_amt
                    discount_obj = dc
                else:
                    discount_amt = self.discount_service.compute_first_purchase_auto_discount(
                        cust, settings, gross_price_toman
                    )
                    final_price = max(0, gross_price_toman - discount_amt)

                if cust.wallet_balance < final_price:
                    raise StoreError(
                        "insufficient_balance",
                        tr(
                            use_lang,
                            "ERR_INSUFFICIENT_BALANCE",
                            final_price=final_price,
                            balance=cust.wallet_balance,
                        ),
                    )

            total_bytes = gb_to_bytes(volume_gb) if volume_gb > 0 else 0
            expiry_at = utc_now() + timedelta(days=duration_days)
            expiry_ms = int(expiry_at.timestamp() * 1000)
            unique_name = f"u{customer_tg_id % 1000000}_{secrets.token_hex(3)}"

            (
                _,
                sub_id,
                client_instances,
                config_links,
                sub_url,
            ) = await self.user_service.provision_clients_on_panel(
                adapter=adapter,
                name=unique_name,
                inbound_dict=inbound_dict,
                valid_inbound_ids=valid_inbound_ids,
                total_bytes=total_bytes,
                expiry_time_ms=expiry_ms,
                limit_ip=limit_ip,
                limit_hwid=limit_hwid,
                tg_id=customer_tg_id,
            )

            was_first_purchase = False
            wallet_tx_id: int | None = None
            created_emails = [inst["email"] for inst in client_instances]

            try:
                async with self.db_manager.session() as session:
                    cust_repo = CustomerRepository(session)
                    wal_repo = WalletRepository(session)
                    user_repo = UserRepository(session)
                    billing_repo = BillingRepository(session)

                    cust = await cust_repo.get_by_id(customer_tg_id)
                    debited, new_balance = await cust_repo.debit_wallet_if_sufficient(
                        customer_tg_id, final_price
                    )
                    if not debited:
                        raise StoreError("insufficient_balance", "⚠️ موجودی کیف پول کافی نیست.")

                    if discount_obj:
                        dc_reloaded = await self.discount_service.validate_code_in_session(
                            session,
                            discount_obj.code,
                            cust,
                            gross_price_toman,
                            config_type_id=config_type_id,
                            package_id=package_id,
                            lang=use_lang,
                        )
                        if not dc_reloaded[0] or not dc_reloaded[4]:
                            raise StoreError(
                                "invalid_discount",
                                dc_reloaded[3] or tr(use_lang, "ERR_INVALID_DISCOUNT"),
                            )
                        try:
                            await self.discount_service.consume_discount_in_session(
                                session, cust, dc_reloaded[4], discount_amt
                            )
                        except ValueError as ve:
                            if str(ve) == "discount_exhausted":
                                raise StoreError(
                                    "invalid_discount", tr(use_lang, "DC_ERR_MAX_USES")
                                ) from ve
                            raise

                    bot_user = await user_repo.create_user(
                        name=unique_name,
                        section=config_type_slug,
                        config_type_id=config_type_id,
                        package_id=package_id,
                        customer_tg_id=customer_tg_id,
                        owner_admin_id=self.super_admin_id,
                        is_test=False,
                        sub_id=sub_id,
                        total_bytes=total_bytes,
                        limit_ip=limit_ip,
                        limit_hwid=limit_hwid,
                        duration_days=duration_days,
                        expiry_at=expiry_at,
                        client_instances=client_instances,
                    )

                    wallet_tx = await wal_repo.add_transaction(
                        customer_tg_id=customer_tg_id,
                        tx_type=WalletTxType.PURCHASE.value,
                        amount_toman=-final_price,
                        gross_amount_toman=gross_price_toman,
                        discount_toman=discount_amt,
                        discount_code_id=discount_obj.id if discount_obj else None,
                        bot_user_id=bot_user.id,
                        config_type_id=config_type_id,
                        description=f"خرید {config_type_name} — {package_label}",
                    )
                    wallet_tx_id = wallet_tx.id

                    if not cust.has_purchased:
                        cust.has_purchased = True
                        was_first_purchase = True

                    period = await billing_repo.get_active_period(config_type_slug)
                    await billing_repo.add_event(
                        period_id=period.id,
                        bot_user_id=bot_user.id,
                        user_name=bot_user.name,
                        event_type=BillingEventType.CREATE.value,
                        billable_bytes=total_bytes,
                        admin_id=self.super_admin_id,
                        to_value=f"{volume_gb} GB / {duration_days} Days",
                        note=f"خرید مشتری ({config_type_name}: {package_label})",
                    )
            except Exception:
                await self.user_service.rollback_created_emails(adapter, created_emails)
                raise

            if was_first_purchase:
                await self.discount_service.handle_referral_trigger(
                    customer_tg_id, ReferralMode.PURCHASE.value
                )

            if self.campaign_service and final_price > 0 and wallet_tx_id:
                try:
                    await self.campaign_service.trigger_repeat_purchase(
                        customer_tg_id, wallet_tx_id, final_price
                    )
                except Exception as e:
                    logger.warning("Campaign trigger_repeat_purchase failed: %s", e)

            receipt_summary = {
                "config_type_name": config_type_name,
                "package_label": package_label,
                "gross_price": gross_price_toman,
                "discount_amount": discount_amt,
                "final_price": final_price,
                "new_balance": new_balance,
            }
            return bot_user, config_links, sub_url, receipt_summary

    async def claim_test_account(
        self,
        customer_tg_id: int,
        config_type_id: int,
        lang: str = "fa",
    ) -> tuple[BotUser, list[str], str]:

        async with self._customer_locks[customer_tg_id]:
            async with self.db_manager.session() as session:
                ct_repo = ConfigTypeRepository(session)
                claim_repo = TestClaimRepository(session)
                cust_repo = CustomerRepository(session)

                cust = await cust_repo.get_by_id(customer_tg_id)
                if not cust:
                    raise StoreError("customer_not_found", tr(lang, "ERR_START_FIRST"))
                use_lang = cust.language or lang or "fa"

                ct = await ct_repo.get_by_id(config_type_id)
                if not ct or not ct.is_active or not ct.test_enabled:
                    raise StoreError("test_disabled", tr(use_lang, "ERR_TEST_DISABLED"))

                settings = await BotSettingsRepository(session).get()
                allowed, next_at = await claim_repo.check_eligibility(
                    customer_tg_id=customer_tg_id,
                    config_type_id=ct.id,
                    scope=settings.test_scope,
                    cooldown_days=settings.test_cooldown_days,
                )
                if not allowed:
                    raise StoreError(
                        "test_limit_reached",
                        tr(use_lang, "ERR_TEST_LIMIT"),
                        next_available_at=next_at,
                    )

                target_inbound_ids = ct_repo.get_effective_test_inbound_ids(ct)
                if not target_inbound_ids:
                    raise StoreError("no_inbounds", tr(use_lang, "ERR_NO_TEST_INBOUNDS"))

                test_vol_gb = ct.test_volume_gb
                test_hours = max(1, ct.test_duration_hours)
                test_limit_ip = ct.test_limit_ip
                ct_slug = ct.slug
                ct_id = ct.id

            adapter = await self.user_service.get_adapter()
            all_inbounds = await adapter.list_inbounds()
            inbound_dict = {ib.id: ib for ib in all_inbounds}
            valid_inbound_ids = [i for i in target_inbound_ids if i in inbound_dict]
            if not valid_inbound_ids:
                raise StoreError("no_valid_inbounds", tr(use_lang, "ERR_NO_VALID_TEST_INBOUNDS"))

            total_bytes = gb_to_bytes(test_vol_gb) if test_vol_gb > 0 else 0
            expiry_at = utc_now() + timedelta(hours=test_hours)
            expiry_ms = int(expiry_at.timestamp() * 1000)
            unique_name = f"tst{customer_tg_id % 1000000}_{secrets.token_hex(3)}"

            (
                _,
                sub_id,
                client_instances,
                config_links,
                sub_url,
            ) = await self.user_service.provision_clients_on_panel(
                adapter=adapter,
                name=unique_name,
                inbound_dict=inbound_dict,
                valid_inbound_ids=valid_inbound_ids,
                total_bytes=total_bytes,
                expiry_time_ms=expiry_ms,
                limit_ip=test_limit_ip,
                tg_id=customer_tg_id,
            )

            created_emails = [inst["email"] for inst in client_instances]
            try:
                async with self.db_manager.session() as session:
                    user_repo = UserRepository(session)
                    claim_repo = TestClaimRepository(session)
                    bot_user = await user_repo.create_user(
                        name=unique_name,
                        section=ct_slug,
                        config_type_id=ct_id,
                        customer_tg_id=customer_tg_id,
                        owner_admin_id=self.super_admin_id,
                        is_test=True,
                        sub_id=sub_id,
                        total_bytes=total_bytes,
                        limit_ip=test_limit_ip,
                        duration_days=max(1, round(test_hours / 24)),
                        expiry_at=expiry_at,
                        client_instances=client_instances,
                    )
                    await claim_repo.record_claim(customer_tg_id, ct_id, bot_user.id)
            except Exception:
                await self.user_service.rollback_created_emails(adapter, created_emails)
                raise

            return bot_user, config_links, sub_url

    async def list_customer_packages(self, customer_tg_id: int) -> list[BotUser]:

        async with self.db_manager.session() as session:
            users, _ = await UserRepository(session).list_users(
                customer_tg_id=customer_tg_id,
                include_deleted=False,
                page=1,
                page_size=50,
            )
            return users

    async def get_customer_package_details(self, customer_tg_id: int, bot_user_id: int) -> dict:

        card = await self.user_service.get_user_card_data(
            user_id=bot_user_id,
            admin_id=customer_tg_id,
            is_super_admin=False,
            customer_tg_id=customer_tg_id,
        )
        links, sub_url = await self.user_service.get_user_configs(
            user_id=bot_user_id,
            admin_id=customer_tg_id,
            is_super_admin=False,
            customer_tg_id=customer_tg_id,
        )
        card["config_links"] = links
        card["sub_url"] = sub_url
        return card
