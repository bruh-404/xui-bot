from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio

from bot.db.models import AdminRole, BillingEventType, SectionType, UserStatus
from bot.db.repository import (
    AdminRepository,
    AuditLogRepository,
    BillingRepository,
    InboundMapRepository,
    UserRepository,
)
from bot.db.session import DatabaseManager


@pytest_asyncio.fixture
async def db_manager(tmp_path):
    db_file = tmp_path / "test.db"
    manager = DatabaseManager(f"sqlite:///{db_file}")
    await manager.init_db(super_admin_id=999999999, super_admin_name="Root Admin")
    yield manager
    await manager.close()


@pytest.mark.asyncio
async def test_init_db_seeds_super_admin_and_periods(db_manager):
    async with db_manager.session() as session:
        admin_repo = AdminRepository(session)
        super_admin = await admin_repo.get_by_id(999999999)
        assert super_admin is not None
        assert super_admin.role == AdminRole.SUPER_ADMIN.value
        assert super_admin.display_name == "Root Admin"
        assert super_admin.is_active is True

        billing_repo = BillingRepository(session)
        tunnel_period = await billing_repo.get_active_period(SectionType.TUNNEL.value)
        normal_period = await billing_repo.get_active_period(SectionType.NORMAL.value)
        assert tunnel_period.id is not None
        assert normal_period.id is not None
        assert tunnel_period.closed_at is None
        assert normal_period.closed_at is None


@pytest.mark.asyncio
async def test_admin_repository(db_manager):
    async with db_manager.session() as session:
        admin_repo = AdminRepository(session)

        admin2 = await admin_repo.add_admin(
            telegram_id=111111111,
            role=AdminRole.ADMIN.value,
            display_name="Admin John",
            created_by=999999999,
        )
        assert admin2.telegram_id == 111111111
        assert admin2.role == AdminRole.ADMIN.value

        await admin_repo.set_active(111111111, False)
        updated = await admin_repo.get_by_id(111111111)
        assert updated.is_active is False

        all_admins = await admin_repo.list_all(active_only=True)
        assert len(all_admins) == 1


@pytest.mark.asyncio
async def test_inbound_map_repository(db_manager):
    async with db_manager.session() as session:
        map_repo = InboundMapRepository(session)

        await map_repo.set_section(1, SectionType.TUNNEL.value)
        await map_repo.set_section(2, SectionType.NORMAL.value)

        mapping = await map_repo.get_all_map()
        assert mapping == {1: "tunnel", 2: "normal"}

        tunnel_ids = await map_repo.get_inbound_ids_for_section(SectionType.TUNNEL.value)
        assert tunnel_ids == [1]

        await map_repo.set_section(1, None)
        assert 1 not in (await map_repo.get_all_map())


@pytest.mark.asyncio
async def test_user_repository_crud(db_manager):
    expiry = datetime.now(timezone.utc) + timedelta(days=30)
    async with db_manager.session() as session:
        user_repo = UserRepository(session)

        user = await user_repo.create_user(
            name="Ali_Tester",
            section="tunnel",
            sub_id="sub_xyz123",
            owner_admin_id=999999999,
            total_bytes=10737418240,
            duration_days=30,
            expiry_at=expiry,
            client_instances=[
                {
                    "inbound_id": 1,
                    "email": "Ali_Tester-1",
                    "client_uuid": "uuid-1",
                },
                {
                    "inbound_id": 2,
                    "email": "Ali_Tester-2",
                    "client_uuid": "uuid-2",
                },
            ],
        )
        assert user.id is not None
        assert user.name == "Ali_Tester"
        assert len(user.clients) == 2

    async with db_manager.session() as session:
        user_repo = UserRepository(session)
        found = await user_repo.get_by_name("ali_tester")
        assert found is not None
        assert found.id == user.id

        by_sub = await user_repo.get_by_sub_id("sub_xyz123")
        assert by_sub is not None

        users, count = await user_repo.list_users(search="ali")
        assert count == 1
        assert len(users) == 1

        await user_repo.update_volume(user.id, 21474836480)
        await user_repo.increment_reset_count(user.id)
        reloaded = await user_repo.get_by_id(user.id)
        assert reloaded.total_bytes == 21474836480
        assert reloaded.reset_count == 1

        await user_repo.soft_delete_user(user.id, final_used_bytes=5368709120)
        deleted = await user_repo.get_by_id(user.id)
        assert deleted.status == UserStatus.DELETED.value
        assert deleted.deleted_at is not None
        assert deleted.final_used_bytes == 5368709120

        _, active_count = await user_repo.list_users(include_deleted=False)
        assert active_count == 0


@pytest.mark.asyncio
async def test_admin_deletion_transfers_users(db_manager):
    async with db_manager.session() as session:
        admin_repo = AdminRepository(session)
        user_repo = UserRepository(session)

        await admin_repo.add_admin(telegram_id=222222222, display_name="Admin 2")

        user = await user_repo.create_user(
            name="UserOfAdmin2",
            section="normal",
            sub_id="sub_test2",
            owner_admin_id=222222222,
            total_bytes=10737418240,
            duration_days=30,
            expiry_at=datetime.now(timezone.utc) + timedelta(days=30),
            client_instances=[],
        )

        ok = await admin_repo.delete_admin(telegram_id=222222222, transfer_to_id=999999999)
        assert ok is True

        transferred_user = await user_repo.get_by_id(user.id)
        assert transferred_user.owner_admin_id == 999999999


@pytest.mark.asyncio
async def test_billing_repository(db_manager):
    async with db_manager.session() as session:
        billing_repo = BillingRepository(session)
        period = await billing_repo.get_active_period("tunnel")

        ev1 = await billing_repo.add_event(
            period_id=period.id,
            bot_user_id=1,
            user_name="User1",
            event_type=BillingEventType.CREATE.value,
            billable_bytes=10737418240,
            admin_id=999999999,
        )
        assert ev1.id is not None

        ev2 = await billing_repo.add_event(
            period_id=period.id,
            bot_user_id=1,
            user_name="User1",
            event_type=BillingEventType.VOLUME_CHANGE.value,
            billable_bytes=10737418240,
            admin_id=999999999,
            from_value="10GB",
            to_value="20GB",
            note="Changed volume",
        )
        assert ev2.id is not None

        events = await billing_repo.get_period_events(period.id)
        assert len(events) == 2

        closed = await billing_repo.close_period(
            period_id=period.id,
            closed_by=999999999,
            excel_path="data/billing/tunnel_2026.xlsx",
        )
        assert closed.closed_at is not None
        assert closed.excel_path == "data/billing/tunnel_2026.xlsx"

        new_active = await billing_repo.get_active_period("tunnel")
        assert new_active.id != period.id
        assert new_active.closed_at is None

        closed_list = await billing_repo.get_closed_periods("tunnel")
        assert len(closed_list) == 1
        assert closed_list[0].id == period.id


@pytest.mark.asyncio
async def test_audit_log_repository(db_manager):
    async with db_manager.session() as session:
        audit_repo = AuditLogRepository(session)
        entry = await audit_repo.log(
            admin_id=999999999,
            action="RESET_TRAFFIC",
            target="User1",
            details="Admin reset traffic manually",
        )
        assert entry.id is not None
        assert entry.action == "RESET_TRAFFIC"
