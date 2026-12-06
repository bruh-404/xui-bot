import logging
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from bot.db.models import (
    Admin,
    AdminRole,
    AuditLog,
    BillingEvent,
    BillingPeriod,
    BotUser,
    InboundMap,
    UserClient,
    UserStatus,
    utc_now,
)

logger = logging.getLogger(__name__)


class AdminRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, telegram_id: int) -> Admin | None:
        stmt = select(Admin).where(Admin.telegram_id == telegram_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_all(self, active_only: bool = False) -> list[Admin]:
        stmt = select(Admin)
        if active_only:
            stmt = stmt.where(Admin.is_active.is_(True))
        stmt = stmt.order_by(Admin.created_at.asc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def add_admin(
        self,
        telegram_id: int,
        role: str = AdminRole.ADMIN.value,
        display_name: str | None = None,
        created_by: int | None = None,
    ) -> Admin:
        admin = await self.get_by_id(telegram_id)
        if admin:
            admin.role = role
            admin.display_name = display_name or admin.display_name
            admin.is_active = True
            return admin

        admin = Admin(
            telegram_id=telegram_id,
            role=role,
            display_name=display_name,
            created_by=created_by,
            is_active=True,
        )
        self.session.add(admin)
        await self.session.flush()
        return admin

    async def set_active(self, telegram_id: int, is_active: bool) -> bool:
        stmt = update(Admin).where(Admin.telegram_id == telegram_id).values(is_active=is_active)
        res = await self.session.execute(stmt)
        return res.rowcount > 0

    async def delete_admin(self, telegram_id: int, transfer_to_id: int) -> bool:
        admin = await self.get_by_id(telegram_id)
        if not admin or admin.role == AdminRole.SUPER_ADMIN.value:
            return False

        for u in admin.users:
            u.owner_admin_id = transfer_to_id

        transfer_stmt = (
            update(BotUser)
            .where(BotUser.owner_admin_id == telegram_id)
            .values(owner_admin_id=transfer_to_id)
        )
        await self.session.execute(transfer_stmt)

        await self.session.delete(admin)
        await self.session.flush()
        return True


class InboundMapRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_all_map(self) -> dict[int, str]:
        stmt = select(InboundMap)
        res = await self.session.execute(stmt)
        return {item.inbound_id: item.section for item in res.scalars().all()}

    async def get_inbound_ids_for_section(self, section: str) -> list[int]:
        stmt = select(InboundMap.inbound_id).where(InboundMap.section == section)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def set_section(self, inbound_id: int, section: str | None) -> None:
        stmt = select(InboundMap).where(InboundMap.inbound_id == inbound_id)
        res = await self.session.execute(stmt)
        item = res.scalar_one_or_none()

        if section is None:
            if item:
                await self.session.delete(item)
        else:
            if item:
                item.section = section
            else:
                self.session.add(InboundMap(inbound_id=inbound_id, section=section))
        await self.session.flush()


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_user(
        self,
        name: str,
        section: str,
        sub_id: str,
        owner_admin_id: int | None,
        total_bytes: int,
        duration_days: int,
        expiry_at: datetime,
        client_instances: list[dict],
        config_type_id: int | None = None,
        package_id: int | None = None,
        customer_tg_id: int | None = None,
        is_test: bool = False,
        limit_ip: int = 0,
        limit_hwid: int = 0,
        panel_id: int | None = None,
        no_expiry: bool = False,
        is_fair_use_unlimited: bool = False,
        fair_use_reset_days: int = 14,
        fair_use_cycle_started_at: datetime | None = None,
    ) -> BotUser:
        user = BotUser(
            name=name,
            section=section,
            config_type_id=config_type_id,
            panel_id=panel_id,
            package_id=package_id,
            customer_tg_id=customer_tg_id,
            owner_admin_id=owner_admin_id,
            is_test=is_test,
            sub_id=sub_id,
            total_bytes=total_bytes,
            limit_ip=limit_ip,
            limit_hwid=limit_hwid,
            duration_days=duration_days,
            expiry_at=expiry_at,
            no_expiry=no_expiry,
            is_fair_use_unlimited=is_fair_use_unlimited,
            fair_use_reset_days=max(1, fair_use_reset_days),
            fair_use_cycle_started_at=fair_use_cycle_started_at
            or (utc_now() if is_fair_use_unlimited else None),
            status=UserStatus.ACTIVE.value,
            reset_count=0,
            final_used_bytes=0,
        )
        self.session.add(user)
        await self.session.flush()

        for inst in client_instances:
            client = UserClient(
                bot_user_id=user.id,
                inbound_id=inst["inbound_id"],
                email=inst["email"],
                client_uuid=inst["client_uuid"],
            )
            self.session.add(client)

        await self.session.flush()
        await self.session.refresh(user, ["clients"])
        return user

    async def get_by_id(self, user_id: int, include_clients: bool = True) -> BotUser | None:
        stmt = select(BotUser).where(BotUser.id == user_id)
        if include_clients:
            stmt = stmt.options(selectinload(BotUser.clients))
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_name(self, name: str) -> BotUser | None:

        stmt = (
            select(BotUser)
            .where(func.lower(BotUser.name) == name.lower())
            .options(selectinload(BotUser.clients))
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_sub_id(self, sub_id: str) -> BotUser | None:
        stmt = (
            select(BotUser).where(BotUser.sub_id == sub_id).options(selectinload(BotUser.clients))
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_users(
        self,
        owner_admin_id: int | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 8,
        include_deleted: bool = False,
        section_filter: str | None = None,
        config_type_id: int | None = None,
        customer_tg_id: int | None = None,
        is_test_filter: bool | None = None,
    ) -> tuple[list[BotUser], int]:
        base_query = select(BotUser)
        count_query = select(func.count(BotUser.id))

        if not include_deleted:
            base_query = base_query.where(BotUser.status != UserStatus.DELETED.value)
            count_query = count_query.where(BotUser.status != UserStatus.DELETED.value)

        if owner_admin_id is not None:
            base_query = base_query.where(BotUser.owner_admin_id == owner_admin_id)
            count_query = count_query.where(BotUser.owner_admin_id == owner_admin_id)

        if customer_tg_id is not None:
            base_query = base_query.where(BotUser.customer_tg_id == customer_tg_id)
            count_query = count_query.where(BotUser.customer_tg_id == customer_tg_id)

        if section_filter is not None:
            base_query = base_query.where(BotUser.section == section_filter)
            count_query = count_query.where(BotUser.section == section_filter)

        if config_type_id is not None:
            base_query = base_query.where(BotUser.config_type_id == config_type_id)
            count_query = count_query.where(BotUser.config_type_id == config_type_id)

        if is_test_filter is not None:
            base_query = base_query.where(BotUser.is_test.is_(is_test_filter))
            count_query = count_query.where(BotUser.is_test.is_(is_test_filter))

        if search:
            search_pattern = f"%{search.lower()}%"
            base_query = base_query.where(func.lower(BotUser.name).like(search_pattern))
            count_query = count_query.where(func.lower(BotUser.name).like(search_pattern))

        total_res = await self.session.execute(count_query)
        total_count = total_res.scalar_one()

        offset = (page - 1) * page_size
        items_stmt = (
            base_query.options(selectinload(BotUser.clients))
            .order_by(BotUser.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        items_res = await self.session.execute(items_stmt)
        users = list(items_res.scalars().all())

        return users, total_count

    async def list_all_active_users(self) -> list[BotUser]:

        stmt = (
            select(BotUser)
            .where(BotUser.status != UserStatus.DELETED.value)
            .options(selectinload(BotUser.clients))
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def list_by_config_type_non_deleted(self) -> list[BotUser]:

        stmt = select(BotUser).options(selectinload(BotUser.clients))
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def update_status(
        self,
        user_id: int,
        status: str,
        expired_or_depleted_at: datetime | None = None,
        clear_expired_marker: bool = False,
    ) -> bool:
        values: dict = {"status": status}
        if clear_expired_marker:
            values["expired_or_depleted_at"] = None
        elif expired_or_depleted_at is not None:
            values["expired_or_depleted_at"] = expired_or_depleted_at
        stmt = update(BotUser).where(BotUser.id == user_id).values(**values)
        res = await self.session.execute(stmt)
        return res.rowcount > 0

    async def update_volume(self, user_id: int, new_total_bytes: int) -> bool:
        stmt = (
            update(BotUser)
            .where(BotUser.id == user_id)
            .values(
                total_bytes=new_total_bytes,
                low_vol_notified=False,
                notified_low_10pct=False,
                notified_depleted=False,
                expired_or_depleted_at=None,
            )
        )
        res = await self.session.execute(stmt)
        return res.rowcount > 0

    async def update_time(
        self,
        user_id: int,
        duration_days: int,
        new_expiry_at: datetime,
    ) -> bool:
        stmt = (
            update(BotUser)
            .where(BotUser.id == user_id)
            .values(
                duration_days=duration_days,
                expiry_at=new_expiry_at,
                notified_3d=False,
                notified_2d=False,
                low_time_notified=False,
                notified_1h=False,
                expired_or_depleted_at=None,
            )
        )
        res = await self.session.execute(stmt)
        return res.rowcount > 0

    async def update_link_identity(
        self,
        user_id: int,
        new_sub_id: str,
        new_client_uuid: str,
        reset_at: datetime,
    ) -> bool:
        await self.session.execute(
            update(BotUser)
            .where(BotUser.id == user_id)
            .values(sub_id=new_sub_id, last_link_reset_at=reset_at)
        )
        await self.session.execute(
            update(UserClient)
            .where(UserClient.bot_user_id == user_id)
            .values(client_uuid=new_client_uuid)
        )
        return True

    async def update_tracking_fields(
        self,
        user_id: int,
        *,
        last_known_used_bytes: int | None = None,
        notified_3d: bool | None = None,
        notified_2d: bool | None = None,
        low_time_notified: bool | None = None,
        notified_1h: bool | None = None,
        notified_low_10pct: bool | None = None,
        low_vol_notified: bool | None = None,
        notified_depleted: bool | None = None,
        expired_or_depleted_at: datetime | None = None,
        auto_renew_enabled: bool | None = None,
        auto_renew_reserved_toman: int | None = None,
        fair_use_cycle_started_at: datetime | None = None,
        fair_use_pending_approval: bool | None = None,
    ) -> bool:
        values: dict = {}
        if last_known_used_bytes is not None:
            values["last_known_used_bytes"] = last_known_used_bytes
        if notified_3d is not None:
            values["notified_3d"] = notified_3d
        if notified_2d is not None:
            values["notified_2d"] = notified_2d
        if low_time_notified is not None:
            values["low_time_notified"] = low_time_notified
        if notified_1h is not None:
            values["notified_1h"] = notified_1h
        if notified_low_10pct is not None:
            values["notified_low_10pct"] = notified_low_10pct
        if low_vol_notified is not None:
            values["low_vol_notified"] = low_vol_notified
        if notified_depleted is not None:
            values["notified_depleted"] = notified_depleted
        if expired_or_depleted_at is not None:
            values["expired_or_depleted_at"] = expired_or_depleted_at
        if auto_renew_enabled is not None:
            values["auto_renew_enabled"] = auto_renew_enabled
        if auto_renew_reserved_toman is not None:
            values["auto_renew_reserved_toman"] = auto_renew_reserved_toman
        if fair_use_cycle_started_at is not None:
            values["fair_use_cycle_started_at"] = fair_use_cycle_started_at
        if fair_use_pending_approval is not None:
            values["fair_use_pending_approval"] = fair_use_pending_approval
        if not values:
            return False
        stmt = update(BotUser).where(BotUser.id == user_id).values(**values)
        res = await self.session.execute(stmt)
        return res.rowcount > 0

    async def increment_reset_count(self, user_id: int) -> int:
        stmt = (
            update(BotUser)
            .where(BotUser.id == user_id)
            .values(reset_count=BotUser.reset_count + 1)
            .returning(BotUser.reset_count)
        )
        res = await self.session.execute(stmt)
        val = res.scalar_one_or_none()
        return val or 0

    async def soft_delete_user(self, user_id: int, final_used_bytes: int) -> bool:
        stmt = (
            update(BotUser)
            .where(BotUser.id == user_id)
            .values(
                status=UserStatus.DELETED.value,
                deleted_at=utc_now(),
                final_used_bytes=final_used_bytes,
            )
        )
        res = await self.session.execute(stmt)
        return res.rowcount > 0


class BillingRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_active_period(self, section: str) -> BillingPeriod:
        stmt = select(BillingPeriod).where(
            BillingPeriod.section == section,
            BillingPeriod.closed_at.is_(None),
        )
        res = await self.session.execute(stmt)
        period = res.scalar_one_or_none()
        if not period:
            period = BillingPeriod(section=section)
            self.session.add(period)
            await self.session.flush()
        return period

    async def add_event(
        self,
        period_id: int,
        bot_user_id: int | None,
        user_name: str,
        event_type: str,
        billable_bytes: int,
        admin_id: int,
        from_value: str | None = None,
        to_value: str | None = None,
        note: str | None = None,
    ) -> BillingEvent:
        event = BillingEvent(
            period_id=period_id,
            bot_user_id=bot_user_id,
            user_name=user_name,
            type=event_type,
            billable_bytes=billable_bytes,
            admin_id=admin_id,
            from_value=from_value,
            to_value=to_value,
            note=note,
        )
        self.session.add(event)
        await self.session.flush()
        return event

    async def get_period_events(self, period_id: int) -> list[BillingEvent]:
        stmt = (
            select(BillingEvent)
            .where(BillingEvent.period_id == period_id)
            .order_by(BillingEvent.created_at.asc())
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def close_period(
        self,
        period_id: int,
        closed_by: int,
        excel_path: str,
    ) -> BillingPeriod:
        stmt = select(BillingPeriod).where(BillingPeriod.id == period_id)
        res = await self.session.execute(stmt)
        period = res.scalar_one()

        period.closed_at = utc_now()
        period.closed_by = closed_by
        period.excel_path = excel_path

        new_period = BillingPeriod(section=period.section)
        self.session.add(new_period)
        await self.session.flush()

        return period

    async def get_closed_periods(self, section: str, limit: int = 12) -> list[BillingPeriod]:
        stmt = (
            select(BillingPeriod)
            .where(
                BillingPeriod.section == section,
                BillingPeriod.closed_at.is_not(None),
            )
            .order_by(BillingPeriod.closed_at.desc())
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())


class AuditLogRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def log(
        self,
        admin_id: int,
        action: str,
        target: str | None = None,
        details: str | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            admin_id=admin_id,
            action=action,
            target=target,
            details=details,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry
