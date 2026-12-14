#!/usr/bin/env bash
# Защита tools/backup_and_verify.sh. Сети нет: вместо psql/pg_dump/pg_restore/initdb/pg_ctl подставляются
# заглушки, которые только фиксируют вызов. Проверяем, что любой отказ происходит ДО подключения,
# что пароль и адрес не печатаются, и что копии не попадают в репозиторий, облачные и публичные папки.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
SCRIPT="$ROOT/tools/backup_and_verify.sh"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
FAKE="$TMP/bin"; mkdir -p "$FAKE"
# psql-эмулятор: параметры options из строки подключения НЕ применяет (как Session pooler Supabase, см. supavisor#206);
# режим «только чтение» действует только после SET SESSION CHARACTERISTICS в той же сессии (как настоящая база).
# SOB_FAKE_RO=off имитирует ситуацию, когда и SET не сработал: проверка должна остановиться.
cat > "$FAKE/psql" <<'PY'
#!/usr/bin/env python3
import os, re, sys
m = os.environ.get('SOB_TEST_MARK')
if m: open(m, 'a').write('psql\n')
args = sys.argv[1:]
if '-f' in args: cmd = open(args[args.index('-f') + 1]).read()
else: cmd = args[args.index('-c') + 1] if '-c' in args else ''
# как настоящий psql: без -q печатает тег каждой команды SET (это и ломало вывод версии)
if '-q' not in args:
    for _ in re.findall(r'^SET ', cmd, re.M): print('SET')
ro = 'SESSION CHARACTERISTICS AS TRANSACTION READ ONLY' in cmd and os.environ.get('SOB_FAKE_RO') != 'off'
if 'server_version_num' in cmd: print('170012'); sys.exit(0)
if 'transaction_read_only' in cmd: print('on' if ro else 'off'); sys.exit(0)
sys.stderr.write('fake psql: запрос не поддержан\n'); sys.exit(1)
PY
chmod +x "$FAKE/psql"
printf '#!/bin/sh\n[ "$1" = "--version" ] && { echo "pg_dump (PostgreSQL) 17.12"; exit 0; }\necho "pg_dump" >> "$SOB_TEST_MARK"\nexit 1\n' > "$FAKE/pg_dump"; chmod +x "$FAKE/pg_dump"
for t in pg_restore initdb pg_ctl; do
  printf '#!/bin/sh\necho "%s" >> "$SOB_TEST_MARK"\nexit 1\n' "$t" > "$FAKE/$t"; chmod +x "$FAKE/$t"; done
PASS=0; FAIL=0; N=0
ok(){ N=$((N+1)); if [ "$1" = 1 ]; then PASS=$((PASS+1)); echo "✓ $2"; else FAIL=$((FAIL+1)); echo "✗ $2"; fi; }
TEST=abcdefghijklmnopqrst; WORK=zyxwvutsrqponmlkjihg; SECRET=SECRETPW123
# run MODE URL [BACKUP_DIR]; MODE=UNSET не задаёт SOB_MODE. Результат: OUT_TXT, RC, MARK (есть ли вызовы утилит)
run(){ local mode="$1" url="$2" bk="${3:-$TMP/bk}"
  MARK="$TMP/mark.$RANDOM$RANDOM"; rm -f "$MARK"
  local envs=(SOB_DB_URL="$url" PGBIN="$FAKE" SOB_TEST_MARK="$MARK" SOB_BACKUP_DIR="$bk")
  if [ "$mode" = UNSET ]; then OUT_TXT="$(env -u SOB_MODE "${envs[@]}" bash "$SCRIPT" 2>&1)"; RC=$?
  else OUT_TXT="$(env SOB_MODE="$mode" "${envs[@]}" bash "$SCRIPT" 2>&1)"; RC=$?; fi
}
connected(){ [ -s "$MARK" ]; }
refused(){ [ "$RC" -ne 0 ] && ! connected; }   # отказ до подключения

