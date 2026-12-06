import datetime
import os
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

INSTALL_DIR = Path(os.environ.get("XUI_BOT_DIR", "/opt/xui-bot"))
ENV_PATH = INSTALL_DIR / ".env"
SERVICE_NAME = "xui-bot.service"
NGINX_SITE = Path("/etc/nginx/sites-available/xui-bot")
NGINX_ENABLED = Path("/etc/nginx/sites-enabled/xui-bot")

C_RESET = "\033[0m"
C_BOLD = "\033[1m"
C_DIM = "\033[2m"
C_CYAN = "\033[36m"
C_BLUE = "\033[34m"
C_GREEN = "\033[32m"
C_YELLOW = "\033[33m"
C_RED = "\033[31m"
C_MAGENTA = "\033[35m"


def _run(cmd: list[str], capture: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, text=True, capture_output=capture, check=False)


def read_env_map(path: Path = ENV_PATH) -> dict[str, str]:
    data: dict[str, str] = {}
    if not path.exists():
        return data
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or "=" not in line:
            continue
        k, v = line.split("=", 1)
        data[k.strip()] = v.strip()
    return data


def update_env_values(updates: dict[str, str], path: Path = ENV_PATH) -> None:
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines() if path.exists() else []
    remaining = dict(updates)
    new_lines: list[str] = []
    for raw in lines:
        if "=" in raw and not raw.strip().startswith("#"):
            k = raw.split("=", 1)[0].strip()
            if k in remaining:
                new_lines.append(f"{k}={remaining.pop(k)}")
                continue
        new_lines.append(raw)
    for k, v in remaining.items():
        new_lines.append(f"{k}={v}")
    path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass


def is_port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) != 0


def detect_cert_paths(domain: str) -> tuple[Path | None, Path | None]:
    if not domain:
        return None, None
    candidates = [
        (Path(f"/root/cert/{domain}.fullchain.cer"), Path(f"/root/cert/{domain}.key")),
        (
            Path(f"/root/.acme.sh/{domain}_ecc/fullchain.cer"),
            Path(f"/root/.acme.sh/{domain}_ecc/{domain}.key"),
        ),
        (
            Path(f"/etc/letsencrypt/live/{domain}/fullchain.pem"),
            Path(f"/etc/letsencrypt/live/{domain}/privkey.pem"),
        ),
    ]
    for cert_p, key_p in candidates:
        if cert_p.exists() and key_p.exists():
            return cert_p, key_p
    return None, None


def get_ssl_expiry_days(cert_path: Path | None) -> int | None:
    if not cert_path or not cert_path.exists():
        return None
    res = _run(["openssl", "x509", "-enddate", "-noout", "-in", str(cert_path)])
    if res.returncode != 0:
        return None
    m = re.search(r"notAfter=(.+)", res.stdout)
    if not m:
        return None
    try:
        dt = datetime.datetime.strptime(m.group(1).strip(), "%b %d %H:%M:%S %Y %Z").replace(
            tzinfo=datetime.timezone.utc
        )
        return max(0, (dt - datetime.datetime.now(datetime.timezone.utc)).days)
    except Exception:
        return None


def get_service_metrics() -> dict:
    active_res = _run(["systemctl", "is-active", SERVICE_NAME])
    is_active = active_res.stdout.strip() == "active"
    head_res = _run(["git", "-C", str(INSTALL_DIR), "rev-parse", "--short", "HEAD"])
    commit = head_res.stdout.strip() or "unknown"
    env = read_env_map()
    domain = env.get("WEBAPP_DOMAIN", "")
    webapp_url = env.get("WEBAPP_URL", "")
    webapp_port = env.get("WEBAPP_PORT", "8787")
    cert_p, _ = detect_cert_paths(domain)
    ssl_days = get_ssl_expiry_days(cert_p)
    return {
        "is_active": is_active,
        "status_raw": active_res.stdout.strip() or "unknown",
        "commit": commit,
        "domain": domain or "Not configured",
        "webapp_url": webapp_url or "Not configured",
        "webapp_port": webapp_port,
        "ssl_ok": cert_p is not None,
        "ssl_days": ssl_days,
    }


