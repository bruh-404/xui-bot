from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from bot.db.models import AdminRole, SectionType
from bot.db.repository import AdminRepository, InboundMapRepository, UserRepository
from bot.db.session import DatabaseManager
from bot.panel.client import PanelClient
from bot.panel.types import Inbound, PanelSettings, ServerStatus
from bot.services.billing import BillingService
from bot.services.users import UserService


@pytest_asyncio.fixture
async def admin_panel_env(tmp_path):
    db_file = tmp_path / "test_admin_panel.db"
    db_manager = DatabaseManager(f"sqlite:///{db_file}")
    super_admin_id = 111111111
    regular_admin_id = 222222222

    await db_manager.init_db(super_admin_id=super_admin_id)

    async with db_manager.session() as session:
        admin_repo = AdminRepository(session)
        await admin_repo.add_admin(
            telegram_id=regular_admin_id,
            role=AdminRole.ADMIN.value,
            display_name="Regular Admin",
            created_by=super_admin_id,
        )

    panel_client = PanelClient(
        base_url="http://mockpanel.local",
        username="admin",
        password="password",
    )
    mock_adapter = AsyncMock()
    mock_adapter.list_inbounds.return_value = [
        Inbound(id=1, port=443, protocol="vless", remark="Inbound-1"),
        Inbound(id=2, port=8443, protocol="vmess", remark="Inbound-2"),
    ]
    mock_adapter.get_server_status.return_value = ServerStatus(
        panel_version="v3.11.0",
        xray_version="1.8.4",
        cpu=12.5,
        mem_current=512 * 1024**2,
        mem_total=2048 * 1024**2,
    )
    mock_adapter.get_all_settings.return_value = PanelSettings(sub_uri="https://sub.myvpn.com")
    panel_client.adapter = mock_adapter

    excel_dir = str(tmp_path / "billing")
    archive_dir = str(tmp_path / "archive")

    billing_service = BillingService(
        db_manager=db_manager,
        panel_client=panel_client,
        excel_output_dir=excel_dir,
        archive_dir=archive_dir,
    )
    user_service = UserService(
        db_manager=db_manager,
        panel_client=panel_client,
    )

    yield {
        "db_manager": db_manager,
        "panel_client": panel_client,
        "mock_adapter": mock_adapter,
        "billing_service": billing_service,
        "user_service": user_service,
        "super_admin_id": super_admin_id,
        "regular_admin_id": regular_admin_id,
        "archive_dir": archive_dir,
    }


@pytest.mark.asyncio
async def test_inbound_map_toggle(admin_panel_env):

    db_manager = admin_panel_env["db_manager"]

    async with db_manager.session() as session:
        map_repo = InboundMapRepository(session)

        mapping = await map_repo.get_all_map()
        assert 1 not in mapping

        await map_repo.set_section(1, SectionType.TUNNEL.value)
        mapping = await map_repo.get_all_map()
        assert mapping[1] == SectionType.TUNNEL.value

        await map_repo.set_section(1, SectionType.NORMAL.value)
        mapping = await map_repo.get_all_map()
        assert mapping[1] == SectionType.NORMAL.value

        await map_repo.set_section(1, None)
        mapping = await map_repo.get_all_map()
        assert 1 not in mapping


@pytest.mark.asyncio
async def test_admin_management_crud_and_transfer(admin_panel_env):

    db_manager = admin_panel_env["db_manager"]
    user_service = admin_panel_env["user_service"]
    super_admin_id = admin_panel_env["super_admin_id"]
    regular_admin_id = admin_panel_env["regular_admin_id"]
    mock_adapter = admin_panel_env["mock_adapter"]

    async with db_manager.session() as session:
        map_repo = InboundMapRepository(session)
        await map_repo.set_section(1, SectionType.TUNNEL.value)

    mock_adapter.add_client.return_value = True

    user, _, _ = await user_service.create_user(
        name="user_to_transfer",
        section=SectionType.TUNNEL.value,
        volume_gb=10.0,
        duration_days=30,
        owner_admin_id=regular_admin_id,
    )

    async with db_manager.session() as session:
        admin_repo = AdminRepository(session)
        user_repo = UserRepository(session)

        new_admin = await admin_repo.add_admin(
            telegram_id=333333333,
            display_name="Third Admin",
            created_by=super_admin_id,
        )
        assert new_admin.telegram_id == 333333333
        assert new_admin.is_active is True

        await admin_repo.set_active(333333333, False)
        updated = await admin_repo.get_by_id(333333333)
        assert updated.is_active is False

        del_result = await admin_repo.delete_admin(
            telegram_id=regular_admin_id,
            transfer_to_id=super_admin_id,
        )
        assert del_result is True

        deleted_admin = await admin_repo.get_by_id(regular_admin_id)
        assert deleted_admin is None

        transferred_user = await user_repo.get_by_id(user.id)
        assert transferred_user.owner_admin_id == super_admin_id


