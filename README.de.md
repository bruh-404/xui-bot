# xui-bot

[English](README.md) | [Deutsch](README.de.md) | [فارسی](README.fa.md)

Telegram-Shop- und Verwaltungs-Bot für das **[MHSanaei/3x-ui](https://github.com/MHSanaei/3x-ui)**-Panel. Der Bot verbindet sich lokal oder von einem **separaten Remote-Server** über die REST-API mit dem Panel, ermöglicht Endnutzern den Kauf von VPN-Tarifen über ein integriertes Wallet und automatisiert Kontingentkontrolle, Testzugänge, Empfehlungsrabatte sowie monatliche Finanzberichte.

---

## Unterstützte 3x-ui-Versionen

- **Offizielles Panel-Repository:** [https://github.com/MHSanaei/3x-ui](https://github.com/MHSanaei/3x-ui)
- **Getestete Versionen:** `v3.10.x` (verifiziert mit `v3.10.2`) und `v3.11.x` (verifiziert mit `v3.11.0`)
- Unterstützt **Cookie + CSRF + 2FA**-Authentifizierung mit automatischer Wiederanmeldung (`401`/`404`) sowie **Bearer API Token**.
- Betrieb sowohl direkt auf dem Panel-Host als auch auf einem **eigenständigen Server** über HTTP/HTTPS möglich.

---

## Funktionsumfang

### Kundenbereich (`/start`)
- **Automatische Registrierung & Willkommensangebote:** Speichert alle Nutzer beim `/start` in SQLite und zeigt automatisch aktive Rabattcodes sowie Empfehlungsaktionen an.
- **Konfigurationskategorien & Pakete:** Dynamische Kategorien (z. B. Tunnel, International, Direkt) mit zugewiesenen Inbounds, festen Paketen (inkl. unbegrenztem Traffic mit `limitIp` / `limitHwid`) sowie flexibler GB-Bestellung zum individuellen Preis pro GB.
- **Wallet & Überweisungsprüfung:** Kunden laden ihr Guthaben in Toman auf und senden ein Foto oder einen Transaktionstext als Beleg. Der Bot leitet den Beleg mit `Accept`- und `Reject`-Buttons an einen Admin-Prüfkanal weiter.
- **Meine Pakete:** Anzeige aktiver Abos inklusive verbleibendem Datenvolumen (bzw. unbegrenzt), verbleibender Laufzeit, Subscription-Link, einzelnen Config-Links und QR-Code.
- **Getrennte Testzugänge pro Kategorie:** Einstellbares Volumen, Stundenlaufzeit, `limitIp`, automatische Löschfrist sowie Wahl zwischen unabhängigem Testlimit pro Typ oder globalem Limit (einmalig, wöchentlich, monatlich oder alle N Tage).
- **Empfehlungsprogramm & Rabattcodes:** Persönliche Einladungslinks, Zähler der eingeladenen und kaufenden Nutzer, Meilenstein-Belohnungen (z. B. je 5 Einladungen ein persönlicher 50.000-Toman-Code mit Sperre bis zur Einlösung) sowie zeitbegrenzte, Erstkauf-, Prozent-, Festbetrag- und benutzergebundene Gutscheine.
- **Rundnachrichten & Support:** Kontaktbutton für Admin-IDs und Broadcast-Funktion an alle registrierten Nutzer.

### Verwaltung, Automatisierung & Finanzen (`/admin`)
- **Einzel-Admin-Steuerung:** Verwaltung von Kategorien, Inbounds, Paketen, gefilterten Nutzerlisten (Tunnel / International / Test / Alle), Hinzufügen/Ändern/Zurücksetzen von Volumen und Laufzeit, Sperren und zweistufiges Löschen.
- **Enforcer & Benachrichtigungen:** Summiert alle 60 Sekunden den Verbrauch über alle Inbounds eines Nutzers (unter Berücksichtigung von `totalGB = 0`), sendet Warnungen **1 Tag vor Ablauf** und bei **< 1 GB Restvolumen** und entfernt abgelaufene Accounts nach konfigurierbaren Tagen automatisch aus dem Panel.
- **Serverkosten & Monatlicher Finanz-Excel-Report (RTL):** Erfassung beliebig vieler fester monatlicher Serverkosten inklusive Kauf- und Verlängerungsdatum sowie variabler GB-Einkaufskosten pro Kategorie (z. B. kostenpflichtiges Tunneling vs. kostenloses International). **2 Tage vor Ablauf jedes Servers** wird automatisch eine mehrblättrige Excel-Auswertung (Transaktionen, Gesamtumsatz, feste Serverkosten, variable Traffic-Kosten und Reingewinn) an den Admin gesendet.

---

## Voraussetzungen

- **Betriebssystem:** Ubuntu 20.04+ oder Debian 11+ (für `install.sh` mit systemd)
- **Python:** `3.11` oder neuer (`python3`, `python3-venv`, `python3-pip`)
- **Systempakete:** `curl`, `git`
- **Zugangsdaten:**
  - Telegram-Bot-Token über [@BotFather](https://t.me/BotFather)
  - Numerische Telegram-ID des Administrators
  - Erreichbares `MHSanaei/3x-ui`-Panel (`v3.10.x` oder `v3.11.x`)

---

## Installation mit `install.sh`

### Schnelle Installation (Ubuntu / Debian)

```bash
git clone https://github.com/bruh-404/xui-bot.git
cd xui-bot
chmod +x install.sh
sudo ./install.sh
```

Das Skript fragt schrittweise ab:
1. Telegram-Bot-Token
2. Numerische Telegram-ID des Admins
3. Vollständige URL des `3x-ui`-Panels (inklusive Port und `webBasePath`, z. B. `https://panel.example.com:2053/path`)
4. Benutzername, Passwort (versteckte Eingabe), optionales 2FA-Geheimnis und TLS-Prüfung

Anschließend übernimmt `install.sh` automatisch:
- Installation der Systemabhängigkeiten und Einrichtung von `/opt/xui-bot/.venv`
- Sicheres Schreiben der Datei `.env` (`chmod 600`)
- Live-Verbindungstest zum Panel via `scripts/preflight.py` (Login, Versionserkennung, Inbound-Abruf)
- Ausführung der Datenbankmigrationen (`alembic upgrade head`)
- Einrichtung und Start des Dienstes `/etc/systemd/system/xui-bot.service`

### Verwaltungsbefehle

```bash
sudo ./install.sh status       # Dienststatus und aktuelle Logs anzeigen
sudo ./install.sh update       # Code aktualisieren, Pakete/Migrationen ausführen & neu starten
sudo ./install.sh reconfigure  # Zugangsdaten neu setzen, testen & neu starten
sudo ./install.sh uninstall    # Optionales DB-Backup anlegen & Dienst/Verzeichnis entfernen
```

### Manuelle Installation

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
python -m bot.main
```

---

## Verzeichnisstruktur

```text
xui-bot/
├── bot/
│   ├── main.py                 # Startpunkt, Dependency-Wiring & Scheduler
│   ├── config.py               # Pydantic-Konfiguration (.env)
│   ├── db/                     # SQLAlchemy-2-Modelle, Repositories & Alembic-Migrationen
│   ├── panel/                  # HTTP-Client (Session/CSRF/Bearer) & Adapter (v3.10 / v3.11)
│   ├── services/               # Shop, Wallet, Rabatte, Enforcer, Finanzen, Excel & Abrechnung
│   ├── handlers/               # Telegram-Router & Zugriffs-Middleware
│   └── ui/                     # Inline-Keyboards, persische Texte, Formatierer & QR
├── scripts/preflight.py        # Vorab-Verbindungsprüfung zum 3x-ui-Panel
├── docs/panel-api-notes.md     # Dokumentation der 3x-ui REST-Endpunkte
├── tests/                      # Automatisierte Unit- & End-to-End-Tests
├── install.sh                  # Interaktives Installationsskript
├── xui-bot.service             # systemd-Service-Vorlage
├── alembic.ini                 # Alembic-Konfiguration
├── pyproject.toml              # Pytest- & Ruff-Konfiguration
└── requirements.txt            # Python-Abhängigkeiten
```

---

## Tests ausführen

```bash
pytest
ruff check .
```
