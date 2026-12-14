# Installation / Установка

You only need a free tier of everything below. **Never use a production database for development.**

## Requirements
Python 3.11+, Node.js 22+, a PostgreSQL server (only for the database tests), Chromium for Playwright (`pip install playwright && playwright install chromium`), `ffmpeg` (only to regenerate sounds). Optional: a Supabase project and a Netlify site.

## 1. Build the app (no backend)
```bash
git clone <your fork> sobranie && cd sobranie
python3 build.py            # → dist/web (PWA) and dist/sobranie.html (single file used by tests)
python3 -m http.server -d dist/web 8080
```
Without a database configuration the app starts with a stub address (`sobranie-local.invalid`): the interface works, cloud features do not.

## 2. Create your own Supabase project
1. Create a project; note the **URL** and the **anon (public) key**. Keep the `service_role` key secret.
2. Choose who the owner will be: sign up in the app with your e-mail, confirm it, then in the SQL editor run `select set_config('sob.creator_email','you@example.com',false);` **before** applying migration `003`. (Or insert your user id into `public.app_admins` afterwards.)
3. Apply `migrations/001_*.sql … 033_*.sql` in numeric order (026–033 each check that the previous one is present). Files named `*_rollback.sql`, `*_verify.sql`, `*_precheck.sql` are helpers, not part of the sequence. Migration `025` (permanent PRO for the owner) is an optional proposal: skip it unless you want that behaviour and have read its header.
4. In Authentication → URL Configuration add your site address to *Redirect URLs*. Set the e-mail code length to **8** (constant `OTP_LEN` in `src/app.js` must match).

## 3. Build with your database
The build reads the database from environment variables (the names are historical — they work for any non-production environment):
```bash
CONTEXT=deploy-preview \
SOBRANIE_TEST_SUPABASE_URL=https://<your-ref>.supabase.co \
SOBRANIE_TEST_SUPABASE_ANON_KEY=<anon-or-publishable-key> \
python3 build.py
```
The key must be the **public** one (the build refuses anything else).

## 4. Serverless functions (optional)
`netlify/functions/auth-otp.mjs` (email-code sign-in) needs: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `OTP_PEPPER` (long random string), `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM`; apply migration `027` first (shared rate counters).
`netlify/functions/ihti.mjs` (assistant) needs `GROQ_API_KEY` and is disabled in production builds unless you enable it. These values live **only** in the host's environment settings — never in the repository.

`netlify/functions/push-send.mjs` (optional Web Push, scheduled every 2 minutes on a published site): apply migration `033`, run `node tools/gen_vapid.mjs` once (prints a key pair to your terminal only), then set `VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY`, `VAPID_SUBJECT` (`mailto:` or `https:` address), `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` in the host settings, and give the build the same public key as `VAPID_PUBLIC_KEY`. Without them the app simply hides push.
Optional "Source code" link in the app (AGPL §13): build with `SOURCE_URL=https://github.com/<you>/<your-fork>` — see `docs/SOURCE_LINK.md`.

## 5. Run the tests
```bash
SOB_NO_SRI=1 python3 build.py      # build for tests
python3 test/quick_check.py        # ~1–2 min
python3 test/run_all.py            # everything (browser, isolated PostgreSQL, simulator)
```
Database tests start their own temporary PostgreSQL (`test/pgstand.py`) on a local port — they never connect to a cloud project. Some tests need the Bible data and the recorded assistant voice, which are not part of the public repository (see `ASSETS.md`); they are skipped.

## Troubleshooting
- *Map is empty*: the free tile/search services need internet access and have usage limits.
- *Sign-in code rejected*: the code length in Supabase must equal `OTP_LEN`.
- *Browser tests time out on slow machines*: run suites one by one (`python3 test/<name>.py`).

---
## Русская краткая версия
Нужно: Python 3.11+, Node 22+, PostgreSQL (для тестов базы), Chromium для Playwright.
1. `python3 build.py` — сборка в `dist/web`. 2. Создайте **собственный** проект Supabase; перед миграцией 003 задайте `sob.creator_email` (или добавьте себя в `app_admins`); примените `migrations/` по порядку. 3. Сборка с базой: `CONTEXT=deploy-preview SOBRANIE_TEST_SUPABASE_URL=… SOBRANIE_TEST_SUPABASE_ANON_KEY=… python3 build.py`. 4. Серверные ключи — только в переменных окружения хостинга. 5. Тесты: `python3 test/run_all.py`.