def render_banner() -> None:
    m = get_service_metrics()
    st_badge = (
        f"{C_GREEN}{C_BOLD}● ACTIVE{C_RESET}"
        if m["is_active"]
        else f"{C_RED}{C_BOLD}● {m['status_raw'].upper()}{C_RESET}"
    )
    if m["ssl_ok"]:
        days_s = f" ({m['ssl_days']}d left)" if m["ssl_days"] is not None else ""
        ssl_badge = f"{C_GREEN}🔒 VALID{days_s}{C_RESET}"
    else:
        ssl_badge = f"{C_YELLOW}🔓 NOT ISSUED{C_RESET}"

    print(
        f"\n{C_CYAN}{C_BOLD}╭──────────────────────────────────────────────────────────╮{C_RESET}"
    )
    print(f"{C_CYAN}{C_BOLD}│       ⚡ xui-bot  •  VPN Store & Mini App Manager        │{C_RESET}")
    print(f"{C_CYAN}{C_BOLD}├──────────────────────────────────────────────────────────┤{C_RESET}")
    print(f"│  Service : {st_badge:<30}  Git : {C_MAGENTA}{m['commit']}{C_RESET}")
    print(f"│  Domain  : {C_BOLD}{m['domain']}{C_RESET}")
    print(f"│  Web App : {C_BLUE}{m['webapp_url']}{C_RESET}")
    print(f"│  SSL/TLS : {ssl_badge}")
    print(f"{C_CYAN}{C_BOLD}╰──────────────────────────────────────────────────────────╯{C_RESET}")


def write_nginx_site(
    domain: str,
    https_port: int,
    backend_port: int,
    cert_path: Path | None,
    key_path: Path | None,
) -> None:
    ssl_block = ""
    if cert_path and key_path:
        ssl_block = (
            f"    listen {https_port} ssl;\n"
            f"    listen [::]:{https_port} ssl;\n"
            f"    ssl_certificate {cert_path};\n"
            f"    ssl_certificate_key {key_path};\n"
            "    ssl_protocols TLSv1.2 TLSv1.3;\n"
            "    ssl_ciphers HIGH:!aNULL:!MD5;\n"
        )
    conf = (
        "server {\n"
        "    listen 80;\n"
        "    listen [::]:80;\n"
        f"{ssl_block}"
        f"    server_name {domain};\n\n"
        "    client_max_body_size 50M;\n\n"
        "    location /.well-known/acme-challenge/ {\n"
        "        root /var/www/html;\n"
        "    }\n\n"
        "    location / {\n"
        f"        proxy_pass http://127.0.0.1:{backend_port};\n"
        "        proxy_http_version 1.1;\n"
        "        proxy_set_header Upgrade $http_upgrade;\n"
        '        proxy_set_header Connection "upgrade";\n'
        "        proxy_set_header Host $host;\n"
        "        proxy_set_header X-Real-IP $remote_addr;\n"
        "        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;\n"
        "        proxy_set_header X-Forwarded-Proto $scheme;\n"
        "    }\n"
        "}\n"
    )
    NGINX_SITE.write_text(conf, encoding="utf-8")
    if not NGINX_ENABLED.exists():
        NGINX_ENABLED.symlink_to(NGINX_SITE)


