import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ClientData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(description="UUID or password of the client")
    email: str = Field(description="Unique email/identifier in inbound")
    total_gb: int = Field(default=0, alias="totalGB", description="Traffic quota in bytes")
    expiry_time: int = Field(default=0, alias="expiryTime", description="Expiry epoch in ms")
    enable: bool = Field(default=True, description="Client enabled state")
    sub_id: str = Field(default="", alias="subId", description="Shared subscription identifier")
    flow: str = Field(default="", description="Flow control (e.g. xtls-rprx-vision)")
    limit_ip: int = Field(default=0, alias="limitIp", description="Max concurrent IPs")
    limit_hwid: int = Field(
        default=0, alias="limitHwid", description="Max devices by HWID (v3.11+)"
    )
    tg_id: int | str = Field(default=0, alias="tgId", description="Telegram ID for panel alerts")
    comment: str = Field(default="", description="Optional client note")


class ClientStat(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int | None = None
    inbound_id: int | None = Field(default=None, alias="inboundId")
    enable: bool = True
    email: str
    up: int = 0
    down: int = 0
    expiry_time: int = Field(default=0, alias="expiryTime")
    total: int = 0
    reset: int = 0


class Inbound(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    up: int = 0
    down: int = 0
    total: int = 0
    remark: str = ""
    enable: bool = True
    expiry_time: int = Field(default=0, alias="expiryTime")
    port: int
    protocol: str
    settings: str = "{}"
    stream_settings: str = Field(default="{}", alias="streamSettings")
    tag: str = ""
    client_stats: list[ClientStat] = Field(default_factory=list, alias="clientStats")

    @field_validator("settings", "stream_settings", mode="before")
    @classmethod
    def _coerce_json_string(cls, value: Any) -> str:
        if isinstance(value, (dict, list)):
            return json.dumps(value)
        if value is None:
            return "{}"
        return str(value)

    @field_validator("client_stats", mode="before")
    @classmethod
    def _coerce_client_stats(cls, value: Any) -> list[Any]:
        if value is None:
            return []
        return value


class ClientTraffic(BaseModel):
    up: int = 0
    down: int = 0
    total: int = 0


class ServerStatus(BaseModel):
    panel_version: str = "unknown"
    xray_version: str = "unknown"
    cpu: float = 0.0
    mem_current: int = 0
    mem_total: int = 0
    uptime: int = 0


class PanelSettings(BaseModel):
    sub_uri: str = ""
    sub_path: str = "/sub/"
    sub_port: int = 0
    sub_domain: str = ""
    sub_title: str = ""
    web_base_path: str = ""
