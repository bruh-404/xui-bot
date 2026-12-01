import argparse
import asyncio
import os
import sys

try:
    from bot.panel.client import PanelClient
    from bot.panel.exceptions import PanelAuthError, PanelUnavailable
except ModuleNotFoundError:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from bot.panel.client import PanelClient
    from bot.panel.exceptions import PanelAuthError, PanelUnavailable


async def run_preflight(
    url: str,
    username: str,
    password: str,
    secret: str = "",
    api_token: str = "",
    verify_ssl: bool = False,
) -> int:
    client = PanelClient(
        base_url=url,
        username=username,
        password=password,
        two_factor_code=secret,
        api_token=api_token,
        verify_ssl=verify_ssl,
        timeout=10.0,
    )

    try:
        if api_token:
            logged_in = True
        else:
            logged_in = await client.login()
        if not logged_in:
            print("ERROR: Panel authentication failed. Invalid username or password.")
            return 1
    except PanelAuthError as e:
        print(f"ERROR: Authentication error: {e}")
        return 1
    except PanelUnavailable as e:
        print(f"ERROR: Cannot connect to panel: {e}")
        return 1
    except Exception as e:
        print(f"ERROR: Connection failed: {e}")
        return 1

    try:
        adapter = await client.detect_version_and_init_adapter()
        inbounds = await adapter.list_inbounds()
        version = client.detected_version or "unknown"
        supported = client.is_supported_version

        if supported:
            print(f"OK: Successfully connected to 3x-ui {version}. Found {len(inbounds)} inbounds.")
            return 0
        else:
            print(
                f"WARN: Panel version {version} is not officially tested (expected v3.10.x or v3.11.x). "
                f"Found {len(inbounds)} inbounds."
            )
            return 2
    except Exception as e:
        print(f"ERROR: Failed reading panel data: {e}")
        return 1
    finally:
        await client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify 3x-ui panel connectivity.")
    parser.add_argument("--url", required=True, help="Panel base URL")
    parser.add_argument("--user", required=True, help="Panel username")
    parser.add_argument("--password", required=True, help="Panel password")
    parser.add_argument("--secret", default="", help="2FA secret token if any")
    parser.add_argument("--api-token", default="", help="Bearer API token if using token auth")
    parser.add_argument("--verify-ssl", action="store_true", help="Verify TLS certificate")

    args = parser.parse_args()
    code = asyncio.run(
        run_preflight(
            url=args.url,
            username=args.user,
            password=args.password,
            secret=args.secret,
            api_token=args.api_token,
            verify_ssl=args.verify_ssl,
        )
    )
    sys.exit(code)


if __name__ == "__main__":
    main()
