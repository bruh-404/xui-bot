import asyncio
import logging
import secrets
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from bot.db.models import (
    BillingEventType,
    BotUser,
    ReferralMode,
    UserStatus,
    WalletTxType,
    utc_now,
)
from bot.db.repository import AuditLogRepository, BillingRepository, UserRepository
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
from bot.ui.formatters import format_currency_amount, format_date_localized, gb_to_bytes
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
        bot=None,
    ):
        self.db_manager = db_manager
        self.user_service = user_service
        self.discount_service = discount_service
        self.super_admin_id = super_admin_id
        self.campaign_service = campaign_service
        self.bot = bot
        self._customer_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)

    @staticmethod
    def _format_insufficient_balance_err(
        *,
        lang: str,
        settings,
        final_price: int,
        wallet_balance: int,
        reserved_total: int,
        reserved_items: list[tuple[str, int]],
    ) -> str:
        avail = max(0, wallet_balance - reserved_total)
        shortfall = max(0, final_price - avail)
        if reserved_total > 0 and reserved_items:
            curr = settings.active_currency or "IRT"
            sf_disp = format_currency_amount(
                shortfall, curr, settings.eur_rate_toman, settings.usd_rate_toman, lang=lang
            )
            res_disp = format_currency_amount(
                reserved_total, curr, settings.eur_rate_toman, settings.usd_rate_toman, lang=lang
            )
            sep = "، " if lang == "fa" else ", "
            svc_names = sep.join(name for name, _ in reserved_items)
            return tr(
                lang,
                "ERR_INSUFFICIENT_WITH_RESERVED",
                shortfall=sf_disp,
                reserved=res_disp,
                services=svc_names,
            )
        return tr(
            lang,
            "ERR_INSUFFICIENT_BALANCE",
            final_price=final_price,
            balance=avail,
        )

    async def preview_checkout_price(
        self,
        customer_tg_id: int,
        gross_price_toman: int,
        discount_code: str | None = None,
        config_type_id: int | None = None,
        package_id: int | None = None,
        lang: str | None = None,
        skip_auto_discount: bool = False,
        is_renewal: bool = False,
    ) -> dict:

        async with self.db_manager.session() as session:
            cust = await CustomerRepository(session).get_by_id(customer_tg_id)
            if not cust:
                raise StoreError("customer_not_found", tr(lang or "fa", "ERR_START_FIRST"))
            use_lang = lang or cust.language or "fa"
            settings = await BotSettingsRepository(session).get()

            eligible_codes = await self.discount_service.list_eligible_discounts_in_session(
                session,
                cust,
                gross_price_toman,
                config_type_id=config_type_id,
                package_id=package_id,
                lang=use_lang,
            )
            first_purchase_amt = (
                0
                if is_renewal
                else self.discount_service.compute_first_purchase_auto_discount(
                    cust, settings, gross_price_toman
                )
            )

            discount_amt = 0
            final_price = gross_price_toman
            applied_code: str | None = None
            discount_err: str | None = None
            auto_selected = False

            if discount_code == "FIRST_PURCHASE":
                if first_purchase_amt > 0:
                    discount_amt = first_purchase_amt
                    final_price = max(0, gross_price_toman - discount_amt)
                    applied_code = "FIRST_PURCHASE"
            elif discount_code:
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
            elif not skip_auto_discount:
                best_code = eligible_codes[0] if eligible_codes else None
                best_code_amt = int(best_code["discount_amount"]) if best_code else 0
                if best_code and best_code_amt >= first_purchase_amt and best_code_amt > 0:
                    discount_amt = best_code_amt
                    final_price = int(best_code["final_price"])
                    applied_code = str(best_code["code"])
                    auto_selected = True
                elif first_purchase_amt > 0:
                    discount_amt = first_purchase_amt
                    final_price = max(0, gross_price_toman - discount_amt)
                    applied_code = "FIRST_PURCHASE"
                    auto_selected = True

            reserved_total, reserved_items = await CustomerRepository(session).get_reserved_balance(
                customer_tg_id
            )
            available_balance = max(0, cust.wallet_balance - reserved_total)

            return {
                "gross_price": gross_price_toman,
                "discount_amount": discount_amt,
                "final_price": final_price,
                "applied_code": applied_code,
                "discount_error": discount_err,
                "auto_selected": auto_selected,
                "eligible_codes": eligible_codes,
                "first_purchase_amount": first_purchase_amt,
                "wallet_balance": cust.wallet_balance,
                "reserved_balance": reserved_total,
                "reserved_items": reserved_items,
                "available_balance": available_balance,
                "can_afford": available_balance >= final_price,
            }

    async def purchase_package(
        self,
        customer_tg_id: int,
        package_id: int,
        discount_code: str | None = None,
        lang: str = "fa",
        skip_auto_discount: bool = False,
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
                panel_id=ct.panel_id,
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
                skip_auto_discount=skip_auto_discount,
                is_fair_use_unlimited=bool(pkg.is_fair_use_unlimited),
                fair_use_reset_days=max(1, int(pkg.fair_use_reset_days)),
            )

    async def purchase_custom_gb(
        self,
        customer_tg_id: int,
        config_type_id: int,
        volume_gb: float,
        discount_code: str | None = None,
        lang: str = "fa",
        skip_auto_discount: bool = False,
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
                panel_id=ct.panel_id,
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
                skip_auto_discount=skip_auto_discount,
            )

    async def _execute_purchase(
        self,
        *,
        customer_tg_id: int,
        config_type_id: int,
        config_type_slug: str,
        config_type_name: str,
        panel_id: int | None = None,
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
        skip_auto_discount: bool = False,
        is_fair_use_unlimited: bool = False,
        fair_use_reset_days: int = 14,
    ) -> tuple[BotUser, list[str], str, dict]:

        if not inbound_ids:
            raise StoreError("no_inbounds", tr(lang, "ERR_NO_INBOUNDS"))

        async with self._customer_locks[customer_tg_id]:
            adapter = await self.user_service.get_adapter(panel_id)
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
                elif skip_auto_discount:
                    discount_amt = 0
                    final_price = gross_price_toman
                else:
                    discount_amt = self.discount_service.compute_first_purchase_auto_discount(
                        cust, settings, gross_price_toman
                    )
                    final_price = max(0, gross_price_toman - discount_amt)

                reserved_total, reserved_items = await cust_repo.get_reserved_balance(
                    customer_tg_id
                )
                available_balance = max(0, cust.wallet_balance - reserved_total)
                if available_balance < final_price:
                    raise StoreError(
                        "insufficient_balance",
                        self._format_insufficient_balance_err(
                            lang=use_lang,
                            settings=settings,
                            final_price=final_price,
                            wallet_balance=cust.wallet_balance,
                            reserved_total=reserved_total,
                            reserved_items=reserved_items,
                        ),
                    )

            total_bytes = gb_to_bytes(volume_gb) if volume_gb > 0 else 0
            no_expiry = duration_days <= 0
            expiry_at = (
                utc_now() + timedelta(days=36500)
                if no_expiry
                else utc_now() + timedelta(days=duration_days)
            )
            expiry_ms = 0 if no_expiry else int(expiry_at.timestamp() * 1000)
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
                panel_id=panel_id,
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
                    settings_inner = await BotSettingsRepository(session).get()

                    cust = await cust_repo.get_by_id(customer_tg_id)
                    res_tot, res_items = await cust_repo.get_reserved_balance(customer_tg_id)
                    if not cust or (cust.wallet_balance - res_tot) < final_price:
                        raise StoreError(
                            "insufficient_balance",
                            self._format_insufficient_balance_err(
                                lang=use_lang,
                                settings=settings_inner,
                                final_price=final_price,
                                wallet_balance=cust.wallet_balance if cust else 0,
                                reserved_total=res_tot,
                                reserved_items=res_items,
                            ),
                        )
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
                        panel_id=panel_id,
                        package_id=package_id,
                        customer_tg_id=customer_tg_id,
                        owner_admin_id=self.super_admin_id,
                        is_test=False,
                        sub_id=sub_id,
                        total_bytes=total_bytes,
                        limit_ip=limit_ip,
                        limit_hwid=limit_hwid,
                        duration_days=max(0, duration_days),
                        expiry_at=expiry_at,
                        no_expiry=no_expiry,
                        is_fair_use_unlimited=is_fair_use_unlimited,
                        fair_use_reset_days=fair_use_reset_days,
                        fair_use_cycle_started_at=utc_now() if is_fair_use_unlimited else None,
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
                ct_panel_id = ct.panel_id

            adapter = await self.user_service.get_adapter(ct_panel_id)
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
                panel_id=ct_panel_id,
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
                        panel_id=ct_panel_id,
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
        card["can_renew"] = self.is_service_renewable(card["user"])
        async with self.db_manager.session() as session:
            settings = await BotSettingsRepository(session).get()
            u = card["user"]
            can_extra = False
            extra_price = 0
            if settings.extra_traffic_enabled and not u.is_test:
                pkg = u.package
                ct = u.config_type
                if pkg is not None and pkg.allow_extra_traffic:
                    extra_price = pkg.extra_traffic_price_per_gb or (
                        ct.extra_traffic_price_per_gb if ct else 0
                    )
                    can_extra = extra_price > 0
                elif (
                    ct is not None and ct.allow_extra_traffic and ct.extra_traffic_price_per_gb > 0
                ):
                    extra_price = ct.extra_traffic_price_per_gb
                    can_extra = True
            card["can_extra_traffic"] = can_extra
            card["extra_traffic_price_per_gb"] = int(extra_price)
            card["auto_renew_feature_enabled"] = bool(
                settings.auto_renew_enabled and not u.is_test and not u.no_expiry
            )
            card["show_region_enabled"] = bool(settings.show_region_enabled)
            card["can_reset_link"] = bool(
                settings.link_reset_enabled
                and not u.is_test
                and u.status == UserStatus.ACTIVE.value
            )
        return card

    @staticmethod
    def is_service_renewable(bot_user: BotUser, now: datetime | None = None) -> bool:
        if bot_user.is_test or bot_user.no_expiry or bot_user.status == UserStatus.DELETED.value:
            return False
        cur = now or utc_now()
        exp = (
            bot_user.expiry_at.replace(tzinfo=timezone.utc)
            if bot_user.expiry_at.tzinfo is None
            else bot_user.expiry_at
        )
        return (exp - cur) <= timedelta(hours=72)

    async def get_renewal_quote(
        self,
        customer_tg_id: int,
        bot_user_id: int,
        lang: str = "fa",
        ignore_window: bool = False,
    ) -> dict:
        async with self.db_manager.session() as session:
            cust = await CustomerRepository(session).get_by_id(customer_tg_id)
            use_lang = (cust.language if cust else lang) or "fa"
            user = await UserRepository(session).get_by_id(bot_user_id)
            if (
                not user
                or user.customer_tg_id != customer_tg_id
                or user.status == UserStatus.DELETED.value
            ):
                raise StoreError("service_not_found", tr(use_lang, "SERVICE_NOT_FOUND"))
            if user.is_test or user.no_expiry:
                raise StoreError("test_no_renew", tr(use_lang, "RENEW_NOT_ELIGIBLE_TEST"))
            if not ignore_window and not self.is_service_renewable(user):
                raise StoreError("renew_too_early", tr(use_lang, "RENEW_TOO_EARLY"))

            ct = (
                await ConfigTypeRepository(session).get_by_id(user.config_type_id)
                if user.config_type_id
                else None
            )
            pkg = (
                await PackageRepository(session).get_by_id(user.package_id)
                if user.package_id
                else None
            )

            if pkg is not None:
                gross_price = pkg.price_toman
                vol_gb = pkg.volume_gb
                duration_days = pkg.duration_days
                limit_ip = pkg.limit_ip
                limit_hwid = pkg.limit_hwid
                pkg_label = pkg.name
                pkg_id = pkg.id
                ct_name = ct.name if ct else user.section
                ct_id = ct.id if ct else user.config_type_id
            elif ct is not None and ct.price_per_gb > 0 and user.total_bytes > 0:
                vol_gb = round(user.total_bytes / (1024**3), 2)
                gross_price = int(round(vol_gb * ct.price_per_gb))
                duration_days = max(1, user.duration_days)
                limit_ip = user.limit_ip
                limit_hwid = user.limit_hwid
                pkg_label = (
                    f"Renewal ({vol_gb:g} GB)" if use_lang != "fa" else f"تمدید ({vol_gb:g} گیگ)"
                )
                pkg_id = None
                ct_name = ct.name
                ct_id = ct.id
            else:
                raise StoreError("renew_no_pricing", tr(use_lang, "RENEW_NO_PRICING"))

            return {
                "bot_user_id": user.id,
                "user_name": user.name,
                "ct_id": ct_id,
                "ct_name": ct_name,
                "package_id": pkg_id,
                "pkg_label": pkg_label,
                "gross_price": gross_price,
                "volume_gb": vol_gb,
                "duration_days": duration_days,
                "limit_ip": limit_ip,
                "limit_hwid": limit_hwid,
            }

    async def renew_service(
        self,
        customer_tg_id: int,
        bot_user_id: int,
        discount_code: str | None = None,
        lang: str = "fa",
    ) -> tuple[BotUser, dict]:
        async with self._customer_locks[customer_tg_id]:
            quote = await self.get_renewal_quote(customer_tg_id, bot_user_id, lang=lang)
            gross_price = int(quote["gross_price"])
            ct_id = quote["ct_id"]
            pkg_id = quote["package_id"]
            vol_gb = float(quote["volume_gb"])
            duration_days = int(quote["duration_days"])
            total_bytes = gb_to_bytes(vol_gb) if vol_gb > 0 else 0

            async with self.db_manager.session() as session:
                cust = await CustomerRepository(session).get_by_id(customer_tg_id)
                if not cust:
                    raise StoreError("customer_not_found", tr(lang, "ERR_START_FIRST"))
                use_lang = cust.language or lang or "fa"
                user = await UserRepository(session).get_by_id(bot_user_id)
                if not user or user.customer_tg_id != customer_tg_id:
                    raise StoreError("service_not_found", tr(use_lang, "SERVICE_NOT_FOUND"))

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
                        gross_price,
                        config_type_id=ct_id,
                        package_id=pkg_id,
                        lang=use_lang,
                    )
                    if not ok:
                        raise StoreError(
                            "invalid_discount", err or tr(use_lang, "ERR_INVALID_DISCOUNT")
                        )
                    discount_amt = disc_amt
                    discount_obj = dc
                else:
                    final_price = gross_price

                settings = await BotSettingsRepository(session).get()
                res_tot, res_items = await CustomerRepository(session).get_reserved_balance(
                    customer_tg_id, exclude_bot_user_id=bot_user_id
                )
                if (cust.wallet_balance - res_tot) < final_price:
                    raise StoreError(
                        "insufficient_balance",
                        self._format_insufficient_balance_err(
                            lang=use_lang,
                            settings=settings,
                            final_price=final_price,
                            wallet_balance=cust.wallet_balance,
                            reserved_total=res_tot,
                            reserved_items=res_items,
                        ),
                    )
                grouped_clients = self.user_service._group_clients_by_email(user.clients)
                user_panel_id = user.panel_id

            adapter = await self.user_service.get_adapter(user_panel_id)
            new_expiry = utc_now() + timedelta(days=duration_days)
            expiry_ms = int(new_expiry.timestamp() * 1000)

            for email, uid, ib_ids in grouped_clients:
                await adapter.reset_client_traffic(email)
                c_data = self.user_service._client_data_for(
                    user,
                    uid,
                    email,
                    total_bytes=total_bytes,
                    expiry_ms=expiry_ms,
                    enable=True,
                )
                await adapter.update_client(email, c_data, inbound_ids=ib_ids)

            wallet_tx_id: int | None = None
            async with self.db_manager.session() as session:
                cust_repo = CustomerRepository(session)
                wal_repo = WalletRepository(session)
                user_repo = UserRepository(session)
                billing_repo = BillingRepository(session)
                settings_in = await BotSettingsRepository(session).get()

                cust = await cust_repo.get_by_id(customer_tg_id)
                res_t2, res_i2 = await cust_repo.get_reserved_balance(
                    customer_tg_id, exclude_bot_user_id=bot_user_id
                )
                if not cust or (cust.wallet_balance - res_t2) < final_price:
                    raise StoreError(
                        "insufficient_balance",
                        self._format_insufficient_balance_err(
                            lang=use_lang,
                            settings=settings_in,
                            final_price=final_price,
                            wallet_balance=cust.wallet_balance if cust else 0,
                            reserved_total=res_t2,
                            reserved_items=res_i2,
                        ),
                    )
                debited, new_balance = await cust_repo.debit_wallet_if_sufficient(
                    customer_tg_id, final_price
                )
                if not debited:
                    raise StoreError(
                        "insufficient_balance", tr(use_lang, "ERR_INSUFFICIENT_BALANCE_SHORT")
                    )

                if discount_obj:
                    dc_reloaded = await self.discount_service.validate_code_in_session(
                        session,
                        discount_obj.code,
                        cust,
                        gross_price,
                        config_type_id=ct_id,
                        package_id=pkg_id,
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

                await user_repo.update_volume(bot_user_id, total_bytes)
                await user_repo.update_time(bot_user_id, duration_days, new_expiry)
                await user_repo.update_tracking_fields(
                    bot_user_id,
                    last_known_used_bytes=0,
                    notified_3d=False,
                    notified_2d=False,
                    low_time_notified=False,
                    notified_1h=False,
                    notified_low_10pct=False,
                    low_vol_notified=False,
                    notified_depleted=False,
                    auto_renew_enabled=False,
                    auto_renew_reserved_toman=0,
                    fair_use_cycle_started_at=utc_now(),
                    fair_use_pending_approval=False,
                )
                await user_repo.increment_reset_count(bot_user_id)
                await user_repo.update_status(
                    bot_user_id, UserStatus.ACTIVE.value, clear_expired_marker=True
                )

                wallet_tx = await wal_repo.add_transaction(
                    customer_tg_id=customer_tg_id,
                    tx_type=WalletTxType.RENEWAL.value,
                    amount_toman=-final_price,
                    gross_amount_toman=gross_price,
                    discount_toman=discount_amt,
                    discount_code_id=discount_obj.id if discount_obj else None,
                    bot_user_id=bot_user_id,
                    config_type_id=ct_id,
                    description=f"تمدید {quote['ct_name']} — {quote['pkg_label']}",
                )
                wallet_tx_id = wallet_tx.id

                refreshed = await user_repo.get_by_id(bot_user_id)
                period = await billing_repo.get_active_period(refreshed.section)
                await billing_repo.add_event(
                    period_id=period.id,
                    bot_user_id=refreshed.id,
                    user_name=refreshed.name,
                    event_type=BillingEventType.VOLUME_RESET.value,
                    billable_bytes=total_bytes,
                    admin_id=self.super_admin_id,
                    to_value=f"{vol_gb:g} GB / {duration_days} Days",
                    note=f"تمدید مشتری ({quote['ct_name']}: {quote['pkg_label']})",
                )

            if self.campaign_service and final_price > 0 and wallet_tx_id:
                try:
                    await self.campaign_service.trigger_repeat_purchase(
                        customer_tg_id, wallet_tx_id, final_price
                    )
                except Exception as e:
                    logger.warning("Campaign trigger_repeat_purchase on renew failed: %s", e)

            summary = {
                "user_name": quote["user_name"],
                "config_type_name": quote["ct_name"],
                "package_label": quote["pkg_label"],
                "gross_price": gross_price,
                "discount_amount": discount_amt,
                "final_price": final_price,
                "new_balance": new_balance,
                "new_expiry_at": new_expiry,
            }
            return refreshed, summary

    async def enable_auto_renew(
        self, customer_tg_id: int, bot_user_id: int, lang: str = "fa"
    ) -> dict:
        async with self._customer_locks[customer_tg_id]:
            async with self.db_manager.session() as session:
                settings = await BotSettingsRepository(session).get()
                cust = await CustomerRepository(session).get_by_id(customer_tg_id)
                use_lang = (cust.language if cust else lang) or "fa"
                if not settings.auto_renew_enabled:
                    raise StoreError(
                        "auto_renew_disabled", tr(use_lang, "AUTO_RENEW_DISABLED_ADMIN")
                    )

            quote = await self.get_renewal_quote(
                customer_tg_id, bot_user_id, lang=lang, ignore_window=True
            )
            renew_price = int(quote["gross_price"])

            async with self.db_manager.session() as session:
                cust_repo = CustomerRepository(session)
                user_repo = UserRepository(session)
                settings = await BotSettingsRepository(session).get()
                cust = await cust_repo.get_by_id(customer_tg_id)
                use_lang = (cust.language if cust else lang) or "fa"
                res_tot, res_items = await cust_repo.get_reserved_balance(
                    customer_tg_id, exclude_bot_user_id=bot_user_id
                )
                avail = max(0, (cust.wallet_balance if cust else 0) - res_tot)
                if avail < renew_price:
                    raise StoreError(
                        "insufficient_balance",
                        self._format_insufficient_balance_err(
                            lang=use_lang,
                            settings=settings,
                            final_price=renew_price,
                            wallet_balance=cust.wallet_balance if cust else 0,
                            reserved_total=res_tot,
                            reserved_items=res_items,
                        ),
                    )
                await user_repo.update_tracking_fields(
                    bot_user_id,
                    auto_renew_enabled=True,
                    auto_renew_reserved_toman=renew_price,
                )
            return {"user_name": quote["user_name"], "reserved_toman": renew_price}

    async def disable_auto_renew(
        self, customer_tg_id: int, bot_user_id: int, lang: str = "fa"
    ) -> dict:
        async with self._customer_locks[customer_tg_id]:
            async with self.db_manager.session() as session:
                user_repo = UserRepository(session)
                user = await user_repo.get_by_id(bot_user_id)
                if not user or user.customer_tg_id != customer_tg_id:
                    raise StoreError("service_not_found", tr(lang, "SERVICE_NOT_FOUND"))
                released = int(user.auto_renew_reserved_toman)
                await user_repo.update_tracking_fields(
                    bot_user_id,
                    auto_renew_enabled=False,
                    auto_renew_reserved_toman=0,
                )
            return {"user_name": user.name, "released_toman": released}

    async def execute_auto_renew(self, bot_user_id: int) -> tuple[bool, dict | None]:
        async with self.db_manager.session() as session:
            user = await UserRepository(session).get_by_id(bot_user_id)
            if (
                not user
                or not user.customer_tg_id
                or not user.auto_renew_enabled
                or user.status == UserStatus.DELETED.value
            ):
                return False, None
            cust = await CustomerRepository(session).get_by_id(user.customer_tg_id)
            use_lang = (cust.language if cust else "fa") or "fa"
            customer_tg_id = user.customer_tg_id

        try:
            _, info = await self.renew_service(
                customer_tg_id=customer_tg_id,
                bot_user_id=bot_user_id,
                discount_code=None,
                lang=use_lang,
            )
        except Exception as err:
            logger.warning("Auto-renew failed for service #%s: %s", bot_user_id, err)
            return False, None

        if self.bot:
            async with self.db_manager.session() as session:
                settings = await BotSettingsRepository(session).get()
            amt_disp = format_currency_amount(
                info["final_price"],
                settings.active_currency or "IRT",
                settings.eur_rate_toman,
                settings.usd_rate_toman,
                lang=use_lang,
            )
            exp_disp = format_date_localized(info["new_expiry_at"], lang=use_lang)
            try:
                await self.bot.send_message(
                    chat_id=customer_tg_id,
                    text=tr(
                        use_lang,
                        "AUTO_RENEW_EXECUTED_USER",
                        name=info["user_name"],
                        amount=amt_disp,
                        expiry=exp_disp,
                    ),
                    parse_mode="HTML",
                )
            except Exception:
                pass
        return True, info

    async def get_extra_traffic_quote(
        self, customer_tg_id: int, bot_user_id: int, lang: str = "fa"
    ) -> dict:
        async with self.db_manager.session() as session:
            settings = await BotSettingsRepository(session).get()
            cust = await CustomerRepository(session).get_by_id(customer_tg_id)
            use_lang = (cust.language if cust else lang) or "fa"
            user = await UserRepository(session).get_by_id(bot_user_id)
            if (
                not user
                or user.customer_tg_id != customer_tg_id
                or user.status == UserStatus.DELETED.value
            ):
                raise StoreError("service_not_found", tr(use_lang, "SERVICE_NOT_FOUND"))
            if not settings.extra_traffic_enabled or user.is_test:
                raise StoreError(
                    "extra_traffic_disabled", tr(use_lang, "EXTRA_TRAFFIC_DISABLED_ERR")
                )
            price_per_gb = 0
            pkg = user.package
            ct = user.config_type
            if pkg is not None and pkg.allow_extra_traffic:
                price_per_gb = pkg.extra_traffic_price_per_gb or (
                    ct.extra_traffic_price_per_gb if ct else 0
                )
            elif ct is not None and ct.allow_extra_traffic:
                price_per_gb = ct.extra_traffic_price_per_gb
            if price_per_gb <= 0:
                raise StoreError(
                    "extra_traffic_disabled", tr(use_lang, "EXTRA_TRAFFIC_DISABLED_ERR")
                )
            res_tot, res_items = await CustomerRepository(session).get_reserved_balance(
                customer_tg_id
            )
            avail = max(0, (cust.wallet_balance if cust else 0) - res_tot)
            return {
                "bot_user_id": user.id,
                "user_name": user.name,
                "ct_id": user.config_type_id,
                "ct_name": ct.name if ct else user.section,
                "price_per_gb": int(price_per_gb),
                "wallet_balance": cust.wallet_balance if cust else 0,
                "reserved_balance": res_tot,
                "reserved_items": res_items,
                "available_balance": avail,
            }

    async def purchase_extra_traffic(
        self, customer_tg_id: int, bot_user_id: int, extra_gb: float, lang: str = "fa"
    ) -> dict:
        if extra_gb <= 0:
            raise StoreError("invalid_volume", tr(lang, "INVALID_NUMBER_POSITIVE"))
        async with self._customer_locks[customer_tg_id]:
            quote = await self.get_extra_traffic_quote(customer_tg_id, bot_user_id, lang=lang)
            cost_toman = int(round(extra_gb * quote["price_per_gb"]))
            extra_bytes = gb_to_bytes(extra_gb)

            async with self.db_manager.session() as session:
                cust_repo = CustomerRepository(session)
                settings = await BotSettingsRepository(session).get()
                cust = await cust_repo.get_by_id(customer_tg_id)
                use_lang = (cust.language if cust else lang) or "fa"
                user = await UserRepository(session).get_by_id(bot_user_id)
                if not user or user.customer_tg_id != customer_tg_id:
                    raise StoreError("service_not_found", tr(use_lang, "SERVICE_NOT_FOUND"))
                res_tot, res_items = await cust_repo.get_reserved_balance(customer_tg_id)
                if not cust or (cust.wallet_balance - res_tot) < cost_toman:
                    raise StoreError(
                        "insufficient_balance",
                        self._format_insufficient_balance_err(
                            lang=use_lang,
                            settings=settings,
                            final_price=cost_toman,
                            wallet_balance=cust.wallet_balance if cust else 0,
                            reserved_total=res_tot,
                            reserved_items=res_items,
                        ),
                    )
                new_total_bytes = user.total_bytes + extra_bytes
                user_exp = (
                    user.expiry_at.replace(tzinfo=timezone.utc)
                    if user.expiry_at.tzinfo is None
                    else user.expiry_at
                )
                expiry_ms = 0 if user.no_expiry else int(user_exp.timestamp() * 1000)
                grouped_clients = self.user_service._group_clients_by_email(user.clients)
                user_panel_id = user.panel_id

            adapter = await self.user_service.get_adapter(user_panel_id)
            for email, uid, ib_ids in grouped_clients:
                c_data = self.user_service._client_data_for(
                    user,
                    uid,
                    email,
                    total_bytes=new_total_bytes,
                    expiry_ms=expiry_ms,
                    enable=True,
                )
                await adapter.update_client(email, c_data, inbound_ids=ib_ids)

            async with self.db_manager.session() as session:
                cust_repo = CustomerRepository(session)
                wal_repo = WalletRepository(session)
                user_repo = UserRepository(session)
                debited, new_balance = await cust_repo.debit_wallet_if_sufficient(
                    customer_tg_id, cost_toman
                )
                if not debited:
                    raise StoreError(
                        "insufficient_balance", tr(use_lang, "ERR_INSUFFICIENT_BALANCE_SHORT")
                    )
                await user_repo.update_volume(bot_user_id, new_total_bytes)
                await user_repo.update_status(
                    bot_user_id, UserStatus.ACTIVE.value, clear_expired_marker=True
                )
                await wal_repo.add_transaction(
                    customer_tg_id=customer_tg_id,
                    tx_type=WalletTxType.PURCHASE.value,
                    amount_toman=-cost_toman,
                    gross_amount_toman=cost_toman,
                    bot_user_id=bot_user_id,
                    config_type_id=quote["ct_id"],
                    description=f"ترافیک اضافه +{extra_gb:g} GB ({quote['user_name']})",
                )
            return {
                "user_name": quote["user_name"],
                "extra_gb": extra_gb,
                "cost_toman": cost_toman,
                "new_balance": new_balance,
                "new_total_bytes": new_total_bytes,
            }

    async def approve_fair_use_reset(self, bot_user_id: int, admin_id: int) -> tuple[bool, str]:
        async with self.db_manager.session() as session:
            user = await UserRepository(session).get_by_id(bot_user_id)
            if not user or user.status == UserStatus.DELETED.value:
                return False, "سرویس یافت نشد."
            grouped = self.user_service._group_clients_by_email(user.clients)
            user_exp = (
                user.expiry_at.replace(tzinfo=timezone.utc)
                if user.expiry_at.tzinfo is None
                else user.expiry_at
            )
            expiry_ms = 0 if user.no_expiry else int(user_exp.timestamp() * 1000)
            panel_id = user.panel_id
            cust_tg_id = user.customer_tg_id
            user_name = user.name

        adapter = await self.user_service.get_adapter(panel_id)
        for email, uid, ib_ids in grouped:
            await adapter.reset_client_traffic(email)
            c_data = self.user_service._client_data_for(
                user,
                uid,
                email,
                total_bytes=user.total_bytes,
                expiry_ms=expiry_ms,
                enable=True,
            )
            await adapter.update_client(email, c_data, inbound_ids=ib_ids)

        async with self.db_manager.session() as session:
            user_repo = UserRepository(session)
            await user_repo.update_tracking_fields(
                bot_user_id,
                last_known_used_bytes=0,
                fair_use_cycle_started_at=utc_now(),
                fair_use_pending_approval=False,
                notified_low_10pct=False,
                low_vol_notified=False,
                notified_depleted=False,
            )
            await user_repo.update_status(
                bot_user_id, UserStatus.ACTIVE.value, clear_expired_marker=True
            )
            await AuditLogRepository(session).log(
                admin_id=admin_id,
                action="FAIR_USE_TRAFFIC_RESET",
                target=user_name,
                details="Traffic reset only; expiry untouched",
            )
            cust = await CustomerRepository(session).get_by_id(cust_tg_id) if cust_tg_id else None
            c_lang = cust.language if cust else "fa"

        if self.bot and cust_tg_id:
            try:
                await self.bot.send_message(
                    chat_id=cust_tg_id,
                    text=tr(c_lang, "FAIR_USE_AUTO_RESET_USER", name=user_name),
                    parse_mode="HTML",
                )
            except Exception:
                pass
        return True, f"✅ حجم سرویس {user_name} ریست شد (تاریخ انقضا بدون تغییر ماند)."

    async def reject_fair_use_reset(self, bot_user_id: int, admin_id: int) -> tuple[bool, str]:
        async with self.db_manager.session() as session:
            user_repo = UserRepository(session)
            user = await user_repo.get_by_id(bot_user_id)
            if not user:
                return False, "سرویس یافت نشد."
            await user_repo.update_tracking_fields(bot_user_id, fair_use_pending_approval=False)
            cust = (
                await CustomerRepository(session).get_by_id(user.customer_tg_id)
                if user.customer_tg_id
                else None
            )
            c_lang = cust.language if cust else "fa"
            cust_tg_id = user.customer_tg_id
            user_name = user.name

        if self.bot and cust_tg_id:
            try:
                await self.bot.send_message(
                    chat_id=cust_tg_id,
                    text=tr(c_lang, "FAIR_USE_REJECTED_USER", name=user_name),
                    parse_mode="HTML",
                )
            except Exception:
                pass
        return True, f"❌ درخواست ریست حجم سرویس {user_name} رد شد."

    async def reset_customer_subscription_link(
        self, customer_tg_id: int, bot_user_id: int, lang: str = "fa"
    ) -> tuple[BotUser, list[str], str]:
        async with self.db_manager.session() as session:
            settings = await BotSettingsRepository(session).get()
            cust = await CustomerRepository(session).get_by_id(customer_tg_id)
            use_lang = (cust.language if cust else lang) or "fa"
            if not settings.link_reset_enabled:
                raise StoreError("link_reset_disabled", tr(use_lang, "LINK_RESET_DISABLED"))
            user = await UserRepository(session).get_by_id(bot_user_id)
            if (
                not user
                or user.customer_tg_id != customer_tg_id
                or user.status == UserStatus.DELETED.value
            ):
                raise StoreError("service_not_found", tr(use_lang, "SERVICE_NOT_FOUND"))
            if user.is_test or user.status != UserStatus.ACTIVE.value:
                raise StoreError("link_reset_not_eligible", tr(use_lang, "LINK_RESET_NOT_ELIGIBLE"))
            cd_mins = max(0, int(settings.link_reset_cooldown_minutes or 0))
            if cd_mins > 0 and user.last_link_reset_at is not None:
                last_dt = (
                    user.last_link_reset_at.replace(tzinfo=timezone.utc)
                    if user.last_link_reset_at.tzinfo is None
                    else user.last_link_reset_at
                )
                elapsed_sec = (utc_now() - last_dt).total_seconds()
                if elapsed_sec < cd_mins * 60:
                    rem_min = max(1, int(((cd_mins * 60) - elapsed_sec + 59) // 60))
                    raise StoreError(
                        "link_reset_cooldown",
                        tr(use_lang, "LINK_RESET_COOLDOWN", minutes=rem_min),
                    )

        return await self.user_service.revoke_and_regenerate_link(
            user_id=bot_user_id,
            actor_id=customer_tg_id,
            is_super_admin=False,
            customer_tg_id=customer_tg_id,
        )

    async def provision_gifted_package(
        self,
        recipient_tg_id: int,
        package_id: int,
        lang: str = "fa",
    ) -> tuple[BotUser, list[str], str, str]:
        async with self.db_manager.session() as session:
            pkg = await PackageRepository(session).get_by_id(package_id)
            if not pkg or not pkg.is_active:
                raise StoreError("package_not_found", tr(lang, "ERR_PACKAGE_NOT_FOUND"))
            ct = await ConfigTypeRepository(session).get_by_id(pkg.config_type_id)
            if not ct or not ct.is_active:
                raise StoreError("config_type_not_found", tr(lang, "ERR_CONFIG_TYPE_INACTIVE"))
            cust = await CustomerRepository(session).get_by_id(recipient_tg_id)
            if not cust:
                raise StoreError("customer_not_found", tr(lang, "ERR_START_FIRST"))

            ct_id = ct.id
            ct_slug = ct.slug
            ct_panel_id = ct.panel_id
            pkg_name = pkg.name
            vol_gb = float(pkg.volume_gb)
            dur_days = int(pkg.duration_days)
            limit_ip = int(pkg.limit_ip)
            limit_hwid = int(pkg.limit_hwid)
            is_fair_use = bool(pkg.is_fair_use_unlimited)
            fair_use_days = int(pkg.fair_use_reset_days or 14)
            inbound_ids = self._parse_inbound_override(pkg.inbound_ids_override) or [
                i.inbound_id for i in ct.inbounds
            ]

        if not inbound_ids:
            raise StoreError("no_inbounds", tr(lang, "ERR_NO_INBOUNDS"))

        adapter = await self.user_service.get_adapter(ct_panel_id)
        all_inbounds = await adapter.list_inbounds()
        inbound_dict = {ib.id: ib for ib in all_inbounds}
        valid_ids = [i for i in inbound_ids if i in inbound_dict]
        if not valid_ids:
            raise StoreError("no_valid_inbounds", tr(lang, "ERR_NO_VALID_INBOUNDS"))

        total_bytes = gb_to_bytes(vol_gb) if vol_gb > 0 else 0
        no_expiry = dur_days <= 0
        now = utc_now()
        expiry_at = now + timedelta(days=36500) if no_expiry else now + timedelta(days=dur_days)
        expiry_ms = 0 if no_expiry else int(expiry_at.timestamp() * 1000)
        unique_name = f"g{str(recipient_tg_id)[-6:]}_{secrets.token_hex(3)}"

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
            valid_inbound_ids=valid_ids,
            total_bytes=total_bytes,
            expiry_time_ms=expiry_ms,
            limit_ip=limit_ip,
            limit_hwid=limit_hwid,
            tg_id=recipient_tg_id,
            panel_id=ct_panel_id,
        )
        created_emails = [inst["email"] for inst in client_instances]
        try:
            async with self.db_manager.session() as session:
                bot_user = await UserRepository(session).create_user(
                    name=unique_name,
                    section=ct_slug,
                    config_type_id=ct_id,
                    panel_id=ct_panel_id,
                    package_id=package_id,
                    customer_tg_id=recipient_tg_id,
                    owner_admin_id=self.super_admin_id,
                    is_test=False,
                    sub_id=sub_id,
                    total_bytes=total_bytes,
                    limit_ip=limit_ip,
                    limit_hwid=limit_hwid,
                    duration_days=0 if no_expiry else dur_days,
                    expiry_at=expiry_at,
                    no_expiry=no_expiry,
                    is_fair_use_unlimited=is_fair_use,
                    fair_use_reset_days=fair_use_days,
                    fair_use_cycle_started_at=now if is_fair_use else None,
                    client_instances=client_instances,
                )
        except Exception:
            await self.user_service.rollback_created_emails(adapter, created_emails)
            raise

        return bot_user, config_links, sub_url, pkg_name
