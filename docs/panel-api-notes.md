# MHSanaei/3x-ui REST API Notes

Technical reference verified against **[MHSanaei/3x-ui](https://github.com/MHSanaei/3x-ui)** tags `v3.10.2` and `v3.11.0`.

## Authentication & Session Handling

1. **Cookie Session + CSRF + 2FA:**
   - Login: `POST {basePath}/login` with JSON body `{"username": "...", "password": "...", "twoFactorCode": "..."}`
   - CSRF Token: `GET {basePath}/csrf-token` -> `X-CSRF-Token` header on state-changing requests (`POST`, `DELETE`)
   - Header `X-Requested-With: XMLHttpRequest` ensures unauthenticated/expired sessions return HTTP `401` instead of `404` (both `401` and `404` are handled with locked re-login).

2. **Bearer API Token:**
   - Header: `Authorization: Bearer <API_TOKEN>` (bypasses CSRF checks when token scope permits).

## Core Endpoints

All routes are relative to `PANEL_URL` (including `webBasePath` if configured).

| Operation | Method & Path | Notes |
| :--- | :--- | :--- |
| Server Status & Version | `GET /panel/api/server/status` | Exposes `obj.panelVersion`, CPU, memory, and Xray state |
| Panel Settings & Sub URI | `POST /panel/api/setting/all` | Falls back to `/panel/setting/all` on older setups |
| List Inbounds & Stats | `GET /panel/api/inbounds/list` | Returns inbounds with embedded `clientStats` |
| Add Client | `POST /panel/api/clients/add` | Body `{"client": {...}, "inboundIds": [...]}`; supports `totalGB` (bytes, `0` = unlimited), `expiryTime` (ms), `limitIp`, `limitHwid`, `subId`, `tgId` |
| Update Client | `POST /panel/api/clients/update/{email}` | Optional query `?inboundIds=1,2` |
| Delete Client | `POST /panel/api/clients/del/{email}` | Query `?keepTraffic=0` |
| Reset Client Traffic | `POST /panel/api/clients/resetTraffic/{email}` | Resets `up` and `down` counters |
| Client Traffic | `GET /panel/api/clients/traffic/{email}` | Returns `up`, `down`, `total` bytes |
| Sub Links | `GET /panel/api/clients/subLinks/{subId}` | Returns array of config URLs |
| Fetch Subscription Raw | `GET {subURI}/{subId}` | Standard `User-Agent`, Base64-decoded fallback |

## Version Differences (`v3.10.x` vs `v3.11.x`)

- `v3.11.0` adds `GET /panel/api/clients/get/subId/{subId}`, `GET /panel/api/clients/links/{email}`, `POST /panel/api/clients/onlines`, and `limitHwid` device-slot enforcement across shared `subId` records.
- `v3.10.2` uses `subLinks/{subId}` and `limitIp` for multi-user connection limits.
