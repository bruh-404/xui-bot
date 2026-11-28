from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from bot.db.models import BillingEventType, SectionType, UserStatus
from bot.db.repository import (
    AdminRepository,
    BillingRepository,
    InboundMapRepository,
    UserRepository,
)
from bot.db.session import DatabaseManager
from bot.panel.client import PanelClient
from bot.panel.types import ClientTraffic, Inbound, PanelSettings
from bot.services.users import UserService


@pytest_asyncio.fixture
async def setup_env(tmp_path):
    db_file = tmp_path / "test_user_mgmt.db"
    db_manager = DatabaseManager(f"sqlite:///{db_file}")
    await db_manager.init_db(super_admin_id=999999999)

    async with db_manager.session() as session:
        admin_repo = AdminRepository(session)
        await admin_repo.add_admin(telegram_id=111111111, display_name="Admin 1")

        map_repo = InboundMapRepository(session)
        await map_repo.set_section(1, SectionType.TUNNEL.value)

    panel_client = PanelClient(
        base_url="http://mockpanel.local",
        username="admin",
        password="password",
    )
    mock_adapter = AsyncMock()
    mock_adapter.list_inbounds.return_value = [
        Inbound(id=1, port=443, protocol="vless", remark="Tunnel-1")
    ]
    mock_adapter.add_client.return_value = True
    mock_adapter.delete_client.return_value = True
    mock_adapter.update_client.return_value = True
    mock_adapter.reset_client_traffic.return_value = True
    mock_adapter.get_client_traffic.return_value = ClientTraffic(up=1024, down=2048, total=3072)
    mock_adapter.get_sub_links.return_value = ["vless://test@host:443#Config"]
    mock_adapter.get_all_settings.return_value = PanelSettings(sub_uri="https://sub.test.com")
    panel_client.adapter = mock_adapter

    user_service = UserService(
        db_manager=db_manager,
        panel_client=panel_client,
    )

    yield {
        "db_manager": db_manager,
        "panel_client": panel_client,
        "mock_adapter": mock_adapter,
        "user_service": user_service,
    }

    await db_manager.close()


@pytest.mark.asyncio
async def test_admin_permissions_isolation(setup_env):
    env = setup_env
    user_service: UserService = env["user_service"]

    user, _, _ = await user_service.create_user(
        name="UserOfAdmin1",
        section="tunnel",
        volume_gb=10.0,
        duration_days=30,
        owner_admin_id=111111111,
    )

    with pytest.raises(PermissionError):
        await user_service.get_user_card_data(user.id, admin_id=777777777, is_super_admin=False)

    with pytest.raises(PermissionError):
        await user_service.delete_user(user.id, admin_id=777777777, is_super_admin=False)

    with pytest.raises(PermissionError):
        await user_service.reset_volume(user.id, admin_id=777777777, is_super_admin=False)

    card = await user_service.get_user_card_data(user.id, admin_id=999999999, is_super_admin=True)
    assert card["user"].id == user.id
    assert card["creator_name"] == "Admin 1"


@pytest.mark.asyncio
async def test_reset_volume_operation(setup_env):
    env = setup_env
    user_service: UserService = env["user_service"]
    db_manager: DatabaseManager = env["db_manager"]
    mock_adapter = env["mock_adapter"]

    user, _, _ = await user_service.create_user(
        name="UserToReset",
        section="tunnel",
        volume_gb=10.0,
        duration_days=30,
        owner_admin_id=999999999,
    )

    ok = await user_service.reset_volume(user.id, admin_id=999999999, is_super_admin=True)
    assert ok is True
    assert mock_adapter.reset_client_traffic.call_count >= 1

    async with db_manager.session() as session:
        user_repo = UserRepository(session)
        updated_user = await user_repo.get_by_id(user.id)
        assert updated_user.reset_count == 1

        billing_repo = BillingRepository(session)
        period = await billing_repo.get_active_period("tunnel")
        events = await billing_repo.get_period_events(period.id)
        reset_events = [e for e in events if e.type == BillingEventType.VOLUME_RESET.value]
        assert len(reset_events) == 1
        assert reset_events[0].billable_bytes == 10 * (1024**3)


