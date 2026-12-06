<div align="center">

# xui-bot

**Produktiv-Telegram-Storefront, Automatisierung & Server-Buchhaltung für MHSanaei 3x-ui**

[English](README.md) · [فارسی](README.fa.md) · [Deutsch](README.de.md)

[![Built on MHSanaei 3x-ui](https://img.shields.io/badge/Built%20on-MHSanaei%203x--ui%20v3.10.2%20%7C%20v3.11.0-e67e22)](https://github.com/MHSanaei/3x-ui)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB)](https://www.python.org/downloads/)
[![OS](https://img.shields.io/badge/OS-Ubuntu%20%7C%20Debian%20%7C%20Windows-4ea94b)](#installation--schnellstart)
[![Telegram](https://img.shields.io/badge/Telegram-aiogram%203-26A5E4)](https://docs.aiogram.dev/)

</div>

---

## Danksagung & Upstream-Quellenangabe

Dieses Projekt ist ein eigenständiger Verwaltungs-, Shop- und Automatisierungsclient auf Basis von **[MHSanaei/3x-ui](https://github.com/MHSanaei/3x-ui)** (getestet mit `v3.10.2` und `v3.11.0`). Besonderer Dank und volle Anerkennung gelten **[MHSanaei](https://github.com/MHSanaei)** sowie allen **3x-ui-Mitwirkenden** für das Xray-Kernpanel, die Multi-Inbound-Verwaltung, den Subscription-Dienst und die REST-API.

- **Upstream-Repository:** [https://github.com/MHSanaei/3x-ui](https://github.com/MHSanaei/3x-ui)
- **Unterstützte Panel-Versionen:** `v3.10.x` (verifiziert auf `v3.10.2`) und `v3.11.x` (verifiziert auf `v3.11.0`)
- **Authentifizierung:** Cookie + CSRF + TOTP-2FA (inkl. automatischem Re-Login bei `401`/`404`) sowie Bearer-API-Token
- **Topologie:** Läuft wahlweise auf demselben Host wie `3x-ui` oder auf einem separaten Remote-VPS über HTTP/HTTPS

---

## Hauptfunktionen

### 1. Mehrsprachige Storefront (EN / FA / DE), Mehrwährung & Beleg-Moderation
- **Dreisprachige Oberfläche mit vollständiger Unicode-Bidi-Isolation:** Automatische Spracherkennung beim `/start` und Wechsel über `/lang`; strikte Bidi-Isolierung (`LRI`/`FSI`/`RLI`) verhindert jede Zahlen- oder Textverschiebung bei gemischten persischen/lateinischen Paketnamen.
- **Vom Admin gesteuerte Währung (`EUR € · USD $ · IRT`):** Ausschließlich der Admin legt in den Bot-Einstellungen die aktive Währung (`EUR €`, `USD $` oder `IRT`) sowie die Wechselkurse für den gesamten Shop fest.
- **Direktzahlung beim Checkout & freie Wallet-Aufladung:** Reicht das Guthaben aus, wird automatisch abgebucht; andernfalls zeigt der Checkout direkt den exakten Differenzbetrag zur Überweisung an (inkl. automatischer Aktivierung nach Freigabe). Zudem können Nutzer beliebige Wunschbeträge aufladen.
- **5-Button-Beleggruppe & Ban/Unban-Verwaltung:** Zahlungsbelege landen in einer verifizierten **Beleggruppe** (schnell koppelbar per `/setreceiptgroup` in der Gruppe oder in den Einstellungen) mit `@username`, Sollbetrag und 5 Buttons: **`✅ Accept`**, **`❌ Reject`**, **`💬 Reply`** (Direktantwort in der Gruppe mit automatischem Löschen der Admin-Nachricht und vollständigem Admin-/Nutzer-Verlauf direkt in derselben Belegnachricht unter `____________`, inkl. Direktlink auf angehängte Nutzer-Fotos), **`✏️ Preis anpassen`** (Betragseingabe in der Gruppe mit automatischem Löschen, Protokoll unter `____________` und direkter Wallet-Gutschrift) sowie **`🚫 Nutzer sperren (Ban)`** plus **Entsperr-Panel (Unban)**.
- Bereich `Meine Pakete` mit Restvolumen (oder Unbegrenzt-Status), Restlaufzeit, Subscription-Link, einzelnen Config-Links und QR-Codes.

### 2. Multi-Panel 3x-ui, Regionen, Paket-Kategorien, Zusatz-Traffic & Fair-Use Unbegrenzt
- **Multi-Panel-Unterstützung & Regionsanzeige:** Mehrere `3x-ui`-Panels gleichzeitig verwalten (`adm:panels`) mit automatischer GeoIP-Erkennung oder manueller Länderflagge/Region; beim Anlegen eines Config-Typs wird zuerst das Zielpanel gewählt und dessen Flagge & Region angezeigt (vom Admin umschaltbar).
- **Shop-Kategorien («Pakete»):** Übergeordnete Kategorien (`adm:categories`) strukturieren die erste Kaufseite (Kategorie → Config-Typ → Tarife & GB-Kauf) inkl. vollständiger Kaufvorschau mit **Region, Volumen und Laufzeit** (inkl. volumenbasierter Tarife ohne Zeitlimit `0 Tage`).
- **Zusatz-Traffic & intelligente Volumenwarnungen:** Pro-GB-Nachbuchung für feste Tarife in «Meine Pakete» mit automatischen Benachrichtigungen bei **< 10 % Restvolumen** (inkl. GB-Preis & Direkt-Button), bei **1 GB Rest** (nur wenn 10 % des Tarifs > 1 GB sind) sowie bei **Aufbrauch**.
- **Automatische Verlängerung mit Guthaben-Reservierung:** Standardmäßig deaktiviert; beim Aktivieren wird der Verlängerungsbetrag im Wallet **blockiert** und für andere Käufe gesperrt (bei unzureichendem verfügbarem Guthaben werden exakter Fehlbetrag, reservierter Betrag und Hinweis zur Freigabe angezeigt). Bei deaktivierter Auto-Verlängerung erfolgen Erinnerungen **3 Tage** und **1 Tag** vor Ablauf; bei aktivierter Auto-Verlängerung entfallen Erinnerungen und die Verlängerung erfolgt automatisch.
- **Fair-Use-Unbegrenzt-Tarife:** Nominelles Fair-Use-Volumen plus Prüfzeitraum (z. B. 14 Tage). Bei vorzeitigem Aufbrauch erfolgt eine Missbrauchswarnung (Support / Zusatz-Traffic); nach Ablauf des Zeitraums wird **nur das Volumen zurückgesetzt** (Laufzeit unverändert) — automatisch oder nach 1-Klick-Admin-Freigabe. Alle Features sind zentral im Admin-Panel (`adm:feature_toggles`) schaltbar.

### 3. Pflichtbeitritt, Geschenkgutscheine, Kampagnen & Paketgebundene Rabatte
- **Pflichtmitgliedschaft für Kanäle/Gruppen:** Vom Admin umschaltbare Beitrittsprüfung mit wählbarem Geltungsbereich (**Gesamter Bot** oder **Nur Test-Account**). Vor dem Hinzufügen prüft der Bot automatisch per Telegram-API, ob er selbst Admin/Mitglied ist.
- **Geschenk- & Gutscheinsystem (Direktversand & Zeitcodes):** Kunden können Guthaben oder VPN-Pakete entweder **direkt per Telegram-ID/`@username`** (inkl. Empfänger-Vorschau, persönlicher Nachricht und automatischer Zustellung beim ersten `/start`) oder als **langen 32-Zeichen-Zeitcode** (Admin-konfigurierbare Gültigkeit, Standard 48 Std.) verschenken. Unbenutzte abgelaufene Codes können vom Käufer kostenlos neu erzeugt werden (nach Einlösung dauerhaft gesperrt).
- **Abo-Link- & UUID-Reset:** Nutzer können geleakte Abo-Links per 2-Schritt-Bestätigung sofort widerrufen und eine neue `UUID` + `subId` auf dem `3x-ui`-Panel erzeugen, während Restvolumen und Ablaufdatum unverändert bleiben.
- **Einheitliche Missbrauchssichere Belohnungskampagnen (6 Modelle):** Automatische Ausgabe von Prozent-, Festbetrags- oder paketgebundenen Gratis-Codes über:
  1. **Bot-Einladungen** — neue Nutzer über Empfehlungslink.
  2. **Kanal-Beitritt** — Live-Prüfung der Mitgliedschaft (einmalig pro Nutzer).
  3. **Kanal-Empfehlungen** — geworbene Freunde müssen allen Zielkanälen (z. B. 6 Kanälen) beitreten.
  4. **Zeitgesteuerte Events** — aktiv bis zu einem definierten Endzeitpunkt.
  5. **Wiederholungskäufe** — z. B. Rabatt nach 4 bezahlten Käufen für den 5. Kauf (`0`-Toman-Gratisbestellungen und Tests zählen nicht).
  6. **Erste bestätigte Aufladung eines Geworbenen** — Belohnung erst nach Admin-Freigabe des Zahlungsbelegs (atomar, Mindestbetrag, kein Selbst-Referral, eindeutiges Kredit-Ledger).
- **Live-Vorschau-Kontrollzentrum für Rabatte & Kampagnen + Smarter Checkout:** Übersichtliche 4-Bereiche-Steuerung (`Rabattcode erstellen`, `Codes verwalten` mit Filtern `Alle / Aktiv / Persönlich / Gratis` und Direktbearbeitung, `Kampagnen & Events` mit Anti-Join/Leave-Schutz, Fortschrittssperre bis zur Code-Einlösung, Ablaufdatum für alle Modelle, globalem Gesamtlimit und persönlichem Nutzerlimit, plus `Erstbestellungs-Rabatt`). Persönliche Codes sind fest an den jeweiligen Account gebunden. Beim Checkout wird standardmäßig automatisch der **beste passende Rabattcode** gewählt; Nutzer können alle aktiven Codes für diesen Tarif ansehen oder den Rabatt mit einem Klick **deaktivieren**, um ihre Codes aufzuheben.
- **Getrennter Support- & Verwaltungs-Admin:** Im Support-Bereich wird ausschließlich der konfigurierte Support-Kontakt angezeigt — die numerische ID des Verwaltungs-Admins wird niemals offengelegt. Rundsendungen (`text`, `photo`, `video`, `document`) inklusive.

### 4. Multi-Admin-Verwaltung, Automatisierung & Lebenszyklus
- **Admin-Verwaltung (`Super-Admin` + Sub-Admins):** Der Super-Admin kann direkt im Bot neue Admins hinzufügen (per ID, `@username` oder Weiterleitung), aktivieren/deaktivieren oder sicher entfernen. Sub-Admins verwalten Shop, Rabatte, Zahlungsbelege und Serverstatus, während Admin-Verwaltung und Periodenabschluss dem Super-Admin vorbehalten bleiben.
- `APScheduler`-Hintergrundjobs prüfen alle 60 Sekunden den Gesamtverbrauch über gemeinsam genutzte `subId`-Clients und berücksichtigen dabei zuverlässig unbegrenzte `totalGB = 0`-Tarife.
- **3-Stufen-Ablauferinnerung & Selbstbedienungs-Verlängerung:** Automatische Benachrichtigungen **2 Tage**, **1 Tag** und **1 Stunde** vor Ablauf inklusive Direkt-Button **Dienst verlängern**. Die Verlängerung wird nur für gekaufte Tarife innerhalb der letzten 48 Stunden freigeschaltet (nicht für Test-Accounts), unterstützt Guthaben, Rabattcodes sowie Direktzahlung und setzt Laufzeit und Traffic auf dem `3x-ui`-Panel vollständig zurück.

### 5. Sicherheit, Anti-Spam-Schutz & Automatischer Neustart
- **Automatische Wiederherstellung nach Neustart / Stromausfall:** Die Unit `xui-bot.service` nutzt `After=network-online.target`, `Wants=network-online.target`, `Restart=always`, `RestartSec=5s` und `StartLimitIntervalSec=0`. Nach jedem Server-Reboot oder Ausfall startet systemd den Bot automatisch wieder, sobald das Netzwerk bereit ist.
- **Vom Admin schaltbarer Anti-Spam-Schutz:** Ein `SlidingWindowRateLimiter` in `AuthMiddleware` blockiert ununterbrochene Request-Floods regulärer Nutzer. Der Admin kann den Schutz jederzeit ein-/ausschalten und das Anfragelimit, Zeitfenster sowie die Sperrdauer konfigurieren; während einer Sperre werden Folge-Anfragen still verworfen (`SUPER_ADMIN_ID` ist stets ausgenommen).
- **Live-Ressourcenmonitor für Host & Panel:** Im Serverstatus-Panel (`adm:status`) sieht der Admin live die Auslastung des **Bot-Host-Servers** (`psutil` CPU%, Kerne, RAM belegt/gesamt/%, Festplatte belegt/gesamt/%, Bot-Prozess-RAM in MB, Server-Uptime) parallel zu den Kennzahlen des **Remote-3x-ui-Panels** (Panel-/Xray-Version, Online-Status, Panel-CPU/-RAM, Inbound-Anzahl).

### 6. Iran-Server-Buchhaltung & RTL-Excel-Berichte
- Verwaltung monatlicher Server mit festen Mietkosten und Verlängerungsdaten sowie Kosten pro GB Rechenzentrumstraffic je Config-Typ.
- Automatischer Versand eines mehrseitigen RTL-Excel-Berichts (`openpyxl`) 2 Tage vor Serververlängerung inklusive erfolgreicher Transaktionen, Umsatz, Server-Fixkosten, dynamischen Tunnelkosten und Nettogewinn.
- Monatliche Verkaufs-Exporte auf Abruf sowie 12-Perioden-Archivierung.

### 7. Automatisches Backup/Restore & Telegram-Topics-Support-CRM
- **Geplante & Sofort-Backups + Sicheres Restore:** Sichert die **Bot-SQLite-DB**, alle aktiven **3x-ui-Panels** (`getDb`) oder **beides** in einen Kanal, eine Gruppe oder ein Forum-Topic (`/setbackups`) inklusive Datums-Caption. Unterstützt **periodenbasierte Aufbewahrung** (ältere Backup-Nachrichten werden automatisch gelöscht) sowie sicheres **Restore** inkl. Integritätsprüfung (`PRAGMA integrity_check`) und automatischer Vorsicherung.
- **Telegram-Topics-Hub & Support-CRM-Forum:** Verknüpft Zahlungsbelege (`/setreceipts`), Anleitungen (`/settutorials`), App-Dateien (`/setappfiles`), Backups (`/setbackups`) und ein dediziertes **Support-CRM-Forum** (`/setsupportforum`). Kunden-Tickets (`#T-XXXX`) erstellen automatisch ein eigenes Kunden-Topic mit sich live aktualisierender **angepinnter Profilkarte**, posten unbeantwortete Tickets in `General` (automatische Löschung nach Admin-Antwort aus Topic oder `General`) und pflegen ein angepinntes **Nutzerverzeichnis** in `General` mit 3-Tage-Regel für inaktive Tarife.

### 8. Telegram Mini App (Web-App), 1-Klick-Apps, Zahlungsgateways & Server-CLI
- **Telegram Mini App (FastAPI + Responsive SPA):** Läuft direkt mit dem Bot über `HMAC-SHA256`-geprüfte Telegram-`initData`, synchronisiert Hell-/Dunkel-Design automatisch und schaltet live zwischen `FA / EN / DE` um. Enthält grafische Traffic-/Laufzeitkarten, 1-Klick-App-Import, QR-Codes, Tarifvergleich, Wallet/Gateways, Geschenke, Video-Anleitungen, Support-Tickets sowie ein **Admin-Dashboard** (7-Tage-Umsatzchart, Host-/Panelstatus, Nutzersuche, 1-Klick-Belegfreigabe, Sofort-Backup und Funktionsschalter).
- **20-App-Katalog, 1-Klick-Redirector & Anpassbare Video-Tutorials:** Vollständige Unterstützung für Android, iOS und Desktop inkl. HTTPS-Redirector (`/open/{app}`), automatischem 24h-Updater über GitHub Releases & App-Stores, direktem Dateiversand (`/setappfiles`), mitgelieferten MP4-Startervideos und live editierbaren Anleitungen (`/settutorials`).
- **Modulare Zahlungsgateways (inkl. PNG-Einrichtungsgrafiken):** Einzeln schaltbare Gateways mit Text- und PNG-Anleitung: **Telegram Stars (`XTR`)**, **OxaPay**, **NOWPayments**, **Direkt TON / USDT**, **Zibal**, **ZarinPal** und **Auto-SMS-Überweisung** (`/webhooks/sms-card`).
- **Interaktive Terminal-CLI (`xui-bot`) & SSL-Installer:** `install.sh` installiert den globalen Befehl `xui-bot` zur automatischen Let's-Encrypt-SSL-Einrichtung (`acme.sh` / `certbot` + Nginx Port 443/2083), Domainwechsel, Live-Status, Neustart, Logs und GitHub-Updates.

---

## Projektstruktur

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

## Voraussetzungen

| Komponente | Anforderung | Hinweise |
| --- | --- | --- |
| **Upstream-Panel** | `MHSanaei/3x-ui` (`v3.10.2` – `v3.11.0`) | Cookie+CSRF+2FA oder Bearer-API-Token |
| **Betriebssystem** | Ubuntu 20.04+ / Debian 11+ (VPS) oder Windows | `install.sh` + `systemd` für Ubuntu/Debian |
| **Python** | `3.11` oder `3.12` (`python3-venv`, `pip`) | Asynchrone Basis (`aiogram 3`, `SQLAlchemy 2`) |
| **Systempakete** | `curl`, `git`, `systemd` | Werden von `install.sh` automatisch installiert |
| **Bibliotheken** | `aiogram`, `httpx`, `psutil`, `openpyxl`, `APScheduler` | Vollständige Liste in [`requirements.txt`](requirements.txt) |
| **Zugangsdaten** | Bot-Token + Super-Admin-ID + Panel-URL | Token über [@BotFather](https://t.me/BotFather) |

---

## Installation & Schnellstart

### Option A — Automatisierte VPS-Installation (Ubuntu / Debian)

```bash
git clone https://github.com/bruh-404/xui-bot.git
cd xui-bot
chmod +x install.sh
sudo ./install.sh
```

Während des Setups fragt `install.sh` interaktiv ab:
1. **Telegram-Bot-Token** (`BOT_TOKEN`)
2. **Numerische Telegram-ID des Super-Admins** (`SUPER_ADMIN_ID`)
3. **Vollständige 3x-ui-Panel-URL** (`PANEL_URL`, inkl. Port und `webBasePath`, z. B. `https://panel.example.com:2053/path`)
4. **Panel-Benutzername, Passwort, optionales 2FA-Secret & SSL-Prüfung**

Anschließend übernimmt das Skript automatisch:
1. Installation der OS-Pakete (`python3`, `python3-venv`, `python3-pip`, `curl`, `git`).
2. Bereitstellung unter `/opt/xui-bot` inkl. Python-`.venv`.
3. Schreiben der `/opt/xui-bot/.env` mit `chmod 600`.
4. Verbindungstest über `scripts/preflight.py` inkl. `3x-ui`-Versionserkennung.
5. Datenbank-Migration via `alembic upgrade head`.
6. Einrichtung und Aktivierung von `/etc/systemd/system/xui-bot.service` für den automatischen Start nach jedem Neustart.

#### Verwaltungsbefehle des Installers

| Befehl | Funktion |
| --- | --- |
| `sudo ./install.sh status` | `systemd`-Status und aktuelle `journalctl`-Logs anzeigen |
| `sudo ./install.sh update` | Updates abrufen, Pakete installieren, DB migrieren und Dienst neu starten |
| `sudo ./install.sh reconfigure` | `.env` neu konfigurieren, Panel-Verbindung prüfen und neu starten |
| `sudo ./install.sh uninstall` | Optionales Backup von `data/bot.db` sowie Entfernung von Dienst und `/opt/xui-bot` |

### Option B — Manuelle Einrichtung (Entwicklung / Windows / Linux)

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

Unter Windows PowerShell vorab `.venv\Scripts\Activate.ps1` aktivieren.

---

## Umgebungsvariablen (`.env`)

| Variable | Beschreibung |
| --- | --- |
| `BOT_TOKEN` | Telegram-Bot-Token von BotFather |
| `SUPER_ADMIN_ID` | Numerische Telegram-ID des Super-Admins (kann weitere Sub-Admins im Bot anlegen) |
| `PANEL_URL` | Basis-URL zu `MHSanaei/3x-ui` inkl. Port und webBasePath |
| `PANEL_USERNAME` | Benutzername für das Panel |
| `PANEL_PASSWORD` | Passwort für das Panel |
| `PANEL_LOGIN_SECRET` | Optionales TOTP-2FA-Secret |
| `PANEL_API_TOKEN` | Optionaler statischer Bearer-API-Token |
| `PANEL_VERIFY_SSL` | `true` für gültige Zertifikate, `false` für Self-Signed |
| `PANEL_TIMEOUT` | HTTP-Timeout in Sekunden (Standard `15`) |
| `DATABASE_URL` | Asynchrone SQLAlchemy-URL (Standard `sqlite+aiosqlite:///data/bot.db`) |
| `CUSTOM_SUB_URL` | Optionale benutzerdefinierte Subscription-Basis-URL |
| `ENFORCER_INTERVAL_SECONDS` | Prüfintervall für Kontingent/Ablauf in Sekunden (Standard `60`) |
| `NOTIFY_INTERVAL_MINUTES` | Intervall für Kunden- und Serverwarnungen in Minuten (Standard `15`) |
| `CLEANUP_INTERVAL_MINUTES` | Bereinigungsintervall abgelaufener Clients in Minuten (Standard `60`) |

---

## Bot-Befehle

| Befehl | Bereich | Funktion |
| --- | --- | --- |
| `/start` | Privat | Shop-Menü öffnen (inkl. Empfehlungs- & Kampagnen-Links) |
| `/menu` | Privat | Zurück zum Hauptmenü |
| `/lang` | Privat | Sprache wechseln (`Deutsch` / `English` / `فارسی`) |
| `/admin` | Privat (Admin) | Admin-Verwaltungspanel öffnen |
| `/setreceiptgroup` | Gruppe (Admin) | Aktuelle Gruppe als verifizierte Zahlungsbeleg-Gruppe verknüpfen |

---

## Tests & Code-Qualität

```bash
pytest
ruff check .
ruff format --check .
```
