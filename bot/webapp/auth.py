import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl


def verify_telegram_init_data(
    init_data: str, bot_token: str, max_age_seconds: int = 86400
) -> dict | None:
    if not init_data or not bot_token:
        return None
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    except Exception:
        return None
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        return None

    auth_date_raw = pairs.get("auth_date")
    if auth_date_raw and str(auth_date_raw).isdigit():
        if (time.time() - int(auth_date_raw)) > max_age_seconds:
            return None

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    computed = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(computed.lower(), received_hash.lower()):
        return None

    user_raw = pairs.get("user")
    if not user_raw:
        return None
    try:
        user_obj = json.loads(user_raw)
    except Exception:
        return None
    if not isinstance(user_obj, dict) or not user_obj.get("id"):
        return None
    return {
        "telegram_id": int(user_obj["id"]),
        "username": user_obj.get("username"),
        "first_name": user_obj.get("first_name") or "",
        "last_name": user_obj.get("last_name") or "",
        "language_code": user_obj.get("language_code"),
    }
