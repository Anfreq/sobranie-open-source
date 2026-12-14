# Roadmap 2027 / Дорожная карта 2027

Honest planning, not promises: the project is young (first commit 27 Nov 2026), maintained by one person plus AI assistance, and priorities may change. Items marked **needs owner/device** cannot be finished by automated work alone. Status words: *done* (in the repository and tested on the isolated stand), *planned*, *research*.

## Foundation — done by end of 2026
- PWA with map of meetings and churches, groups, chats, prayers, Bible reader (Synodal text), moderation, account deletion — *done* (tested in Chromium on mocks and an isolated PostgreSQL).
- Server-side blocks, ban-evasion guard (same e-mail), reliable file purge, consent + export (migrations 026–032) — *done on the isolated stand*; applying them to a live test project is a **needs owner/device** step.

## Q1 2027 — verify on real systems
- Apply migrations 026–032 to a live *test* Supabase project and run the real-service check script (`tools/test_supabase_realcheck.py`) — **needs owner/device**.
- Re-run the WebKit mobile suite and test on a real iPhone (Safari and installed PWA) and a real Android phone (Chrome) — **needs owner/device**.
- Publish a first tagged pre-1.0 release; choose and add a license (decision: owner; analysis in `docs/LICENSE_COMPARISON.md`).
- Make the privacy documents complete: processor agreements reviewed, retention periods, records of processing — **needs owner**.
- Public issue tracker with "good first issue" labels; CI on every pull request (see `.github/workflows/ci.yml`).

## Q2 2027 — usable beyond one city
- **English interface** and a translation workflow (all UI strings in one catalogue) — *planned*.
- **Web Push notifications** (standard Web Push + VAPID, no paid service): subscriptions table with a destination allow-list, outbox without text, sender function with hand-written VAPID signing (no third-party dependency), opt-in UI — *implemented in December 2026, verified only on an isolated database and mocks*; Q1: verify on real Android/iPhone/desktop devices and a live test project, optional encrypted payloads only if they stay free of personal data.
- Accessibility audit (screen reader, contrast, focus order) and fixes — *planned*.
- Data export button already exists; add a machine-readable schema description for the export — *planned*.

## Q3 2027 — safer growth
- Moderation tooling: appeals, repeat-offender signals that do not rely on extra personal data, transparency report — *research*.
- Load and abuse testing on an isolated local database up to 100 simulated residents and beyond; query plans and indexes review — *planned*.
- Optional self-hosted Photon/OSRM instructions for communities that outgrow the free public map services — *research*.
- Independent security review (volunteer or community-funded) — *planned*; results published.

## Q4 2027 — distribution
- Android package (Capacitor/TWA) and Google Play closed testing — **needs owner**; the Play requirements list is tracked in the maintainers' release gate. No mobile build is started before the owner agrees.
- Packaging selected components as separate libraries (isolated PostgreSQL RLS stand, rate limiter, life simulator) with their own docs — *planned*.
- Additional interface languages contributed by communities.

## Not planned
Advertising, data sales, algorithmic feeds, analytics that track individuals, paid access to safety features.

## How to influence the roadmap
Open an issue with the *Feature request* template, describe the community need and the privacy impact. Security topics: see `SECURITY.md`.

## Русская версия
Планы честные, не обещания. **1 кв.:** проверить миграции 026–032 и скрипт реальной проверки на живом тестовом Supabase, перепрогнать WebKit, проверить на настоящих iPhone и Android, выпустить первую версию с тегом, выбрать лицензию, довести документы о данных (нужны владелец и устройства). **2 кв.:** английский интерфейс, Web Push без платных сервисов, аудит доступности. **3 кв.:** инструменты модерации (апелляции, прозрачность), нагрузочные и «злоумышленные» тесты на изолированной базе, независимая проверка безопасности. **4 кв.:** Android-сборка и закрытое тестирование Google Play (только с согласия владельца), выделение компонентов в отдельные библиотеки, новые языки. Не планируется: реклама, продажа данных, ленты с алгоритмами, слежка за людьми, платный доступ к безопасности.
