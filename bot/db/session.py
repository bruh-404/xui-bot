import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from bot.db.models import Admin, AdminRole, Base, BillingPeriod, BotSettings, SectionType

logger = logging.getLogger(__name__)


class DatabaseManager:
    def __init__(self, db_url: str):

        if db_url.startswith("sqlite:///"):
            self.db_url = db_url.replace("sqlite:///", "sqlite+aiosqlite:///")
        else:
            self.db_url = db_url

        self.engine: AsyncEngine = create_async_engine(
            self.db_url,
            echo=False,
            future=True,
        )
        self.session_factory = async_sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
            class_=AsyncSession,
        )

    async def init_db(
        self,
        super_admin_id: int | None = None,
        super_admin_name: str = "Super Admin",
    ) -> None:

        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with self.session_factory() as session:
            if super_admin_id:
                stmt = select(Admin).where(Admin.telegram_id == super_admin_id)
                res = await session.execute(stmt)
                admin = res.scalar_one_or_none()
                if not admin:
                    admin = Admin(
                        telegram_id=super_admin_id,
                        role=AdminRole.SUPER_ADMIN.value,
                        display_name=super_admin_name,
                        is_active=True,
                    )
                    session.add(admin)
                    logger.info("Created super admin record with Telegram ID: %s", super_admin_id)
                elif admin.role != AdminRole.SUPER_ADMIN.value:
                    admin.role = AdminRole.SUPER_ADMIN.value
                    admin.is_active = True

            for sec in (SectionType.TUNNEL.value, SectionType.NORMAL.value):
                stmt = select(BillingPeriod).where(
                    BillingPeriod.section == sec,
                    BillingPeriod.closed_at.is_(None),
                )
                res = await session.execute(stmt)
                active_period = res.scalar_one_or_none()
                if not active_period:
                    new_period = BillingPeriod(section=sec)
                    session.add(new_period)
                    logger.info("Initialized first active billing period for section: %s", sec)

            settings_stmt = select(BotSettings).where(BotSettings.id == 1)
            settings_res = await session.execute(settings_stmt)
            if not settings_res.scalar_one_or_none():
                session.add(BotSettings(id=1))
                logger.info("Initialized default BotSettings row.")

            await session.commit()

    @asynccontextmanager
    async def session(self) -> AsyncGenerator[AsyncSession, None]:

        async with self.session_factory() as s:
            try:
                yield s
                await s.commit()
            except Exception:
                await s.rollback()
                raise

    async def close(self) -> None:

        await self.engine.dispose()
