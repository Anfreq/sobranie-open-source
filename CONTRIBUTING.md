# Contributing / Как участвовать

Thank you for your interest! Contributions of code, tests, documentation, translations and accessibility improvements are welcome.

## Before you start
- Open an issue to discuss larger changes. Security problems: see `SECURITY.md` (private report).
- **Never** commit secrets, real user data, or real e-mail addresses. Use synthetic data only.
- Do not point tests at someone else's database. All DB tests run on an isolated local PostgreSQL.

## Workflow
1. Fork, branch from `main`.
2. **Bug fixes: write a failing regression test first**, then the fix. Tests are never weakened or deleted to get green; if a check becomes obsolete because of an agreed change, replace it and explain in the commit message.
3. Run the checks: `python3 build.py && python3 test/quick_check.py`, and the full `python3 test/run_all.py` before opening a pull request.
4. New database changes are **migrations** (`migrations/NNN_name.sql` + `NNN_rollback.sql` + a test using `test/pgstand.py`). Never edit an already-published migration. A new table needs RLS and an explicit explanation of who can read and who can write.
5. Keep changes focused: do not change unrelated screens, wording or visual design. The mark ΙΧΘΥΣ, the assistant character and the name are not licensed for reuse (see `docs/ASSETS.md`).
6. Scripture quotations must match the Synodal text (tests check this when the Bible data is installed).

## Good first contributions
- Tests for untested screens and edge cases; accessibility fixes (labels, contrast, focus order); documentation and translations (an English UI catalogue is planned).
- Components in `docs/COMPONENTS.md` that could become standalone packages.
- Look for issues labelled `good first issue` once the tracker is open.

## Project governance
The project is currently maintained by its founder (benevolent-dictator model). Decisions are explained in issues and pull requests. Changes that affect privacy, security or the database need a written rationale and tests; special-category data (religion) needs explicit consent in the design.

## Sign-off and licensing of contributions
By submitting a contribution you confirm that you wrote it (or have the right to submit it) and agree that it is provided under the project's license **and** that the project owner may also distribute it under other terms (for example a commercial license for the optional PRO edition). Add a `Signed-off-by:` line to each commit (`git commit -s`) to confirm the Developer Certificate of Origin (https://developercertificate.org/). A formal CLA may replace this once the license is finalized — see `docs/LICENSE_COMPARISON.md`.

## Style
Python: standard library first; JavaScript: no build step beyond `build.py`, no new runtime dependencies without discussion (first-screen budget is 330 KB gzip, enforced by `test/stage32_load.py`).

Спасибо! Принимаются код, тесты, документация, переводы. Перед крупными изменениями создайте issue. Не добавляйте секреты и данные настоящих людей. Каждая ошибка — сначала падающий тест, потом исправление. Миграции — только новые файлы с откатом и тестом. К коммитам добавляйте `Signed-off-by` (`git commit -s`).

## License of contributions
By opening a pull request you confirm that you wrote the change (or have the right to submit it) and that it is licensed under the same terms as the project, **AGPL-3.0-only**. Please sign off your commits (`git commit -s`, the Developer Certificate of Origin, https://developercertificate.org). Do not copy code, sounds, images or fonts from other projects unless their license is compatible with AGPL-3.0 and you list them in `THIRD_PARTY_LICENSES.md`.
