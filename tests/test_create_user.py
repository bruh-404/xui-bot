from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from bot.db.models import BillingEventType, SectionType, UserStatus
from bot.db.repository import BillingRepository, InboundMapRepository, UserRepository
from bot.db.session import DatabaseManager
from bot.panel.client import PanelClient
from bot.panel.types import Inbound, PanelSettings
from bot.services.users import UserService
from bot.ui.qr import generate_qr_png_bytes


@pytest_asyncio.fixture
async def setup_environment(tmp_path):
    db_file = tmp_path / "test_user_create.db"
    db_manager = DatabaseManager(f"sqlite:///{db_file}")
    await db_manager.init_db(super_admin_id=999999999)

    async with db_manager.session() as session:
        map_repo = InboundMapRepository(session)
        await map_repo.set_section(1, SectionType.TUNNEL.value)
        await map_repo.set_section(2, SectionType.TUNNEL.value)
        await map_repo.set_section(3, SectionType.NORMAL.value)

    panel_client = PanelClient(
        base_url="http://mockpanel.local",
        username="admin",
        password="password",
    )
    mock_adapter = AsyncMock()
    mock_adapter.list_inbounds.return_value = [
        Inbound(id=1, port=443, protocol="vless", remark="Tunnel-1"),
        Inbound(id=2, port=8443, protocol="vmess", remark="Tunnel-2"),
        Inbound(id=3, port=443, protocol="trojan", remark="Normal-1"),
    ]
    mock_adapter.add_client.return_value = True
    mock_adapter.get_sub_links.return_value = [
        "vless://uuid@host:443?type=tcp#Tunnel-1",
        "vmess://uuid@host:8443?type=ws#Tunnel-2",
    ]
    mock_adapter.get_all_settings.return_value = PanelSettings(
        sub_uri="https://sub.myvpn.com",
        sub_path="/sub/",
    )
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
async def test_create_user_tunnel_success(setup_environment):
    env = setup_environment
    user_service: UserService = env["user_service"]
    db_manager: DatabaseManager = env["db_manager"]
    mock_adapter = env["mock_adapter"]

    user, configs, sub_url = await user_service.create_user(
        name="John_Doe",
        section="tunnel",
        volume_gb=20.0,
        duration_days=30,
        owner_admin_id=999999999,
    )

    assert user.id is not None
    assert user.name == "John_Doe"
    assert user.section == "tunnel"
    assert user.duration_days == 30
    assert user.total_bytes == 20 * (1024**3)
    assert user.status == UserStatus.ACTIVE.value
    assert len(user.clients) == 2
    assert "https://sub.myvpn.com/" in sub_url
    assert len(configs) == 2

    assert mock_adapter.add_client.call_count == 2

    async with db_manager.session() as session:
        billing_repo = BillingRepository(session)
        period = await billing_repo.get_active_period("tunnel")
        events = await billing_repo.get_period_events(period.id)
        assert len(events) == 1
        assert events[0].type == BillingEventType.CREATE.value
        assert events[0].billable_bytes == 20 * (1024**3)
        assert events[0].user_name == "John_Doe"


@pytest.mark.asyncio
async def test_create_user_normal_success(setup_environment):
    env = setup_environment
    user_service: UserService = env["user_service"]
    mock_adapter = env["mock_adapter"]

    mock_adapter.add_client.reset_mock()
    user, configs, sub_url = await user_service.create_user(
        name="Jane_Normal",
        section="normal",
        volume_gb=10.0,
        duration_days=60,
        owner_admin_id=999999999,
    )

    assert user.id is not None
    assert user.section == "normal"
    assert len(user.clients) == 1
    assert mock_adapter.add_client.call_count == 1


@pytest.mark.asyncio
async def test_create_user_duplicate_name_fails(setup_environment):
    env = setup_environment
    user_service: UserService = env["user_service"]

    await user_service.create_user(
        name="Unique_User",
        section="normal",
        volume_gb=10.0,
        duration_days=30,
        owner_admin_id=999999999,
    )

    with pytest.raises(ValueError, match="username_exists"):
        await user_service.create_user(
            name="unique_user",
            section="normal",
            volume_gb=10.0,
            duration_days=30,
            owner_admin_id=999999999,
        )


@pytest.mark.asyncio
async def test_create_user_rollback_on_partial_failure(setup_environment):
    env = setup_environment
    user_service: UserService = env["user_service"]
    db_manager: DatabaseManager = env["db_manager"]
    mock_adapter = env["mock_adapter"]

    call_count = 0

    async def side_effect_add(inbound_ids, client):
        nonlocal call_count
        call_count += 1
        if call_count == 2:
            raise RuntimeError("Inbound 2 connection timed out")
        return True

    mock_adapter.add_client.side_effect = side_effect_add
    mock_adapter.delete_client.return_value = True

    with pytest.raises(RuntimeError, match="Inbound 2 connection timed out"):
        await user_service.create_user(
            name="Rollback_User",
            section="tunnel",
            volume_gb=15.0,
            duration_days=30,
            owner_admin_id=999999999,
        )

    mock_adapter.delete_client.assert_called_once_with("Rollback_User-1", keep_traffic=False)

    async with db_manager.session() as session:
        user_repo = UserRepository(session)
        user = await user_repo.get_by_name("Rollback_User")
        assert user is None


def test_qr_code_generator():
    png_bytes = generate_qr_png_bytes("https://sub.myvpn.com/sub/xyz123")
    assert isinstance(png_bytes, bytes)

    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"
