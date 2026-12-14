# Mission and public benefit / Миссия и общественная польза

## Why this project exists
Faith communities — small house groups, immigrant congregations, people who have just moved to a new country — often live where the usual tools do not fit. Social networks mix prayer with advertising and tracking; church-management systems serve large organisations, not a person looking for a prayer meeting nearby. **SOBRANIE** (Russian: "assembly, gathering") helps people **find and safely join** prayer meetings, house groups and churches, ask for prayer, and read the Bible — without selling their data.

The project began as a tool for one Russian-speaking community in Kiel, Germany, whose members do not speak German and found it hard to locate each other. It is young (first commit 27 November 2026), has no public user base yet, and is being built in the open so that its safety engineering can be reviewed and reused.

## Public benefit
1. **Privacy and safety for a sensitive audience.** Religious belief is a *special category* of personal data (GDPR Art. 9). SOBRANIE treats it that way: explicit, separate, withdrawable consent; a one-tap export of one's data; real account deletion including files; anonymous prayer requests whose author id is not readable through the API; exact meeting addresses released only after the host approves; server-side blocking and moderation; no advertising, no data sales.
2. **Safe meeting of strangers.** People are invited to gatherings in private homes. The design (approval-based access, private address tables, reports, moderator decision log, bans that survive account re-creation with the same e-mail) is documented and tested, so other community projects can learn from it.
3. **Free, open building blocks.** Several pieces are useful outside this app (see [COMPONENTS.md](COMPONENTS.md)): an isolated PostgreSQL stand that imitates Supabase auth to test Row Level Security without a cloud project; a shared server-side rate limiter; a "life simulator" that runs virtual residents against the real schema; a migration chain with order guards and rollbacks; a sanitised public-export tool with a secrets scanner.
4. **Honest quality reporting.** A "Quality Center" separates *automatic tests*, *checks against real services* and *what is still unverified*. We state plainly what has **not** been tested (for example: real iPhone and Android devices, a live Supabase project, push notifications).
5. **Accessibility for migrants.** The interface is currently Russian; an English interface and further languages are on the [roadmap](../ROADMAP.md) so that diaspora communities can reuse the project.

## What it is not
Not a social network, not an advertising platform, not a church-management system, and not a replacement for pastoral care. It does not rank people, does not profile users and does not sell or share data for marketing.

## Principles
- **Privacy by design** — collect the minimum; special-category data only with explicit consent; the user can leave with their data at any time.
- **Safety first** — server-enforced rules; every bug gets a regression test before the fix.
- **Radical honesty** — no invented users, reviews, statistics or test results; limits are written down.
- **Free to run** — the reference deployment needs no paid service (free tiers of Supabase and Netlify, free map services used within their policies).
- **Respect** — for people of every background; see the [Code of Conduct](../CODE_OF_CONDUCT.md).

## Русская версия
**Собрание** помогает людям **находить и безопасно посещать** молитвенные встречи, домашние группы и церкви, просить о молитве и читать Библию — без продажи данных. Проект начат для русскоязычной общины в Киле (Германия), где многие не знают немецкого. Религиозные убеждения — особая категория данных (ст. 9 GDPR), поэтому в приложении отдельное явное согласие с отзывом, выгрузка своих данных, настоящее удаление аккаунта, анонимные молитвы, адреса домашних встреч только после одобрения хозяина, серверные блокировки и модерация. Проект молодой (первый коммит 27.11.2026), публичных пользователей пока нет; всё, что не проверено (настоящие iPhone/Android, живой Supabase, push), прямо отмечено как непроверенное.
