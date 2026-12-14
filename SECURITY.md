# Security policy / Политика безопасности

## Reporting a vulnerability / Как сообщить об уязвимости
**Please do not open a public issue for security problems.**
Use GitHub → *Security* → *Report a vulnerability* (private advisory) on this repository.
If that is unavailable, contact the maintainers at the address shown on the repository profile.
Please include: affected component and version, steps to reproduce, impact, and (if you have it) a suggested fix.

**Пожалуйста, не создавайте публичный issue об уязвимости.**
Используйте GitHub → *Security* → *Report a vulnerability* (закрытое сообщение). Укажите компонент и версию, шаги воспроизведения, последствия.

We aim to acknowledge reports within **7 days** and to share a plan or fix within **30 days**, and we will credit reporters who wish to be named.

## Scope / Что в области проверки
In scope: this repository's code and migrations — Row Level Security rules, `SECURITY DEFINER` functions, the email-code sign-in handler (`netlify/functions/auth-otp.mjs`), the assistant proxy (`netlify/functions/ihti.mjs`), the web client (XSS, service worker, storage), moderation and account-deletion flows.
Out of scope: attacks on third-party services (Supabase, Netlify, OpenFreeMap, Photon, Nominatim, OSRM, Groq), social engineering, denial of service by volume, and **any deployment you do not own**.

## Rules for testers / Правила для проверяющих
- Test only your **own** deployment or a local copy. Do **not** probe other people's production services.
- Do not access, modify or exfiltrate other users' data. Use synthetic data.
- Stop and report as soon as you can demonstrate the issue; do not escalate further.
- Never include real secrets in a report.

## Design principles (what you can rely on)
- The client contains **only a public anon key**; the `service_role` key, SMTP credentials, the OTP pepper and the assistant API key exist only in server environment variables.
- Authorization lives in the database: **RLS on all application tables**, `SECURITY DEFINER` functions with an empty `search_path`, and least-privilege grants.
- Anonymous prayers do not expose the author's id through the API; exact meeting addresses are in separate tables readable only after host approval.
- The app creator/owner is a **server-side role** (`app_admins`), not an email address in code.
- Sign-in codes: server-side counters (shared PostgreSQL), HMAC-hashed keys, identical responses for existing and non-existing e-mails.
- Account deletion (`delete_me`) removes personal data and cascades to related records; it can only delete the caller.
- Moderation decisions are written to an append-only log.

## Known limitations / Известные ограничения
- Ban evasion is only partly covered: a suspended or banned user cannot register again **with the same e-mail address** (a salted hash is kept for at most 365 days and deleted automatically; Gmail dots, `+tags` and case are normalised), but a **different** address is not detected. Stronger measures (device or phone checks) would add personal data and are deliberately not implemented.
- Blocking and suspension are enforced by the database (RLS and triggers, migrations 029 and 031); the isolated test stand checks this, but it has not yet been verified against a live Supabase project by an independent party.
- Age (16+) is a self-declaration; the server stores the declaration and its time, it cannot verify age.
- Free map services (OpenFreeMap, Photon, Nominatim, OSRM) have usage policies and no SLA.
- Web Push is implemented but **not yet verified on real devices or a live Supabase project**: opt-in only, empty (content-free) signals, subscriptions stored server-side without client read access; the signal itself still reveals to Google/Apple/Mozilla that *a notification was sent to a device*. Real iPhone and Android verification is pending.

## Supported versions
Only the latest commit on `main` is supported until a stable release is tagged.
