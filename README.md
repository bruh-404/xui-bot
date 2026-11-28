# xui-bot

[English](README.md) | [Deutsch](README.de.md) | [فارسی](README.fa.md)

Telegram storefront and management bot for the **[MHSanaei/3x-ui](https://github.com/MHSanaei/3x-ui)** panel. Connects remotely or locally via the panel REST API, allowing customers to purchase VPN subscriptions through an integrated wallet while giving the bot administrator automated quota enforcement, test accounts, referral/discount campaigns, and monthly server profit reporting.

---

## Supported 3x-ui Versions

- **Upstream Panel:** [https://github.com/MHSanaei/3x-ui](https://github.com/MHSanaei/3x-ui)
- **Tested Versions:** `v3.10.x` (verified on `v3.10.2`) and `v3.11.x` (verified on `v3.11.0`)
- Supports **Cookie + CSRF + 2FA** authentication with automatic re-login on session expiration (`401`/`404`) as well as **Bearer API Token** authentication.
- Designed to run either on the same host as `3x-ui` or on a **separate remote server** over HTTP/HTTPS.

---

## Features

### Customer Storefront
- **Automatic Registration & Welcome Promos:** Stores users in SQLite on `/start` and displays active public/personal discounts and referral campaigns in the welcome message.
- **Dynamic Config Types & Plans:** Admin defines config categories (e.g., Tunnel, International, Direct), attaches panel inbounds, and offers either fixed packages (including unlimited quota plans with `limitIp` / `limitHwid`) or custom pay-per-GB purchases.
- **Wallet & Card-to-Card Verification:** Customers top up their wallet in Toman and submit photo or text receipts. Receipts are forwarded to an admin channel with `Accept` and `Reject` inline buttons.
- **My Packages:** Lists active subscriptions with remaining GB (or unlimited indicator), remaining days/hours, subscription URL, separated proxy links, and QR codes.
- **Independent / Global Test Accounts:** Configurable per config type (with custom subset of inbounds, volume, hours, IP limit, and auto-cleanup delay) and global or independent lifetime/periodic cooldown limits.
- **Referrals & Discount Codes:** Referral links with signup/purchase milestone rewards (optionally locked until the user spends their current reward code), plus date-limited, first-purchase, percentage, fixed, and account-bound discount codes with instant user alerts.
- **Broadcast & Admin Contact:** Customer support button showing configured admin contacts and an admin broadcast tool for sending announcements to all registered users.

### Management, Automation & Accounting
- **Single-Admin Panel (`/admin`):** Manage config types, packages, user filters (Tunnel / International / Test / All), add/modify/reset volume and duration, enable/disable, or 2-step delete users.
- **Enforcer & Alerts (`APScheduler`):** Aggregates traffic across all clients sharing a `subId` every 60 seconds, handles quota/expiration enforcement (respecting `totalGB = 0` unlimited plans), sends 24-hour expiry and < 1 GB warnings, and automatically deletes expired accounts from the panel after N configured days.
- **Iran Server & Monthly Profit Excel (`openpyxl` RTL):** Register fixed monthly server costs and renewal dates; set per-GB datacenter costs per config type (e.g., paid Tunnel vs. free International). Automatically dispatches a multi-sheet RTL financial Excel report (successful transactions, total revenue, fixed server costs, dynamic bandwidth costs, net profit) 2 days before server renewal dates, alongside monthly sales exports and 12-period archives.

---

## Prerequisites

- **OS:** Ubuntu 20.04+ or Debian 11+ (for automated systemd installation)
- **Python:** `3.11` or higher (`python3`, `python3-venv`, `python3-pip`)
- **Tools:** `curl`, `git`
- **Credentials Required:**
  - Telegram Bot Token (from [@BotFather](https://t.me/BotFather))
  - Numeric Telegram ID of the main Admin
  - Running `MHSanaei/3x-ui` instance (`v3.10.x` or `v3.11.x`) accessible via URL

---

## Installation & Usage (`install.sh`)

### Quick Installation (Ubuntu / Debian)

```bash
git clone https://github.com/bruh-404/xui-bot.git
cd xui-bot
chmod +x install.sh
sudo ./install.sh
```

During setup, `install.sh` will interactively prompt you for:
1. Telegram Bot Token
2. Super Admin Telegram numeric ID
3. Full `3x-ui` panel URL (including port and `webBasePath`, e.g. `https://panel.example.com:2053/path`)
4. Panel username, password, optional 2FA secret, and TLS verification toggle

The script then performs the following steps automatically:
- Installs OS prerequisites (`python3`, `python3-venv`, `python3-pip`, `curl`, `git`)
- Deploys files to `/opt/xui-bot` and creates a Python virtual environment
- Writes `/opt/xui-bot/.env` with `chmod 600`
- Runs `scripts/preflight.py` to test panel login, detect the `3x-ui` version, and verify inbound access
- Applies database migrations via `alembic upgrade head`
- Installs and enables `/etc/systemd/system/xui-bot.service`

### Management Subcommands

```bash
sudo ./install.sh status       # Check systemd status and recent journalctl logs
sudo ./install.sh update       # Pull updates, install requirements, run migrations & restart
sudo ./install.sh reconfigure  # Re-enter .env values, verify panel connection & restart
sudo ./install.sh uninstall    # Backup bot.db (optional) and remove service & /opt/xui-bot
```

### Manual Setup (Development / Windows / Other Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
python -m bot.main
```

---

## Project Structure

```text
xui-bot/
├── bot/
│   ├── main.py                 # Entrypoint, DI wiring & scheduler startup
│   ├── config.py               # Environment settings loader
│   ├── db/
│   │   ├── models.py           # SQLAlchemy 2 models
│   │   ├── session.py          # Async engine & bootstrap seeding
│   │   ├── repository.py       # User, inbound & periodic billing queries
│   │   ├── store_repository.py # Store, wallet, discount, test & server queries
│   │   └── migrations/         # Alembic migration scripts
│   ├── panel/
│   │   ├── client.py           # Session/CSRF/Bearer HTTP client with auto-relogin
│   │   ├── types.py            # Panel schemas (limitIp, limitHwid, etc.)
│   │   ├── links.py            # Fallback link builder & subscription decoder
│   │   └── adapters/           # v3.10 and v3.11 adapters
│   ├── services/
│   │   ├── store.py            # Package, custom GB & test account provisioning
│   │   ├── wallet.py           # Top-up receipts & channel verification
│   │   ├── discounts.py        # Promo codes & locked referral rewards
│   │   ├── users.py            # User management & atomic rollback logic
│   │   ├── enforcer.py         # Quota/expiry enforcement, 1d/1GB alerts & auto-cleanup
│   │   ├── finance.py          # Iran server costs, profit calculation & RTL Excel
│   │   ├── billing.py          # Periodic admin settlement & archives
│   │   └── excel.py            # RTL period workbook builder
│   ├── handlers/               # aiogram 3 routers & role middleware
│   └── ui/                     # Keyboards, Persian texts, formatters & QR generator
├── scripts/
│   └── preflight.py            # Panel connection & version pre-flight check
├── docs/
│   └── panel-api-notes.md      # 3x-ui REST API contract notes
├── tests/                      # Unit & end-to-end test suite
├── install.sh                  # Interactive Ubuntu/Debian installer
├── xui-bot.service             # systemd service unit
├── alembic.ini                 # Alembic configuration
├── pyproject.toml              # Project, pytest & ruff config
└── requirements.txt            # Python dependencies
```

---

## Running Tests

```bash
pytest
ruff check .
```
