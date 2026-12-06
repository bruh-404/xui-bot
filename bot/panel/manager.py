import logging

from bot.db.session import DatabaseManager
from bot.db.store_repository import PanelServerRepository
from bot.panel.adapters.base import BasePanelAdapter
from bot.panel.client import PanelClient
from bot.panel.regions import detect_region_for_url

logger = logging.getLogger(__name__)


class PanelManager:
    def __init__(
        self,
        db_manager: DatabaseManager,
        default_client: PanelClient,
        default_custom_sub_url: str = "",
    ):
        self.db_manager = db_manager
        self.default_client = default_client
        self.default_custom_sub_url = default_custom_sub_url
        self._clients: dict[int, PanelClient] = {}
        self._default_panel_id: int | None = None

    async def ensure_default_panel(self, settings) -> int:
        async with self.db_manager.session() as session:
            repo = PanelServerRepository(session)
            panels = await repo.list_all(active_only=False)
            if panels:
                default_p = next((p for p in panels if p.is_default), panels[0])
                self._default_panel_id = default_p.id
                return default_p.id

            cc, flag, cname = await detect_region_for_url(settings.panel_url)
            panel = await repo.create(
                name="پنل اصلی",
                base_url=settings.panel_url,
                username=settings.panel_username,
                password=settings.panel_password,
                two_factor_code=settings.panel_login_secret,
                api_token=settings.panel_api_token,
                verify_ssl=settings.panel_verify_ssl,
                timeout=float(settings.panel_timeout),
                region_code=cc,
                region_flag=flag,
                region_name=cname,
                custom_sub_url=settings.custom_sub_url,
                is_default=True,
            )
            self._default_panel_id = panel.id
            logger.info("Seeded default panel server #%s (%s %s)", panel.id, flag, cname)
            return panel.id

    async def get_client(self, panel_id: int | None = None) -> PanelClient:
        if panel_id is None or (
            self._default_panel_id is not None and panel_id == self._default_panel_id
        ):
            return self.default_client

        if panel_id in self._clients:
            return self._clients[panel_id]

        async with self.db_manager.session() as session:
            panel = await PanelServerRepository(session).get_by_id(panel_id)

        if not panel:
            return self.default_client
        if panel.is_default:
            self._default_panel_id = panel.id
            return self.default_client

        client = PanelClient(
            base_url=panel.base_url,
            username=panel.username,
            password=panel.password,
            two_factor_code=panel.two_factor_code,
            api_token=panel.api_token,
            verify_ssl=panel.verify_ssl,
            timeout=panel.timeout,
        )
        self._clients[panel.id] = client
        return client

    async def get_adapter(self, panel_id: int | None = None) -> BasePanelAdapter:
        client = await self.get_client(panel_id)
        if client.adapter:
            return client.adapter
        return await client.detect_version_and_init_adapter()

    async def get_custom_sub_url(self, panel_id: int | None = None) -> str:
        if panel_id is None:
            return self.default_custom_sub_url
        async with self.db_manager.session() as session:
            panel = await PanelServerRepository(session).get_by_id(panel_id)
        if panel and panel.custom_sub_url:
            return panel.custom_sub_url
        return self.default_custom_sub_url

    async def invalidate(self, panel_id: int) -> None:
        client = self._clients.pop(panel_id, None)
        if client:
            await client.close()

    async def close_all(self) -> None:
        for client in list(self._clients.values()):
            await client.close()
        self._clients.clear()
        await self.default_client.close()
