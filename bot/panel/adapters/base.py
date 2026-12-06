from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from bot.panel.types import ClientData, ClientTraffic, Inbound, PanelSettings, ServerStatus

if TYPE_CHECKING:
    from bot.panel.client import PanelClient


class BasePanelAdapter(ABC):
    def __init__(self, client: "PanelClient"):
        self.client = client

    @property
    @abstractmethod
    def version_name(self) -> str:
        pass

    @abstractmethod
    async def list_inbounds(self) -> list[Inbound]:
        pass

    @abstractmethod
    async def add_client(self, inbound_ids: list[int], client: ClientData) -> bool:
        pass

    @abstractmethod
    async def update_client(
        self,
        email: str,
        client: ClientData,
        inbound_ids: list[int] | None = None,
    ) -> bool:
        pass

    @abstractmethod
    async def delete_client(self, email: str, keep_traffic: bool = False) -> bool:
        pass

    @abstractmethod
    async def reset_client_traffic(self, email: str) -> bool:
        pass

    @abstractmethod
    async def get_client_traffic(self, email: str) -> ClientTraffic:
        pass

    @abstractmethod
    async def get_sub_links(self, sub_id: str) -> list[str]:
        pass

    @abstractmethod
    async def get_server_status(self) -> ServerStatus:
        pass

    @abstractmethod
    async def get_all_settings(self) -> PanelSettings:
        pass

    async def download_db_backup(self) -> bytes:
        raise NotImplementedError

    async def import_db_backup(self, db_bytes: bytes) -> bool:
        raise NotImplementedError
