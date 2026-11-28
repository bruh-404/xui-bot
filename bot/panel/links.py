import base64
import json
import logging
from urllib.parse import quote, urlencode

from bot.panel.types import ClientData, Inbound

logger = logging.getLogger(__name__)


def decode_subscription(content: str | bytes) -> list[str]:

    if isinstance(content, bytes):
        raw_text = content.decode("utf-8", errors="ignore").strip()
    else:
        raw_text = content.strip()

    if not raw_text:
        return []

    if raw_text.startswith(("vless://", "vmess://", "trojan://", "ss://", "hysteria://")):
        return [line.strip() for line in raw_text.splitlines() if line.strip()]

    padded = raw_text + "=" * (-len(raw_text) % 4)
    try:
        decoded_bytes = base64.b64decode(padded)
        decoded_text = decoded_bytes.decode("utf-8", errors="ignore").strip()
        lines = [line.strip() for line in decoded_text.splitlines() if line.strip()]
        if lines:
            return lines
    except Exception as e:
        logger.debug("Failed base64 decoding subscription content: %s", e)

    try:
        decoded_bytes = base64.urlsafe_b64decode(padded)
        decoded_text = decoded_bytes.decode("utf-8", errors="ignore").strip()
        lines = [line.strip() for line in decoded_text.splitlines() if line.strip()]
        if lines:
            return lines
    except Exception as e:
        logger.debug("Failed urlsafe base64 decoding subscription content: %s", e)

    return []


def generate_client_link(
    inbound: Inbound,
    client: ClientData,
    host: str,
    remark_override: str | None = None,
) -> str | None:

    try:
        proto = inbound.protocol.lower()
        remark = remark_override or f"{inbound.remark}-{client.email}"
        port = inbound.port

        stream_settings = {}
        if inbound.stream_settings:
            try:
                stream_settings = json.loads(inbound.stream_settings)
            except Exception:
                pass

        network = stream_settings.get("network", "tcp")
        security = stream_settings.get("security", "none")

        if proto == "vless":
            params: dict[str, str] = {
                "type": network,
                "security": security,
            }
            if client.flow:
                params["flow"] = client.flow

            if security == "reality":
                reality = stream_settings.get("realitySettings", {})
                if reality.get("serverNames"):
                    params["sni"] = reality["serverNames"][0]
                if reality.get("publicKey"):
                    params["pbk"] = reality["publicKey"]
                if reality.get("fingerprint"):
                    params["fp"] = reality["fingerprint"]
                if reality.get("shortIds"):
                    params["sid"] = reality["shortIds"][0]
                if reality.get("spiderX"):
                    params["spx"] = reality["spiderX"]
            elif security == "tls":
                tls = stream_settings.get("tlsSettings", {})
                if tls.get("serverName"):
                    params["sni"] = tls["serverName"]
                if tls.get("alpn"):
                    params["alpn"] = ",".join(tls["alpn"])
                if tls.get("fingerprint"):
                    params["fp"] = tls["fingerprint"]

            if network == "ws":
                ws = stream_settings.get("wsSettings", {})
                if ws.get("path"):
                    params["path"] = ws["path"]
                if ws.get("headers", {}).get("Host"):
                    params["host"] = ws["headers"]["Host"]
            elif network == "grpc":
                grpc = stream_settings.get("grpcSettings", {})
                if grpc.get("serviceName"):
                    params["serviceName"] = grpc["serviceName"]

            query = urlencode(params)
            return f"vless://{client.id}@{host}:{port}?{query}#{quote(remark)}"

        elif proto == "vmess":
            vmess_obj = {
                "v": "2",
                "ps": remark,
                "add": host,
                "port": str(port),
                "id": client.id,
                "aid": "0",
                "scy": "auto",
                "net": network,
                "type": "none",
                "host": "",
                "path": "",
                "tls": security if security == "tls" else "",
                "sni": "",
                "alpn": "",
            }
            if security == "tls":
                tls = stream_settings.get("tlsSettings", {})
                vmess_obj["sni"] = tls.get("serverName", "")
                if tls.get("alpn"):
                    vmess_obj["alpn"] = ",".join(tls["alpn"])
            if network == "ws":
                ws = stream_settings.get("wsSettings", {})
                vmess_obj["path"] = ws.get("path", "")
                vmess_obj["host"] = ws.get("headers", {}).get("Host", "")

            encoded = base64.b64encode(json.dumps(vmess_obj).encode("utf-8")).decode("utf-8")
            return f"vmess://{encoded}"

        elif proto == "trojan":
            params = {
                "type": network,
                "security": security,
            }
            if security == "tls":
                tls = stream_settings.get("tlsSettings", {})
                if tls.get("serverName"):
                    params["sni"] = tls["serverName"]
                if tls.get("alpn"):
                    params["alpn"] = ",".join(tls["alpn"])
            if network == "ws":
                ws = stream_settings.get("wsSettings", {})
                if ws.get("path"):
                    params["path"] = ws["path"]
                if ws.get("headers", {}).get("Host"):
                    params["host"] = ws["headers"]["Host"]

            query = urlencode(params)
            password = client.id or getattr(client, "password", "")
            return f"trojan://{password}@{host}:{port}?{query}#{quote(remark)}"

        elif proto == "shadowsocks":
            inbound_settings = {}
            if inbound.settings:
                try:
                    inbound_settings = json.loads(inbound.settings)
                except Exception:
                    pass
            method = inbound_settings.get("method", "aes-256-gcm")
            password = client.id or inbound_settings.get("password", "")
            user_info = f"{method}:{password}"
            encoded = base64.b64encode(user_info.encode("utf-8")).decode("utf-8")
            return f"ss://{encoded}@{host}:{port}#{quote(remark)}"

        return None
    except Exception as e:
        logger.warning("Error generating fallback link for client %s: %s", client.email, e)
        return None
