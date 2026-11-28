from io import BytesIO
from unittest.mock import AsyncMock

import openpyxl
import pytest
import pytest_asyncio

from bot.db.models import AdminRole, SectionType
from bot.db.repository import (
    AdminRepository,
    InboundMapRepository,
)
from bot.db.session import DatabaseManager
from bot.panel.client import PanelClient
from bot.panel.types import Inbound, PanelSettings
from bot.services.billing import BillingService
from bot.services.users import UserService


@pytest_asyncio.fixture
async def billing_env(tmp_path):
    db_file = tmp_path / "test_billing.db"
    db_manager = DatabaseManager(f"sqlite:///{db_file}")
    super_admin_id = 111111111
    admin_id = 222222222

    await db_manager.init_db(super_admin_id=super_admin_id)

    async with db_manager.session() as session:
        admin_repo = AdminRepository(session)
        await admin_repo.add_admin(
            telegram_id=admin_id,
            role=AdminRole.ADMIN.value,
            display_name="Regular Admin",
            created_by=super_admin_id,
        )

        map_repo = InboundMapRepository(session)
        await map_repo.set_section(1, SectionType.TUNNEL.value)
        await map_repo.set_section(2, SectionType.NORMAL.value)

    panel_client = PanelClient(
        base_url="http://mockpanel.local",
        username="admin",
        password="password",
    )
    mock_adapter = AsyncMock()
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
        "admin_id": admin_id,
        "archive_dir": archive_dir,
    }


@pytest.mark.asyncio
async def test_billing_sample_scenario(billing_env):

    mock_adapter = billing_env["mock_adapter"]
    user_service = billing_env["user_service"]
    billing_service = billing_env["billing_service"]
    super_admin_id = billing_env["super_admin_id"]

    mock_adapter.list_inbounds.return_value = [
        Inbound(id=1, port=443, protocol="vless", remark="T1")
    ]
    mock_adapter.add_client.return_value = True
    mock_adapter.update_client.return_value = True
    mock_adapter.reset_client_traffic.return_value = True
    mock_adapter.delete_client.return_value = True

    user, _, _ = await user_service.create_user(
        name="scenario_user",
        section=SectionType.TUNNEL.value,
        volume_gb=20.0,
        duration_days=30,
        owner_admin_id=super_admin_id,
    )

    await user_service.change_volume(
        user_id=user.id,
        new_volume_gb=50.0,
        admin_id=super_admin_id,
        is_super_admin=True,
    )

    await user_service.reset_volume(
        user_id=user.id,
        admin_id=super_admin_id,
        is_super_admin=True,
    )

    mock_adapter.get_client_traffic.return_value = AsyncMock(
        up=7 * 1024**3,
        down=8 * 1024**3,
    )
    await user_service.delete_user(
        user_id=user.id,
        admin_id=super_admin_id,
        is_super_admin=True,
    )

    summary = await billing_service.get_active_billing_summary(
        section=SectionType.TUNNEL.value,
        admin_id=super_admin_id,
        is_super_admin=True,
    )

    assert summary["users_count"] == 1

    assert summary["total_allocated_bytes"] == 100 * 1024**3

    assert summary["total_used_bytes"] == 15 * 1024**3

    row = summary["rows"][0]
    assert row["user_name"] == "scenario_user"
    assert row["allocated_bytes"] == 100 * 1024**3
    assert row["used_bytes"] == 15 * 1024**3
    assert row["reset_count"] == 1
    assert row["remaining_time_str"] == "حذف شد"
    assert "حذف شد" in row["notes"]

    excel_bytes, filename = await billing_service.generate_active_billing_excel(
        section=SectionType.TUNNEL.value,
        admin_id=super_admin_id,
        is_super_admin=True,
    )
    assert filename.startswith("billing_tunnel_")

    wb = openpyxl.load_workbook(BytesIO(excel_bytes))
    ws = wb.active
    assert ws.views.sheetView[0].rightToLeft is True

    assert ws.cell(row=1, column=1).value == "نام کاربر"
    assert ws.cell(row=1, column=2).value == "حجم تنظیم‌شده (GB)"

    assert ws.cell(row=2, column=1).value == "scenario_user"
    assert ws.cell(row=2, column=2).value == 100.0
    assert ws.cell(row=2, column=3).value == 15.0


