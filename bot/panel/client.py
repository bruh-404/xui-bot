import asyncio
import logging
from typing import Any

import httpx

from bot.panel.adapters.base import BasePanelAdapter
from bot.panel.adapters.v3_10 import V3_10Adapter
from bot.panel.adapters.v3_11 import V3_11Adapter
from bot.panel.exceptions import (
    PanelApiError,
    PanelAuthError,
    PanelUnavailable,
)
from bot.panel.links import decode_subscription

logger = logging.getLogger(__name__)


class PanelClient:
    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        two_factor_code: str = "",
        api_token: str = "",
        timeout: float = 15.0,
        verify_ssl: bool = False,
    ):
        self.base_url = base_url.rstrip("/")
        self.username = username
        self._password = password
        self._two_factor_code = two_factor_code
        self._api_token = api_token
        self.timeout = timeout
        self.verify_ssl = verify_ssl

        self.csrf_token: str | None = None
        self._relogin_lock = asyncio.Lock()
        self.detected_version: str | None = None
        self.is_supported_version: bool = True
        self.adapter: BasePanelAdapter | None = None

        self._client: httpx.AsyncClient | None = None

    def __repr__(self) -> str:
        return f"<PanelClient url={self.base_url} user={self.username} version={self.detected_version}>"

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                verify=self.verify_ssl,
                timeout=self.timeout,
                follow_redirects=True,
            )
        return self._client

    async def close(self) -> None:

        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _resolve_url(self, path: str) -> str:
        if path.startswith("http://") or path.startswith("https://"):
            return path
        if not path.startswith("/"):
            path = "/" + path
        return f"{self.base_url}{path}"

    async def login(self) -> bool:

        client = await self._get_client()
        await self.refresh_csrf_token()
        login_url = self._resolve_url("/login")
        payload = {
            "username": self.username,
            "password": self._password,
            "twoFactorCode": self._two_factor_code,
        }
        headers = {
            "X-Requested-With": "XMLHttpRequest",
            "User-Agent": "Sanaei-Telegram-Bot/1.0",
        }
        if self.csrf_token:
            headers["X-CSRF-Token"] = self.csrf_token

        try:
            resp = await client.post(login_url, json=payload, headers=headers)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.NetworkError) as e:
            logger.error("Failed to connect to panel at %s: %s", self.base_url, e)
            raise PanelUnavailable(f"Cannot connect to panel: {e}") from e
        except httpx.TimeoutException as e:
            logger.error("Timeout while logging in to panel at %s", self.base_url)
            raise PanelUnavailable("Connection timed out while logging into panel") from e

        if resp.status_code != 200:
            logger.warning("Login failed with HTTP status %s", resp.status_code)
            raise PanelAuthError(f"Login failed with status {resp.status_code}")

        try:
            data = resp.json()
        except Exception:
            data = {}

        if not data.get("success"):
            msg = data.get("msg", "Invalid credentials or 2FA code")
            logger.warning("Login rejected by panel: %s", msg)
            raise PanelAuthError(f"Panel login rejected: {msg}")

        await self.refresh_csrf_token()
        logger.info("Successfully logged in to panel at %s", self.base_url)
        return True

    async def refresh_csrf_token(self) -> str | None:

        client = await self._get_client()
        csrf_url = self._resolve_url("/csrf-token")
        try:
            resp = await client.get(
                csrf_url,
                headers={"X-Requested-With": "XMLHttpRequest"},
            )
            if resp.status_code == 200:
                data = resp.json()
                if data.get("success"):
                    self.csrf_token = data.get("obj")
                    return self.csrf_token
        except Exception as e:
            logger.debug("Could not fetch CSRF token: %s", e)
        return None

    async def request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        json_data: Any = None,
        is_retry: bool = False,
    ) -> dict[str, Any]:

        client = await self._get_client()
        url = self._resolve_url(path)

        headers: dict[str, str] = {
            "X-Requested-With": "XMLHttpRequest",
            "User-Agent": "Sanaei-Telegram-Bot/1.0",
        }

        if self._api_token:
            headers["Authorization"] = f"Bearer {self._api_token}"
        elif self.csrf_token and method.upper() in ("POST", "PUT", "DELETE", "PATCH"):
            headers["X-CSRF-Token"] = self.csrf_token

        try:
            resp = await client.request(
                method=method.upper(),
                url=url,
                params=params,
                json=json_data,
                headers=headers,
            )
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.NetworkError) as e:
            raise PanelUnavailable(f"Network error connecting to panel: {e}") from e
        except httpx.TimeoutException as e:
            raise PanelUnavailable(f"Request to {path} timed out") from e

        if (resp.status_code in (401, 403, 404)) and not is_retry and not self._api_token:
            logger.info(
                "Session expired or unauthorized (%s), attempting relogin...", resp.status_code
            )
            async with self._relogin_lock:
                await self.login()

            return await self.request(method, path, params, json_data, is_retry=True)

        if resp.status_code == 401:
            raise PanelAuthError("Unauthorized panel access")

        if resp.status_code >= 400:
            raise PanelApiError(
                f"HTTP {resp.status_code} for {path}",
                status_code=resp.status_code,
                response_text=resp.text,
            )

        try:
            data = resp.json()
        except Exception as e:
            raise PanelApiError(f"Invalid JSON returned from {path}: {resp.text[:200]}") from e

        if not data.get("success", False):
            msg = data.get("msg", "Unknown panel error")
            raise PanelApiError(f"Panel returned failure: {msg}")

        return data

    async def detect_version_and_init_adapter(self) -> BasePanelAdapter:

        status_resp = await self.request("GET", "/panel/api/server/status")
        obj = status_resp.get("obj") or {}
        version_str = str(obj.get("panelVersion", "")).strip()
        self.detected_version = version_str or "unknown"

        logger.info("Detected panel version: %s", self.detected_version)

        if self.detected_version.startswith("3.11"):
            self.adapter = V3_11Adapter(self)
            self.is_supported_version = True
        elif self.detected_version.startswith("3.10"):
            self.adapter = V3_10Adapter(self)
            self.is_supported_version = True
        else:
            logger.warning(
                "Panel version '%s' is not officially verified (expected v3.10.x or v3.11.x). "
                "Defaulting to V3_10 adapter.",
                self.detected_version,
            )
            self.adapter = V3_10Adapter(self)
            self.is_supported_version = False

        return self.adapter

    async def get_adapter(self) -> BasePanelAdapter:

        if self.adapter is not None:
            return self.adapter
        return await self.detect_version_and_init_adapter()

    async def fetch_subscription_links(self, sub_url: str) -> list[str]:

        client = await self._get_client()
        headers = {"User-Agent": "v2rayNG/1.8.5"}
        try:
            resp = await client.get(sub_url, headers=headers)
            if resp.status_code == 200:
                return decode_subscription(resp.content)
            logger.warning(
                "Subscription fetch returned status %s for %s", resp.status_code, sub_url
            )
        except Exception as e:
            logger.warning("Error fetching subscription from %s: %s", sub_url, e)
        return []

    async def download_bytes(self, path: str, is_retry: bool = False) -> bytes:
        client = await self._get_client()
        url = self._resolve_url(path)
        headers: dict[str, str] = {
            "X-Requested-With": "XMLHttpRequest",
            "User-Agent": "Sanaei-Telegram-Bot/1.0",
        }
        if self._api_token:
            headers["Authorization"] = f"Bearer {self._api_token}"

        try:
            resp = await client.get(url, headers=headers)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.NetworkError) as e:
            raise PanelUnavailable(f"Network error downloading {path}: {e}") from e
        except httpx.TimeoutException as e:
            raise PanelUnavailable(f"Timeout downloading {path}") from e

        if (resp.status_code in (401, 403, 404)) and not is_retry and not self._api_token:
            async with self._relogin_lock:
                await self.login()
            return await self.download_bytes(path, is_retry=True)

        if resp.status_code >= 400:
            raise PanelApiError(
                f"HTTP {resp.status_code} for {path}",
                status_code=resp.status_code,
                response_text=resp.text[:200],
            )
        return bytes(resp.content)

    async def upload_file(
        self,
        path: str,
        field_name: str,
        filename: str,
        content: bytes,
        is_retry: bool = False,
    ) -> dict[str, Any]:
        client = await self._get_client()
        url = self._resolve_url(path)
        headers: dict[str, str] = {
            "X-Requested-With": "XMLHttpRequest",
            "User-Agent": "Sanaei-Telegram-Bot/1.0",
        }
        if self._api_token:
            headers["Authorization"] = f"Bearer {self._api_token}"
        elif self.csrf_token:
            headers["X-CSRF-Token"] = self.csrf_token

        files = {field_name: (filename, content, "application/octet-stream")}
        try:
            resp = await client.post(url, files=files, headers=headers)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.NetworkError) as e:
            raise PanelUnavailable(f"Network error uploading {path}: {e}") from e
        except httpx.TimeoutException as e:
            raise PanelUnavailable(f"Timeout uploading {path}") from e

        if (resp.status_code in (401, 403, 404)) and not is_retry and not self._api_token:
            async with self._relogin_lock:
                await self.login()
            return await self.upload_file(path, field_name, filename, content, is_retry=True)

        if resp.status_code >= 400:
            raise PanelApiError(
                f"HTTP {resp.status_code} for {path}",
                status_code=resp.status_code,
                response_text=resp.text[:200],
            )
        try:
            data = resp.json()
        except Exception:
            return {"success": resp.status_code == 200}
        if not data.get("success", False):
            raise PanelApiError(f"Panel upload failed: {data.get('msg', 'unknown')}")
        return data