def provision_ssl_for_domain(domain: str, https_port: int | None = None) -> bool:
    clean = domain.strip().lower().replace("https://", "").replace("http://", "").split("/")[0]
    if not clean or "." not in clean:
        print(f"{C_RED}✖ Invalid domain name.{C_RESET}")
        return False

    env = read_env_map()
    backend_port = int(env.get("WEBAPP_PORT", "8787") or 8787)
    if https_port is None:
        https_port = 443 if is_port_free(443) else 2083

    Path("/var/www/html").mkdir(parents=True, exist_ok=True)
    Path("/root/cert").mkdir(parents=True, exist_ok=True)

    if not shutil.which("nginx"):
        print(f"{C_BLUE}➜ Installing nginx...{C_RESET}")
        _run(["apt-get", "update", "-qq"], capture=False)
        _run(["apt-get", "install", "-y", "-qq", "nginx"], capture=False)

    write_nginx_site(clean, https_port, backend_port, None, None)
    _run(["nginx", "-t"], capture=False)
    _run(["systemctl", "reload", "nginx"], capture=False)

    acme_sh = Path("/root/.acme.sh/acme.sh")
    cert_dest = Path(f"/root/cert/{clean}.fullchain.cer")
    key_dest = Path(f"/root/cert/{clean}.key")

    if acme_sh.exists():
        print(f"{C_BLUE}➜ Issuing Let's Encrypt certificate via acme.sh for {clean}...{C_RESET}")
        _run([str(acme_sh), "--set-default-ca", "--server", "letsencrypt"], capture=False)
        res = _run(
            [str(acme_sh), "--issue", "-d", clean, "-w", "/var/www/html", "--keylength", "ec-256"],
            capture=False,
        )
        if res.returncode in (0, 2):
            _run(
                [
                    str(acme_sh),
                    "--install-cert",
                    "-d",
                    clean,
                    "--ecc",
                    "--fullchain-file",
                    str(cert_dest),
                    "--key-file",
                    str(key_dest),
                    "--reloadcmd",
                    "systemctl reload nginx",
                ],
                capture=False,
            )
        else:
            acct = Path("/root/.acme.sh/account.conf")
            if acct.exists() and (
                "CF_Key" in acct.read_text(errors="ignore")
                or "CF_Token" in acct.read_text(errors="ignore")
            ):
                print(f"{C_YELLOW}➜ HTTP-01 failed; retrying via Cloudflare DNS-01...{C_RESET}")
                res_cf = _run(
                    [
                        str(acme_sh),
                        "--issue",
                        "--dns",
                        "dns_cf",
                        "-d",
                        clean,
                        "--keylength",
                        "ec-256",
                    ],
                    capture=False,
                )
                if res_cf.returncode in (0, 2):
                    _run(
                        [
                            str(acme_sh),
                            "--install-cert",
                            "-d",
                            clean,
                            "--ecc",
                            "--fullchain-file",
                            str(cert_dest),
                            "--key-file",
                            str(key_dest),
                            "--reloadcmd",
                            "systemctl reload nginx",
                        ],
                        capture=False,
                    )
    else:
        if not shutil.which("certbot"):
            print(f"{C_BLUE}➜ Installing certbot...{C_RESET}")
            _run(["apt-get", "update", "-qq"], capture=False)
            _run(["apt-get", "install", "-y", "-qq", "certbot"], capture=False)
        print(f"{C_BLUE}➜ Issuing Let's Encrypt certificate via certbot for {clean}...{C_RESET}")
        _run(
            [
                "certbot",
                "certonly",
                "--webroot",
                "-w",
                "/var/www/html",
                "-d",
                clean,
                "--non-interactive",
                "--agree-tos",
                "--register-unsafely-without-email",
            ],
            capture=False,
        )

    cert_p, key_p = detect_cert_paths(clean)
    if not cert_p or not key_p:
        print(f"{C_RED}✖ Failed to obtain SSL certificate for {clean}.{C_RESET}")
        return False

    write_nginx_site(clean, https_port, backend_port, cert_p, key_p)
    test_r = _run(["nginx", "-t"])
    if test_r.returncode != 0:
        print(f"{C_RED}✖ Nginx config error:\n{test_r.stderr}{C_RESET}")
        return False
    _run(["systemctl", "reload", "nginx"], capture=False)

    public_url = f"https://{clean}" if https_port == 443 else f"https://{clean}:{https_port}"
    update_env_values(
        {
            "WEBAPP_ENABLED": "true",
            "WEBAPP_DOMAIN": clean,
            "WEBAPP_URL": public_url,
            "WEBAPP_PORT": str(backend_port),
        }
    )
    _run(["systemctl", "restart", SERVICE_NAME], capture=False)
    print(f"{C_GREEN}{C_BOLD}✔ SSL active! Web App URL: {public_url}{C_RESET}")
    return True


def cmd_restart() -> None:
    print(f"{C_BLUE}➜ Restarting {SERVICE_NAME}...{C_RESET}")
    _run(["systemctl", "restart", SERVICE_NAME], capture=False)
    render_banner()


