import asyncio
import json
import logging
from datetime import timedelta, timezone
from typing import TYPE_CHECKING

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from bot.db.models import UserStatus, utc_now
from bot.db.repository import AuditLogRepository, UserRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import BotSettingsRepository, CustomerRepository
from bot.panel.client import PanelClient
from bot.panel.types import ClientData, ClientStat
from bot.ui.formatters import BYTES_PER_GB, format_bytes, format_currency_amount
from bot.ui.i18n import tr
from bot.ui.texts_fa import CLIENT_MISSING_ALERT

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger(__name__)


def _ensure_utc(dt):
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


class EnforcerService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        panel_client: PanelClient,
        super_admin_id: int,
        interval_seconds: int = 60,
        cleanup_interval_minutes: int = 60,
        bot: "Bot | None" = None,
        panel_manager=None,
        store_service=None,
    ):
        self.db_manager = db_manager
        self.panel_client = panel_client
        self.panel_manager = panel_manager
        self.store_service = store_service
        self.super_admin_id = super_admin_id
        self.interval_seconds = interval_seconds
        self.cleanup_interval_minutes = cleanup_interval_minutes
        self.bot = bot

        self.scheduler = AsyncIOScheduler()
        self._check_lock = asyncio.Lock()
        self._cleanup_lock = asyncio.Lock()
        self._alerted_missing: set[str] = set()

    async def _get_adapter(self, panel_id: int | None = None):
        if self.panel_manager is not None:
            return await self.panel_manager.get_adapter(panel_id)
        return await self.panel_client.get_adapter()

    def start(self) -> None:
        if not self.scheduler.running:
            self.scheduler.add_job(
                self.check_all_users,
                "interval",
                seconds=self.interval_seconds,
                id="enforcer_check_users",
                replace_existing=True,
            )
            self.scheduler.add_job(
                self.cleanup_expired_users,
                "interval",
                minutes=max(1, self.cleanup_interval_minutes),
                id="enforcer_auto_cleanup",
                replace_existing=True,
            )
            self.scheduler.start()
            logger.info(
                "EnforcerService started (check=%ds, cleanup=%dm)",
                self.interval_seconds,
                self.cleanup_interval_minutes,
            )

    def stop(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("EnforcerService stopped")

    def _extra_traffic_tariff(self, user, settings) -> tuple[bool, int]:
        if not settings.extra_traffic_enabled or user.is_test:
            return False, 0
        pkg = getattr(user, "package", None)
        ct = getattr(user, "config_type", None)
        if pkg is not None and pkg.allow_extra_traffic:
            price = pkg.extra_traffic_price_per_gb or (ct.extra_traffic_price_per_gb if ct else 0)
            if price > 0:
                return True, int(price)
        if ct is not None and ct.allow_extra_traffic and ct.extra_traffic_price_per_gb > 0:
            return True, int(ct.extra_traffic_price_per_gb)
        return False, 0

    async def check_all_users(self) -> dict[str, int]:
        if self._check_lock.locked():
            logger.debug("Enforcer check already in progress, skipping tick")
            return {"skipped": 1}

        async with self._check_lock:
            metrics = {
                "total": 0,
                "depleted": 0,
                "expired": 0,
                "reactivated": 0,
                "unhealthy": 0,
                "alerts_sent": 0,
                "auto_renewed": 0,
                "fair_use_resets": 0,
            }

            async with self.db_manager.session() as session:
                user_repo = UserRepository(session)
                settings = await BotSettingsRepository(session).get()
                users = await user_repo.list_all_active_users()
                metrics["total"] = len(users)
                now = utc_now()

                panel_ids: set[int | None] = {u.panel_id for u in users}
                if not panel_ids:
                    panel_ids = {None}

                panel_cache: dict[int | None, tuple[object, dict[str, ClientStat], set[str]]] = {}
                for pid in panel_ids:
                    try:
                        adapter = await self._get_adapter(pid)
                        inbounds = await adapter.list_inbounds()
                    except Exception as e:
                        logger.warning(
                            "Enforcer could not fetch inbounds from panel %s: %s", pid, e
                        )
                        continue
                    stat_map: dict[str, ClientStat] = {}
                    email_set: set[str] = set()
                    for ib in inbounds:
                        for cs in ib.client_stats:
                            stat_map[cs.email] = cs
                            email_set.add(cs.email)
                        if ib.settings:
                            try:
                                settings_data = json.loads(ib.settings)
                                for c in settings_data.get("clients", []):
                                    if "email" in c:
                                        email_set.add(c["email"])
                            except Exception:
                                pass
                    panel_cache[pid] = (adapter, stat_map, email_set)

                if not panel_cache:
                    return metrics

                auto_renew_queue: list[int] = []

                for user in users:
                    if user.status == UserStatus.DELETED.value:
                        continue
                    p_entry = panel_cache.get(user.panel_id) or panel_cache.get(None)
                    if not p_entry:
                        continue
                    adapter, stat_by_email, existing_emails = p_entry

                    missing = [c for c in user.clients if c.email not in existing_emails]
                    if missing:
                        metrics["unhealthy"] += 1
                        if user.status != UserStatus.UNHEALTHY.value:
                            await user_repo.update_status(user.id, UserStatus.UNHEALTHY.value)

                        for mc in missing:
                            alert_key = f"{user.id}:{mc.email}"
                            if alert_key not in self._alerted_missing and self.bot:
                                try:
                                    msg = CLIENT_MISSING_ALERT.format(
                                        name=user.name,
                                        email=mc.email,
                                        inbound_id=mc.inbound_id,
                                    )
                                    await self.bot.send_message(
                                        self.super_admin_id, msg, parse_mode="HTML"
                                    )
                                    self._alerted_missing.add(alert_key)
                                except Exception as err:
                                    logger.warning("Failed alerting super admin: %s", err)

                    grouped_clients: dict[str, tuple[str, list[int]]] = {}
                    for c in user.clients:
                        if c.email not in grouped_clients:
                            grouped_clients[c.email] = (c.client_uuid, [c.inbound_id])
                        elif c.inbound_id not in grouped_clients[c.email][1]:
                            grouped_clients[c.email][1].append(c.inbound_id)

                    total_used = 0
                    for email in grouped_clients:
                        st = stat_by_email.get(email)
                        if st:
                            total_used += st.up + st.down

                    if total_used != user.last_known_used_bytes:
                        await user_repo.update_tracking_fields(
                            user.id, last_known_used_bytes=total_used
                        )

                    user_exp = _ensure_utc(user.expiry_at)
                    expiry_ms = 0 if user.no_expiry else int(user_exp.timestamp() * 1000)
                    sec_remaining = (
                        999999999 if user.no_expiry else (user_exp - now).total_seconds()
                    )

                    if (
                        settings.auto_renew_enabled
                        and user.auto_renew_enabled
                        and not user.no_expiry
                        and not user.is_test
                        and sec_remaining <= 300
                        and self.store_service is not None
                    ):
                        auto_renew_queue.append(user.id)
                        continue

                    is_time_expired = False if user.no_expiry else (now >= user_exp)
                    is_unlimited = user.total_bytes == 0
                    is_quota_exceeded = (not is_unlimited) and (total_used >= user.total_bytes)

                    if (
                        user.is_fair_use_unlimited
                        and is_quota_exceeded
                        and not is_time_expired
                        and not user.is_test
                    ):
                        cycle_start = _ensure_utc(user.fair_use_cycle_started_at or user.created_at)
                        elapsed_days = (now - cycle_start).total_seconds() / 86400.0
                        if elapsed_days >= max(1, user.fair_use_reset_days):
                            if settings.fair_use_auto_reset_enabled:
                                for email, uid, ib_ids in (
                                    (em, u, ibs) for em, (u, ibs) in grouped_clients.items()
                                ):
                                    try:
                                        await adapter.reset_client_traffic(email)
                                        c_data = ClientData(
                                            id=uid,
                                            email=email,
                                            totalGB=user.total_bytes,
                                            expiryTime=expiry_ms,
                                            enable=True,
                                            subId=user.sub_id,
                                            limitIp=user.limit_ip,
                                            limitHwid=user.limit_hwid,
                                            tgId=user.customer_tg_id or 0,
                                        )
                                        await adapter.update_client(
                                            email, c_data, inbound_ids=ib_ids
                                        )
                                    except Exception as err:
                                        logger.warning(
                                            "Fair-use auto-reset failed for %s: %s", email, err
                                        )
                                await user_repo.update_tracking_fields(
                                    user.id,
                                    last_known_used_bytes=0,
                                    fair_use_cycle_started_at=now,
                                    fair_use_pending_approval=False,
                                    notified_low_10pct=False,
                                    low_vol_notified=False,
                                    notified_depleted=False,
                                )
                                await user_repo.update_status(
                                    user.id, UserStatus.ACTIVE.value, clear_expired_marker=True
                                )
                                metrics["fair_use_resets"] += 1
                                if self.bot and user.customer_tg_id:
                                    cust = await CustomerRepository(session).get_by_id(
                                        user.customer_tg_id
                                    )
                                    c_lang = cust.language if cust else "fa"
                                    try:
                                        await self.bot.send_message(
                                            chat_id=user.customer_tg_id,
                                            text=tr(
                                                c_lang, "FAIR_USE_AUTO_RESET_USER", name=user.name
                                            ),
                                            parse_mode="HTML",
                                        )
                                    except Exception:
                                        pass
                                continue
                            else:
                                if not user.fair_use_pending_approval and self.bot:
                                    await user_repo.update_tracking_fields(
                                        user.id, fair_use_pending_approval=True
                                    )
                                    adm_kb = InlineKeyboardMarkup(
                                        inline_keyboard=[
                                            [
                                                InlineKeyboardButton(
                                                    text="✅ تأیید ریست حجم",
                                                    callback_data=f"adm:fureset_ok:{user.id}",
                                                ),
                                                InlineKeyboardButton(
                                                    text="❌ رد درخواست",
                                                    callback_data=f"adm:fureset_no:{user.id}",
                                                ),
                                            ]
                                        ]
                                    )
                                    try:
                                        await self.bot.send_message(
                                            chat_id=self.super_admin_id,
                                            text=(
                                                f"♻️ <b>درخواست تأیید ریست حجم بسته نامحدود</b>\n\n"
                                                f"سرویس: <code>{user.name}</code>\n"
                                                f"👤 آیدی کاربر: <code>{user.customer_tg_id}</code>\n"
                                                f"📅 مدت سپری‌شده: <b>{elapsed_days:.1f} روز</b> "
                                                f"(حداقل مجاز: {user.fair_use_reset_days} روز)\n\n"
                                                f"<i>در صورت تأیید، فقط حجم ریست می‌شود و تاریخ انقضا بدون تغییر می‌ماند.</i>"
                                            ),
                                            reply_markup=adm_kb,
                                            parse_mode="HTML",
                                        )
                                        metrics["alerts_sent"] += 1
                                    except Exception as err:
                                        logger.warning(
                                            "Failed sending fair-use approval alert: %s", err
                                        )
                                continue

                    if is_quota_exceeded or is_time_expired:
                        target_status = (
                            UserStatus.EXPIRED.value
                            if is_time_expired
                            else UserStatus.DEPLETED.value
                        )

                        needs_disable = any(
                            stat_by_email.get(email) is None or stat_by_email[email].enable
                            for email in grouped_clients
                        ) or user.status not in (
                            UserStatus.DEPLETED.value,
                            UserStatus.EXPIRED.value,
                        )

                        if needs_disable:
                            for email, uid, ib_ids in (
                                (em, u, ibs) for em, (u, ibs) in grouped_clients.items()
                            ):
                                try:
                                    c_data = ClientData(
                                        id=uid,
                                        email=email,
                                        totalGB=user.total_bytes,
                                        expiryTime=expiry_ms,
                                        enable=False,
                                        subId=user.sub_id,
                                        limitIp=user.limit_ip,
                                        limitHwid=user.limit_hwid,
                                        tgId=user.customer_tg_id or 0,
                                    )
                                    await adapter.update_client(email, c_data, inbound_ids=ib_ids)
                                except Exception as e:
                                    logger.warning(
                                        "Enforcer failed to disable client %s: %s", email, e
                                    )

                            marker = (
                                now
                                if user.expired_or_depleted_at is None
                                else user.expired_or_depleted_at
                            )
                            await user_repo.update_status(
                                user.id, target_status, expired_or_depleted_at=marker
                            )

                            if is_time_expired:
                                metrics["expired"] += 1
                            else:
                                metrics["depleted"] += 1

                        if (
                            is_quota_exceeded
                            and not is_time_expired
                            and not user.notified_depleted
                            and not user.is_test
                            and user.customer_tg_id
                            and self.bot
                            and settings.traffic_alerts_enabled
                        ):
                            cust = await CustomerRepository(session).get_by_id(user.customer_tg_id)
                            cust_lang = cust.language if cust else "fa"
                            can_extra, extra_price = self._extra_traffic_tariff(user, settings)
                            btn_rows: list[list[InlineKeyboardButton]] = []
                            extra_note = ""
                            if can_extra:
                                p_disp = format_currency_amount(
                                    extra_price,
                                    settings.active_currency or "IRT",
                                    settings.eur_rate_toman,
                                    settings.usd_rate_toman,
                                    lang=cust_lang,
                                )
                                extra_note = tr(cust_lang, "EXTRA_TRAFFIC_PRICE_NOTE", price=p_disp)
                                btn_rows.append(
                                    [
                                        InlineKeyboardButton(
                                            text=tr(cust_lang, "BTN_BUY_EXTRA_TRAFFIC"),
                                            callback_data=f"mypkg:xtraf:{user.id}",
                                        )
                                    ]
                                )
                            if user.is_fair_use_unlimited:
                                btn_rows.append(
                                    [
                                        InlineKeyboardButton(
                                            text=tr(cust_lang, "BTN_SUPPORT"),
                                            callback_data="cust:support",
                                        )
                                    ]
                                )
                                alert_txt = tr(
                                    cust_lang,
                                    "FAIR_USE_ABUSE_ALERT",
                                    name=user.name,
                                    days=user.fair_use_reset_days,
                                )
                            else:
                                alert_txt = tr(
                                    cust_lang,
                                    "DEPLETED_VOL_ALERT",
                                    name=user.name,
                                    extra_note=extra_note,
                                )
                            try:
                                await self.bot.send_message(
                                    chat_id=user.customer_tg_id,
                                    text=alert_txt,
                                    reply_markup=InlineKeyboardMarkup(inline_keyboard=btn_rows)
                                    if btn_rows
                                    else None,
                                    parse_mode="HTML",
                                )
                                await user_repo.update_tracking_fields(
                                    user.id, notified_depleted=True
                                )
                                metrics["alerts_sent"] += 1
                            except Exception as err:
                                logger.warning("Failed sending depletion alert: %s", err)

                    else:
                        if user.status in (UserStatus.DEPLETED.value, UserStatus.EXPIRED.value):
                            for email, uid, ib_ids in (
                                (em, u, ibs) for em, (u, ibs) in grouped_clients.items()
                            ):
                                try:
                                    c_data = ClientData(
                                        id=uid,
                                        email=email,
                                        totalGB=user.total_bytes,
                                        expiryTime=expiry_ms,
                                        enable=True,
                                        subId=user.sub_id,
                                        limitIp=user.limit_ip,
                                        limitHwid=user.limit_hwid,
                                        tgId=user.customer_tg_id or 0,
                                    )
                                    await adapter.update_client(email, c_data, inbound_ids=ib_ids)
                                except Exception as e:
                                    logger.warning(
                                        "Enforcer failed to re-enable client %s: %s", email, e
                                    )

                            await user_repo.update_status(
                                user.id, UserStatus.ACTIVE.value, clear_expired_marker=True
                            )
                            metrics["reactivated"] += 1

                        elif user.status == UserStatus.UNHEALTHY.value and not missing:
                            await user_repo.update_status(
                                user.id, UserStatus.ACTIVE.value, clear_expired_marker=True
                            )

                        elif (
                            user.status == UserStatus.ACTIVE.value
                            and user.customer_tg_id is not None
                            and not user.is_test
                            and self.bot is not None
                        ):
                            cust = await CustomerRepository(session).get_by_id(user.customer_tg_id)
                            cust_lang = cust.language if cust else "fa"

                            if (
                                settings.expiry_reminders_enabled
                                and not user.auto_renew_enabled
                                and not user.no_expiry
                            ):
                                renew_kb = InlineKeyboardMarkup(
                                    inline_keyboard=[
                                        [
                                            InlineKeyboardButton(
                                                text=tr(cust_lang, "BTN_MYPKG_RENEW"),
                                                callback_data=f"mypkg:renew:{user.id}",
                                            )
                                        ]
                                    ]
                                )
                                if not user.notified_1h and 0 < sec_remaining <= 3600:
                                    try:
                                        await self.bot.send_message(
                                            chat_id=user.customer_tg_id,
                                            text=tr(cust_lang, "EXPIRY_ALERT_1H", name=user.name),
                                            reply_markup=renew_kb,
                                            parse_mode="HTML",
                                        )
                                        await user_repo.update_tracking_fields(
                                            user.id,
                                            notified_1h=True,
                                            low_time_notified=True,
                                            notified_2d=True,
                                            notified_3d=True,
                                        )
                                        metrics["alerts_sent"] += 1
                                    except Exception as err:
                                        logger.warning("Failed sending 1-hour alert: %s", err)
                                elif (
                                    not user.low_time_notified
                                    and 3600 < sec_remaining <= 86400
                                    and user.duration_days >= 2
                                ):
                                    try:
                                        await self.bot.send_message(
                                            chat_id=user.customer_tg_id,
                                            text=tr(cust_lang, "LOW_TIME_ALERT", name=user.name),
                                            reply_markup=renew_kb,
                                            parse_mode="HTML",
                                        )
                                        await user_repo.update_tracking_fields(
                                            user.id,
                                            low_time_notified=True,
                                            notified_2d=True,
                                            notified_3d=True,
                                        )
                                        metrics["alerts_sent"] += 1
                                    except Exception as err:
                                        logger.warning("Failed sending 1-day alert: %s", err)
                                elif (
                                    not user.notified_3d
                                    and 86400 < sec_remaining <= 259200
                                    and user.duration_days >= 4
                                ):
                                    try:
                                        await self.bot.send_message(
                                            chat_id=user.customer_tg_id,
                                            text=tr(cust_lang, "EXPIRY_ALERT_3D", name=user.name),
                                            reply_markup=renew_kb,
                                            parse_mode="HTML",
                                        )
                                        await user_repo.update_tracking_fields(
                                            user.id, notified_3d=True, notified_2d=True
                                        )
                                        metrics["alerts_sent"] += 1
                                    except Exception as err:
                                        logger.warning("Failed sending 3-day alert: %s", err)

                            if (
                                settings.traffic_alerts_enabled
                                and not is_unlimited
                                and not user.is_fair_use_unlimited
                                and user.total_bytes > 0
                            ):
                                rem_bytes = user.total_bytes - total_used
                                ten_pct_bytes = int(user.total_bytes * 0.10)
                                can_extra, extra_price = self._extra_traffic_tariff(user, settings)
                                extra_note = ""
                                extra_kb = None
                                if can_extra:
                                    p_disp = format_currency_amount(
                                        extra_price,
                                        settings.active_currency or "IRT",
                                        settings.eur_rate_toman,
                                        settings.usd_rate_toman,
                                        lang=cust_lang,
                                    )
                                    extra_note = tr(
                                        cust_lang, "EXTRA_TRAFFIC_PRICE_NOTE", price=p_disp
                                    )
                                    extra_kb = InlineKeyboardMarkup(
                                        inline_keyboard=[
                                            [
                                                InlineKeyboardButton(
                                                    text=tr(cust_lang, "BTN_BUY_EXTRA_TRAFFIC"),
                                                    callback_data=f"mypkg:xtraf:{user.id}",
                                                )
                                            ]
                                        ]
                                    )

                                if (
                                    ten_pct_bytes > BYTES_PER_GB
                                    and not user.low_vol_notified
                                    and 0 < rem_bytes <= BYTES_PER_GB
                                ):
                                    try:
                                        await self.bot.send_message(
                                            chat_id=user.customer_tg_id,
                                            text=tr(
                                                cust_lang,
                                                "LOW_VOL_1GB_ALERT",
                                                name=user.name,
                                                rem=format_bytes(rem_bytes, lang=cust_lang),
                                                extra_note=extra_note,
                                            ),
                                            reply_markup=extra_kb,
                                            parse_mode="HTML",
                                        )
                                        await user_repo.update_tracking_fields(
                                            user.id,
                                            low_vol_notified=True,
                                            notified_low_10pct=True,
                                        )
                                        metrics["alerts_sent"] += 1
                                    except Exception as err:
                                        logger.warning("Failed sending 1-GB alert: %s", err)
                                elif not user.notified_low_10pct and 0 < rem_bytes <= ten_pct_bytes:
                                    try:
                                        await self.bot.send_message(
                                            chat_id=user.customer_tg_id,
                                            text=tr(
                                                cust_lang,
                                                "LOW_VOL_10PCT_ALERT",
                                                name=user.name,
                                                rem=format_bytes(rem_bytes, lang=cust_lang),
                                                extra_note=extra_note,
                                            ),
                                            reply_markup=extra_kb,
                                            parse_mode="HTML",
                                        )
                                        await user_repo.update_tracking_fields(
                                            user.id, notified_low_10pct=True
                                        )
                                        metrics["alerts_sent"] += 1
                                    except Exception as err:
                                        logger.warning("Failed sending 10pct alert: %s", err)

            for uid in auto_renew_queue:
                try:
                    ok_ar, _ = await self.store_service.execute_auto_renew(uid)
                    if ok_ar:
                        metrics["auto_renewed"] += 1
                except Exception as err:
                    logger.warning("Auto-renew execution failed for user #%s: %s", uid, err)

            return metrics

    async def cleanup_expired_users(self) -> int:
        if self._cleanup_lock.locked():
            return 0

        async with self._cleanup_lock:
            cleaned_count = 0
            async with self.db_manager.session() as session:
                user_repo = UserRepository(session)
                audit_repo = AuditLogRepository(session)
                users = await user_repo.list_all_active_users()
                now = utc_now()

                for user in users:
                    if user.status not in (
                        UserStatus.DEPLETED.value,
                        UserStatus.EXPIRED.value,
                    ):
                        continue
                    if user.expired_or_depleted_at is None:
                        continue

                    exp_dt = _ensure_utc(user.expired_or_depleted_at)
                    if user.config_type:
                        delay_days = (
                            user.config_type.test_cleanup_days
                            if user.is_test
                            else user.config_type.auto_delete_days
                        )
                    else:
                        delay_days = 1 if user.is_test else 3

                    if now < exp_dt + timedelta(days=max(0, delay_days)):
                        continue

                    try:
                        adapter = await self._get_adapter(user.panel_id)
                    except Exception as e:
                        logger.warning(
                            "Auto-cleanup could not obtain panel %s adapter: %s", user.panel_id, e
                        )
                        continue

                    final_used = user.last_known_used_bytes
                    for email in dict.fromkeys(c.email for c in user.clients):
                        try:
                            tr_stat = await adapter.get_client_traffic(email)
                            if (tr_stat.up + tr_stat.down) > final_used:
                                final_used = tr_stat.up + tr_stat.down
                        except Exception:
                            pass
                        try:
                            await adapter.delete_client(email, keep_traffic=False)
                        except Exception as err:
                            logger.warning("Auto-cleanup delete failed for %s: %s", email, err)

                    await user_repo.soft_delete_user(user.id, final_used_bytes=final_used)
                    await audit_repo.log(
                        admin_id=self.super_admin_id,
                        action="AUTO_CLEANUP_USER",
                        target=user.name,
                        details=f"Removed after {delay_days}d expiry; final_used={final_used}",
                    )
                    cleaned_count += 1

            if cleaned_count:
                logger.info(
                    "Auto-cleanup removed %d expired/depleted users from panel.", cleaned_count
                )
            return cleaned_count