@pytest.mark.asyncio
async def test_close_and_archive_billing_period(admin_panel_env):

    db_manager = admin_panel_env["db_manager"]
    billing_service = admin_panel_env["billing_service"]
    user_service = admin_panel_env["user_service"]
    super_admin_id = admin_panel_env["super_admin_id"]
    mock_adapter = admin_panel_env["mock_adapter"]

    async with db_manager.session() as session:
        map_repo = InboundMapRepository(session)
        await map_repo.set_section(1, SectionType.TUNNEL.value)

    mock_adapter.add_client.return_value = True

    await user_service.create_user(
        name="arch_user",
        section=SectionType.TUNNEL.value,
        volume_gb=25.0,
        duration_days=30,
        owner_admin_id=super_admin_id,
    )

    summary, excel_bytes, filename, excel_path = await billing_service.close_and_archive_period(
        section=SectionType.TUNNEL.value,
        closed_by=super_admin_id,
    )

    assert summary["users_count"] == 1
    assert summary["total_allocated_bytes"] == 25 * 1024**3
    assert len(excel_bytes) > 0

    archives = await billing_service.get_archived_periods(section=SectionType.TUNNEL.value)
    assert len(archives) == 1
    assert archives[0].closed_by == super_admin_id

    new_summary = await billing_service.get_active_billing_summary(
        section=SectionType.TUNNEL.value,
        admin_id=super_admin_id,
        is_super_admin=True,
    )
    assert new_summary["users_count"] == 0


@pytest.mark.asyncio
async def test_server_status_retrieval(admin_panel_env):

    panel_client = admin_panel_env["panel_client"]
    adapter = await panel_client.get_adapter()

    status = await adapter.get_server_status()
    assert status.panel_version == "v3.11.0"
    assert status.xray_version == "1.8.4"
    assert status.cpu == 12.5

    inbounds = await adapter.list_inbounds()
    assert len(inbounds) == 2


@pytest.mark.asyncio
async def test_host_resource_stats_and_server_status_card(admin_panel_env):
    from unittest.mock import MagicMock

    from aiogram.types import CallbackQuery, Message

    from bot.handlers.admin import get_host_resource_stats, handle_server_status

    host_stats = await get_host_resource_stats()
    expected_keys = {
        "host_cpu_percent",
        "host_cpu_cores",
        "host_ram_used",
        "host_ram_total",
        "host_ram_percent",
        "host_disk_used",
        "host_disk_total",
        "host_disk_percent",
        "bot_ram_mb",
        "host_uptime",
    }
    assert set(host_stats.keys()) == expected_keys
    assert all(isinstance(v, str) and len(v) > 0 for v in host_stats.values())

    msg = MagicMock(spec=Message)
    msg.edit_text = AsyncMock()
    cb = MagicMock(spec=CallbackQuery)
    cb.message = msg
    cb.answer = AsyncMock()

    await handle_server_status(
        callback=cb,
        is_super_admin=True,
        panel_client=admin_panel_env["panel_client"],
    )

    msg.edit_text.assert_called_once()
    rendered = msg.edit_text.call_args.kwargs.get("text") or msg.edit_text.call_args.args[0]
    assert "سرور میزبان ربات" in rendered
    assert "v3.11.0" in rendered
    assert "GB" in rendered
    assert "MB" in rendered
