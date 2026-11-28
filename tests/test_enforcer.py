from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from bot.db.models import SectionType, UserStatus
from bot.db.repository import InboundMapRepository, UserRepository
from bot.db.session import DatabaseManager
from bot.panel.client import PanelClient
from bot.panel.exceptions import PanelUnavailable
from bot.panel.types import ClientStat, Inbound, PanelSettings
from bot.services.enforcer import EnforcerService
from bot.services.users import UserService


@pytest_asyncio.fixture
async def enforcer_env(tmp_path):
    db_file = tmp_path / "test_enforcer.db"
    db_manager = DatabaseManager(f"sqlite:///{db_file}")
    super_admin_id = 999999999
    await db_manager.init_db(super_admin_id=super_admin_id)

    async with db_manager.session() as session:
        map_repo = InboundMapRepository(session)
        await map_repo.set_section(1, SectionType.TUNNEL.value)

    panel_client = PanelClient(
        base_url="http://mockpanel.local",
        username="admin",
        password="password",
    )
    mock_adapter = AsyncMock()
    mock_adapter.get_all_settings.return_value = PanelSettings(sub_uri="https://sub.myvpn.com")
    panel_client.adapter = mock_adapter

    mock_bot = AsyncMock()

    enforcer = EnforcerService(
        db_manager=db_manager,
        panel_client=panel_client,
        super_admin_id=super_admin_id,
        interval_seconds=60,
        bot=mock_bot,
    )

    user_service = UserService(
        db_manager=db_manager,
        panel_client=panel_client,
    )

    yield {
        "db_manager": db_manager,
        "panel_client": panel_client,
        "mock_adapter": mock_adapter,
        "mock_bot": mock_bot,
        "enforcer": enforcer,
        "user_service": user_service,
        "super_admin_id": super_admin_id,
    }


@pytest.mark.asyncio
async def test_enforcer_disables_depleted_user(enforcer_env):

    db_manager = enforcer_env["db_manager"]
    mock_adapter = enforcer_env["mock_adapter"]
    enforcer = enforcer_env["enforcer"]
    user_service = enforcer_env["user_service"]

    mock_adapter.list_inbounds.return_value = [
        Inbound(id=1, port=443, protocol="vless", remark="T1")
    ]
    mock_adapter.add_client.return_value = True

    user, _, _ = await user_service.create_user(
        name="user_deplete",
        section=SectionType.TUNNEL.value,
        volume_gb=10.0,
        duration_days=30,
        owner_admin_id=enforcer_env["super_admin_id"],
    )

    used_bytes = 11 * 1024**3
    mock_adapter.list_inbounds.return_value = [
        Inbound(
            id=1,
            port=443,
            protocol="vless",
            remark="T1",
            client_stats=[
                ClientStat(
                    inbound_id=1,
                    email=f"{user.name}-1",
                    up=used_bytes // 2,
                    down=used_bytes // 2,
                    enable=True,
                )
            ],
        )
    ]
    mock_adapter.update_client.return_value = True

    res = await enforcer.check_all_users()
    assert res["depleted"] == 1

    mock_adapter.update_client.assert_awaited()
    last_call = mock_adapter.update_client.await_args
    assert last_call.args[0] == f"{user.name}-1"
    assert last_call.args[1].enable is False

    async with db_manager.session() as session:
        user_repo = UserRepository(session)
        updated_user = await user_repo.get_by_id(user.id)
        assert updated_user.status == UserStatus.DEPLETED.value


@pytest.mark.asyncio
async def test_enforcer_disables_expired_user(enforcer_env):

    db_manager = enforcer_env["db_manager"]
    mock_adapter = enforcer_env["mock_adapter"]
    enforcer = enforcer_env["enforcer"]

    async with db_manager.session() as session:
        user_repo = UserRepository(session)
        user = await user_repo.create_user(
            name="user_expired",
            section=SectionType.TUNNEL.value,
            sub_id="sub_exp_123",
            owner_admin_id=enforcer_env["super_admin_id"],
            total_bytes=10 * 1024**3,
            duration_days=30,
            expiry_at=datetime.now(timezone.utc) - timedelta(days=1),
            client_instances=[
                {"inbound_id": 1, "email": "user_expired-1", "client_uuid": "uuid-123"}
            ],
        )

    mock_adapter.list_inbounds.return_value = [
        Inbound(
            id=1,
            port=443,
            protocol="vless",
            client_stats=[
                ClientStat(
                    inbound_id=1,
                    email="user_expired-1",
                    up=1024,
                    down=1024,
                    enable=True,
                )
            ],
        )
    ]
    mock_adapter.update_client.return_value = True

    res = await enforcer.check_all_users()
    assert res["expired"] == 1

    mock_adapter.update_client.assert_awaited()
    assert mock_adapter.update_client.await_args.args[1].enable is False

    async with db_manager.session() as session:
        user_repo = UserRepository(session)
        updated_user = await user_repo.get_by_id(user.id)
        assert updated_user.status == UserStatus.EXPIRED.value


