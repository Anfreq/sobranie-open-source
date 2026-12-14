## What and why / Что и зачем


## Checklist
- [ ] Bug fix: a **failing regression test was added first**, then the fix
- [ ] No test was weakened, skipped or deleted to get green (if a check became obsolete by an agreed change, it is replaced and the commit message says so)
- [ ] `python3 build.py && python3 test/quick_check.py` passes; full `python3 test/run_all.py` for larger changes
- [ ] Database changes are a **new migration** (`NNN_name.sql` + `NNN_rollback.sql` + isolated test); no published migration was edited
- [ ] No secrets, real e-mail addresses or real user data
- [ ] Privacy impact considered (new personal data? special-category data needs explicit consent)
- [ ] Signed-off (`git commit -s`)

## Checked how? / Как проверено
Say what was tested and what was **not** (for example: "Chromium only; not on a real iPhone").
