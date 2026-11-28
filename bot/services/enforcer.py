import asyncio
import json
import logging
from datetime import timedelta, timezone
from typing import TYPE_CHECKING

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from bot.db.models import UserStatus, utc_now
from bot.db.repository import AuditLogRepository, UserRepository
from bot.db.session import DatabaseManager
from bot.panel.client import PanelClient
from bot.panel.types import ClientData, ClientStat
from bot.ui.formatters import BYTES_PER_GB, format_bytes
from bot.ui.texts_fa import CLIENT_MISSING_ALERT

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger(__name__)


class EnforcerService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        panel_client: PanelClient,
        super_admin_id: int,
        interval_seconds: int = 60,
        cleanup_interval_minutes: int = 60,
        bot: "Bot | None" = None,
    ):
        self.db_manager = db_manager
        self.panel_client = panel_client
        self.super_admin_id = super_admin_id
        self.interval_seconds = interval_seconds
        self.cleanup_interval_minutes = cleanup_interval_minutes
        self.bot = bot

        self.scheduler = AsyncIOScheduler()
        self._check_lock = asyncio.Lock()
        self._cleanup_lock = asyncio.Lock()
        self._alerted_missing: set[str] = set()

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
            }

            try:
                adapter = await self.panel_client.get_adapter()
                inbounds = await adapter.list_inbounds()
            except Exception as e:
                logger.warning("Enforcer could not fetch inbounds from panel: %s", e)
                return metrics

            stat_by_email: dict[str, ClientStat] = {}
            existing_emails: set[str] = set()

            for ib in inbounds:
                for cs in ib.client_stats:
                    stat_by_email[cs.email] = cs
                    existing_emails.add(cs.email)

                if ib.settings:
                    try:
                        settings_data = json.loads(ib.settings)
                        for c in settings_data.get("clients", []):
                            if "email" in c:
                                existing_emails.add(c["email"])
                    except Exception:
                        pass

            async with self.db_manager.session() as session:
                user_repo = UserRepository(session)
                users = await user_repo.list_all_active_users()
                metrics["total"] = len(users)
                now = utc_now()

                for user in users:
                    if user.status == UserStatus.DELETED.value:
                        continue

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

                    user_exp = (
                        user.expiry_at.replace(tzinfo=timezone.utc)
                        if user.expiry_at.tzinfo is None
                        else user.expiry_at
                    )
                    is_time_expired = now >= user_exp
                    is_unlimited = user.total_bytes == 0
                    is_quota_exceeded = (not is_unlimited) and (total_used >= user.total_bytes)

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
                                        expiryTime=int(user_exp.timestamp() * 1000),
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
                                        expiryTime=int(user_exp.timestamp() * 1000),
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
                            from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

                            from bot.db.store_repository import CustomerRepository
                            from bot.ui.i18n import tr

                            cust = await CustomerRepository(session).get_by_id(user.customer_tg_id)
                            cust_lang = cust.language if cust else "fa"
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
                            sec_remaining = (user_exp - now).total_seconds()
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
                                    )
                                    metrics["alerts_sent"] += 1
                                except Exception as err:
                                    logger.warning("Failed sending 1-day alert: %s", err)
                            elif (
                                not user.notified_2d
                                and 86400 < sec_remaining <= 172800
                                and user.duration_days >= 3
                            ):
                                try:
                                    await self.bot.send_message(
                                        chat_id=user.customer_tg_id,
                                        text=tr(cust_lang, "EXPIRY_ALERT_2D", name=user.name),
                                        reply_markup=renew_kb,
                                        parse_mode="HTML",
                                    )
                                    await user_repo.update_tracking_fields(
                                        user.id, notified_2d=True
                                    )
                                    metrics["alerts_sent"] += 1
                                except Exception as err:
                                    logger.warning("Failed sending 2-day alert: %s", err)

                            if (
                                not is_unlimited
                                and user.total_bytes > BYTES_PER_GB
                                and not user.low_vol_notified
                            ):
                                rem_bytes = user.total_bytes - total_used
                                if 0 < rem_bytes <= BYTES_PER_GB:
                                    try:
                                        await self.bot.send_message(
                                            chat_id=user.customer_tg_id,
                                            text=tr(
                                                cust_lang,
                                                "LOW_VOL_ALERT",
                                                name=user.name,
                                                rem=format_bytes(rem_bytes, lang=cust_lang),
                                            ),
                                            parse_mode="HTML",
                                        )
                                        await user_repo.update_tracking_fields(
                                            user.id, low_vol_notified=True
                                        )
                                        metrics["alerts_sent"] += 1
                                    except Exception as err:
                                        logger.warning("Failed sending 1-GB alert: %s", err)

            return metrics

    async def cleanup_expired_users(self) -> int:

        if self._cleanup_lock.locked():
            return 0

        async with self._cleanup_lock:
            cleaned_count = 0
            try:
                adapter = await self.panel_client.get_adapter()
            except Exception as e:
                logger.warning("Auto-cleanup could not obtain panel adapter: %s", e)
                return 0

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

                    exp_dt = (
                        user.expired_or_depleted_at.replace(tzinfo=timezone.utc)
                        if user.expired_or_depleted_at.tzinfo is None
                        else user.expired_or_depleted_at
                    )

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

                    final_used = user.last_known_used_bytes
                    for email in dict.fromkeys(c.email for c in user.clients):
                        try:
                            tr = await adapter.get_client_traffic(email)
                            if (tr.up + tr.down) > final_used:
                                final_used = tr.up + tr.down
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
