import os
from unittest.mock import AsyncMock, patch

import pytest

from bot.panel.exceptions import PanelAuthError
from bot.panel.types import Inbound
from scripts.preflight import run_preflight


def test_systemd_service_file_structure():

    service_path = os.path.join(os.path.dirname(__file__), "..", "xui-bot.service")
    assert os.path.exists(service_path)

    with open(service_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "[Unit]" in content
    assert "[Service]" in content
    assert "[Install]" in content
    assert "WorkingDirectory=/opt/xui-bot" in content
    assert "ExecStart=/opt/xui-bot/.venv/bin/python -m bot.main" in content
    assert "EnvironmentFile=/opt/xui-bot/.env" in content
    assert "Restart=always" in content
    assert "NoNewPrivileges=true" in content


def test_install_script_structure():

    install_path = os.path.join(os.path.dirname(__file__), "..", "install.sh")
    assert os.path.exists(install_path)

    with open(install_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "#!/usr/bin/env bash" in content
    assert "cmd_install" in content
    assert "cmd_update" in content
    assert "cmd_reconfigure" in content
    assert "cmd_status" in content
    assert "cmd_uninstall" in content
    assert "preflight.py" in content
    assert "chmod 600" in content


@pytest.mark.asyncio
async def test_preflight_success():

    with patch("scripts.preflight.PanelClient") as mock_client_cls:
        mock_instance = AsyncMock()
        mock_instance.login.return_value = True
        mock_instance.detected_version = "v3.11.0"
        mock_instance.is_supported_version = True

        mock_adapter = AsyncMock()
        mock_adapter.list_inbounds.return_value = [Inbound(id=1, port=443, protocol="vless")]
        mock_instance.detect_version_and_init_adapter.return_value = mock_adapter

        mock_client_cls.return_value = mock_instance

        code = await run_preflight(
            url="http://panel.test",
            username="admin",
            password="pass",
        )
        assert code == 0


@pytest.mark.asyncio
async def test_preflight_auth_failure():

    with patch("scripts.preflight.PanelClient") as mock_client_cls:
        mock_instance = AsyncMock()
        mock_instance.login.side_effect = PanelAuthError("Invalid username or password")
        mock_client_cls.return_value = mock_instance

        code = await run_preflight(
            url="http://panel.test",
            username="admin",
            password="bad",
        )
        assert code == 1


@pytest.mark.asyncio
async def test_preflight_unsupported_version():

    with patch("scripts.preflight.PanelClient") as mock_client_cls:
        mock_instance = AsyncMock()
        mock_instance.login.return_value = True
        mock_instance.detected_version = "v3.8.0"
        mock_instance.is_supported_version = False

        mock_adapter = AsyncMock()
        mock_adapter.list_inbounds.return_value = []
        mock_instance.detect_version_and_init_adapter.return_value = mock_adapter

        mock_client_cls.return_value = mock_instance

        code = await run_preflight(
            url="http://panel.test",
            username="admin",
            password="pass",
        )
        assert code == 2
