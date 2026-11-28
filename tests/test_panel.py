import base64
import json

import httpx
import pytest

from bot.panel.adapters.v3_10 import V3_10Adapter
from bot.panel.adapters.v3_11 import V3_11Adapter
from bot.panel.client import PanelClient
from bot.panel.exceptions import PanelAuthError
from bot.panel.links import decode_subscription, generate_client_link
from bot.panel.types import ClientData, Inbound


@pytest.fixture
def sample_client_data():
    return ClientData(
        id="a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
        email="testuser-1",
        totalGB=10737418240,
        expiryTime=1735689600000,
        enable=True,
        subId="sub12345678",
    )


@pytest.fixture
def sample_inbound():
    return Inbound(
        id=1,
        up=1000,
        down=2000,
        total=0,
        remark="Germany-VLESS",
        enable=True,
        port=443,
        protocol="vless",
        streamSettings=json.dumps(
            {
                "network": "tcp",
                "security": "reality",
                "realitySettings": {
                    "serverNames": ["yahoo.com"],
                    "publicKey": "pubkey123",
                    "fingerprint": "chrome",
                    "shortIds": ["sid123"],
                },
            }
        ),
    )


class MockPanelHandler:
    def __init__(self, version: str = "3.10.2"):
        self.version = version
        self.is_logged_in = False
        self.csrf_token = "mock-csrf-token-12345"
        self.clients_db = {}
        self.inbounds_db = [
            {
                "id": 1,
                "up": 1000,
                "down": 2000,
                "total": 0,
                "remark": "Test Inbound 1",
                "enable": True,
                "expiryTime": 0,
                "port": 443,
                "protocol": "vless",
                "settings": '{"clients":[]}',
                "streamSettings": '{"network":"tcp","security":"none"}',
                "tag": "inbound-443",
                "clientStats": [
                    {
                        "id": 10,
                        "inboundId": 1,
                        "enable": True,
                        "email": "testuser-1",
                        "up": 500,
                        "down": 1500,
                        "expiryTime": 1735689600000,
                        "total": 10737418240,
                        "reset": 0,
                    }
                ],
            }
        ]

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path

        if path == "/login" and request.method == "POST":
            data = json.loads(request.content)
            if data.get("username") == "admin" and data.get("password") == "correct":
                self.is_logged_in = True
                return httpx.Response(
                    200,
                    json={"success": True, "msg": "Login success"},
                    headers={"Set-Cookie": "3x-ui=mock-session-cookie; Path=/"},
                )
            return httpx.Response(200, json={"success": False, "msg": "Wrong credentials"})

        if path == "/csrf-token" and request.method == "GET":
            return httpx.Response(200, json={"success": True, "obj": self.csrf_token})

        if not self.is_logged_in and not request.headers.get("Authorization"):
            return httpx.Response(401, json={"success": False, "msg": "Unauthorized"})

        if request.method in ("POST", "DELETE") and not request.headers.get("Authorization"):
            if request.headers.get("X-CSRF-Token") != self.csrf_token:
                return httpx.Response(403, json={"success": False, "msg": "Invalid CSRF Token"})

        if path == "/panel/api/server/status":
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "obj": {
                        "panelVersion": self.version,
                        "cpu": 12.5,
                        "mem": {"current": 2048, "total": 8192},
                        "uptime": 123456,
                        "xray": {"state": "running", "version": "1.8.24"},
                    },
                },
            )

        if path in ("/panel/api/setting/all", "/panel/setting/all"):
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "obj": {
                        "subURI": "https://sub.example.com",
                        "subPath": "/sub/",
                        "subPort": 2096,
                        "subDomain": "sub.example.com",
                        "subTitle": "MyPanel",
                        "webBasePath": "",
                    },
                },
            )

        if path == "/panel/api/inbounds/list":
            return httpx.Response(200, json={"success": True, "obj": self.inbounds_db})

        if path == "/panel/api/clients/add" and request.method == "POST":
            data = json.loads(request.content)
            client = data.get("client", {})
            email = client.get("email")
            self.clients_db[email] = client
            return httpx.Response(200, json={"success": True, "msg": "Client added"})

        if path.startswith("/panel/api/clients/update/") and request.method == "POST":
            email = path.split("/")[-1]
            data = json.loads(request.content)
            self.clients_db[email] = data
            return httpx.Response(200, json={"success": True, "msg": "Client updated"})

        if path.startswith("/panel/api/clients/del/") and request.method == "POST":
            email = path.split("/")[-1]
            self.clients_db.pop(email, None)
            return httpx.Response(200, json={"success": True, "msg": "Client deleted"})

        if path.startswith("/panel/api/clients/resetTraffic/") and request.method == "POST":
            return httpx.Response(200, json={"success": True, "msg": "Traffic reset"})

        if path.startswith("/panel/api/clients/traffic/") and request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "obj": {"up": 1000, "down": 2000, "total": 10737418240},
                },
            )

        if path.startswith("/panel/api/clients/subLinks/") and request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "obj": [
                        "vless://uuid@host:443?security=none#Config1",
                        "vmess://base64json#Config2",
                    ],
                },
            )

        if path.startswith("/panel/api/clients/get/subId/") and request.method == "GET":
            sub_id = path.split("/")[-1]
            if self.version.startswith("3.11"):
                return httpx.Response(
                    200,
                    json={
                        "success": True,
                        "obj": [{"email": f"user-{sub_id}", "subId": sub_id}],
                    },
                )
            return httpx.Response(404, json={"success": False, "msg": "Not found"})

        if path.startswith("/panel/api/clients/links/") and request.method == "GET":
            if self.version.startswith("3.11"):
                return httpx.Response(
                    200,
                    json={"success": True, "obj": ["vless://uuid@host:443#Test"]},
                )
            return httpx.Response(404, json={"success": False, "msg": "Not found"})

        if path == "/panel/api/clients/onlines" and request.method == "POST":
            if self.version.startswith("3.11"):
                return httpx.Response(
                    200,
                    json={"success": True, "obj": ["testuser-1"]},
                )
            return httpx.Response(404, json={"success": False, "msg": "Not found"})

        return httpx.Response(404, json={"success": False, "msg": "Route not found"})