@pytest.mark.asyncio
async def test_change_volume_billing_rules(setup_env):
    env = setup_env
    user_service: UserService = env["user_service"]
    db_manager: DatabaseManager = env["db_manager"]

    user, _, _ = await user_service.create_user(
        name="UserVolChange",
        section="tunnel",
        volume_gb=20.0,
        duration_days=30,
        owner_admin_id=999999999,
    )

    await user_service.change_volume(
        user.id, new_volume_gb=50.0, admin_id=999999999, is_super_admin=True
    )

    async with db_manager.session() as session:
        billing_repo = BillingRepository(session)
        period = await billing_repo.get_active_period("tunnel")
        events = await billing_repo.get_period_events(period.id)
        inc_event = [e for e in events if e.type == BillingEventType.VOLUME_CHANGE.value][-1]

        assert inc_event.billable_bytes == 30 * (1024**3)

    await user_service.change_volume(
        user.id, new_volume_gb=30.0, admin_id=999999999, is_super_admin=True
    )

    async with db_manager.session() as session:
        billing_repo = BillingRepository(session)
        period = await billing_repo.get_active_period("tunnel")
        events = await billing_repo.get_period_events(period.id)
        dec_event = [e for e in events if e.type == BillingEventType.VOLUME_CHANGE.value][-1]

        assert dec_event.billable_bytes == 0


@pytest.mark.asyncio
async def test_delete_user_operation(setup_env):
    env = setup_env
    user_service: UserService = env["user_service"]
    db_manager: DatabaseManager = env["db_manager"]
    mock_adapter = env["mock_adapter"]

    user, _, _ = await user_service.create_user(
        name="UserToDelete",
        section="tunnel",
        volume_gb=10.0,
        duration_days=30,
        owner_admin_id=999999999,
    )

    ok = await user_service.delete_user(user.id, admin_id=999999999, is_super_admin=True)
    assert ok is True
    assert mock_adapter.delete_client.call_count >= 1

    async with db_manager.session() as session:
        user_repo = UserRepository(session)
        deleted = await user_repo.get_by_id(user.id)
        assert deleted.status == UserStatus.DELETED.value
        assert deleted.deleted_at is not None
        assert deleted.final_used_bytes == 3072

        billing_repo = BillingRepository(session)
        period = await billing_repo.get_active_period("tunnel")
        events = await billing_repo.get_period_events(period.id)
        del_events = [e for e in events if e.type == BillingEventType.DELETE.value]
        assert len(del_events) == 1
        assert del_events[0].billable_bytes == 0


@pytest.mark.asyncio
async def test_toggle_enable_and_reset_time(setup_env):
    env = setup_env
    user_service: UserService = env["user_service"]
    db_manager: DatabaseManager = env["db_manager"]
    mock_adapter = env["mock_adapter"]

    user, _, _ = await user_service.create_user(
        name="UserToggle",
        section="tunnel",
        volume_gb=10.0,
        duration_days=30,
        owner_admin_id=999999999,
    )

    await user_service.toggle_enable(user.id, enable=False, admin_id=999999999, is_super_admin=True)
    async with db_manager.session() as session:
        u = await UserRepository(session).get_by_id(user.id)
        assert u.status == UserStatus.DISABLED.value

    await user_service.toggle_enable(user.id, enable=True, admin_id=999999999, is_super_admin=True)
    async with db_manager.session() as session:
        u = await UserRepository(session).get_by_id(user.id)
        assert u.status == UserStatus.ACTIVE.value

    mock_adapter.update_client.reset_mock()
    await user_service.reset_time(user.id, admin_id=999999999, is_super_admin=True)
    assert mock_adapter.update_client.call_count >= 1