@pytest.mark.asyncio
async def test_billing_volume_decrease_rule(billing_env):

    mock_adapter = billing_env["mock_adapter"]
    user_service = billing_env["user_service"]
    billing_service = billing_env["billing_service"]
    super_admin_id = billing_env["super_admin_id"]

    mock_adapter.list_inbounds.return_value = [
        Inbound(id=1, port=443, protocol="vless", remark="T1")
    ]
    mock_adapter.add_client.return_value = True
    mock_adapter.update_client.return_value = True

    user, _, _ = await user_service.create_user(
        name="user_decrease",
        section=SectionType.TUNNEL.value,
        volume_gb=50.0,
        duration_days=30,
        owner_admin_id=super_admin_id,
    )

    await user_service.change_volume(
        user_id=user.id,
        new_volume_gb=30.0,
        admin_id=super_admin_id,
        is_super_admin=True,
    )

    summary = await billing_service.get_active_billing_summary(
        section=SectionType.TUNNEL.value,
        admin_id=super_admin_id,
        is_super_admin=True,
    )

    assert summary["users_count"] == 1

    assert summary["total_allocated_bytes"] == 50 * 1024**3
    row = summary["rows"][0]
    assert "کاهش یافت" in row["notes"]


@pytest.mark.asyncio
async def test_billing_role_isolation(billing_env):

    mock_adapter = billing_env["mock_adapter"]
    user_service = billing_env["user_service"]
    billing_service = billing_env["billing_service"]
    super_admin_id = billing_env["super_admin_id"]
    admin_id = billing_env["admin_id"]

    mock_adapter.list_inbounds.return_value = [
        Inbound(id=1, port=443, protocol="vless", remark="T1")
    ]
    mock_adapter.add_client.return_value = True

    await user_service.create_user(
        name="user_super",
        section=SectionType.TUNNEL.value,
        volume_gb=10.0,
        duration_days=30,
        owner_admin_id=super_admin_id,
    )

    await user_service.create_user(
        name="user_regular",
        section=SectionType.TUNNEL.value,
        volume_gb=20.0,
        duration_days=30,
        owner_admin_id=admin_id,
    )

    admin_summary = await billing_service.get_active_billing_summary(
        section=SectionType.TUNNEL.value,
        admin_id=admin_id,
        is_super_admin=False,
    )
    assert admin_summary["users_count"] == 1
    assert admin_summary["rows"][0]["user_name"] == "user_regular"
    assert admin_summary["total_allocated_bytes"] == 20 * 1024**3

    super_summary = await billing_service.get_active_billing_summary(
        section=SectionType.TUNNEL.value,
        admin_id=super_admin_id,
        is_super_admin=True,
    )
    assert super_summary["users_count"] == 2
    assert super_summary["total_allocated_bytes"] == 30 * 1024**3


@pytest.mark.asyncio
async def test_close_and_archive_period(billing_env):

    mock_adapter = billing_env["mock_adapter"]
    user_service = billing_env["user_service"]
    billing_service = billing_env["billing_service"]
    super_admin_id = billing_env["super_admin_id"]

    mock_adapter.list_inbounds.return_value = [
        Inbound(id=2, port=8443, protocol="vmess", remark="N1")
    ]
    mock_adapter.add_client.return_value = True

    await user_service.create_user(
        name="normal_user1",
        section=SectionType.NORMAL.value,
        volume_gb=15.0,
        duration_days=30,
        owner_admin_id=super_admin_id,
    )

    summary, excel_bytes, filename, excel_path = await billing_service.close_and_archive_period(
        section=SectionType.NORMAL.value,
        closed_by=super_admin_id,
    )
    assert summary["users_count"] == 1
    assert "final.xlsx" in filename

    archived = await billing_service.get_archived_periods(section=SectionType.NORMAL.value)
    assert len(archived) == 1
    assert archived[0].excel_path == excel_path

    new_summary = await billing_service.get_active_billing_summary(
        section=SectionType.NORMAL.value,
        admin_id=super_admin_id,
        is_super_admin=True,
    )
    assert new_summary["users_count"] == 0
    assert new_summary["total_allocated_bytes"] == 0
