# Changelog / История изменений

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) in spirit; there are no tagged releases yet (pre-1.0). Dates are 2026. Entries describe what exists in the repository and how it was checked; "isolated" means an isolated local PostgreSQL stand or mocked servers — **not** a live Supabase project, a real iPhone or a real Android phone.

## [Unreleased]
### Added
- **Age 16+** declaration at registration and a **separate, explicit, withdrawable consent** for processing data that reveals religious beliefs (GDPR Art. 8 and 9); migration 032 (`user_consents`, `record_consent`, `withdraw_religious_consent`, publish-blocking trigger). Checked on the isolated stand.
- **Export of personal data** as JSON (`export_my_data`, Art. 15 and 20) with an explicit table allow-list and a coverage test that fails when a new table is not classified. Checked on the isolated stand.
- Settings section "Consents and my data" (lazy part `src/lazy/privacy.js`).
- Public documents for developers: mission, components list, roadmap 2027, architecture diagrams, issue and pull-request templates, CI workflow.
### Changed
- Minimum age 13 → **16**; privacy policy and terms updated.

## 2026-12-13
### Added
- Migration 031: server-side blocks (RLS), ban-evasion guard by salted e-mail hash (≤365 days, auto-deleted), reliable Storage purge queue with retries, retention clean-up; migration order guards for 028–031; chain test with reverse rollback.
- Report/moderation (029): reports, decision log, sanctions, "ban" decision, quiz removal.
- "Report a bug" (030) with server-side sanitising.
- Direct-API bypass test (privilege escalation, spoofed authors, private tables, banned-user writes, e-mail variants).
- Real-service check script for a *test* Supabase project with a leaky-fake-server self-test (not yet run against a live project).
- Quality Center: three confidence levels (automatic / real / unverified) and per-risk-area table.
### Fixed
- `blocked_either` leaked other people's blocks; ban did not cover quizzes, prayer support and meeting requests; missing retention for ban hashes; purge tool could target a non-test project.
- Public-copy tooling: owner e-mail, project references and non-free assets are replaced; scanner added.

## 2026-12-10 … 12-12
- Environment isolation: database address only at build time; production project rejected by the build.
- Registration only by e-mail one-time code; shared PostgreSQL rate limits (027); delete-account RPC (028).
- Row Level Security hardening (018, 020–026), PRO entitlements on the server, least-privilege grants, capacity lock for meetings.
- Map attribution without `innerHTML` (MapLibre advisory), meeting recurrence in the series' time zone, "life simulator" with social actions and network chaos.
- New interface "Astra" (opt-in), Bible reader (Synodal text), PRO screen without payment.

## 2026-11-27 … 12-09
- First version: PWA, map of meetings and cells, church catalog (OpenStreetMap), chats, prayers, onboarding tour, assistant "Ihti" (server-side proxy), sound system, dark theme.
- Quality Gate: Playwright UI suites, isolated PostgreSQL tests per migration, Node function tests, security scans (semgrep, gitleaks), bundle budgets.

## Русская версия
Версий с тегами ещё нет. Последнее: возраст 16+, отдельное явное согласие на религиозные данные с отзывом, выгрузка своих данных, документы для разработчиков (миссия, компоненты, дорожная карта, схемы, шаблоны, CI). Ранее: серверные блокировки, защита от повторной регистрации по хешу почты, надёжное удаление файлов, жалобы и модерация, тест обхода через прямые запросы, изоляция окружений, вход по коду, усиление RLS, безопасная атрибуция карты, симулятор «Жизнь». «Изолированно» — значит на локальной базе и моках, а не на живом Supabase, настоящем iPhone или Android.