def cmd_logs(lines: int = 40) -> None:
    _run(["journalctl", "-u", SERVICE_NAME, "-n", str(lines), "--no-pager"], capture=False)


def cmd_update() -> None:
    print(f"{C_BLUE}➜ Pulling latest code, installing packages & migrating DB...{C_RESET}")
    _run(["git", "-C", str(INSTALL_DIR), "pull", "--ff-only", "origin", "main"], capture=False)
    _run(
        [
            str(INSTALL_DIR / ".venv/bin/pip"),
            "install",
            "-r",
            str(INSTALL_DIR / "requirements.txt"),
            "-q",
        ],
        capture=False,
    )
    _run(
        [
            str(INSTALL_DIR / ".venv/bin/alembic"),
            "-c",
            str(INSTALL_DIR / "alembic.ini"),
            "upgrade",
            "head",
        ],
        capture=False,
    )
    _run(["systemctl", "restart", SERVICE_NAME], capture=False)
    print(f"{C_GREEN}✔ Updated and restarted!{C_RESET}")


def interactive_menu() -> None:
    while True:
        render_banner()
        print(f"  {C_CYAN}[1]{C_RESET} 📊 Show Service & SSL Status")
        print(f"  {C_CYAN}[2]{C_RESET} 🔄 Restart Bot & Web App")
        print(f"  {C_CYAN}[3]{C_RESET} 🔒 Issue / Renew SSL Certificate")
        print(f"  {C_CYAN}[4]{C_RESET} 🌐 Change Web App Domain & Re-Issue SSL")
        print(f"  {C_CYAN}[5]{C_RESET} 📜 Show Recent Logs")
        print(f"  {C_CYAN}[6]{C_RESET} ⬆️  Update from GitHub & Migrate DB")
        print(f"  {C_CYAN}[0]{C_RESET} 🚪 Exit\n")
        choice = input(f"{C_BOLD}Select option [0-6]: {C_RESET}").strip()
        if choice == "0":
            break
        elif choice == "1":
            _run(["systemctl", "status", SERVICE_NAME, "--no-pager", "-n", "10"], capture=False)
        elif choice == "2":
            cmd_restart()
        elif choice == "3":
            env = read_env_map()
            dom = env.get("WEBAPP_DOMAIN") or input("Enter domain (e.g. app.example.com): ").strip()
            provision_ssl_for_domain(dom)
        elif choice == "4":
            dom = input("Enter NEW domain (e.g. app.example.com): ").strip()
            port_in = input("HTTPS Port (leave empty for auto 443/2083): ").strip()
            hp = int(port_in) if port_in.isdigit() else None
            provision_ssl_for_domain(dom, https_port=hp)
        elif choice == "5":
            cmd_logs(50)
        elif choice == "6":
            cmd_update()
        else:
            print(f"{C_YELLOW}Invalid selection.{C_RESET}")


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if not args:
        interactive_menu()
        return 0
    sub = args[0].lower()
    if sub == "install-bin":
        bin_p = Path("/usr/local/bin/xui-bot")
        bin_p.write_text(
            '#!/usr/bin/env bash\nexec /opt/xui-bot/.venv/bin/python /opt/xui-bot/scripts/cli.py "$@"\n',
            encoding="utf-8",
            newline="\n",
        )
        os.chmod(bin_p, 0o755)
        print(f"{C_GREEN}✔ Installed {bin_p}{C_RESET}")
        return 0
    if sub == "status":
        render_banner()
        return 0
    if sub == "restart":
        cmd_restart()
        return 0
    if sub == "logs":
        cmd_logs(int(args[1]) if len(args) > 1 and args[1].isdigit() else 40)
        return 0
    if sub == "update":
        cmd_update()
        return 0
    if sub in ("ssl", "domain"):
        dom = args[1] if len(args) > 1 else read_env_map().get("WEBAPP_DOMAIN", "")
        if not dom:
            dom = input("Enter domain: ").strip()
        hp = int(args[2]) if len(args) > 2 and args[2].isdigit() else None
        return 0 if provision_ssl_for_domain(dom, https_port=hp) else 1
    print(
        "Usage: xui-bot [status | restart | logs [N] | ssl <domain> [port] | domain <domain> [port] | update]"
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
