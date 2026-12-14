# Architecture / Архитектура

## Overview
```
 phone / browser (PWA, one JS bundle)            Netlify                       Supabase (Postgres)
┌─────────────────────────────┐   HTTPS    ┌──────────────────────┐   REST   ┌───────────────────────────┐
│ src/app.js + src/modules/*  │──────────▶│ static files + SW      │         │ tables with RLS            │
│ MapLibre GL (vendored)      │            │ functions/auth-otp     │──────▶  │ SECURITY DEFINER RPCs      │
│ Service worker (offline)    │──── REST ─▶ (service_role only here)│  service│ storage (private buckets)  │
└─────────────────────────────┘            │ functions/ihti (LLM)   │         └───────────────────────────┘
        │ anon key + user JWT              └──────────────────────┘
        └────────────────────── direct REST/RPC with the user's JWT ───────────────────────▶
```
- **Client**: a single-page PWA built by `build.py` from `src/app.js` plus `src/modules/*.js` (concatenated by file name). Heavy, rarely used parts are *lazy* (`src/lazy/*.js`, loaded with `lazyLoad('name')`): Bible reader, PRO screen, moderator panel. The first-screen budget is 330 KB gzip (`test/stage32_load.py`).
- **Authorization lives in the database.** The client only holds the public anon key and the user's JWT. Every table has RLS; privileged operations are `SECURITY DEFINER` functions with `search_path=''` and explicit grants.
- **Server functions** hold the only secrets: the email-code sign-in handler and the assistant proxy.
- **Map stack**: MapLibre GL + OpenFreeMap tiles; search = own church catalog + Photon (suggestions) + Nominatim (on explicit request); routes via OSRM. All free public services with usage policies.

## Diagrams

### Sign-up, consent and publishing
```mermaid
sequenceDiagram
  participant P as Person (PWA)
  participant F as auth-otp function
  participant D as Postgres (RLS)
  P->>P: ticks "I am 16+" (required) and optionally "explicit consent: religious data"
  P->>F: e-mail + password, signup/start (rate-limited in PostgreSQL)
  F-->>P: one-time code by e-mail (no link, no password)
  P->>F: code, signup/verify
  F-->>P: confirmed
  P->>D: sign-in, then rpc record_consent(age16, religious)
  D-->>P: stored in user_consents (own row only)
  P->>D: insert prayer/post/meeting
  D-->>P: allowed only with active consent (trigger consent_required)
  P->>D: rpc withdraw_religious_consent(erase=true)
  D-->>P: consent withdrawn, religious content erased
```

### Account deletion and file purge
```mermaid
flowchart TD
  A[delete_me RPC] --> B[remember e-mail hash if a ban is active]
  B --> C[queue Storage files in sob_private.storage_purge]
  C --> D[delete auth.users row - cascade removes personal data]
  C --> W[purge worker: Storage API, retries with growing back-off]
  W -->|12 failures| X[dead-letter, visible in purge_stats]
  W -->|done| Y[cleaned after 30 days by retention_cleanup]
```

### Who can see what (server-enforced)
```mermaid
flowchart LR
  subgraph Client
    K[anon key + user JWT]
  end
  subgraph Postgres
    T[tables with RLS]
    R[SECURITY DEFINER RPCs<br/>search_path empty]
    S[sob_private schema<br/>hashes, purge queue, rate counters<br/>no grants to clients]
  end
  K --> T
  K --> R
  R --> S
  K -. denied .-> S
```

### Test pyramid
```mermaid
flowchart BT
  A[Isolated PostgreSQL: RLS, triggers, migrations, rollbacks, bypass attempts]
  B[Node tests: serverless functions, rate limiter, properties]
  C[Playwright Chromium on mocked servers: UI flows]
  D[Life simulator: virtual residents on the real schema]
  E[Real-service checks - maintainers' laptop: live test Supabase, WebKit, real phones]
  A --> B --> C --> D --> E
```
Levels A–D run automatically in CI; level E is manual and is reported separately in the Quality Center.

## Data model highlights (see `migrations/`)
- `profiles` (public columns only), `prayers` (author id not readable through the API), `posts`, `meets` + `meet_private` (exact address only after approval), `cells` (groups), `chats`/`messages`, `follows`/`blocks`.
- Moderation: `reports` (server fills author, target and excerpt; clients cannot forge them), `moderation_log` (append-only), `user_sanctions`, `app_moderators`; the owner role is `app_admins`.
- Account deletion: `delete_me()` (migrations 028, 031) deletes the caller and cascades; Storage files go to a purge queue with retries.
- Consent and export: `user_consents`, `record_consent`, `withdraw_religious_consent`, `export_my_data` (migration 032); publishing religious content requires an active consent (trigger `consent_required`).
- Blocks and bans: server-side RLS (031); a salted hash of the normalised e-mail (≤365 days, auto-deleted) stops re-registration with the same address.
- Sign-in rate limits: shared counters in PostgreSQL (migration 027); only HMAC keys are stored.

## Testing strategy
| Layer | Tools | Notes |
|---|---|---|
| Browser UI | Playwright (Chromium), mocked REST | `test/stage*.py` — one suite per feature; server is mocked, so these verify the client only |
| Database & RLS | isolated local PostgreSQL via `test/pgstand.py` | stubs `auth.users`, `auth.uid()`, JWT claims, storage; one test file per migration |
| Server functions | Node tests with a fake database | `test/*.test.mjs` |
| Properties | fast-check | limiter invariants (`test/property`) |
| Simulation | `tools/simulator/` | 20 named residents (up to 100 on an isolated DB) act on the real schema; failures are saved with a replay command |
| Budgets | `test/bundle_budget.py`, `test/stage32_load.py` | script weight and first-screen size |
Every bug found gets a failing regression test first. Tests that depend on wall-clock time follow `test/` stability rules (no sleeps for correctness).

## Notes that may help other PWA/Supabase projects
- **Service worker + extra HTML pages**: navigation requests to other static pages (e.g. `privacy.html`) must not overwrite the cached `index.html` — see `src/public/sw.js` and `test/sw_static_pages.test.mjs`.
- **Map attribution** is rendered without `innerHTML` (`safeAttribControl`) because an old MapLibre version had an XSS advisory; see `test/map_attrib_xss.py`.
- **Recurring events** are computed in the series' own time zone, not the phone's (`test/recurrence_tz.test.mjs` runs under five zones).
- **Isolation of environments**: the database address is injected at build time only and the production project is rejected by the build; stored addresses on the device are never trusted.
- **Local PostgreSQL traps**: `dec` is a reserved word; an OUT parameter named `found` collides with PL/pgSQL `FOUND`.

## Русская версия
Клиент — один PWA (`src/app.js` + `src/modules`), сборка `build.py`. Авторизация — в базе: у всех таблиц RLS, привилегированные действия — функции `SECURITY DEFINER` с пустым `search_path`. Секреты только у серверных функций Netlify. Тесты: Playwright (интерфейс на моках), изолированный PostgreSQL для каждой миграции, Node-тесты функций, property-тесты, симулятор «Жизнь», бюджеты веса. Каждая найденная ошибка — сначала тест, потом исправление.