# --- режим и разрешённые адреса
run test "postgresql://postgres:$SECRET@db.$TEST.supabase.co:5432/postgres"
ok $([ "$RC" -ne 0 ] && connected && echo 1 || echo 0) "A прямой адрес sobranie-test проходит проверку и доходит до подключения"
run test "postgresql://postgres.$TEST:$SECRET@aws-0-eu-central-1.pooler.supabase.com:5432/postgres"
ok $([ "$RC" -ne 0 ] && connected && echo 1 || echo 0) "B pooler sobranie-test (aws-0-*.pooler.supabase.com, имя postgres.<ref>) проходит проверку"
run test "postgresql://postgres:$SECRET@db.$WORK.supabase.co:5432/postgres"
ok $(refused && echo "$OUT_TXT" | grep -q "тестовый режим" && echo 1 || echo 0) "C рабочий проект (прямой адрес): отказ до подключения"
run test "postgresql://postgres.$WORK:$SECRET@aws-0-eu-central-1.pooler.supabase.com:5432/postgres"
ok $(refused && echo 1 || echo 0) "D рабочий проект (pooler): отказ до подключения"
run test "postgresql://postgres:$SECRET@db.abcdefghijklmnopqrst.supabase.co:5432/postgres"
ok $(refused && echo 1 || echo 0) "E неизвестный проект: отказ до подключения"
run test "postgresql://postgres.$TEST:$SECRET@aws-0-eu-central-1.pooler.supabase.com:5432/postgres?application=$WORK"
ok $(refused && echo 1 || echo 0) "F рабочий ref в параметрах строки: отказ"
run test "postgresql://postgres.$WORK:$SECRET@db.$TEST.supabase.co:5432/postgres"
ok $(refused && echo 1 || echo 0) "G противоречие: хост sobranie-test, имя рабочего проекта: отказ"
run test "postgresql://postgres:$SECRET-$WORK@aws-0-eu-central-1.pooler.supabase.com:5432/postgres"
ok $(refused && echo 1 || echo 0) "H рабочий ref только в пароле: отказ"
run test "mysql://postgres:$SECRET@db.$TEST.supabase.co:5432/postgres"
ok $(refused && echo "$OUT_TXT" | grep -q "не распознана" && echo 1 || echo 0) "I неверная схема: отказ, сообщение общее"
# регрессия: совпадение имени пользователя без официального адреса Supabase недостаточно
run test "postgresql://postgres.$TEST:$SECRET@evil.example.com:5432/postgres"
ok $(refused && echo 1 || echo 0) "P имя sobranie-test у чужого хоста evil.example.com: отказ до подключения"
run test "postgresql://postgres.$TEST:$SECRET@aws-0-eu-central-1.pooler.supabase.com.evil.example:5432/postgres"
ok $(refused && echo 1 || echo 0) "Q подделка pooler-адреса (суффикс .evil.example): отказ до подключения"
run test "postgresql://postgres:$SECRET@db.$TEST.supabase.co.evil.example:5432/postgres"
ok $(refused && echo 1 || echo 0) "O подделка прямого адреса (лишний суффикс): отказ до подключения"
run test "postgresql://postgres.$TEST:$SECRET@db.$TEST.supabase.co:5432/postgres"
ok $(refused && echo 1 || echo 0) "O2 прямой адрес с именем pooler (postgres.<ref>): отказ до подключения"
# --- режим local (автотесты): только loopback; sobranie-test-режим по-прежнему отказывает loopback
run test "postgresql://postgres@127.0.0.1:5432/postgres"
ok $(refused && echo 1 || echo 0) "L1 режим test не принимает локальный адрес (защита sobranie-test не ослаблена)"
run local "postgresql://postgres:$SECRET@db.$TEST.supabase.co:5432/postgres"
ok $(refused && echo 1 || echo 0) "L2 режим local отказывает адресу Supabase до подключения"
run local "postgresql://postgres.$TEST:$SECRET@aws-1-eu-west-1.pooler.supabase.com:5432/postgres"
ok $(refused && echo 1 || echo 0) "L3 режим local отказывает pooler sobranie-test"
run local "postgresql://postgres:$SECRET@$WORK.supabase.co:5432/postgres"
ok $(refused && echo 1 || echo 0) "L4 режим local отказывает рабочему проекту"
# --- режим обязателен
run UNSET "postgresql://postgres:$SECRET@db.$TEST.supabase.co:5432/postgres"
ok $(refused && echo "$OUT_TXT" | grep -q "SOB_MODE=test" && echo 1 || echo 0) "M без SOB_MODE скрипт не запускается и не подключается"
run prod "postgresql://postgres:$SECRET@db.$TEST.supabase.co:5432/postgres"
ok $(refused && echo 1 || echo 0) "N SOB_MODE=prod (любое значение, кроме test): отказ до подключения"
# --- папка копии: не в репозиторий, не в облачные и публичные каталоги
run test "postgresql://postgres:$SECRET@db.$TEST.supabase.co:5432/postgres" "$ROOT/backups-guard-test"
ok $(refused && echo "$OUT_TXT" | grep -q "папка копии" && echo 1 || echo 0) "R папка копии внутри репозитория: отказ до подключения"
run test "postgresql://postgres:$SECRET@db.$TEST.supabase.co:5432/postgres" "$TMP/Dropbox/bk"
ok $(refused && echo "$OUT_TXT" | grep -q "папка копии" && echo 1 || echo 0) "T папка копии в облачной папке (Dropbox): отказ до подключения"
run test "postgresql://postgres:$SECRET@db.$TEST.supabase.co:5432/postgres" "$TMP/site/dist/bk"
ok $(refused && echo "$OUT_TXT" | grep -q "папка копии" && echo 1 || echo 0) "U папка копии в публичной папке (dist): отказ до подключения"
# --- утечки в вывод
run test "postgresql://postgres:$SECRET@evil.example.com:5432/postgres"
ok $(echo "$OUT_TXT" | grep -q "$SECRET" && echo 0 || echo 1) "J пароль не печатается ни в одном случае"
ok $(echo "$OUT_TXT" | grep -qE "@(db\.|aws-0)" && echo 0 || echo 1) "K адрес подключения (хост) не печатается"
# --- статические требования
ok $(grep -q "chmod 600" "$SCRIPT" && grep -q "chmod 700" "$SCRIPT" && echo 1 || echo 0) "L в скрипте есть ограничение прав копии (600/700)"
GI="$ROOT/.gitignore"
ok $(grep -qx "backups/" "$GI" && grep -qx "sobranie-backups/" "$GI" && grep -qx "\*.dump" "$GI" && grep -qx "\*.pgpass" "$GI" && echo 1 || echo 0) "S .gitignore исключает копии (backups/, sobranie-backups/, *.dump, *.pgpass)"
# --- режим «только чтение» в Session pooler (регрессия: options не применяются, проверка должна пройти через SQL)
run test "postgresql://postgres.$TEST:$SECRET@aws-0-eu-central-1.pooler.supabase.com:5432/postgres"
ok $(echo "$OUT_TXT" | grep -q "Сервер PostgreSQL 17" && ! echo "$OUT_TXT" | grep -q "только чтение" && echo 1 || echo 0) "V через pooler режим «только чтение» включается SQL-командой в той же сессии и проверка проходит"
run test "postgresql://postgres.$TEST:$SECRET@aws-0-eu-central-1.pooler.supabase.com:5432/postgres"
ok $(connected && echo 1 || echo 0) "V2 после проверки режима скрипт доходит до подключения к базе (счёт строк)"
SOB_FAKE_RO=off run test "postgresql://postgres.$TEST:$SECRET@aws-0-eu-central-1.pooler.supabase.com:5432/postgres"
ok $([ "$RC" -ne 0 ] && echo "$OUT_TXT" | grep -q "только чтение" && echo "$OUT_TXT" | grep -q "сервер сообщил: off" && ! grep -q pg_dump "$MARK" && echo 1 || echo 0) "W если режим только чтение не включился: остановка с указанием значения (off), без дампа и без пароля"
ok $(grep -q "options=" "$SCRIPT" && echo 0 || echo 1) "X в строке подключения нет параметра options (его pooler не применяет)"
ok $(grep -q "SESSION CHARACTERISTICS AS TRANSACTION READ ONLY" "$SCRIPT" && echo 1 || echo 0) "Y скрипт сам включает режим только чтение SQL-командой"
ok $(grep -q 'pg_dump" "\$RO"' "$SCRIPT" && echo 0 || echo 1) "Z pg_dump не получает старую строку с options"
# --- регрессия: точная ошибка «SET: unbound variable» (теги SET попадали в вывод версии)
run test "postgresql://postgres.$TEST:$SECRET@aws-0-eu-central-1.pooler.supabase.com:5432/postgres"
ok $(echo "$OUT_TXT" | grep -q "unbound variable" && echo 0 || echo 1) "AA вывод версии без «unbound variable»"
ok $(grep -q "^q(){ local f=" "$SCRIPT" && grep -q '\-q -X -At' "$SCRIPT" && echo 1 || echo 0) "AB запросы идут файлом -f с -q (теги SET не попадают в вывод)"
ok $(bash "$ROOT/test/backup_readonly_local_test.sh" >/dev/null 2>&1 && echo 1 || echo 0) "AC проверка на настоящем локальном PostgreSQL проходит (4/4)"
echo "ИТОГО $PASS / $N"; [ "$FAIL" -eq 0 ]