@pytest.mark.asyncio
async def test_panel_client_login_success():
    handler = MockPanelHandler("3.10.2")
    transport = httpx.MockTransport(handler.handle)
    client = PanelClient(
        base_url="http://mockpanel.local",
        username="admin",
        password="correct",
    )
    client._client = httpx.AsyncClient(transport=transport)

    assert await client.login() is True
    assert client.csrf_token == "mock-csrf-token-12345"
    await client.close()


@pytest.mark.asyncio
async def test_panel_client_login_bad_credentials():
    handler = MockPanelHandler("3.10.2")
    transport = httpx.MockTransport(handler.handle)
    client = PanelClient(
        base_url="http://mockpanel.local",
        username="admin",
        password="WRONG_PASSWORD",
    )
    client._client = httpx.AsyncClient(transport=transport)

    with pytest.raises(PanelAuthError):
        await client.login()
    await client.close()


@pytest.mark.asyncio
async def test_v3_10_adapter_all_operations(sample_client_data):
    handler = MockPanelHandler("3.10.2")
    transport = httpx.MockTransport(handler.handle)
    client = PanelClient(
        base_url="http://mockpanel.local",
        username="admin",
        password="correct",
    )
    client._client = httpx.AsyncClient(transport=transport)

    await client.login()
    adapter = await client.detect_version_and_init_adapter()

    assert isinstance(adapter, V3_10Adapter)
    assert adapter.version_name == "3.10.x"
    assert client.is_supported_version is True

    status = await adapter.get_server_status()
    assert status.panel_version == "3.10.2"
    assert status.xray_version == "1.8.24"
    assert status.cpu == 12.5

    settings = await adapter.get_all_settings()
    assert settings.sub_uri == "https://sub.example.com"
    assert settings.sub_port == 2096

    inbounds = await adapter.list_inbounds()
    assert len(inbounds) == 1
    assert inbounds[0].id == 1
    assert inbounds[0].protocol == "vless"
    assert inbounds[0].client_stats[0].email == "testuser-1"

    add_ok = await adapter.add_client(inbound_ids=[1], client=sample_client_data)
    assert add_ok is True
    assert "testuser-1" in handler.clients_db

    sample_client_data.total_gb = 21474836480
    update_ok = await adapter.update_client("testuser-1", sample_client_data)
    assert update_ok is True

    traffic = await adapter.get_client_traffic("testuser-1")
    assert traffic.up == 1000
    assert traffic.down == 2000

    reset_ok = await adapter.reset_client_traffic("testuser-1")
    assert reset_ok is True

    links = await adapter.get_sub_links("sub12345678")
    assert len(links) == 2
    assert links[0].startswith("vless://")

    del_ok = await adapter.delete_client("testuser-1")
    assert del_ok is True
    assert "testuser-1" not in handler.clients_db

    await client.close()


