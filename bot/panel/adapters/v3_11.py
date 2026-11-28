import logging

from bot.panel.adapters.v3_10 import V3_10Adapter
from bot.panel.exceptions import PanelApiError

logger = logging.getLogger(__name__)


class V3_11Adapter(V3_10Adapter):
    @property
    def version_name(self) -> str:
        return "3.11.x"

    async def get_clients_by_sub_id(self, sub_id: str) -> list[dict]:

        try:
            resp = await self.client.request("GET", f"/panel/api/clients/get/subId/{sub_id}")
            obj = resp.get("obj")
            if isinstance(obj, list):
                return obj
            return []
        except PanelApiError as e:
            if e.status_code == 404:
                return []
            raise

    async def get_client_links(self, email: str) -> list[str]:

        try:
            resp = await self.client.request("GET", f"/panel/api/clients/links/{email}")
            obj = resp.get("obj")
            if isinstance(obj, list):
                return [str(item) for item in obj if item]
            return []
        except PanelApiError as e:
            if e.status_code == 404:
                return []
            raise

    async def get_online_clients(self) -> list[str]:

        try:
            resp = await self.client.request("POST", "/panel/api/clients/onlines")
            obj = resp.get("obj")
            if isinstance(obj, list):
                return [str(email) for email in obj if email]
            return []
        except PanelApiError:
            return []
