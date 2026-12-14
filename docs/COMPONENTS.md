# Reusable open components / Открытые компоненты для других разработчиков

These pieces are **not yet published as separate packages**; you can copy them from this repository (under AGPL-3.0, see the README). Each entry says where it is, what it does, how it is tested and what is **not** proven.

| Component | Path | What it gives you | Tested by | Not proven |
|---|---|---|---|---|
| **Isolated PostgreSQL stand for Supabase-style RLS tests** | `test/pgstand.py`, `test/sql/supabase_default_privs.sql` | Starts a throw-away local PostgreSQL, stubs `auth.users`, `auth.uid()`, JWT claims and roles (`anon`, `authenticated`), applies your migrations and lets you run SQL "as a user". Lets you test RLS and `SECURITY DEFINER` functions without a cloud project | every `test/db_*.py` | Behaviour of the real Supabase platform (extensions, hosted auth) — verify separately |
| **Migration chain with order guards, rollbacks and chain test** | `migrations/026_*.sql` … `migrations/033_*.sql`, `test/db_chain_026_033.py` | Each migration refuses to run if its predecessor is missing; reverse rollback and re-apply are tested by snapshot equality | `test/db_chain_026_033.py` | Applying to a live project (laptop step documented) |
| **Shared server-side rate limiter in PostgreSQL** | `netlify/lib/otp-rate.mjs`, `migrations/027_otp_rate_limit.sql` | Counters shared by all serverless instances; only HMAC keys stored; identical answers for existing and non-existing e-mails | `test/auth_otp.test.mjs`, `test/db_027_rate_limit.py`, property tests | Load beyond the isolated stand |
| **E-mail one-time-code sign-in handler** | `netlify/functions/auth-otp.mjs` | Code issue/verify with lockout, resend limits, no password in mail | `test/auth_otp.test.mjs`, `test/stage_register_otp.py` | Real mail delivery |
| **Account deletion with a reliable file-purge queue** | `migrations/028_delete_me.sql`, `migrations/031_blocks_bans_purge.sql`, `netlify/functions/purge-storage.mjs`, `tools/purge_storage.mjs` | One `delete_me()` removes the account and queues Storage files; a worker retries with growing back-off, dead-letters after 12 tries, 30-day cleanup | `test/db_031_blocks_bans_purge.py`, `test/fn_purge_storage.test.mjs` | A live Storage API |
| **Ban evasion guard by e-mail hash** | `migrations/031_blocks_bans_purge.sql` | Salted hash (≤365 days, auto-deleted) of the normalised e-mail blocks re-registration; Gmail dots/`+tags` handled | `test/db_031_blocks_bans_purge.py`, `test/db_bypass_direct_api.py` | Different e-mail addresses are not detected (by design) |
| **Consent (GDPR Art. 9) + data export + withdrawal** | `migrations/032_consents_export.sql`, `src/lazy/privacy.js` | Separate withdrawable consent, publish-blocking trigger, erase-on-withdraw, JSON export with an explicit table allow-list and a coverage test that fails when a new table is not classified | `test/db_032_consents_export.py`, `test/stage_privacy.py` | Not a legal opinion |
| **Direct-API bypass test** | `test/db_bypass_direct_api.py` | A pattern for attacking your own schema: privilege escalation, spoofed authors, private tables, banned-user writes | itself | — |
| **"Life simulator"** | `tools/simulator/` | 20 named virtual residents (generator up to 100) act on the real schema; failures are saved with a replay command | `test/sim_life_db.py` | Real users |
| **Real-service check script with a leaky fake server** | `tools/test_supabase_realcheck.py`, `test/realcheck_selftest.py` | Guarded script to verify a *test* Supabase project; its self-test proves the checks can fail (deliberately leaky server variants are detected) | `test/realcheck_selftest.py` | Not run against a live project yet |
| **XSS-safe map attribution control** | `safeAttribControl` in `src/app.js`, `test/map_attrib_xss.py` | Renders attribution without `innerHTML` (MapLibre 4.7.1 advisory GHSA-jrc7-96c5-q579) | `test/map_attrib_xss.py` | — |
| **Recurring meetings in the series' own time zone** | `occDates(…, tz)` in `src/app.js`, `test/recurrence_tz.test.mjs` | Occurrences computed in the series zone, not the phone's; tested under five zones and DST changes | `test/recurrence_tz.test.mjs` | — |
| **Service-worker pitfalls for multi-page PWAs** | `src/public/sw.js`, `test/sw_static_pages.test.mjs` | Extra static pages must not overwrite the cached app shell | `test/sw_static_pages.test.mjs` | — |
| **Quality Center generator** | `tools/quality_center.py` | One HTML page separating automatic tests / real-service checks / unverified areas, with history and per-risk-area table | `test/quality_center_test.py` (maintainers' repo) | — |
| **Sanitised public-export tool + secrets scanner** | `tools/make_public_copy.py` (maintainers' repo) | Creates a clean copy with placeholders, replaces non-free assets, scans for keys and private references, runs the full tests inside the copy | run on every export | — |

Contributions that turn any of these into a standalone package (with its own tests and docs) are very welcome — open an issue first.

## How to try a component / Как попробовать
Requirements: Python 3.11+, PostgreSQL server binaries (`initdb`, `postgres`) for the database stands, Node 20+ for `*.mjs` tests, Playwright for browser tests. The first command builds the app; every other command is independent.
```bash
SOB_NO_SRI=1 python3 build.py                      # builds dist/sobranie.html (needed by browser tests)
python3 test/db_033_push.py                         # PostgreSQL stand + RLS checks for Web Push
python3 test/db_chain_026_033.py                    # migration chain: order guards, rollback, re-apply
node test/fn_push_send.test.mjs                     # VAPID sender with a mocked network
node test/auth_otp.test.mjs                         # one-time-code handler + shared rate limiter
python3 test/sim_life_db.py                         # life simulator on an isolated database
python3 test/run_all.py                             # everything (about an hour on a laptop)
```
All database tests start a throw-away local PostgreSQL in `/tmp` and never connect to any remote project. A component entry is "documented" when it names its files, its tests and what is **not** proven; `test/components_check.py` verifies that every path above exists.

## Русская версия
Таблица выше — список частей проекта, которыми можно пользоваться отдельно: изолированный PostgreSQL для проверки RLS в стиле Supabase, цепочка миграций с проверкой порядка и откатом, общий ограничитель попыток входа, обработчик входа по коду, удаление аккаунта с надёжной очередью удаления файлов, защита от повторной регистрации по хешу почты, согласие по ст. 9 GDPR с отзывом и экспортом данных, тест обхода через прямые запросы, «симулятор жизни», скрипт реальной проверки с самопроверкой на дырявом сервере, безопасная атрибуция карты, повторы встреч в поясе серии, заметки по service worker, генератор Quality Center и инструмент безопасной публичной копии. У каждой строки указано, чем проверено и что **не** доказано.

## Web Push without a paid service / Web Push без платных сервисов
| Component | Paths | Tests | Not proven |
|---|---|---|---|
| VAPID (RFC 8292) signing + empty-payload sender with destination allow-list, in ~80 lines on Node's built-in `crypto` (no `web-push` dependency) | `netlify/functions/push-send.mjs`, `tools/gen_vapid.mjs` | `test/fn_push_send.test.mjs` | not run against real FCM/Mozilla/Apple services |
| Subscriptions + outbox schema with RLS, endpoint allow-list, device limit | `migrations/033_web_push.sql` | `test/db_033_push.py` | not applied to a live project |
| Opt-in client and service-worker handlers (content-free notification) | `src/lazy/push.js`, `src/public/sw.js` | `test/stage_push.py`, `test/sw_push.test.mjs` | no real device tested |