@pytest.mark.asyncio
async def test_enforcer_reactivates_user_after_reset(enforcer_env):

    db_manager = enforcer_env["db_manager"]
    mock_adapter = enforcer_env["mock_adapter"]
    enforcer = enforcer_env["enforcer"]

    async with db_manager.session() as session:
        user_repo = UserRepository(session)
        user = await user_repo.create_user(
            name="user_restored",
            section=SectionType.TUNNEL.value,
            sub_id="sub_rst_123",
            owner_admin_id=enforcer_env["super_admin_id"],
            total_bytes=10 * 1024**3,
            duration_days=30,
            expiry_at=datetime.now(timezone.utc) + timedelta(days=20),
            client_instances=[
                {"inbound_id": 1, "email": "user_restored-1", "client_uuid": "uuid-456"}
            ],
        )
        await user_repo.update_status(user.id, UserStatus.DEPLETED.value)

    mock_adapter.list_inbounds.return_value = [
        Inbound(
            id=1,
            port=443,
            protocol="vless",
            client_stats=[
                ClientStat(
                    inbound_id=1,
                    email="user_restored-1",
                    up=0,
                    down=0,
                    enable=False,
                )
            ],
        )
    ]
    mock_adapter.update_client.return_value = True

    res = await enforcer.check_all_users()
    assert res["reactivated"] == 1

    mock_adapter.update_client.assert_awaited()
    assert mock_adapter.update_client.await_args.args[1].enable is True

    async with db_manager.session() as session:
        user_repo = UserRepository(session)
        updated_user = await user_repo.get_by_id(user.id)
        assert updated_user.status == UserStatus.ACTIVE.value


@pytest.mark.asyncio
async def test_enforcer_detects_missing_client_and_alerts(enforcer_env):

    db_manager = enforcer_env["db_manager"]
    mock_adapter = enforcer_env["mock_adapter"]
    mock_bot = enforcer_env["mock_bot"]
    enforcer = enforcer_env["enforcer"]

    async with db_manager.session() as session:
        user_repo = UserRepository(session)
        user = await user_repo.create_user(
            name="user_missing",
            section=SectionType.TUNNEL.value,
            sub_id="sub_mis_123",
            owner_admin_id=enforcer_env["super_admin_id"],
            total_bytes=10 * 1024**3,
            duration_days=30,
            expiry_at=datetime.now(timezone.utc) + timedelta(days=20),
            client_instances=[
                {"inbound_id": 1, "email": "user_missing-1", "client_uuid": "uuid-789"}
            ],
        )

    mock_adapter.list_inbounds.return_value = [
        Inbound(
            id=1,
            port=443,
            protocol="vless",
            client_stats=[],
        )
    ]

    res = await enforcer.check_all_users()
    assert res["unhealthy"] == 1

    mock_bot.send_message.assert_awaited_once()
    alert_text = mock_bot.send_message.await_args.args[1]
    assert "user_missing" in alert_text

    async with db_manager.session() as session:
        user_repo = UserRepository(session)
        updated_user = await user_repo.get_by_id(user.id)
        assert updated_user.status == UserStatus.UNHEALTHY.value


@pytest.mark.asyncio
async def test_enforcer_handles_panel_unavailable(enforcer_env):

    mock_adapter = enforcer_env["mock_adapter"]
    enforcer = enforcer_env["enforcer"]

    mock_adapter.list_inbounds.side_effect = PanelUnavailable("Connection timed out")

    res = await enforcer.check_all_users()
    assert res["total"] == 0


@pytest.mark.asyncio
async def test_enforcer_scheduler_lifecycle(enforcer_env):

    import asyncio

    enforcer = enforcer_env["enforcer"]
    enforcer.start()
    assert enforcer.scheduler.running is True

    enforcer.stop()
    await asyncio.sleep(0.02)
    assert enforcer.scheduler.running is False


