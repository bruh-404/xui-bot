import logging
from typing import Any

from bot.panel.adapters.base import BasePanelAdapter
from bot.panel.exceptions import PanelApiError
from bot.panel.types import ClientData, ClientTraffic, Inbound, PanelSettings, ServerStatus

logger = logging.getLogger(__name__)


class V3_10Adapter(BasePanelAdapter):
    @property
    def version_name(self) -> str:
        return "3.10.x"

    async def list_inbounds(self) -> list[Inbound]:
        resp = await self.client.request("GET", "/panel/api/inbounds/list")
        obj = resp.get("obj") or []
        inbounds: list[Inbound] = []
        for item in obj:
            inbounds.append(Inbound.model_validate(item))
        return inbounds

    async def add_client(self, inbound_ids: list[int], client: ClientData) -> bool:
        payload = {
            "client": client.model_dump(by_alias=True, exclude_none=True),
            "inboundIds": inbound_ids,
        }
        resp = await self.client.request("POST", "/panel/api/clients/add", json_data=payload)
        return bool(resp.get("success"))

    async def update_client(
        self,
        email: str,
        client: ClientData,
        inbound_ids: list[int] | None = None,
    ) -> bool:
        params: dict[str, Any] = {}
        if inbound_ids:
            params["inboundIds"] = ",".join(str(i) for i in inbound_ids)

        payload = client.model_dump(by_alias=True, exclude_none=True)
        resp = await self.client.request(
            "POST",
            f"/panel/api/clients/update/{email}",
            params=params,
            json_data=payload,
        )
        return bool(resp.get("success"))

    async def delete_client(self, email: str, keep_traffic: bool = False) -> bool:
        params = {"keepTraffic": "1" if keep_traffic else "0"}
        resp = await self.client.request(
            "POST",
            f"/panel/api/clients/del/{email}",
            params=params,
        )
        return bool(resp.get("success"))

    async def reset_client_traffic(self, email: str) -> bool:
        resp = await self.client.request(
            "POST",
            f"/panel/api/clients/resetTraffic/{email}",
        )
        return bool(resp.get("success"))

    async def get_client_traffic(self, email: str) -> ClientTraffic:
        resp = await self.client.request(
            "GET",
            f"/panel/api/clients/traffic/{email}",
        )
        obj = resp.get("obj") or {}
        return ClientTraffic(
            up=obj.get("up", 0),
            down=obj.get("down", 0),
            total=obj.get("total", 0),
        )

    async def get_sub_links(self, sub_id: str) -> list[str]:
        resp = await self.client.request(
            "GET",
            f"/panel/api/clients/subLinks/{sub_id}",
        )
        obj = resp.get("obj")
        if isinstance(obj, list):
            return [str(link) for link in obj if link]
        return []

    async def get_server_status(self) -> ServerStatus:
        resp = await self.client.request("GET", "/panel/api/server/status")
        obj = resp.get("obj") or {}
        xray_info = obj.get("xray") or {}
        mem_info = obj.get("mem") or {}

        return ServerStatus(
            panel_version=str(obj.get("panelVersion", "unknown")),
            xray_version=str(xray_info.get("version", "unknown")),
            cpu=float(obj.get("cpu", 0.0)),
            mem_current=int(mem_info.get("current", 0)),
            mem_total=int(mem_info.get("total", 0)),
            uptime=int(obj.get("uptime", 0)),
        )

    async def get_all_settings(self) -> PanelSettings:

        try:
            resp = await self.client.request("POST", "/panel/api/setting/all")
        except PanelApiError as e:
            if e.status_code == 404:
                resp = await self.client.request("POST", "/panel/setting/all")
            else:
                raise

        obj = resp.get("obj") or {}
        return PanelSettings(
            sub_uri=str(obj.get("subURI", "")),
            sub_path=str(obj.get("subPath", "/sub/")),
            sub_port=int(obj.get("subPort", 0) or 0),
            sub_domain=str(obj.get("subDomain", "")),
            sub_title=str(obj.get("subTitle", "")),
            web_base_path=str(obj.get("webBasePath", "")),
        )

    async def download_db_backup(self) -> bytes:
        try:
            return await self.client.download_bytes("/panel/api/server/getDb")
        except PanelApiError as e:
            if e.status_code == 404:
                return await self.client.download_bytes("/server/getDb")
            raise

    async def import_db_backup(self, db_bytes: bytes) -> bool:
        try:
            resp = await self.client.upload_file(
                "/panel/api/server/importdb", "db", "x-ui.db", db_bytes
            )
            return bool(resp.get("success", True))
        except PanelApiError as e:
            if e.status_code == 404:
                resp = await self.client.upload_file("/server/importdb", "db", "x-ui.db", db_bytes)
                return bool(resp.get("success", True))
            raise
