from datetime import datetime, timedelta, timezone
from io import BytesIO
from unittest.mock import AsyncMock

import openpyxl
import pytest
import pytest_asyncio

from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    ConfigTypeRepository,
    CustomerRepository,
    IranServerRepository,
    PackageRepository,
)
from bot.panel.client import PanelClient
from bot.panel.types import ClientStat, ClientTraffic, Inbound, PanelSettings
from bot.services.discounts import DiscountService
from bot.services.finance import FinanceService
from bot.services.store import StoreService
from bot.services.users import UserService


@pytest_asyncio.fixture
async def finance_env(tmp_path):
    db_file = tmp_path / "test_finance.db"
    db_manager = DatabaseManager(f"sqlite:///{db_file}")
    super_admin_id = 111
    await db_manager.init_db(super_admin_id=super_admin_id)

    panel_client = PanelClient("http://mock.local", "admin", "pw")
    mock_adapter = AsyncMock()
    mock_adapter.list_inbounds.return_value = [
        Inbound(id=1, port=443, protocol="vless", remark="Tunnel"),
        Inbound(id=2, port=8443, protocol="vmess", remark="Intl"),
    ]
    mock_adapter.add_client.return_value = True
    mock_adapter.get_sub_links.return_value = ["vless://u@h:443#A"]
    mock_adapter.get_client_traffic.return_value = ClientTraffic(up=0, down=0)
    mock_adapter.get_all_settings.return_value = PanelSettings(sub_uri="https://sub.test")
    panel_client.adapter = mock_adapter

    mock_bot = AsyncMock()
    user_svc = UserService(db_manager, panel_client)
    disc_svc = DiscountService(db_manager)
    store_svc = StoreService(db_manager, user_svc, disc_svc, super_admin_id)
    finance_svc = FinanceService(db_manager, panel_client, super_admin_id, bot=mock_bot)

    yield {
        "db_manager": db_manager,
        "mock_adapter": mock_adapter,
        "mock_bot": mock_bot,
        "store_svc": store_svc,
        "finance_svc": finance_svc,
    }
    await db_manager.close()


@pytest.mark.asyncio
async def test_monthly_finance_profit_and_excel_and_2day_reminder(finance_env):
    db_manager = finance_env["db_manager"]
    mock_adapter = finance_env["mock_adapter"]
    mock_bot = finance_env["mock_bot"]
    store_svc = finance_env["store_svc"]
    finance_svc = finance_env["finance_svc"]

    now = datetime.now(timezone.utc)
    async with db_manager.session() as session:
        ct_repo = ConfigTypeRepository(session)
        pkg_repo = PackageRepository(session)
        srv_repo = IranServerRepository(session)
        cust_repo = CustomerRepository(session)

        ct_tun = await ct_repo.create("تانل", "tunnel", cost_per_gb=1000)
        await ct_repo.toggle_inbound(ct_tun.id, 1)
        ct_intl = await ct_repo.create("بین‌الملل", "international", cost_per_gb=0)
        await ct_repo.toggle_inbound(ct_intl.id, 2)

        p_tun = await pkg_repo.create(ct_tun.id, "تانل ۵۰ گیگ", 50.0, 30, 1, 200000)
        p_intl = await pkg_repo.create(ct_intl.id, "بین‌الملل ۵۰ گیگ", 50.0, 30, 1, 150000)

        await srv_repo.add_server(
            "سرور ۱", 100000, now - timedelta(days=28), now + timedelta(days=1, hours=12)
        )
        await srv_repo.add_server(
            "سرور ۲", 200000, now - timedelta(days=10), now + timedelta(days=20)
        )

        await cust_repo.upsert_on_start(9001, "buyer1", "خریدار ۱")
        await cust_repo.credit_wallet(9001, 500000)

    u_tun, _, _, _ = await store_svc.purchase_package(9001, p_tun.id)
    u_intl, _, _, _ = await store_svc.purchase_package(9001, p_intl.id)

    mock_adapter.list_inbounds.return_value = [
        Inbound(
            id=1,
            port=443,
            protocol="vless",
            client_stats=[
                ClientStat(
                    inbound_id=1, email=f"{u_tun.name}-1", up=10 * 1024**3, down=10 * 1024**3
                )
            ],
        ),
        Inbound(
            id=2,
            port=8443,
            protocol="vmess",
            client_stats=[
                ClientStat(
                    inbound_id=2, email=f"{u_intl.name}-2", up=20 * 1024**3, down=20 * 1024**3
                )
            ],
        ),
    ]

    summary, excel_bytes, filename = await finance_svc.generate_monthly_financial_excel()
    assert filename.startswith("financial_report_")
    assert summary["total_revenue_toman"] == 350000
    assert summary["fixed_server_cost_toman"] == 300000
    assert summary["dynamic_gb_cost_toman"] == 20000
    assert summary["total_cost_toman"] == 320000
    assert summary["net_profit_toman"] == 30000

    wb = openpyxl.load_workbook(BytesIO(excel_bytes))
    assert len(wb.sheetnames) == 3
    assert wb.active.views.sheetView[0].rightToLeft is True

    sent_count = await finance_svc.check_server_renewals()
    assert sent_count == 1
    mock_bot.send_document.assert_awaited_once()

    sent_count2 = await finance_svc.check_server_renewals()
    assert sent_count2 == 0
