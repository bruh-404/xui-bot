<div align="center">

# xui-bot

**Production Telegram Storefront, Automation & Server Accounting Suite for MHSanaei 3x-ui**

[English](README.md) · [فارسی](README.fa.md) · [Deutsch](README.de.md)

[![Built on MHSanaei 3x-ui](https://img.shields.io/badge/Built%20on-MHSanaei%203x--ui%20v3.10.2%20%7C%20v3.11.0-e67e22)](https://github.com/MHSanaei/3x-ui)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB)](https://www.python.org/downloads/)
[![OS](https://img.shields.io/badge/OS-Ubuntu%20%7C%20Debian%20%7C%20Windows-4ea94b)](#installation--quick-start)
[![Telegram](https://img.shields.io/badge/Telegram-aiogram%203-26A5E4)](https://docs.aiogram.dev/)

</div>

---

## Acknowledgments & Upstream Attribution

This project is a standalone management, storefront, and automation client built on top of **[MHSanaei/3x-ui](https://github.com/MHSanaei/3x-ui)** (`v3.10.x` verified on `v3.10.2`, `v3.11.x` verified on `v3.11.0`). Full credit goes to **[MHSanaei](https://github.com/MHSanaei)** and all **3x-ui contributors** for developing and maintaining the core Xray panel, multi-inbound engine, subscription service, and REST API.

- **Upstream Repository:** [https://github.com/MHSanaei/3x-ui](https://github.com/MHSanaei/3x-ui)
- **Supported Panel Versions:** `v3.10.2` through `v3.11.0` (`v3.10` & `v3.11` adapter layer)
- **Authentication:** Cookie + CSRF + TOTP 2FA (with automatic re-login on `401`/`404`) and Bearer API Token
- **Topology:** Runs alongside `3x-ui` on the same VPS or on a separate remote server over HTTP/HTTPS

---

## Key Features

### 1. Customer Storefront, Multi-Language UI, Multi-Currency & Wallet
- **Trilingual Bot UI (`English · فارسی · Deutsch`) with Full Unicode Bidi Isolation:** Automatically detects each user's language (`en`, `fa`, `de`) on `/start` and offers `/lang` + **`🌐 Language`** switching with strict directional isolation (`LRI`/`FSI`/`RLI`) so Persian plan names never scramble numbers or buttons in English/German.
- **Admin-Controlled Currency (`IRT · EUR · USD`):** The admin selects the bot's active currency (`IRT`, `EUR €`, or `USD $`) and configures conversion rates directly in Bot Settings so every price, wallet balance, and receipt follows the admin's chosen currency.
- **Seamless Direct Checkout & Custom Wallet Top-Up:** If wallet balance covers a plan, it deducts automatically; if not, checkout offers a **Direct Payment** button with the exact shortfall amount so the user sends their receipt photo/text immediately (and auto-activates the plan upon approval). Users can also top up any custom amount in their selected currency.
- **5-Button Receipts Group Moderation & Ban/Unban:** Forwarded receipts go to a verified admin **Receipts Group** (bindable via `/setreceiptgroup` inside the group or Admin Settings) with the customer's `@username`, expected amount, and 5 inline controls: **`✅ Accept`**, **`❌ Reject`**, **`💬 Reply`** (in-group reply mode that deletes the admin's message and appends the entire admin/customer conversation inline under `____________` on the single original receipt message, turning attached customer reply photos into clickable deep links right to the photo message), **`✏️ Edit Price`** (in-group price input that deletes the admin's message, logs the change under `____________`, and credits the actual received amount to the user's wallet), and **`🚫 Ban User`** — paired with an **Unban** panel in Admin Settings.
- `My Packages` dashboard showing active subscriptions, remaining traffic (or unlimited status), remaining duration, subscription URL, per-inbound links, and QR codes.

### 2. Multi-Panel 3x-ui, Regions, Categories, Extra Traffic & Fair-Use Unlimited
- **Multi-Panel `3x-ui` Support & Region Display:** Connect multiple `3x-ui` panels (`adm:panels`) with automatic GeoIP country/flag detection or custom region selection. When creating a Config Type, the admin selects its target panel first and displays its flag & region alongside the name (toggleable via `show_region_enabled`).
- **Storefront Categories («Packages»):** Admins can create top-level Store Categories (`adm:categories`) so page 1 of checkout displays categories -> config types -> plans & custom GB side by side, with a full pre-purchase summary showing **Region, Volume, and Duration** (supporting `0` days = unlimited time).
- **Extra Traffic Top-Up & Smart Low-Volume Alerts:** Admins can enable per-GB extra traffic purchases on fixed plans (`adm:feature_toggles`, per Config Type or Package). Customers receive automatic alerts at **<10% remaining** (with tariff & 1-tap buy button), at **1 GB remaining** (only if 10% of the plan exceeds 1 GB), and upon **depletion**.
- **Auto-Renewal with Wallet Balance Blocking:** Customers can enable Auto-Renew on any paid subscription (default OFF), reserving/blocking the renewal amount in their wallet so it cannot be spent elsewhere (showing exact shortfall + blocked amount & release instructions if another purchase lacks available balance). When Auto-Renew is OFF, reminders fire **3 days** and **1 day** before expiry; when ON, expiry reminders are suppressed and renewal runs automatically.
- **Fair-Use Unlimited Plans:** Mark fixed plans as Unlimited with a nominal traffic guardrail and configurable reset window (e.g., 14 days). Exhausting before the threshold triggers a suspicious-usage alert; exhausting after the threshold resets **only traffic** (never touching expiry) either automatically or after 1-click admin approval.
- Dedicated test configuration system supporting per-type inbound subsets, configurable traffic/duration/IP limits, and either shared global or independent per-type periodic/lifetime cooldowns.

### 3. Forced Channel Join, Gifts & Vouchers, Campaigns & Package-Scoped Discounts
- **Forced Channel/Group Membership:** Admin-toggleable forced-join gate across one or more Telegram channels/groups, with selectable enforcement scope (`Entire Bot` or `Free Trial Only`). Before adding any chat, the bot automatically checks via Telegram API that it is already an admin/member and prompts the admin to add it first if not.
- **Gift & Voucher System (Direct & Timed Codes):** Customers can gift wallet credit or fixed VPN packages either **directly by Telegram ID/`@username`** (with recipient profile preview, confirmation, custom greeting message, and automatic pending delivery on `/start` if unregistered) or via a **32-character secure timed gift code** (configurable TTL, default 48h). Unused expired codes stay in *My Purchased Gifts* for free one-tap **Code Regeneration** (strictly locked once redeemed). Admin can toggle the entire system or each delivery method independently.
- **Subscription Link & UUID Reset (Revoke & Regenerate):** Customers can revoke a leaked subscription link and rotate both `UUID` and `subId` on the target `3x-ui` panel in one tap (with 2-step confirmation and configurable admin cooldown) while preserving exact remaining traffic and expiry.
- **Unified Anti-Abuse Reward Campaigns:** Issue percentage, fixed Toman, or package-scoped free-purchase codes through 6 acquisition models:
  1. **Bot Referrals** — inviting new users to the Telegram bot.
  2. **Channel Join** — joining specified channel(s) (verified live, 1 claim per user).
  3. **Channel Referral** — inviting friends via referral link who join all specified channels (e.g., 6 channels).
  4. **Time-Limited Events** — active until a configured end timestamp.
  5. **Repeat Purchases** — e.g., earn a discount after 4 paid orders for the 5th purchase (`0`-Toman free orders and trials never count).
  6. **Referral First Approved Top-Up** — rewards the referrer once an invited user's first payment receipt is approved by an admin (protected by atomic approval, minimum-amount floor, self-referral blocking, and unique credit ledgers).
- **Live-Preview Discount & Campaign Control Center + Smart Checkout Picker:** Modular 4-section admin hub (`Create Discount`, `Manage Codes` with `All / Active / Personal / Free` filters and in-place editing, `Campaigns & Events` with anti-join-leave-rejoin live member verification, progress lock until reward code is used, universal expiration dates, global claim caps, and per-user claim limits, plus `First-Purchase Auto Discount`). All personal codes are strictly bound to their owner account. On checkout, the **best eligible discount** is selected automatically by default, users can pick from all active codes valid for that exact plan, or toggle discounts **OFF** in one tap to save their codes for later.
- **Separated Support & Management Admins:** The Support Contact page displays only the explicitly configured support admin contact and never exposes the management admin's numeric Telegram ID. Multi-type broadcast sender (`text`, `photo`, `video`, `document`) included.

### 4. Multi-Admin Access, Quota Enforcement & Lifecycle
- **Admin Management (`Super Admin` + Sub-Admins):** The Super Admin can add sub-admins directly from the bot (by Telegram ID, `@username`, or forwarded message), toggle them active/inactive, or remove them (safely transferring ownership). Sub-admins gain access to storefront management, broadcast, receipt approval, discount creation, and server resource monitoring while only the Super Admin manages admins and closes billing periods.
- `APScheduler` background jobs poll the panel every 60 seconds, aggregate traffic across clients sharing a `subId`, and enforce traffic/expiry caps safely without tripping over `totalGB = 0` unlimited plans.
- **3-Stage Expiry Reminders & Self-Service Renewal:** Automatically notifies customers at **2 days**, **1 day**, and **1 hour** before expiration with a one-tap **Renew Service** button. Renewal unlocks only for paid plans within 48 hours of expiry (disabled for trial accounts), supports wallet balance, discount codes, and direct card-to-card checkout, and resets both duration and traffic seamlessly on the `3x-ui` panel.
- Automated post-expiry panel cleanup honoring per-config-type and test cleanup day settings.

### 5. Security, Anti-Spam Shield & Auto-Recovery
- **Auto-Recovery After Reboot / Power Loss:** Deployed via `xui-bot.service` with `After=network-online.target`, `Wants=network-online.target`, `Restart=always`, `RestartSec=5s`, and `StartLimitIntervalSec=0`. If the VPS shuts down, reboots, or loses power, systemd waits for network readiness and automatically restarts and keeps the bot running.
- **Admin-Toggleable Anti-Spam Shield:** Built-in `SlidingWindowRateLimiter` inside `AuthMiddleware` stops continuous flood requests from non-admin users. The admin can toggle protection ON/OFF and customize max requests, sliding time window, and cooldown duration directly in Bot Settings. Once a user enters cooldown, extra flood requests are dropped silently to protect bot stability and Telegram API limits (`SUPER_ADMIN_ID` is always exempt).
- **Live Host & Panel Resource Monitor:** From the Server Status view (`adm:status`), the admin inspects live **Bot Host Server** metrics (`psutil` CPU%, logical cores, RAM used/total/%, Disk used/total/%, bot process RSS in MB, system uptime) alongside live **Remote 3x-ui Panel** metrics (panel/Xray version, online state, panel CPU/RAM, inbound count).

### 6. Iran Server Accounting & RTL Excel Reports
- Manage monthly Iran server records with fixed server rental cost and billing renewal dates, alongside per-GB datacenter cost rules per config type.
- Automatically dispatches a multi-sheet RTL Excel financial report 2 days before server renewal dates containing successful transactions, gross revenue, fixed costs, dynamic tunnel bandwidth costs, and net profit.
- On-demand monthly sales Excel downloads and 12-period settlement archives.

### 7. Automated Backup/Restore & Telegram Topics CRM Forum
- **Scheduled & On-Demand Backups + Safe Restore:** Backs up the **Bot SQLite DB** (`sqlite3.backup`), all active **3x-ui Panels** (`GET /panel/api/server/getDb`), or **Both** to any configured Telegram Channel, Group, or Forum Topic (`/setbackups`) with Jalali & Gregorian dated captions. Enforces **period-based retention** (e.g., keeping the last 4 monthly backups and auto-deleting older messages from the channel/group). Includes one-click on-demand backup and validated **Restore** (`PRAGMA integrity_check` + automatic pre-restore safety snapshot for Bot DB; `POST /panel/api/server/importdb` for 3x-ui panels).
- **Telegram Topics Hub & Support CRM Forum:** Bind payment receipts (`/setreceipts`), tutorials (`/settutorials`), app files (`/setappfiles`), backups (`/setbackups`), and a dedicated **Support CRM Forum** (`/setsupportforum`) to forum topics or standalone groups. Customer tickets (`#T-XXXX`) auto-create a dedicated per-customer topic with an auto-updating **Pinned Live Profile Card** (account info, wallet balance, transactions, all active & historical configs), post an **Unanswered Ticket Alert** in `General` (auto-deleted as soon as an admin replies from either the topic or `General`), and maintain a **Pinned Master Users Directory** in `General` that hides inactive config tags after 3 days of inactivity while preserving full detail inside each customer's topic.

### 8. Telegram Mini App (Web App), 1-Click Apps, Payment Gateways & CLI Manager
- **Telegram Mini App (FastAPI + Responsive SPA):** Runs alongside the bot with cryptographic Telegram `initData` (`HMAC-SHA256`) authentication, automatic Dark/Light theme sync, and instant `FA / EN / DE` switching. Customers get visual usage/time meters, 1-click app import, QR codes, side-by-side plan comparison, wallet/gateway top-ups, gifts, video tutorials, and support tickets. Admins unlock a live dashboard with 7-day sales charts, host/panel health, instant user search, 1-click receipt approval/rejection, instant backup, and live feature toggles.
- **20-App Multi-Platform Catalog, 1-Click Redirector & Customizable Video Tutorials:** Full catalog for Android (`v2rayNG`, `Hiddify`, `Happ`, `Karing`, `v2RayTun`, `NekoBox`, `FlClash`), iOS (`Streisand`, `Happ`, `V2Box`, `Shadowrocket`, `Hiddify`, `Karing`, `v2RayTun`, `FoXray`), and Desktop (`Hiddify`, `v2rayN`, `Happ`, `Clash Verge Rev`, `Karing`) with an HTTPS 1-click redirector (`/open/{app}`), automatic 24h GitHub Releases & store link updater (configurable interval + manual refresh), direct Telegram installer file delivery (`/setappfiles`), bundled starter MP4 tutorial videos, and fully editable tutorials synced with `/settutorials`.
- **Modular Iranian & International Payment Gateways (with Visual Setup Guides):** Every gateway can be toggled ON/OFF independently in Admin Settings with step-by-step text + rendered PNG visual guides: **Telegram Stars (`XTR`)**, **OxaPay**, **NOWPayments**, **Direct TON / USDT Wallet** (zero-fee Memo verification), **Zibal**, **ZarinPal**, and **Auto-SMS Card-to-Card** (unique-amount matching + secured `/webhooks/sms-card`).
- **Interactive Terminal CLI (`xui-bot`) & SSL-Enabled Installer:** Upgraded `install.sh` installs the global `xui-bot` terminal manager for issuing/renewing Let's Encrypt SSL (`acme.sh` / `certbot` + Nginx auto-port 443/2083 detection), changing Web App domain, viewing live status & SSL days remaining, restarting, viewing logs, and updating from GitHub.

---

## Project Structure

```text
xui-bot/
├── bot/
│   ├── main.py
│   ├── config.py
│   ├── db/
│   │   ├── extra_repository.py
│   │   ├── models.py
│   │   ├── phase4_repository.py
│   │   ├── session.py
│   │   ├── repository.py
│   │   ├── store_repository.py
│   │   └── migrations/
│   ├── panel/
│   │   ├── client.py
│   │   ├── exceptions.py
│   │   ├── links.py
│   │   ├── manager.py
│   │   ├── regions.py
│   │   ├── types.py
│   │   └── adapters/
│   ├── services/
│   │   ├── anti_spam.py
│   │   ├── apps_tutorials.py
│   │   ├── backup.py
│   │   ├── billing.py
│   │   ├── campaigns.py
│   │   ├── discounts.py
│   │   ├── enforcer.py
│   │   ├── excel.py
│   │   ├── finance.py
│   │   ├── gateways.py
│   │   ├── gifts.py
│   │   ├── store.py
│   │   ├── support_crm.py
│   │   ├── users.py
│   │   └── wallet.py
│   ├── handlers/
│   │   ├── admin.py
│   │   ├── admin_backup.py
│   │   ├── admin_discounts.py
│   │   ├── admin_panels.py
│   │   ├── admin_store.py
│   │   ├── apps_tutorials.py
│   │   ├── billing.py
│   │   ├── create_user.py
│   │   ├── gateways.py
│   │   ├── gifts.py
│   │   ├── middlewares.py
│   │   ├── start.py
│   │   ├── store.py
│   │   ├── support.py
│   │   ├── users.py
│   │   └── wallet.py
│   ├── webapp/
│   │   ├── auth.py
│   │   ├── server.py
│   │   └── static/
│   └── ui/
│       ├── formatters.py
│       ├── gateway_guides.py
│       ├── i18n.py
│       ├── i18n_data.py
│       ├── keyboards.py
│       ├── qr.py
│       └── texts_fa.py
├── assets/
│   └── tutorials/
├── scripts/
│   ├── cli.py
│   └── preflight.py
├── docs/
│   └── panel-api-notes.md
├── tests/
├── install.sh
├── xui-bot.service
├── alembic.ini
├── pyproject.toml
├── requirements.txt
└── .env.example
```

---

## Prerequisites

| Component | Requirement | Notes |
| --- | --- | --- |
| **Upstream Panel** | `MHSanaei/3x-ui` (`v3.10.2` – `v3.11.0`) | Cookie+CSRF+2FA or Bearer API token enabled |
| **Operating System** | Ubuntu 20.04+ / Debian 11+ (VPS) or Windows | Automated `systemd` service supports Ubuntu/Debian |
| **Python** | `3.11` or `3.12` (`python3-venv`, `pip`) | Asynchronous runtime (`aiogram 3`, `SQLAlchemy 2`) |
| **System Tools** | `curl`, `git`, `systemd` | Installed automatically by `install.sh` on Debian/Ubuntu |
| **Core Libraries** | `aiogram`, `httpx`, `psutil`, `openpyxl`, `APScheduler` | Full list in [`requirements.txt`](requirements.txt) |
| **Bot Credentials** | Bot Token + Super Admin Numeric ID + Panel URL | Create token via [@BotFather](https://t.me/BotFather) |

---

## Installation & Quick Start

### Option A — Automated VPS Setup (Ubuntu / Debian)

```bash
git clone https://github.com/bruh-404/xui-bot.git
cd xui-bot
chmod +x install.sh
sudo ./install.sh
```

During installation, `install.sh` prompts interactively for:
1. **Telegram Bot Token** (`BOT_TOKEN`)
2. **Super Admin Telegram ID** (`SUPER_ADMIN_ID`)
3. **3x-ui Panel URL** (`PANEL_URL`, including port and `webBasePath`, e.g. `https://panel.example.com:2053/path`)
4. **Panel Username, Password, Optional 2FA Secret & SSL Verification Setting**

The installer automatically performs the following steps:
1. Updates `apt` and installs `python3`, `python3-venv`, `python3-pip`, `curl`, and `git`.
2. Copies project files to `/opt/xui-bot` and creates `/opt/xui-bot/.venv`.
3. Writes `/opt/xui-bot/.env` with `chmod 600`.
4. Runs `scripts/preflight.py` to validate panel authentication and detect the `3x-ui` version.
5. Runs `alembic upgrade head` against SQLite storage.
6. Registers, enables, and starts `/etc/systemd/system/xui-bot.service` so the bot resumes automatically after every server reboot or crash.

#### Installer Management Subcommands

| Command | Purpose |
| --- | --- |
| `sudo ./install.sh status` | Show `systemd` unit state and recent `journalctl` logs |
| `sudo ./install.sh update` | Pull repository updates, install dependencies, migrate DB, and restart service |
| `sudo ./install.sh reconfigure` | Update `.env` credentials, re-run preflight verification, and restart service |
| `sudo ./install.sh uninstall` | Optionally back up `data/bot.db` and remove the service and `/opt/xui-bot` |

### Option B — Manual Setup (Development / Windows / Custom Linux)

```bash
git clone https://github.com/bruh-404/xui-bot.git
cd xui-bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
python -m bot.main
```

On Windows PowerShell, activate `.venv\Scripts\Activate.ps1` before installing dependencies and running migrations.

---

## Configuration (`.env`)

| Variable | Description |
| --- | --- |
| `BOT_TOKEN` | Telegram Bot API token from BotFather |
| `SUPER_ADMIN_ID` | Numeric Telegram user ID of the Super Admin (can add sub-admins in-bot) |
| `PANEL_URL` | Full base URL to `MHSanaei/3x-ui` including port and web base path |
| `PANEL_USERNAME` | Panel login username |
| `PANEL_PASSWORD` | Panel login password |
| `PANEL_LOGIN_SECRET` | Optional TOTP 2FA secret |
| `PANEL_API_TOKEN` | Optional static Bearer API token |
| `PANEL_VERIFY_SSL` | Set `true` for trusted TLS certificates or `false` for self-signed |
| `PANEL_TIMEOUT` | HTTP request timeout in seconds (default `15`) |
| `DATABASE_URL` | SQLAlchemy async DB URL (default `sqlite+aiosqlite:///data/bot.db`) |
| `CUSTOM_SUB_URL` | Optional custom subscription base URL override |
| `ENFORCER_INTERVAL_SECONDS` | Quota/expiry check interval in seconds (default `60`) |
| `NOTIFY_INTERVAL_MINUTES` | Low-balance/expiry/renewal alert interval in minutes (default `15`) |
| `CLEANUP_INTERVAL_MINUTES` | Expired client auto-cleanup interval in minutes (default `60`) |

---

## Bot Commands

| Command | Scope | Purpose |
| --- | --- | --- |
| `/start` | Private | Open storefront menu (supports referral & campaign deep links) |
| `/menu` | Private | Return to the main customer/admin menu |
| `/lang` | Private | Switch interface language (`English` / `فارسی` / `Deutsch`) |
| `/admin` | Private (Admin) | Open Admin Management Panel |
| `/setreceiptgroup` | Group (Admin) | Bind the current group as the verified payment Receipts Group |

---

## Verification & Testing

```bash
pytest
ruff check .
ruff format --check .
```
