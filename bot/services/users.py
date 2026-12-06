import asyncio
import logging
import secrets
import uuid
from collections import defaultdict
from datetime import timedelta, timezone

from bot.db.models import (
    BillingEventType,
    BotUser,
    UserStatus,
    utc_now,
)
from bot.db.repository import (
    AuditLogRepository,
    BillingRepository,
    InboundMapRepository,
    UserRepository,
)
from bot.db.session import DatabaseManager
from bot.panel.adapters.base import BasePanelAdapter
from bot.panel.client import PanelClient
from bot.panel.links import generate_client_link
from bot.panel.types import ClientData, Inbound
from bot.ui.formatters import format_bytes, gb_to_bytes

logger = logging.getLogger(__name__)


class UserService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        panel_client: PanelClient,
        custom_sub_url: str = "",
        panel_manager=None,
    ):
        self.db_manager = db_manager
        self.panel_client = panel_client
        self.custom_sub_url = custom_sub_url
        self.panel_manager = panel_manager
        self._user_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)

    def _get_user_lock(self, user_id: int) -> asyncio.Lock:
        return self._user_locks[user_id]

    async def get_panel_client(self, panel_id: int | None = None) -> PanelClient:
        if self.panel_manager is not None:
            return await self.panel_manager.get_client(panel_id)
        return self.panel_client

    async def get_adapter(self, panel_id: int | None = None) -> BasePanelAdapter:
        if self.panel_manager is not None:
            return await self.panel_manager.get_adapter(panel_id)
        if self.panel_client.adapter:
            return self.panel_client.adapter
        return await self.panel_client.detect_version_and_init_adapter()

    async def get_sub_url(self, sub_id: str, panel_id: int | None = None) -> str:
        custom_url = (
            await self.panel_manager.get_custom_sub_url(panel_id)
            if self.panel_manager is not None
            else self.custom_sub_url
        )
        if custom_url:
            base = custom_url.rstrip("/")
            return f"{base}/{sub_id}"

        client = await self.get_panel_client(panel_id)
        adapter = await self.get_adapter(panel_id)
        settings = await adapter.get_all_settings()

        if settings.sub_uri:
            return f"{settings.sub_uri.rstrip('/')}/{sub_id}"

        host = settings.sub_domain or client.base_url.split("://")[-1].split(":")[0].split("/")[0]
        scheme = "https" if "https://" in client.base_url else "http"
        port_part = (
            f":{settings.sub_port}"
            if settings.sub_port and settings.sub_port not in (80, 443)
            else ""
        )
        sub_path = (
            settings.sub_path if settings.sub_path.startswith("/") else f"/{settings.sub_path}"
        )
        if not sub_path.endswith("/"):
            sub_path += "/"

        return f"{scheme}://{host}{port_part}{sub_path}{sub_id}"

    @staticmethod
    def _group_clients_by_email(clients) -> list[tuple[str, str, list[int]]]:
        grouped: dict[str, tuple[str, list[int]]] = {}
        for c in clients:
            if c.email not in grouped:
                grouped[c.email] = (c.client_uuid, [c.inbound_id])
            else:
                if c.inbound_id not in grouped[c.email][1]:
                    grouped[c.email][1].append(c.inbound_id)
        return [(em, uid, ibs) for em, (uid, ibs) in grouped.items()]

    async def provision_clients_on_panel(
        self,
        adapter: BasePanelAdapter,
        name: str,
        inbound_dict: dict[int, Inbound],
        valid_inbound_ids: list[int],
        total_bytes: int,
        expiry_time_ms: int,
        *,
        limit_ip: int = 0,
        limit_hwid: int = 0,
        tg_id: int = 0,
        panel_id: int | None = None,
    ) -> tuple[str, str, list[dict], list[str], str]:

        client_uuid = str(uuid.uuid4())
        sub_id = secrets.token_hex(8)
        email = name
        created_emails: list[str] = []
        client_instances: list[dict] = []

        try:
            client_data = ClientData(
                id=client_uuid,
                email=email,
                totalGB=total_bytes,
                expiryTime=expiry_time_ms,
                enable=True,
                subId=sub_id,
                limitIp=limit_ip,
                limitHwid=limit_hwid,
                tgId=tg_id,
            )
            ok = await adapter.add_client(list(valid_inbound_ids), client_data)
            if not ok:
                raise RuntimeError(f"Panel refused client creation on inbounds {valid_inbound_ids}")
            created_emails.append(email)
            for ib_id in valid_inbound_ids:
                client_instances.append(
                    {"inbound_id": ib_id, "email": email, "client_uuid": client_uuid}
                )
        except Exception as e:
            logger.error(
                "Failed provisioning '%s' on panel: %s. Rolling back %d clients.",
                name,
                e,
                len(created_emails),
            )
            await self.rollback_created_emails(adapter, created_emails)
            raise

        sub_url = await self.get_sub_url(sub_id, panel_id=panel_id)
        config_links = await self.fetch_links_with_fallback(
            adapter,
            sub_id,
            sub_url,
            client_instances,
            inbound_dict,
            client_uuid,
            panel_id=panel_id,
        )
        return client_uuid, sub_id, client_instances, config_links, sub_url

    async def rollback_created_emails(self, adapter: BasePanelAdapter, emails: list[str]) -> None:

        for em in dict.fromkeys(emails):
            try:
                await adapter.delete_client(em, keep_traffic=False)
            except Exception as rb_err:
                logger.critical("CRITICAL: Failed rolling back panel client %s: %s", em, rb_err)

    async def fetch_links_with_fallback(
        self,
        adapter: BasePanelAdapter,
        sub_id: str,
        sub_url: str,
        client_instances: list[dict],
        inbound_dict: dict[int, Inbound],
        client_uuid: str,
        panel_id: int | None = None,
    ) -> list[str]:

        config_links: list[str] = []
        try:
            config_links = await adapter.get_sub_links(sub_id)
        except Exception:
            pass

        client = await self.get_panel_client(panel_id)
        if not config_links:
            config_links = await client.fetch_subscription_links(sub_url)

        if not config_links:
            host = client.base_url.split("://")[-1].split(":")[0].split("/")[0]
            for inst in client_instances:
                ib = inbound_dict.get(inst["inbound_id"])
                if ib:
                    c_data = ClientData(id=client_uuid, email=inst["email"], subId=sub_id)
                    link = generate_client_link(ib, c_data, host)
                    if link:
                        config_links.append(link)

        return config_links

    async def create_user(
        self,
        name: str,
        section: str,
        volume_gb: float,
        duration_days: int,
        owner_admin_id: int,
        *,
        limit_ip: int = 0,
        limit_hwid: int = 0,
        config_type_id: int | None = None,
    ) -> tuple[BotUser, list[str], str]:

        adapter = await self.get_adapter()

        async with self.db_manager.session() as session:
            user_repo = UserRepository(session)
            map_repo = InboundMapRepository(session)
            billing_repo = BillingRepository(session)
            audit_repo = AuditLogRepository(session)

            existing = await user_repo.get_by_name(name)
            if existing and existing.status != UserStatus.DELETED.value:
                raise ValueError("username_exists")

            inbound_ids = await map_repo.get_inbound_ids_for_section(section)
            if not inbound_ids:
                raise ValueError("no_inbounds")

            all_inbounds = await adapter.list_inbounds()
            inbound_dict: dict[int, Inbound] = {ib.id: ib for ib in all_inbounds}
            valid_inbound_ids = [ib_id for ib_id in inbound_ids if ib_id in inbound_dict]
            if not valid_inbound_ids:
                raise ValueError("no_valid_inbounds")

            total_bytes = gb_to_bytes(volume_gb) if volume_gb > 0 else 0
            expiry_at = utc_now() + timedelta(days=duration_days)
            expiry_time_ms = int(expiry_at.timestamp() * 1000)

            (
                _,
                sub_id,
                client_instances,
                config_links,
                sub_url,
            ) = await self.provision_clients_on_panel(
                adapter=adapter,
                name=name,
                inbound_dict=inbound_dict,
                valid_inbound_ids=valid_inbound_ids,
                total_bytes=total_bytes,
                expiry_time_ms=expiry_time_ms,
                limit_ip=limit_ip,
                limit_hwid=limit_hwid,
            )

            bot_user = await user_repo.create_user(
                name=name,
                section=section,
                config_type_id=config_type_id,
                sub_id=sub_id,
                owner_admin_id=owner_admin_id,
                total_bytes=total_bytes,
                limit_ip=limit_ip,
                limit_hwid=limit_hwid,
                duration_days=duration_days,
                expiry_at=expiry_at,
                client_instances=client_instances,
            )

            period = await billing_repo.get_active_period(section)
            await billing_repo.add_event(
                period_id=period.id,
                bot_user_id=bot_user.id,
                user_name=bot_user.name,
                event_type=BillingEventType.CREATE.value,
                billable_bytes=total_bytes,
                admin_id=owner_admin_id,
                to_value=f"{volume_gb} GB / {duration_days} Days",
                note=f"ساخت کاربر با حجم {volume_gb} گیگابایت",
            )

            await audit_repo.log(
                admin_id=owner_admin_id,
                action="CREATE_USER",
                target=bot_user.name,
                details=f"Section: {section}, Vol: {volume_gb} GB, Days: {duration_days}",
            )

            return bot_user, config_links, sub_url

    async def get_user_card_data(
        self,
        user_id: int,
        admin_id: int,
        is_super_admin: bool,
        *,
        customer_tg_id: int | None = None,
    ) -> dict:

        async with self.db_manager.session() as session:
            user_repo = UserRepository(session)
            user = await user_repo.get_by_id(user_id)
            if not user or user.status == UserStatus.DELETED.value:
                raise ValueError("user_not_found")

            if customer_tg_id is not None:
                if user.customer_tg_id != customer_tg_id and not is_super_admin:
                    raise PermissionError("access_denied")
            elif not is_super_admin and user.owner_admin_id != admin_id:
                raise PermissionError("access_denied")

            adapter = await self.get_adapter(user.panel_id)

            if user.owner_admin:
                creator_name = user.owner_admin.display_name or str(user.owner_admin.telegram_id)
            elif user.customer:
                creator_name = user.customer.full_name
            else:
                creator_name = "فروشگاه"

            total_used_bytes = 0
            for email, _, _ in self._group_clients_by_email(user.clients):
                try:
                    traffic = await adapter.get_client_traffic(email)
                    total_used_bytes += traffic.up + traffic.down
                except Exception as e:
                    logger.debug("Failed getting live traffic for %s: %s", email, e)

            now = utc_now()
            user_exp = (
                user.expiry_at.replace(tzinfo=timezone.utc)
                if user.expiry_at.tzinfo is None
                else user.expiry_at
            )
            is_unlimited = user.total_bytes == 0 or bool(user.is_fair_use_unlimited)
            status_fa = "فعال"
            status_emoji = "🟢"

            if user.status == UserStatus.DISABLED.value:
                status_fa = "غیرفعال"
                status_emoji = "⚫"
            elif user.status == UserStatus.UNHEALTHY.value:
                status_fa = "ناسالم"
                status_emoji = "⚠️"
            elif not user.no_expiry and now >= user_exp:
                status_fa = "منقضی شده"
                status_emoji = "🔴"
            elif user.total_bytes > 0 and total_used_bytes >= user.total_bytes:
                status_fa = "اتمام حجم"
                status_emoji = "🔴"
            elif not is_unlimited and (user.total_bytes - total_used_bytes) <= (
                0.2 * user.total_bytes
            ):
                status_fa = "رو به اتمام"
                status_emoji = "🟡"

            sub_url = await self.get_sub_url(user.sub_id, panel_id=user.panel_id)
            remaining_bytes = -1 if is_unlimited else max(0, user.total_bytes - total_used_bytes)

            return {
                "user": user,
                "used_bytes": total_used_bytes,
                "remaining_bytes": remaining_bytes,
                "is_unlimited": is_unlimited,
                "status_fa": status_fa,
                "status_emoji": status_emoji,
                "creator_name": creator_name,
                "sub_url": sub_url,
            }

    async def delete_user(
        self,
        user_id: int,
        admin_id: int,
        is_super_admin: bool,
    ) -> bool:

        async with self._get_user_lock(user_id):
            adapter = await self.get_adapter()

            async with self.db_manager.session() as session:
                user_repo = UserRepository(session)
                billing_repo = BillingRepository(session)
                audit_repo = AuditLogRepository(session)

                user = await user_repo.get_by_id(user_id)
                if not user or user.status == UserStatus.DELETED.value:
                    return False

                if not is_super_admin and user.owner_admin_id != admin_id:
                    raise PermissionError("access_denied")

                final_used = 0
                unique_clients = self._group_clients_by_email(user.clients)
                for email, _, _ in unique_clients:
                    try:
                        tr = await adapter.get_client_traffic(email)
                        final_used += tr.up + tr.down
                    except Exception:
                        pass

                for email, _, _ in unique_clients:
                    try:
                        await adapter.delete_client(email, keep_traffic=False)
                    except Exception as e:
                        logger.warning("Error deleting client %s on panel: %s", email, e)

                await user_repo.soft_delete_user(user_id, final_used_bytes=final_used)

                period = await billing_repo.get_active_period(user.section)
                await billing_repo.add_event(
                    period_id=period.id,
                    bot_user_id=user.id,
                    user_name=user.name,
                    event_type=BillingEventType.DELETE.value,
                    billable_bytes=0,
                    admin_id=admin_id,
                    note="حذف شد",
                )

                await audit_repo.log(
                    admin_id=admin_id,
                    action="DELETE_USER",
                    target=user.name,
                    details=f"Final used bytes: {final_used}",
                )

                return True

    def _client_data_for(
        self,
        user: BotUser,
        client_uuid: str,
        email: str,
        *,
        total_bytes: int | None = None,
        expiry_ms: int | None = None,
        enable: bool = True,
    ) -> ClientData:
        exp = (
            user.expiry_at.replace(tzinfo=timezone.utc)
            if user.expiry_at.tzinfo is None
            else user.expiry_at
        )
        return ClientData(
            id=client_uuid,
            email=email,
            totalGB=user.total_bytes if total_bytes is None else total_bytes,
            expiryTime=int(exp.timestamp() * 1000) if expiry_ms is None else expiry_ms,
            enable=enable,
            subId=user.sub_id,
            limitIp=user.limit_ip,
            limitHwid=user.limit_hwid,
            tgId=user.customer_tg_id or 0,
        )

    async def reset_volume(
        self,
        user_id: int,
        admin_id: int,
        is_super_admin: bool,
    ) -> bool:

        async with self._get_user_lock(user_id):
            adapter = await self.get_adapter()

            async with self.db_manager.session() as session:
                user_repo = UserRepository(session)
                billing_repo = BillingRepository(session)
                audit_repo = AuditLogRepository(session)

                user = await user_repo.get_by_id(user_id)
                if not user or user.status == UserStatus.DELETED.value:
                    return False

                if not is_super_admin and user.owner_admin_id != admin_id:
                    raise PermissionError("access_denied")

                for email, uid, ib_ids in self._group_clients_by_email(user.clients):
                    await adapter.reset_client_traffic(email)
                    c_data = self._client_data_for(user, uid, email, enable=True)
                    await adapter.update_client(email, c_data, inbound_ids=ib_ids)

                await user_repo.increment_reset_count(user_id)
                await user_repo.update_tracking_fields(user_id, low_vol_notified=False)
                await user_repo.update_status(
                    user_id, UserStatus.ACTIVE.value, clear_expired_marker=True
                )

                period = await billing_repo.get_active_period(user.section)
                await billing_repo.add_event(
                    period_id=period.id,
                    bot_user_id=user.id,
                    user_name=user.name,
                    event_type=BillingEventType.VOLUME_RESET.value,
                    billable_bytes=user.total_bytes,
                    admin_id=admin_id,
                    note=f"ریست حجم ({format_bytes(user.total_bytes)})",
                )

                await audit_repo.log(
                    admin_id=admin_id,
                    action="RESET_VOLUME",
                    target=user.name,
                )

                return True

    async def reset_time(
        self,
        user_id: int,
        admin_id: int,
        is_super_admin: bool,
    ) -> bool:

        async with self._get_user_lock(user_id):
            adapter = await self.get_adapter()

            async with self.db_manager.session() as session:
                user_repo = UserRepository(session)
                billing_repo = BillingRepository(session)
                audit_repo = AuditLogRepository(session)

                user = await user_repo.get_by_id(user_id)
                if not user or user.status == UserStatus.DELETED.value:
                    return False

                if not is_super_admin and user.owner_admin_id != admin_id:
                    raise PermissionError("access_denied")

                new_expiry = utc_now() + timedelta(days=user.duration_days)
                expiry_ms = int(new_expiry.timestamp() * 1000)

                for email, uid, ib_ids in self._group_clients_by_email(user.clients):
                    c_data = self._client_data_for(
                        user, uid, email, expiry_ms=expiry_ms, enable=True
                    )
                    await adapter.update_client(email, c_data, inbound_ids=ib_ids)

                await user_repo.update_time(user_id, user.duration_days, new_expiry)
                await user_repo.update_status(
                    user_id, UserStatus.ACTIVE.value, clear_expired_marker=True
                )

                period = await billing_repo.get_active_period(user.section)
                await billing_repo.add_event(
                    period_id=period.id,
                    bot_user_id=user.id,
                    user_name=user.name,
                    event_type=BillingEventType.TIME_RESET.value,
                    billable_bytes=0,
                    admin_id=admin_id,
                    note=f"ریست تایم ({user.duration_days} روز)",
                )

                await audit_repo.log(
                    admin_id=admin_id,
                    action="RESET_TIME",
                    target=user.name,
                    details=f"New expiry: {new_expiry}",
                )

                return True

    async def change_volume(
        self,
        user_id: int,
        new_volume_gb: float,
        admin_id: int,
        is_super_admin: bool,
    ) -> bool:

        async with self._get_user_lock(user_id):
            adapter = await self.get_adapter()

            async with self.db_manager.session() as session:
                user_repo = UserRepository(session)
                billing_repo = BillingRepository(session)
                audit_repo = AuditLogRepository(session)

                user = await user_repo.get_by_id(user_id)
                if not user or user.status == UserStatus.DELETED.value:
                    return False

                if not is_super_admin and user.owner_admin_id != admin_id:
                    raise PermissionError("access_denied")

                old_bytes = user.total_bytes
                new_bytes = gb_to_bytes(new_volume_gb) if new_volume_gb > 0 else 0

                for email, uid, ib_ids in self._group_clients_by_email(user.clients):
                    c_data = self._client_data_for(
                        user, uid, email, total_bytes=new_bytes, enable=True
                    )
                    await adapter.update_client(email, c_data, inbound_ids=ib_ids)

                await user_repo.update_volume(user_id, new_bytes)
                if user.status in (UserStatus.DEPLETED.value, UserStatus.DISABLED.value):
                    await user_repo.update_status(
                        user_id, UserStatus.ACTIVE.value, clear_expired_marker=True
                    )

                billable_diff = 0
                if new_bytes > old_bytes:
                    billable_diff = new_bytes - old_bytes
                    note = (
                        f"حجم از {format_bytes(old_bytes)} به {format_bytes(new_bytes)} افزایش یافت"
                    )
                else:
                    note = (
                        f"حجم از {format_bytes(old_bytes)} به {format_bytes(new_bytes)} کاهش یافت"
                    )

                period = await billing_repo.get_active_period(user.section)
                await billing_repo.add_event(
                    period_id=period.id,
                    bot_user_id=user.id,
                    user_name=user.name,
                    event_type=BillingEventType.VOLUME_CHANGE.value,
                    billable_bytes=billable_diff,
                    admin_id=admin_id,
                    from_value=f"{old_bytes}",
                    to_value=f"{new_bytes}",
                    note=note,
                )

                await audit_repo.log(
                    admin_id=admin_id,
                    action="CHANGE_VOLUME",
                    target=user.name,
                    details=note,
                )

                return True

    async def add_volume(
        self,
        user_id: int,
        extra_gb: float,
        admin_id: int,
        is_super_admin: bool,
    ) -> bool:

        if extra_gb <= 0:
            raise ValueError("invalid_volume")
        async with self.db_manager.session() as session:
            user = await UserRepository(session).get_by_id(user_id)
            if not user or user.status == UserStatus.DELETED.value:
                return False
            if user.total_bytes == 0:
                raise ValueError("user_is_unlimited")
            current_gb = user.total_bytes / (1024**3)
        return await self.change_volume(user_id, current_gb + extra_gb, admin_id, is_super_admin)

    async def change_time(
        self,
        user_id: int,
        new_duration_days: int,
        admin_id: int,
        is_super_admin: bool,
    ) -> bool:

        async with self._get_user_lock(user_id):
            adapter = await self.get_adapter()

            async with self.db_manager.session() as session:
                user_repo = UserRepository(session)
                billing_repo = BillingRepository(session)
                audit_repo = AuditLogRepository(session)

                user = await user_repo.get_by_id(user_id)
                if not user or user.status == UserStatus.DELETED.value:
                    return False

                if not is_super_admin and user.owner_admin_id != admin_id:
                    raise PermissionError("access_denied")

                new_expiry = utc_now() + timedelta(days=new_duration_days)
                expiry_ms = int(new_expiry.timestamp() * 1000)

                for email, uid, ib_ids in self._group_clients_by_email(user.clients):
                    c_data = self._client_data_for(
                        user, uid, email, expiry_ms=expiry_ms, enable=True
                    )
                    await adapter.update_client(email, c_data, inbound_ids=ib_ids)

                await user_repo.update_time(user_id, new_duration_days, new_expiry)
                if user.status in (UserStatus.EXPIRED.value, UserStatus.DISABLED.value):
                    await user_repo.update_status(
                        user_id, UserStatus.ACTIVE.value, clear_expired_marker=True
                    )

                period = await billing_repo.get_active_period(user.section)
                await billing_repo.add_event(
                    period_id=period.id,
                    bot_user_id=user.id,
                    user_name=user.name,
                    event_type=BillingEventType.TIME_CHANGE.value,
                    billable_bytes=0,
                    admin_id=admin_id,
                    note=f"تغییر زمان به {new_duration_days} روز",
                )

                await audit_repo.log(
                    admin_id=admin_id,
                    action="CHANGE_TIME",
                    target=user.name,
                    details=f"New duration: {new_duration_days} days",
                )

                return True

    async def add_time(
        self,
        user_id: int,
        extra_days: int,
        admin_id: int,
        is_super_admin: bool,
    ) -> bool:

        if extra_days <= 0:
            raise ValueError("invalid_duration")
        async with self._get_user_lock(user_id):
            adapter = await self.get_adapter()

            async with self.db_manager.session() as session:
                user_repo = UserRepository(session)
                billing_repo = BillingRepository(session)
                audit_repo = AuditLogRepository(session)

                user = await user_repo.get_by_id(user_id)
                if not user or user.status == UserStatus.DELETED.value:
                    return False

                if not is_super_admin and user.owner_admin_id != admin_id:
                    raise PermissionError("access_denied")

                now = utc_now()
                cur_exp = (
                    user.expiry_at.replace(tzinfo=timezone.utc)
                    if user.expiry_at.tzinfo is None
                    else user.expiry_at
                )
                base_time = max(now, cur_exp)
                new_expiry = base_time + timedelta(days=extra_days)
                new_duration = user.duration_days + extra_days
                expiry_ms = int(new_expiry.timestamp() * 1000)

                for email, uid, ib_ids in self._group_clients_by_email(user.clients):
                    c_data = self._client_data_for(
                        user, uid, email, expiry_ms=expiry_ms, enable=True
                    )
                    await adapter.update_client(email, c_data, inbound_ids=ib_ids)

                await user_repo.update_time(user_id, new_duration, new_expiry)
                if user.status in (UserStatus.EXPIRED.value, UserStatus.DISABLED.value):
                    await user_repo.update_status(
                        user_id, UserStatus.ACTIVE.value, clear_expired_marker=True
                    )

                period = await billing_repo.get_active_period(user.section)
                await billing_repo.add_event(
                    period_id=period.id,
                    bot_user_id=user.id,
                    user_name=user.name,
                    event_type=BillingEventType.TIME_CHANGE.value,
                    billable_bytes=0,
                    admin_id=admin_id,
                    note=f"افزایش زمان (+{extra_days} روز)",
                )

                await audit_repo.log(
                    admin_id=admin_id,
                    action="ADD_TIME",
                    target=user.name,
                    details=f"Added {extra_days} days; new expiry: {new_expiry}",
                )

                return True

    async def toggle_enable(
        self,
        user_id: int,
        enable: bool,
        admin_id: int,
        is_super_admin: bool,
    ) -> bool:

        async with self._get_user_lock(user_id):
            adapter = await self.get_adapter()

            async with self.db_manager.session() as session:
                user_repo = UserRepository(session)
                audit_repo = AuditLogRepository(session)

                user = await user_repo.get_by_id(user_id)
                if not user or user.status == UserStatus.DELETED.value:
                    return False

                if not is_super_admin and user.owner_admin_id != admin_id:
                    raise PermissionError("access_denied")

                for email, uid, ib_ids in self._group_clients_by_email(user.clients):
                    c_data = self._client_data_for(user, uid, email, enable=enable)
                    await adapter.update_client(email, c_data, inbound_ids=ib_ids)

                new_status = UserStatus.ACTIVE.value if enable else UserStatus.DISABLED.value
                await user_repo.update_status(user_id, new_status)

                await audit_repo.log(
                    admin_id=admin_id,
                    action="TOGGLE_ENABLE",
                    target=user.name,
                    details=f"Enabled: {enable}",
                )

                return True

    async def get_user_configs(
        self,
        user_id: int,
        admin_id: int,
        is_super_admin: bool,
        *,
        customer_tg_id: int | None = None,
    ) -> tuple[list[str], str]:

        async with self.db_manager.session() as session:
            user_repo = UserRepository(session)
            user = await user_repo.get_by_id(user_id)
            if not user or user.status == UserStatus.DELETED.value:
                raise ValueError("user_not_found")

            if customer_tg_id is not None:
                if user.customer_tg_id != customer_tg_id and not is_super_admin:
                    raise PermissionError("access_denied")
            elif not is_super_admin and user.owner_admin_id != admin_id:
                raise PermissionError("access_denied")

            adapter = await self.get_adapter(user.panel_id)
            sub_url = await self.get_sub_url(user.sub_id, panel_id=user.panel_id)
            all_inbounds = await adapter.list_inbounds()
            inbound_dict = {ib.id: ib for ib in all_inbounds}
            instances = [
                {"inbound_id": c.inbound_id, "email": c.email, "client_uuid": c.client_uuid}
                for c in user.clients
            ]
            c_uuid = user.clients[0].client_uuid if user.clients else ""
            links = await self.fetch_links_with_fallback(
                adapter,
                user.sub_id,
                sub_url,
                instances,
                inbound_dict,
                c_uuid,
                panel_id=user.panel_id,
            )
            return links, sub_url

    async def revoke_and_regenerate_link(
        self,
        user_id: int,
        actor_id: int,
        *,
        is_super_admin: bool = False,
        customer_tg_id: int | None = None,
    ) -> tuple[BotUser, list[str], str]:
        async with self._get_user_lock(user_id):
            async with self.db_manager.session() as session:
                user_repo = UserRepository(session)
                audit_repo = AuditLogRepository(session)
                user = await user_repo.get_by_id(user_id)
                if not user or user.status == UserStatus.DELETED.value:
                    raise ValueError("user_not_found")
                if customer_tg_id is not None:
                    if user.customer_tg_id != customer_tg_id and not is_super_admin:
                        raise PermissionError("access_denied")
                elif not is_super_admin and user.owner_admin_id != actor_id:
                    raise PermissionError("access_denied")

                adapter = await self.get_adapter(user.panel_id)
                new_uuid = str(uuid.uuid4())
                new_sub_id = secrets.token_hex(8)
                expiry_ms = (
                    0
                    if user.no_expiry
                    else int(
                        (
                            user.expiry_at.replace(tzinfo=timezone.utc)
                            if user.expiry_at.tzinfo is None
                            else user.expiry_at
                        ).timestamp()
                        * 1000
                    )
                )
                is_enabled = user.status == UserStatus.ACTIVE.value
                grouped = self._group_clients_by_email(user.clients)
                for email, _, ib_ids in grouped:
                    c_data = ClientData(
                        id=new_uuid,
                        email=email,
                        totalGB=user.total_bytes,
                        expiryTime=expiry_ms,
                        enable=is_enabled,
                        subId=new_sub_id,
                        limitIp=user.limit_ip,
                        limitHwid=user.limit_hwid,
                        tgId=user.customer_tg_id or 0,
                    )
                    ok = await adapter.update_client(email, c_data, inbound_ids=ib_ids)
                    if not ok:
                        raise RuntimeError("panel_update_failed")

                now = utc_now()
                await user_repo.update_link_identity(user_id, new_sub_id, new_uuid, now)
                await audit_repo.log(
                    admin_id=actor_id,
                    action="REVOKE_REGENERATE_LINK",
                    target=user.name,
                    details=f"Rotated UUID and sub_id to {new_sub_id}",
                )
                updated_user = await user_repo.get_by_id(user_id)
                panel_id = user.panel_id
                instances = [
                    {"inbound_id": c.inbound_id, "email": c.email, "client_uuid": new_uuid}
                    for c in user.clients
                ]

            sub_url = await self.get_sub_url(new_sub_id, panel_id=panel_id)
            all_inbounds = await adapter.list_inbounds()
            inbound_dict = {ib.id: ib for ib in all_inbounds}
            links = await self.fetch_links_with_fallback(
                adapter,
                new_sub_id,
                sub_url,
                instances,
                inbound_dict,
                new_uuid,
                panel_id=panel_id,
            )
            return updated_user, links, sub_url