@pytest.mark.asyncio
async def test_enforcer_respects_unlimited_and_sends_low_vol_and_1day_alerts(enforcer_env):

    from bot.db.store_repository import CustomerRepository
    from bot.panel.types import ClientTraffic

    db_manager = enforcer_env["db_manager"]
    mock_adapter = enforcer_env["mock_adapter"]
    mock_bot = enforcer_env["mock_bot"]
    enforcer = enforcer_env["enforcer"]
    mock_adapter.get_client_traffic.return_value = ClientTraffic(up=0, down=0)

    async with db_manager.session() as session:
        await CustomerRepository(session).upsert_on_start(55501, "cust_alert", "خریدار")
        u_repo = UserRepository(session)

        await u_repo.create_user(
            name="unlim_user",
            section="tunnel",
            sub_id="sub_u1",
            owner_admin_id=enforcer_env["super_admin_id"],
            customer_tg_id=55501,
            total_bytes=0,
            duration_days=30,
            expiry_at=datetime.now(timezone.utc) + timedelta(days=15),
            client_instances=[{"inbound_id": 1, "email": "unlim_user-1", "client_uuid": "uu1"}],
        )

        await u_repo.create_user(
            name="warn_user",
            section="tunnel",
            sub_id="sub_w1",
            owner_admin_id=enforcer_env["super_admin_id"],
            customer_tg_id=55501,
            total_bytes=5 * 1024**3,
            duration_days=30,
            expiry_at=datetime.now(timezone.utc) + timedelta(hours=12),
            client_instances=[{"inbound_id": 1, "email": "warn_user-1", "client_uuid": "uw1"}],
        )

    mock_adapter.list_inbounds.return_value = [
        Inbound(
            id=1,
            port=443,
            protocol="vless",
            client_stats=[
                ClientStat(
                    inbound_id=1, email="unlim_user-1", up=300 * 1024**3, down=0, enable=True
                ),
                ClientStat(
                    inbound_id=1,
                    email="warn_user-1",
                    up=4 * 1024**3,
                    down=512 * 1024**2,
                    enable=True,
                ),
            ],
        )
    ]

    res1 = await enforcer.check_all_users()
    assert res1["depleted"] == 0
    assert res1["alerts_sent"] == 2
    assert mock_bot.send_message.await_count == 2

    res2 = await enforcer.check_all_users()
    assert res2["alerts_sent"] == 0
    assert mock_bot.send_message.await_count == 2


@pytest.mark.asyncio
async def test_enforcer_auto_cleanup_expired_after_config_days(enforcer_env):

    from bot.db.store_repository import ConfigTypeRepository
    from bot.panel.types import ClientTraffic

    db_manager = enforcer_env["db_manager"]
    mock_adapter = enforcer_env["mock_adapter"]
    enforcer = enforcer_env["enforcer"]

    async with db_manager.session() as session:
        ct = await ConfigTypeRepository(session).create("تانل", "tunnel", auto_delete_days=2)
        u_repo = UserRepository(session)
        user = await u_repo.create_user(
            name="old_expired",
            section="tunnel",
            config_type_id=ct.id,
            sub_id="sub_old",
            owner_admin_id=enforcer_env["super_admin_id"],
            total_bytes=10 * 1024**3,
            duration_days=30,
            expiry_at=datetime.now(timezone.utc) - timedelta(days=5),
            client_instances=[{"inbound_id": 1, "email": "old_expired-1", "client_uuid": "uo1"}],
        )
        await u_repo.update_status(
            user.id,
            UserStatus.EXPIRED.value,
            expired_or_depleted_at=datetime.now(timezone.utc) - timedelta(days=3),
        )
        await u_repo.update_tracking_fields(user.id, last_known_used_bytes=7 * 1024**3)

    mock_adapter.get_client_traffic.return_value = ClientTraffic(up=7 * 1024**3, down=0)
    mock_adapter.delete_client.return_value = True

    cleaned = await enforcer.cleanup_expired_users()
    assert cleaned == 1
    mock_adapter.delete_client.assert_awaited_once_with("old_expired-1", keep_traffic=False)

    async with db_manager.session() as session:
        u_deleted = await UserRepository(session).get_by_id(user.id)
        assert u_deleted.status == UserStatus.DELETED.value
        assert u_deleted.final_used_bytes == 7 * 1024**3