@pytest.mark.asyncio
async def test_v3_11_adapter_all_operations(sample_client_data):
    handler = MockPanelHandler("3.11.0")
    transport = httpx.MockTransport(handler.handle)
    client = PanelClient(
        base_url="http://mockpanel.local",
        username="admin",
        password="correct",
    )
    client._client = httpx.AsyncClient(transport=transport)

    await client.login()
    adapter = await client.detect_version_and_init_adapter()

    assert isinstance(adapter, V3_11Adapter)
    assert adapter.version_name == "3.11.x"
    assert client.is_supported_version is True

    status = await adapter.get_server_status()
    assert status.panel_version == "3.11.0"

    inbounds = await adapter.list_inbounds()
    assert len(inbounds) == 1

    add_ok = await adapter.add_client(inbound_ids=[1], client=sample_client_data)
    assert add_ok is True

    sample_client_data.total_gb = 0
    sample_client_data.limit_ip = 1
    sample_client_data.limit_hwid = 2
    assert await adapter.add_client(inbound_ids=[1], client=sample_client_data) is True
    assert handler.clients_db[sample_client_data.email]["limitHwid"] == 2

    sub_clients = await adapter.get_clients_by_sub_id("sub12345678")
    assert len(sub_clients) == 1
    assert sub_clients[0]["subId"] == "sub12345678"

    links_by_email = await adapter.get_client_links("testuser-1")
    assert links_by_email == ["vless://uuid@host:443#Test"]

    onlines = await adapter.get_online_clients()
    assert onlines == ["testuser-1"]

    await client.close()


@pytest.mark.asyncio
async def test_unsupported_version_warning():
    handler = MockPanelHandler("4.5.0")
    transport = httpx.MockTransport(handler.handle)
    client = PanelClient(
        base_url="http://mockpanel.local",
        username="admin",
        password="correct",
    )
    client._client = httpx.AsyncClient(transport=transport)

    await client.login()
    adapter = await client.detect_version_and_init_adapter()

    assert isinstance(adapter, V3_10Adapter)
    assert client.is_supported_version is False
    assert client.detected_version == "4.5.0"

    await client.close()


@pytest.mark.asyncio
async def test_relogin_on_session_expiration(sample_client_data):
    handler = MockPanelHandler("3.10.2")
    transport = httpx.MockTransport(handler.handle)
    client = PanelClient(
        base_url="http://mockpanel.local",
        username="admin",
        password="correct",
    )
    client._client = httpx.AsyncClient(transport=transport)

    await client.login()
    adapter = await client.detect_version_and_init_adapter()

    handler.is_logged_in = False

    inbounds = await adapter.list_inbounds()
    assert len(inbounds) == 1
    assert handler.is_logged_in is True

    await client.close()


def test_decode_subscription():

    raw_plain = "vless://abc@host:443?type=tcp\nvmess://xyz@host:443"
    assert decode_subscription(raw_plain) == [
        "vless://abc@host:443?type=tcp",
        "vmess://xyz@host:443",
    ]

    encoded = base64.b64encode(raw_plain.encode("utf-8")).decode("utf-8")
    assert decode_subscription(encoded) == [
        "vless://abc@host:443?type=tcp",
        "vmess://xyz@host:443",
    ]

    assert decode_subscription("") == []


def test_generate_client_link(sample_inbound, sample_client_data):

    link = generate_client_link(
        inbound=sample_inbound,
        client=sample_client_data,
        host="node1.server.com",
    )
    assert link is not None
    assert link.startswith("vless://a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d@node1.server.com:443")
    assert "security=reality" in link
    assert "pbk=pubkey123" in link
    assert "sni=yahoo.com" in link


@pytest.mark.asyncio
async def test_login_sends_csrf_token_and_inbound_accepts_dict_settings():
    csrf_seen_on_login: list[str] = []

    def strict_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/csrf-token":
            return httpx.Response(200, json={"success": True, "obj": "pre-login-csrf"})
        if request.url.path == "/login":
            csrf_header = request.headers.get("X-CSRF-Token", "")
            csrf_seen_on_login.append(csrf_header)
            if csrf_header != "pre-login-csrf":
                return httpx.Response(403, json={"success": False, "msg": "Missing CSRF"})
            return httpx.Response(200, json={"success": True, "msg": "OK"})
        return httpx.Response(404)

    client = PanelClient(
        base_url="http://mockpanel.local",
        username="admin",
        password="secret",
    )
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(strict_handler))
    assert await client.login() is True
    assert csrf_seen_on_login == ["pre-login-csrf"]
    await client.close()

    ib = Inbound.model_validate(
        {
            "id": 2,
            "port": 443,
            "protocol": "vless",
            "settings": {"clients": [{"id": "u1", "email": "e1"}]},
            "streamSettings": {"network": "tcp", "security": "tls"},
            "clientStats": None,
        }
    )
    assert json.loads(ib.settings)["clients"][0]["email"] == "e1"
    assert json.loads(ib.stream_settings)["security"] == "tls"
    assert ib.client_stats == []
